"""Google Agenda (docs/decisoes/agenda.md): criar, avisar conflito, listar e desfazer só o que a ALICE criou."""
import json
from datetime import datetime

import httpx
import pytest

from src import agenda
from src.reminders import TZ

AGORA = datetime(2026, 12, 7, 14, 0, tzinfo=TZ)  # uma segunda


@pytest.fixture
def google(tmp_path, monkeypatch):
    """API do Google falsa: guarda os eventos em memória e registra os pedidos."""
    token = tmp_path / "calendar-token.json"
    token.write_text(json.dumps({"client_id": "c", "client_secret": "s", "refresh_token": "r"}))
    monkeypatch.setattr(agenda, "AGENDA_TOKEN_PATH", token)
    monkeypatch.setattr(agenda, "_access", None)
    estado = {"eventos": {}, "pedidos": [], "tokens": 0}

    def responder(request: httpx.Request) -> httpx.Response:
        estado["pedidos"].append((request.method, request.url.path))
        if request.url.host == "oauth2.googleapis.com":
            estado["tokens"] += 1
            return httpx.Response(200, json={"access_token": "a", "expires_in": 3600})
        assert request.headers["Authorization"] == "Bearer a"
        caminho = request.url.path.split("/events", 1)[1]
        if request.method == "POST":
            evento = json.loads(request.content)
            estado["eventos"][evento["id"]] = evento
            return httpx.Response(200, json=evento)
        if request.method == "GET" and not caminho:
            inicio = datetime.fromisoformat(request.url.params["timeMin"])
            fim = datetime.fromisoformat(request.url.params["timeMax"])
            itens = []
            for e in estado["eventos"].values():
                a = e["start"].get("dateTime") or e["start"]["date"] + "T00:00-03:00"
                b = e["end"].get("dateTime") or e["end"]["date"] + "T00:00-03:00"
                if datetime.fromisoformat(a) < fim and datetime.fromisoformat(b) > inicio:
                    itens.append(e)
            return httpx.Response(200, json={"items": itens})
        evento = estado["eventos"].get(caminho.strip("/"))
        if evento is None:
            return httpx.Response(404)
        if request.method == "DELETE":
            del estado["eventos"][caminho.strip("/")]
            return httpx.Response(204)
        return httpx.Response(200, json=evento)

    monkeypatch.setattr(agenda, "_client_factory", lambda: httpx.Client(transport=httpx.MockTransport(responder)))
    return estado


def test_cria_compromisso_com_uma_hora_por_padrao_e_marca(google):
    msg = agenda.create_event("Reunião  do sumo", "2026-12-10T18:00-03:00", at=AGORA)
    assert msg.startswith("Evento criado na agenda: qui 10/12 18:00–19:00 · Reunião do sumo"), msg
    [evento] = google["eventos"].values()
    assert evento["extendedProperties"]["private"] == {"alice": "1"}
    assert agenda.created_id(msg) == evento["id"]
    assert agenda.short_title(msg) == "Reunião do sumo"


def test_prazo_vira_dia_inteiro(google):
    msg = agenda.create_event("Inscrição da competição", "2026-12-11", at=AGORA)
    assert "sex 11/12 · prazo · Inscrição da competição" in msg
    [evento] = google["eventos"].values()
    assert evento["start"] == {"date": "2026-12-11"} and evento["end"] == {"date": "2026-12-12"}


def test_recusa_passado_sem_fuso_e_fim_antes_do_inicio(google):
    assert "já passou" in agenda.create_event("X", "2026-12-07T10:00-03:00", at=AGORA)
    assert "sem fuso" in agenda.create_event("X", "2026-12-10T18:00", at=AGORA)
    assert "depois do início" in agenda.create_event("X", "2026-12-10T18:00-03:00", "2026-12-10T17:00-03:00", at=AGORA)
    assert "24 horas" in agenda.create_event("X", "2026-12-10T18:00-03:00", "2026-12-12T18:00-03:00", at=AGORA)
    assert "já passou" in agenda.create_event("X", "2026-12-06", at=AGORA)
    assert not google["eventos"]


def test_avisa_conflito_mas_cria(google):
    agenda.create_event("Aula", "2026-12-10T19:00-03:00", "2026-12-10T20:30-03:00", at=AGORA)
    msg = agenda.create_event("Reunião", "2026-12-10T19:30-03:00", at=AGORA)
    assert "⚠ Bate com: qui 10/12 19:00–20:30 · Aula" in msg
    assert len(google["eventos"]) == 2


def test_prazo_no_dia_nao_conta_como_conflito(google):
    agenda.create_event("Entrega", "2026-12-10", at=AGORA)
    assert "Bate com" not in agenda.create_event("Reunião", "2026-12-10T18:00-03:00", at=AGORA)


def test_lista_periodo(google):
    agenda.create_event("Reunião", "2026-12-10T18:00-03:00", location="Laboratório", at=AGORA)
    agenda.create_event("Entrega", "2026-12-11", at=AGORA)
    msg = agenda.list_events("2026-12-10", "2026-12-11", at=AGORA)
    assert "qui 10/12 18:00–19:00 · Reunião (Laboratório)" in msg
    assert "sex 11/12 · prazo · Entrega" in msg
    assert agenda.list_events("2026-12-12", at=AGORA) == "Nada na agenda em sáb 12/12."
    assert "no máximo" in agenda.list_events("2026-12-01", "2027-01-31", at=AGORA)


def test_desfaz_so_o_que_a_alice_criou(google):
    msg = agenda.create_event("Reunião", "2026-12-10T18:00-03:00", at=AGORA)
    google["eventos"]["dousuario"] = {"id": "dousuario", "summary": "Aula",
                                      "start": {"dateTime": "2026-12-10T19:00-03:00"},
                                      "end": {"dateTime": "2026-12-10T20:00-03:00"}}
    assert "não foi criado pela ALICE" in agenda.undo_event("dousuario")
    assert "dousuario" in google["eventos"]
    assert agenda.undo_event(agenda.created_id(msg)).startswith("Evento desfeito: qui 10/12")
    assert list(google["eventos"]) == ["dousuario"]
    assert agenda.undo_event(agenda.created_id(msg)) == "Esse evento não existe mais."
    assert agenda.undo_event("../calendars") == "Id de evento inválido."


def test_token_renovado_uma_vez(google):
    agenda.create_event("A", "2026-12-10T18:00-03:00", at=AGORA)
    agenda.list_events("2026-12-10", at=AGORA)
    assert google["tokens"] == 1


def test_token_revogado_vira_mensagem(google, monkeypatch):
    def recusa(request):
        return httpx.Response(400, json={"error": "invalid_grant"})
    monkeypatch.setattr(agenda, "_client_factory", lambda: httpx.Client(transport=httpx.MockTransport(recusa)))
    msg = agenda.create_event("A", "2026-12-10T18:00-03:00", at=AGORA)
    assert "autorizar de novo" in msg


def test_agente_devolve_id_do_evento_para_o_botao(monkeypatch):
    from google.genai import types
    from src import agent

    def resposta(parts, chamadas=None, texto=None):
        content = types.Content(role="model", parts=parts)
        return type("R", (), {"function_calls": chamadas, "text": texto,
                              "candidates": [type("C", (), {"content": content})()]})()

    fc = types.FunctionCall(name="add_event", args={"title": "Reunião", "start": "2026-12-10T18:00-03:00"})
    fila = [resposta([types.Part(function_call=fc)], chamadas=[fc]),
            resposta([types.Part.from_text(text="📅 Marquei na agenda.")], texto="📅 Marquei na agenda.")]

    class Falso:
        def __init__(self, **kw):
            self.models = self

        def generate_content(self, model, contents, config):
            return fila.pop(0)

    monkeypatch.setattr(agent.genai, "Client", Falso)
    monkeypatch.setattr(agent, "available_tools", lambda: [])
    monkeypatch.setattr(agent, "execute_tool", lambda nome, args:
                        "Evento criado na agenda: qui 10/12 18:00–19:00 · Reunião (id: abc123)")
    eventos: list = []
    texto = agent._process_with_gemini("reunião quinta 18h", None, "", "", [], events_out=eventos)
    assert texto == "📅 Marquei na agenda."
    assert eventos == [("abc123", "Reunião")]
