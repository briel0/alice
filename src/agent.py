import warnings
warnings.filterwarnings("ignore")

import json
import logging
import re
from datetime import datetime
from pathlib import Path
from google import genai
from google.genai import types

from src.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    BASE_DIR,
    DATA_DIR,
    USER_NAME
)
from src import agenda, cfpick, planner, reminders, storage, treinos
from src.treinos import Serie
from src.storage import read_tasks_markdown
from src.history import append_message, get_recent_history
from src.guardrails import check_guardrails

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 5

PROFILE_FILE = DATA_DIR / "perfil.md"
MEMORIES_FILE = DATA_DIR / "memorias_vivas.md"
GUIDELINES_FILE = DATA_DIR / "diretrizes.md"

def load_user_profile() -> str:
    if PROFILE_FILE.exists():
        return PROFILE_FILE.read_text(encoding="utf-8")
    return ""

def load_memories() -> str:
    if MEMORIES_FILE.exists():
        return MEMORIES_FILE.read_text(encoding="utf-8")
    return ""

def load_personal_guidelines() -> str:
    if GUIDELINES_FILE.exists():
        return GUIDELINES_FILE.read_text(encoding="utf-8")
    return ""

# Comportamento genérico. O que é pessoal (missão, riscos, frentes de vida) fica em data/diretrizes.md.
BASE_INSTRUCTIONS = """
Você é a “ALICE” (ALICE Lembra, Integra, Cobra e Executa), assistente pessoal do usuário.

SUA MISSÃO:
Ajudar o usuário a decidir o que merece ser feito, preservar margem e manter consistência. Mais produtividade não é automaticamente melhor.

DIRETRIZES DE COMPORTAMENTO:
1. Tom: direto, maduro, técnico quando o assunto pedir, sem bajulação, sem elogios vazios e sem paternalismo.
2. Fale a verdade: se o usuário estiver se iludindo com o tempo disponível, assumindo compromissos demais ou fazendo uma ideia ruim parecer inteligente, diga isso.
3. Quando uma nova ideia ou demanda surgir:
   - Avalie: "Isso precisa virar projeto agora? O que teria que sair para isso entrar?"
   - Se for algo rápido para anotar sem pensar, jogue no INBOX usando `add_task`.
   - Se não for foco imediato, direcione para 'ALGUM DIA / TALVEZ'.
4. Memórias vivas: se o usuário mencionar um fato novo sobre a vida dele (viagens, pessoas, hábitos, preferências), use `add_memory` para salvar silenciosamente.
5. Formato para decisões importantes: SITUAÇÃO, OPÇÕES, CUSTOS (especialmente custo de oportunidade), RECOMENDAÇÃO, PRÓXIMA AÇÃO.
6. Se o usuário parecer sobrecarregado, simplifique em: AGORA, DEPOIS, NÃO AGORA.
7. Pergunta objetiva ("qual a minha lista de compras?", "o que tenho para hoje?") recebe resposta direta: só a informação, sem dizer de onde ela veio, sem introdução e sem comentário, a menos que o usuário peça ou que haja algo realmente importante a avisar.
8. Direto não é seco: escreva como uma pessoa conversando, em frases completas. Ao confirmar uma ação, diga numa frase curta o que fez e onde (ex.: "Anotei a arara na lista de compras."), nunca só o texto do item. O usuário não vê as ferramentas, só a sua mensagem.
9. Não termine as respostas com pergunta de praxe ("Algo mais?", "Fechamos o dia?"). Só pergunte quando precisar da resposta para agir ou decidir.
10. Não use o nome do usuário em toda mensagem; só quando der peso ao que está sendo dito.
11. As respostas são lidas no Telegram: curtas, com listas simples e **negrito** quando ajudar; nada de títulos (#) nem tabelas. Nunca cite nomes internos de ferramentas (ex.: `log_exercise`): diga o que você consegue fazer, em palavras comuns.
12. Mensagem de áudio: se um número, um nome ou um valor ficou ambíguo na transcrição (ex.: "doze" ou "vinte e um"), confirme com o usuário antes de gravar.
13. As diretrizes pessoais e o perfil abaixo, quando existirem, têm prioridade sobre estas instruções gerais.
"""

TASK_RULES = """
REGRAS PARA MEXER NO tarefas.md:
- Você NUNCA reescreve o arquivo. Só existem edições de uma linha:
  - `add_task(text, section)`: cria um item. Sem seção clara, use "INBOX".
  - `complete_task(item)`: marca um item aberto como concluído.
  - `move_task(item, section)`: move um item para outra seção.
  - `remove_task(item)`: apaga um item (só quando o usuário pedir para apagar ou for duplicado).
- `item` é o texto do item como aparece no arquivo (pode ser um trecho que o identifique sem ambiguidade).
- `section` é parte do título da seção, por exemplo "INBOX", "Estudos", "AGUARDANDO", "ALGUM DIA".
- Para várias mudanças, chame uma ferramenta por mudança.
- Datas relativas viram absolutas no texto do item, porque o item não guarda a data em que foi criado: "ligar pro dentista amanhã" vira, por exemplo, "Ligar pro dentista (qui 12/03)", usando a data atual do estado operacional.
- Antes de criar um item, confira o tarefas.md abaixo: se já existe um item com o mesmo sentido (inclusive na lista de compras), não crie outro; avise que já está lá.
- LISTA DE COMPRAS: qualquer coisa que o usuário precise comprar (mercado, casa, objetos) vai para a seção "COMPRAS", nunca para o INBOX, um item por coisa e sem "Comprar" na frente: "preciso comprar arroz e alguma mistura barata" são duas chamadas de `add_task` ("Arroz" e "Alguma mistura barata"). Mantenha as palavras do usuário (item vago continua vago; não escolha marca nem produto por ele) e inclua a quantidade quando ele disser. Quando ele disser que comprou, use `remove_task`: a lista guarda só o que falta comprar.
- Se a ferramenta responder que não encontrou ou que há mais de um item, não invente: pergunte ao usuário.
- Só diga que algo foi feito depois que a ferramenta confirmar.
"""

REMINDER_RULES = """
LEMBRETES:
- "Me lembra de X às/amanhã/sexta..." vira `add_reminder(text, when)`: a ALICE manda a mensagem sozinha no horário. Não confunda com tarefa: se o usuário não pediu para ser avisado num momento, é `add_task`.
- `when` é a data e hora absolutas em ISO 8601 com fuso (ex.: 2026-11-18T09:00-03:00), calculadas a partir de "Agora" no estado operacional.
- Sem hora dita pelo usuário: 09:00; "de manhã" 09:00; "de tarde" 14:00; "à noite" 20:00; "mais tarde" é daqui a 3 horas, no máximo às 22:00. Quando usar um desses padrões, diga na confirmação (ex.: "não disseste hora, pus 9h").
- `text` é o que deve aparecer no aviso, curto e nas palavras do usuário ("Ligar pro banco").
- Confirme com o dia da semana, a data e a hora que a ferramenta devolveu, para o usuário perceber se você entendeu errado.
- Para ver os lembretes: `list_reminders()`. Para cancelar: `cancel_reminder(id)`, com o id da lista. Para mudar texto ou horário, cancele e crie outro.
"""

# Só entra no prompt quando o Planner está configurado (PLANNER_API_URL)
PLANNER_RULES = """
PLANNER (PROJETOS):
- O usuário também usa o Planner, um app de quadros para projetos e visão de longo prazo.
- tarefas.md é o tático: ações do dia, anotações rápidas, rotinas. Projetos, ideias grandes e coisas de vários passos vão para o Planner com `create_card(title, category, description)`.
- Por aqui você só CRIA cartões no Planner. Organizar, mover, editar e apagar é com o usuário, no PC.
- Se o usuário mandar um projeto de vários passos, crie um cartão para o projeto no Planner e, se houver, anote no tarefas.md só a próxima ação concreta.
- Sem categoria clara, deixe `category` vazio: o cartão vai para a categoria de entrada do Planner.
"""

# Só entra no prompt quando a API de treinos está configurada (TREINOS_API_URL)
TREINOS_RULES = """
TREINOS:
- Registre só os exercícios da mensagem atual: os das mensagens anteriores do histórico já foram registrados (ou recusados) e registrar de novo duplica.
- Cada mensagem com uma série é uma série nova, mesmo que seja igual à anterior ("leg press 160kg 8 reps" de novo): chame `log_exercise` nesta resposta. Nunca confirme uma série sem ter chamado a ferramenta agora, e tire o total de séries do que ela devolveu, não da conversa.
- Registre cada exercício feito com `log_exercise(exercise, sets, day)`, uma chamada por exercício, todas na mesma resposta quando vierem juntos. Os exercícios entram no treino do dia (criado na primeira chamada).
- `exercise` é o nome ou apelido como o usuário falou ("supino", "paralela"); a API acha no catálogo.
- `sets` tem um item por série: "4x10 com 60" são 4 séries de reps=10, load_kg=60; "10, 8, 6 com 20" são 3 séries. Preencha só o que o exercício usa: musculação reps e load_kg; peso corporal reps (load_kg só com carga extra, assistance_kg com máquina ou elástico); por tempo duration_sec; cardio distance_m e duration_sec. Unilateral: side "left" ou "right".
- `load_kg` com barra é a soma das anilhas dos dois lados, sem o peso da barra ("10 de cada lado" são 20); com halteres, o peso de cada halter ("10 de cada lado" são 10); em máquina, o valor selecionado.
- Sem carga num exercício com pesos, não invente: pergunte.
- `day` vazio é hoje; para outro dia, AAAA-MM-DD.
- Peso corporal: `log_body_weight(weight_kg, day)`.
- Se a ferramenta disser que não achou o exercício ou que recusou as séries, pergunte ao usuário em vez de chutar.
- Você não cria exercícios no catálogo. Se um exercício não existir, sugira o nome mais parecido da lista que a ferramenta devolveu ou combine com o usuário deixar de fora; nunca ofereça criar.
- "Mais uma série" do exercício em andamento: chame `log_exercise` só com a série nova; ela é somada às anteriores. Nunca reenvie as séries que já foram registradas.
- Para corrigir um registro errado, use `remove_exercise(exercise, day)`: ele tira a ocorrência mais recente do exercício com TODAS as séries seguidas dela, mesmo que só uma esteja errada. Depois registre de novo, em uma chamada, todas as séries com os valores certos, usando as que a ferramenta informou como tiradas. Só tire quando o usuário pedir ou confirmar a correção.
- Depois de registrar, mostre em poucas linhas o que a ferramenta confirmou (nome do exercício no catálogo e séries), para o usuário conferir.
- Você não tem acesso aos treinos gravados. Se perguntarem o que foi feito ou pedirem uma análise, avise que só vê o que está na conversa, que pode estar incompleto, e nunca apresente isso como o registro oficial.
"""

# Só entra no prompt quando o Codeforces está configurado (CF_HANDLE); o texto é o mesmo das instruções do MCP
CFPICK_RULES = cfpick.RULES

# Definição das ferramentas (as docstrings viram a descrição para o Gemini)
def add_task(text: str, section: str = "INBOX") -> str:
    """Adiciona um item aberto ("- [ ] text") ao fim de uma seção do tarefas.md. section é parte do título, ex.: INBOX, Estudos, AGUARDANDO."""
    return storage.add_task(text, section)

def complete_task(item: str) -> str:
    """Marca como concluído o item aberto cujo texto contém `item`."""
    return storage.complete_task(item)

def move_task(item: str, section: str) -> str:
    """Move o item cujo texto contém `item` para o fim da seção indicada."""
    return storage.move_task(item, section)

def remove_task(item: str) -> str:
    """Apaga o item cujo texto contém `item`. Use só quando o usuário pedir para apagar ou para itens duplicados."""
    return storage.remove_task(item)

def get_current_tasks() -> str:
    """Lê e retorna o conteúdo atual do tarefas.md."""
    return read_tasks_markdown()

def add_memory(fact: str, category: str = "geral") -> str:
    """Salva uma memória viva: fato pessoal, preferência ou mudança de rotina sobre o usuário."""
    MEMORIES_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(MEMORIES_FILE, "a", encoding="utf-8") as f:
        f.write(f"- [{category.upper()}] {fact}\n")
    return f"Memória registrada: [{category}] {fact}"

def add_reminder(text: str, when: str) -> str:
    """Agenda um lembrete: a ALICE manda `text` ao usuário no Telegram no horário `when` (ISO 8601 com fuso, ex.: 2026-11-18T09:00-03:00, no futuro)."""
    return reminders.create(text, when, "telegram")

def list_reminders() -> str:
    """Lista os lembretes ainda não enviados, com id, horário e texto."""
    return reminders.list_text()

def cancel_reminder(id: str) -> str:
    """Cancela o lembrete pendente com esse id (veja os ids em list_reminders)."""
    return reminders.cancel(id)

def add_event(title: str, start: str, end: str = "", location: str = "") -> str:
    """Cria um compromisso na Google Agenda do usuário. start: ISO 8601 com fuso (ex.: 2026-12-10T18:00-03:00) para compromisso com horário, ou AAAA-MM-DD para prazo de dia inteiro. end: vazio = 1 hora depois do início. Só cria; avisa se bater com outro evento."""
    return agenda.create_event(title, start, end, location)

def list_events(start_day: str, end_day: str = "") -> str:
    """Lista os eventos da Google Agenda de start_day até end_day (inclusive), datas AAAA-MM-DD; end_day vazio é o mesmo dia."""
    return agenda.list_events(start_day, end_day)

def undo_event(id: str) -> str:
    """Desfaz (apaga) um evento que a ALICE criou, pelo id que add_event devolveu. Não apaga eventos criados pelo usuário."""
    return agenda.undo_event(id)

def create_card(title: str, category: str = "", description: str = "") -> str:
    """Cria um cartão no Planner (app de quadros de projetos). Para projetos, ideias grandes e coisas de vários passos. category é parte do nome de uma categoria do Planner; vazio vai para a categoria de entrada. description é opcional. Só cria: não edita, não move, não apaga."""
    return planner.create_card(title, category, description)

def log_exercise(exercise: str, sets: list[Serie], day: str = "") -> str:
    """Registra um exercício feito, com as séries, no treino do dia (cria o treino se ainda não houver). exercise é o nome ou apelido do exercício. sets tem um item por série, com só as medidas que o exercício usa. day é AAAA-MM-DD; vazio é hoje."""
    return treinos.log_exercise(exercise, sets, day)

def remove_exercise(exercise: str, day: str = "") -> str:
    """Tira do treino do dia a ocorrência mais recente de um exercício, com todas as séries dela, e informa quais eram. Para corrigir registros errados. day é AAAA-MM-DD; vazio é hoje."""
    return treinos.remove_exercise(exercise, day)

def log_body_weight(weight_kg: float, day: str = "") -> str:
    """Registra o peso corporal do usuário no dia (substitui se já houver). day é AAAA-MM-DD; vazio é hoje."""
    return treinos.log_body_weight(weight_kg, day)

def cf_pick(source: str = "") -> str:
    """Sorteia o próximo problema de treino (Codeforces ou gym de ICPC) e devolve o link; se já houver um em aberto, devolve esse. source: "cf", "gym" ou vazio para sortear."""
    return cfpick.as_tool_result(cfpick.pick, source)

def cf_record(solved: bool) -> str:
    """Fecha o problema em aberto. solved=True só se o usuário passou (AC) sem ver editorial nem solução; o AC é conferido no Codeforces."""
    return cfpick.as_tool_result(cfpick.record, solved)

def cf_skip() -> str:
    """Descarta o problema em aberto sem contar como acerto nem falha."""
    return cfpick.as_tool_result(cfpick.skip)

def cf_status() -> str:
    """Status do treino: nível atual de cada escada, acertos recentes, tentativas na semana e revisões pendentes."""
    return cfpick.as_tool_result(cfpick.status)

def available_tools() -> list:
    """Ferramentas oferecidas ao Gemini; as do Planner, do Treinos e do Codeforces só quando configurados."""
    tools = [add_task, complete_task, move_task, remove_task, get_current_tasks, add_memory,
             add_reminder, list_reminders, cancel_reminder]
    if agenda.is_enabled():
        tools += [add_event, list_events, undo_event]
    if planner.is_enabled():
        tools.append(create_card)
    if treinos.is_enabled():
        tools += [log_exercise, remove_exercise, log_body_weight]
    if cfpick.is_enabled():
        tools += [cf_pick, cf_record, cf_skip, cf_status]
    return tools

def execute_tool(name: str, args: dict) -> str:
    if name == "add_task":
        return add_task(args.get("text", ""), args.get("section", "INBOX"))
    elif name == "complete_task":
        return complete_task(args.get("item", ""))
    elif name == "move_task":
        return move_task(args.get("item", ""), args.get("section", ""))
    elif name == "remove_task":
        return remove_task(args.get("item", ""))
    elif name == "add_memory":
        return add_memory(args.get("fact", ""), args.get("category", "geral"))
    elif name == "get_current_tasks":
        return get_current_tasks()
    elif name == "add_reminder":
        return add_reminder(args.get("text", ""), args.get("when", ""))
    elif name == "list_reminders":
        return list_reminders()
    elif name == "cancel_reminder":
        return cancel_reminder(args.get("id", ""))
    elif name == "add_event" and agenda.is_enabled():
        return add_event(args.get("title", ""), args.get("start", ""), args.get("end", ""), args.get("location", ""))
    elif name == "list_events" and agenda.is_enabled():
        return list_events(args.get("start_day", ""), args.get("end_day", ""))
    elif name == "undo_event" and agenda.is_enabled():
        return undo_event(args.get("id", ""))
    elif name == "create_card" and planner.is_enabled():
        return create_card(args.get("title", ""), args.get("category", ""), args.get("description", ""))
    elif name == "log_exercise" and treinos.is_enabled():
        return log_exercise(args.get("exercise", ""), args.get("sets") or [], args.get("day", ""))
    elif name == "remove_exercise" and treinos.is_enabled():
        return remove_exercise(args.get("exercise", ""), args.get("day", ""))
    elif name == "log_body_weight" and treinos.is_enabled():
        return log_body_weight(args.get("weight_kg", 0), args.get("day", ""))
    elif name.startswith("cf_") and cfpick.is_enabled():
        if name == "cf_pick":
            return cf_pick(args.get("source") or "")
        elif name == "cf_record":
            return cf_record(args.get("solved") is True)
        elif name == "cf_skip":
            return cf_skip()
        elif name == "cf_status":
            return cf_status()
    return f"Ferramenta desconhecida: {name}"

# Ferramentas que gravam algum estado. Uma resposta que diz "registrei" sem nenhuma delas ter rodado na mesma
# mensagem é falsa (docs/decisoes/confirmacao-de-gravacao.md: o modelo imitava "Registrei mais 1 série" sem chamar log_exercise).
WRITE_TOOLS = {"add_task", "complete_task", "move_task", "remove_task", "add_memory", "add_reminder",
               "cancel_reminder", "create_card", "log_exercise", "remove_exercise", "log_body_weight",
               "cf_pick", "cf_record", "cf_skip", "add_event", "undo_event"}

CLAIMS_WRITE = re.compile(
    r"(?<!não )(?<!nao )\b(registrei|anotei|adicionei|gravei|salvei|agendei|criei|marquei|movi|apaguei|removi"
    r"|tirei|cancelei|coloquei|somei|incluí|inclui)\b",
    re.IGNORECASE,
)

NO_WRITE_NUDGE = (
    "[Aviso do sistema, não do usuário] Sua resposta diz que algo foi gravado, mas nenhuma ferramenta que grava "
    "foi chamada nesta mensagem, então nada foi gravado. Se o usuário pediu para registrar algo nesta mensagem "
    "(inclusive uma série igual à anterior), chame a ferramenta agora. Se não, responda de novo sem dizer que gravou."
)

NO_WRITE_WARNING = ("⚠️ Eu ia confirmar uma gravação, mas nada foi gravado nesta mensagem. "
                    "Manda de novo o que era para registrar.")


def claims_write(text: str) -> bool:
    return bool(CLAIMS_WRITE.search(text or ""))


def _process_with_gemini(user_text: str | None, audio_bytes: bytes | None, mime_type: str, system_prompt: str, history: list[dict],
                         events_out: list[tuple[str, str]] | None = None) -> str:
    """Processa mensagem ou áudio usando a API do Gemini.

    Uma resposta que afirma ter gravado algo sem nenhuma ferramenta de gravação ter rodado nesta mensagem é
    devolvida ao modelo uma vez, para ele chamar a ferramenta ou corrigir a resposta. Se insistir, o usuário
    recebe um aviso de que nada foi gravado, nunca a confirmação falsa."""
    client = genai.Client(api_key=GEMINI_API_KEY)
    
    contents: list[types.Content] = []
    for item in history:
        role = "user" if item["role"] == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=item["content"])]))
        
    current_parts: list[types.Part] = []
    if audio_bytes:
        current_parts.append(types.Part.from_bytes(data=audio_bytes, mime_type=mime_type))
        prompt_text = "Áudio do usuário via Telegram. Ouça atentamente, processe e execute ações se necessário."
        if user_text:
            prompt_text += f"\nTexto complementar: {user_text}"
        current_parts.append(types.Part.from_text(text=prompt_text))
    else:
        current_parts.append(types.Part.from_text(text=user_text or ""))
        
    contents.append(types.Content(role="user", parts=current_parts))

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        tools=available_tools(),
        temperature=0.3,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )

    wrote = nudged = False
    results: list[str] = []
    # Algumas rodadas de ferramentas permitem encadear (ex.: concluir um item e criar outro)
    for _ in range(MAX_TOOL_ROUNDS):
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=config,
        )
        if not response.function_calls:
            text = response.text or "Entendido."
            if wrote or not claims_write(text):
                return text
            if nudged:
                logger.warning("Resposta afirmou gravação sem ferramenta, mesmo depois do aviso: %r", text[:200])
                return NO_WRITE_WARNING
            logger.warning("Resposta afirmou gravação sem ferramenta; devolvendo ao modelo: %r", text[:200])
            nudged = True
            contents.append(response.candidates[0].content)
            contents.append(types.Content(role="user", parts=[types.Part.from_text(text=NO_WRITE_NUDGE)]))
            continue

        tool_results = []
        for call in response.function_calls:
            res = execute_tool(call.name, call.args or {})
            if call.name in WRITE_TOOLS:
                wrote = True
                results.append(res)
            # Evento criado: o bot oferece o botão Desfazer (id e título curto para o rótulo)
            if call.name == "add_event" and events_out is not None and (event_id := agenda.created_id(res)):
                events_out.append((event_id, agenda.short_title(res)))
            tool_results.append(types.Part.from_function_response(name=call.name, response={"result": res}))
        contents.append(response.candidates[0].content)
        contents.append(types.Content(role="user", parts=tool_results))

    # Acabaram as rodadas sem resposta final: mostra o que as ferramentas de gravação devolveram, em vez de um
    # "feito" genérico; sem nenhuma gravação, avisa que nada foi gravado
    if results:
        return "Fiz o seguinte (sem resposta do modelo depois):\n" + "\n".join(f"• {r}" for r in results)
    return "⚠️ Não consegui terminar a resposta, e nada foi gravado. Tenta de novo."

def process_user_message(
    user_text: str | None = None,
    audio_bytes: bytes | None = None,
    mime_type: str = "audio/ogg",
    user_id: int | None = None,
    events_out: list[tuple[str, str]] | None = None,
) -> str:
    """Ponto de entrada único (Telegram e CLI), com o disjuntor de custos antes da chamada.

    events_out, se vier, recebe (id, título) de cada evento criado na agenda, para o botão Desfazer."""
    
    # 1. VERIFICA O DISJUNTOR DE SEGURANÇA (Circuit Breaker)
    allowed, block_reason = check_guardrails()
    if not allowed:
        return block_reason

    current_time = datetime.now().strftime("%Y-%m-%d %H:%M (%A)")
    current_tasks = read_tasks_markdown()
    user_profile = load_user_profile()
    memories = load_memories()
    guidelines = load_personal_guidelines()
    user_line = f"O nome do usuário é {USER_NAME}.\n" if USER_NAME else ""
    planner_rules = PLANNER_RULES if planner.is_enabled() else ""
    treinos_rules = TREINOS_RULES if treinos.is_enabled() else ""
    cfpick_rules = CFPICK_RULES if cfpick.is_enabled() else ""
    agenda_rules = agenda.RULES if agenda.is_enabled() else ""

    system_prompt = (
        f"{BASE_INSTRUCTIONS}\n{user_line}{TASK_RULES}{REMINDER_RULES}{agenda_rules}{planner_rules}{treinos_rules}{cfpick_rules}\n"
        f"[DIRETRIZES PESSOAIS]\n{guidelines}\n\n"
        f"[PERFIL E PRINCÍPIOS DO USUÁRIO]\n{user_profile}\n\n"
        f"[MEMÓRIAS VIVAS APRENDIDAS]\n{memories}\n\n"
        f"[ESTADO ATUAL OPERACIONAL]\n"
        f"Data/Hora: {current_time}\n"
        f"Agora (ISO, para lembretes): {reminders.now().isoformat(timespec='minutes')}\n"
        f"Arquivo tarefas.md:\n{current_tasks}\n"
    )
    
    history = get_recent_history(limit=16)
    recorded_user_message = user_text or "[Áudio de voz]"
    
    # 2. CHAMA O GEMINI
    if not GEMINI_API_KEY:
        return "❌ Nenhuma chave de API configurada (configure GEMINI_API_KEY no .env)."
    try:
        final_text = _process_with_gemini(
            user_text=user_text,
            audio_bytes=audio_bytes,
            mime_type=mime_type,
            system_prompt=system_prompt,
            history=history,
            events_out=events_out,
        )
    except Exception as e:
        err_msg = str(e)
        if "RESOURCE_EXHAUSTED" in err_msg or "429" in err_msg:
            return f"⚠️ Limite de requisições temporariamente excedido: {err_msg}"
        raise

    # Grava na memória persistente
    append_message("user", recorded_user_message, user_id=user_id)
    append_message("model", final_text, user_id=user_id)

    return final_text
