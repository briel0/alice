"""Google Agenda (opcional): a ALICE cria compromissos, lê a agenda e desfaz o que ela mesma criou.

Decisões em docs/decisoes/agenda.md. Resumo: só CRIA (alterar e apagar evento existente é com o usuário, no
Calendar); evento com horário ou prazo de dia inteiro, sem repetição; sem horário de fim, 1 hora; antes de
criar, avisa se bate com outro evento, mas cria mesmo assim. Todo evento criado aqui leva a marca
`alice=1` nas propriedades privadas, e só esses podem ser desfeitos.

Token próprio, só com o escopo calendar.events (scripts/agenda_autorizar.py), separado do token do Gmail.
Fala com a API pelo httpx, sem a biblioteca do Google, como o filtro de e-mails.
"""
import json
import time
import urllib.parse
import uuid
from datetime import date, datetime, timedelta

import httpx

from src.config import AGENDA_CALENDAR_ID, AGENDA_TOKEN_PATH
from src.reminders import TZ, WEEKDAYS, fmt_when, now

API = "https://www.googleapis.com/calendar/v3"
TOKEN_URL = "https://oauth2.googleapis.com/token"
TIMEOUT = 20
DEFAULT_DURATION = timedelta(hours=1)
MAX_DURATION = timedelta(hours=24)  # mais que isso é quase certamente data de fim errada
MAX_LIST_DAYS = 31
MARK = {"alice": "1"}

_access: str | None = None
_expires = 0.0
# Trocado nos testes por um cliente com transporte falso
_client_factory = lambda: httpx.Client(timeout=TIMEOUT, headers={"User-Agent": "alice-agenda"})


def is_enabled() -> bool:
    return AGENDA_TOKEN_PATH.exists()


class AgendaError(Exception):
    """Falha ao falar com o Google: vira mensagem para o modelo repassar, nunca derruba a conversa."""


def _token(client: httpx.Client) -> str:
    global _access, _expires
    if _access and time.time() < _expires - 60:
        return _access
    cred = json.loads(AGENDA_TOKEN_PATH.read_text(encoding="utf-8"))
    r = client.post(TOKEN_URL, data={
        "client_id": cred["client_id"],
        "client_secret": cred["client_secret"],
        "refresh_token": cred["refresh_token"],
        "grant_type": "refresh_token",
    })
    if r.status_code in (400, 401) and "invalid_grant" in r.text:
        raise AgendaError("o Google recusou o acesso à agenda (token revogado); é preciso autorizar de novo")
    r.raise_for_status()
    data = r.json()
    _access = data["access_token"]
    _expires = time.time() + int(data.get("expires_in", 3600))
    return _access


def _call(method: str, path: str, **kwargs) -> httpx.Response:
    """Uma chamada à API, renovando o token uma vez se ele expirou no meio."""
    global _access
    with _client_factory() as client:
        url = f"{API}/calendars/{urllib.parse.quote(AGENDA_CALENDAR_ID, safe='')}{path}"
        r = client.request(method, url, headers={"Authorization": f"Bearer {_token(client)}"}, **kwargs)
        if r.status_code == 401:
            _access = None
            r = client.request(method, url, headers={"Authorization": f"Bearer {_token(client)}"}, **kwargs)
        return r


# --- Datas ---

def _parse_point(value: str) -> datetime | date | str:
    """Data e hora com fuso (compromisso) ou só a data AAAA-MM-DD (prazo); senão, a mensagem de erro."""
    value = (value or "").strip()
    if len(value) == 10:
        try:
            return date.fromisoformat(value)
        except ValueError:
            return f"Data inválida: '{value}'. Use AAAA-MM-DD para prazo."
    try:
        dt = datetime.fromisoformat(value)
    except ValueError:
        return f"Data inválida: '{value}'. Use ISO 8601 com fuso (ex.: 2026-11-18T18:00-03:00) ou AAAA-MM-DD."
    if dt.tzinfo is None:
        return f"Data sem fuso: '{value}'. Inclua o fuso, ex.: 2026-11-18T18:00-03:00."
    return dt.astimezone(TZ)


def _fmt_day(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]} {d:%d/%m}"


def _fmt_event(event: dict) -> str:
    """Ex.: 'qui 10/12 18:00–19:00 · Reunião (Laboratório)' ou 'sex 11/12 · prazo · Inscrição'."""
    title = event.get("summary") or "(sem título)"
    place = f" ({event['location']})" if event.get("location") else ""
    start, end = event.get("start", {}), event.get("end", {})
    if "date" in start:
        return f"{_fmt_day(date.fromisoformat(start['date']))} · prazo · {title}{place}"
    a = datetime.fromisoformat(start["dateTime"]).astimezone(TZ)
    b = datetime.fromisoformat(end["dateTime"]).astimezone(TZ)
    until = f"{b:%H:%M}" if b.date() == a.date() else fmt_when(b)
    return f"{fmt_when(a)}–{until} · {title}{place}"


def _events_between(start: datetime, end: datetime) -> list[dict]:
    r = _call("GET", "/events", params={
        "timeMin": start.isoformat(), "timeMax": end.isoformat(), "singleEvents": "true",
        "orderBy": "startTime", "maxResults": 250, "timeZone": "America/Sao_Paulo",
    })
    if r.status_code >= 400:
        raise AgendaError(f"o Google respondeu {r.status_code} ao listar a agenda")
    return [e for e in r.json().get("items", []) if e.get("status") != "cancelled"]


# --- Operações ---

def create_event(title: str, start: str, end: str = "", location: str = "", at: datetime | None = None) -> str:
    """Cria o evento e devolve a confirmação com data absoluta e id; se bater com outro evento, avisa."""
    at = at or now()
    title = " ".join((title or "").split())
    if not title:
        return "Falta o título do compromisso."
    begin = _parse_point(start)
    if isinstance(begin, str):
        return begin

    body: dict = {"summary": title, "extendedProperties": {"private": MARK}}
    if location.strip():
        body["location"] = location.strip()
    conflicts: list[dict] = []

    try:
        if isinstance(begin, datetime):
            if begin <= at:
                return f"O horário {fmt_when(begin)} já passou (agora é {fmt_when(at)})."
            finish = _parse_point(end) if end.strip() else begin + DEFAULT_DURATION
            if isinstance(finish, str):
                return finish
            if not isinstance(finish, datetime) or finish <= begin:
                return "O fim precisa ser data e hora depois do início."
            if finish - begin > MAX_DURATION:
                return "O compromisso passaria de 24 horas: confira o horário de fim."
            body["start"] = {"dateTime": begin.isoformat(), "timeZone": "America/Sao_Paulo"}
            body["end"] = {"dateTime": finish.isoformat(), "timeZone": "America/Sao_Paulo"}
            conflicts = [e for e in _events_between(begin, finish) if "dateTime" in e.get("start", {})]
        else:
            if begin < at.date():
                return f"O dia {_fmt_day(begin)} já passou."
            # Prazo: evento de dia inteiro (no Dojo, aparece na linha PRAZOS). O fim do Google é exclusivo.
            body["start"] = {"date": begin.isoformat()}
            body["end"] = {"date": (begin + timedelta(days=1)).isoformat()}

        # Id gerado aqui (hex é base32hex válido): um pedido repetido não duplica o evento
        body["id"] = uuid.uuid4().hex
        r = _call("POST", "/events", json=body)
        if r.status_code >= 400:
            return f"Não consegui criar o evento: o Google respondeu {r.status_code}."
        event = r.json()
    except AgendaError as e:
        return f"Não consegui falar com a agenda: {e}."
    except httpx.HTTPError as e:
        return f"Não consegui falar com a agenda ({e.__class__.__name__})."

    msg = f"Evento criado na agenda: {_fmt_event(event)} (id: {event['id']})"
    if conflicts:
        msg += "\n⚠ Bate com: " + "; ".join(_fmt_event(e) for e in conflicts)
    return msg


def list_events(start_day: str, end_day: str = "", at: datetime | None = None) -> str:
    """Os eventos de start_day até end_day (inclusive), ambos AAAA-MM-DD; end_day vazio é o mesmo dia."""
    at = at or now()
    try:
        first = date.fromisoformat((start_day or "").strip() or at.date().isoformat())
        last = date.fromisoformat(end_day.strip()) if end_day.strip() else first
    except ValueError:
        return "Use datas AAAA-MM-DD."
    if last < first:
        return "O fim vem antes do início."
    if (last - first).days >= MAX_LIST_DAYS:
        return f"Peça no máximo {MAX_LIST_DAYS} dias de uma vez."
    start = datetime.combine(first, datetime.min.time(), TZ)
    end = datetime.combine(last + timedelta(days=1), datetime.min.time(), TZ)
    try:
        events = _events_between(start, end)
    except AgendaError as e:
        return f"Não consegui ler a agenda: {e}."
    except httpx.HTTPError as e:
        return f"Não consegui ler a agenda ({e.__class__.__name__})."
    period = _fmt_day(first) if first == last else f"{_fmt_day(first)} a {_fmt_day(last)}"
    if not events:
        return f"Nada na agenda em {period}."
    return f"Agenda, {period}:\n" + "\n".join(f"- {_fmt_event(e)}" for e in events)


def undo_event(event_id: str) -> str:
    """Apaga um evento criado pela ALICE. Evento sem a marca (criado pelo usuário) nunca é apagado."""
    event_id = (event_id or "").strip()
    if not event_id or not event_id.isalnum():
        return "Id de evento inválido."
    try:
        r = _call("GET", f"/events/{event_id}")
        if r.status_code in (404, 410):
            return "Esse evento não existe mais."
        if r.status_code >= 400:
            return f"Não consegui achar o evento: o Google respondeu {r.status_code}."
        event = r.json()
        if event.get("status") == "cancelled":
            return "Esse evento já tinha sido apagado."
        if (event.get("extendedProperties") or {}).get("private", {}).get("alice") != "1":
            return "Esse evento não foi criado pela ALICE: só o usuário apaga, no Calendar."
        r = _call("DELETE", f"/events/{event_id}")
        if r.status_code not in (200, 204, 410):
            return f"Não consegui apagar: o Google respondeu {r.status_code}."
    except AgendaError as e:
        return f"Não consegui falar com a agenda: {e}."
    except httpx.HTTPError as e:
        return f"Não consegui falar com a agenda ({e.__class__.__name__})."
    return f"Evento desfeito: {_fmt_event(event)}"


def created_id(result: str) -> str | None:
    """O id que create_event pôs na confirmação, para o bot oferecer o botão Desfazer."""
    if not result.startswith("Evento criado na agenda:") or "(id: " not in result:
        return None
    return result.split("(id: ", 1)[1].split(")", 1)[0]


def short_title(result: str) -> str:
    """O título do evento a partir da confirmação, curto, para o rótulo do botão."""
    line = result.split("\n", 1)[0].rsplit(" (id: ", 1)[0]
    title = line.rsplit(" · ", 1)[-1]
    return title if len(title) <= 28 else title[:27] + "…"


RULES = """
AGENDA (GOOGLE AGENDA):
- Você tem dois destinos para coisas com data, e o usuário não escolhe: você decide.
  - Algo que ACONTECE num horário, com o usuário presente (reunião, aula, prova, consulta, treino marcado com alguém, viagem), ou um PRAZO ("inscrição até sexta"), vai para a agenda: `add_event`.
  - Uma AÇÃO do usuário que precisa de um cutucão ("pagar o aluguel", "mandar mensagem pro fulano"), ou qualquer pedido que comece com "me lembra", é lembrete: `add_reminder`.
  - Na dúvida entre os dois, pergunte em uma frase curta antes de gravar.
- `start` em ISO 8601 com fuso (ex.: 2026-12-10T18:00-03:00), calculado a partir de "Agora" no estado operacional. Sem horário de fim, deixe `end` vazio: vira 1 hora. Com dia mas sem hora, é prazo: `start` = AAAA-MM-DD. Sem dia, NÃO grave: pergunte o dia.
- Não crie eventos repetidos ("toda terça"): diga que repetição se cria no Calendar.
- Ao confirmar, diga onde gravou e repita o que a ferramenta devolveu (dia da semana, data e horário), ex.: "📅 Marquei na agenda: qui 10/12 18:00–19:00 · Reunião do sumo." Para lembrete, comece com "⏰". Se a ferramenta avisou que bate com outro evento, diga qual.
- Você só CRIA. Para mudar ou cancelar um evento que já existia, diga que é no Calendar. `undo_event(id)` só desfaz o que você mesma criou (o usuário também tem um botão Desfazer na mensagem).
- "O que eu tenho amanhã?", "estou livre quinta à noite?": `list_events(start_day, end_day)` com datas AAAA-MM-DD, e responda só com o que interessa.
"""
