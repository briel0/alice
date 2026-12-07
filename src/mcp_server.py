"""Servidor MCP da ALICE.

Pode ser consumido por:
- Claude Desktop
- Claude Code / Cline
- Antigravity
- Cursor / Neovim
- E pelo cliente interno do Telegram Bot
"""

from pathlib import Path
from mcp.server.mcpserver import MCPServer
from src import agenda, cfpick, planner, reminders
from src.config import DATA_DIR
from src.storage import (
    add_task,
    complete_task,
    move_task,
    read_tasks_markdown,
    remove_task,
    save_tasks_markdown,
)

PROFILE_FILE = DATA_DIR / "perfil.md"
MEMORIES_FILE = DATA_DIR / "memorias_vivas.md"
BLUEPRINT_FILE = DATA_DIR / "blueprint.md"

server = MCPServer(
    name="alice",
    version="1.0.0",
    description="Servidor MCP da ALICE, assistente pessoal",
    instructions=cfpick.RULES if cfpick.is_enabled() else None,
)

# --- RECURSOS (Resources) ---

@server.resource("alice://tasks")
def resource_tasks() -> str:
    """Conteúdo completo do arquivo de tarefas ativas e backlog."""
    return read_tasks_markdown()

@server.resource("alice://profile")
def resource_profile() -> str:
    """Perfil, frentes de vida, riscos e princípios do usuário."""
    if PROFILE_FILE.exists():
        return PROFILE_FILE.read_text(encoding="utf-8")
    return "Perfil não encontrado."

@server.resource("alice://blueprint")
def resource_blueprint() -> str:
    """Diretrizes operacionais e protocolos da assistente pessoal."""
    if BLUEPRINT_FILE.exists():
        return BLUEPRINT_FILE.read_text(encoding="utf-8")
    return "Blueprint não encontrado."

# --- FERRAMENTAS (Tools) ---

@server.tool(name="get_tasks", description="Retorna o arquivo tarefas.md completo com todas as seções (Inbox, Próximas Ações, Rotinas, Aguardando, Algum Dia).")
def tool_get_tasks() -> str:
    return read_tasks_markdown()

@server.tool(name="update_tasks", description="Reescreve o tarefas.md inteiro. Só para reorganizações grandes; para mudar itens, prefira add_task, complete_task, move_task e remove_task.")
def tool_update_tasks(new_markdown_content: str, reason: str = "atualização de tarefas") -> str:
    save_tasks_markdown(new_markdown_content, commit_message=f"chore: {reason}")
    return f"Tarefas atualizadas com sucesso. Motivo: {reason}"

@server.tool(name="add_to_inbox", description="Adiciona um item ou ideia rapidamente na seção INBOX do tarefas.md sem alterar o restante.")
def tool_add_to_inbox(item_text: str) -> str:
    return add_task(item_text, "INBOX")

@server.tool(name="add_task", description="Adiciona um item aberto ao fim de uma seção do tarefas.md. section é parte do título, ex.: INBOX, Estudos, AGUARDANDO.")
def tool_add_task(text: str, section: str = "INBOX") -> str:
    return add_task(text, section)

@server.tool(name="complete_task", description="Marca como concluído o item aberto cujo texto contém `item`.")
def tool_complete_task(item: str) -> str:
    return complete_task(item)

@server.tool(name="move_task", description="Move o item cujo texto contém `item` para o fim da seção indicada.")
def tool_move_task(item: str, section: str) -> str:
    return move_task(item, section)

@server.tool(name="remove_task", description="Apaga o item cujo texto contém `item`.")
def tool_remove_task(item: str) -> str:
    return remove_task(item)

@server.tool(name="get_profile", description="Retorna as regras de conduta, frentes ativas e limitações do usuário.")
def tool_get_profile() -> str:
    if PROFILE_FILE.exists():
        return PROFILE_FILE.read_text(encoding="utf-8")
    return "Perfil não configurado."

@server.tool(name="add_memory", description="Salva uma memória viva, fato aprendido, preferência ou mudança de rotina sobre o usuário.")
def tool_add_memory(fact: str, category: str = "geral") -> str:
    MEMORIES_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(MEMORIES_FILE, "a", encoding="utf-8") as f:
        f.write(f"- [{category.upper()}] {fact}\n")
    return f"Memória registrada: [{category}] {fact}"

@server.tool(name="get_memories", description="Retorna todas as memórias vivas aprendidas sobre o usuário.")
def tool_get_memories() -> str:
    if MEMORIES_FILE.exists():
        return MEMORIES_FILE.read_text(encoding="utf-8")
    return "Nenhuma memória viva registrada ainda."

@server.tool(name="add_reminder", description="Agenda um lembrete: a ALICE manda `text` ao usuário no Telegram no horário `when`, que é ISO 8601 com fuso e no futuro (ex.: 2026-11-18T09:00-03:00; o usuário está em America/Sao_Paulo). Para mudar um lembrete, cancele e crie outro.")
def tool_add_reminder(text: str, when: str) -> str:
    return reminders.create(text, when, "mcp")

@server.tool(name="list_reminders", description="Lista os lembretes ainda não enviados, com id, horário e texto.")
def tool_list_reminders() -> str:
    return reminders.list_text()

@server.tool(name="cancel_reminder", description="Cancela o lembrete pendente com esse id (veja os ids em list_reminders).")
def tool_cancel_reminder(id: str) -> str:
    return reminders.cancel(id)

# Só existem quando há token da agenda (AGENDA_TOKEN_PATH); como no Telegram, só cria e desfaz o que criou
if agenda.is_enabled():
    @server.tool(name="add_event", description="Cria um compromisso na Google Agenda do usuário (America/Sao_Paulo). start: ISO 8601 com fuso (ex.: 2026-12-10T18:00-03:00) para compromisso com horário, ou AAAA-MM-DD para prazo de dia inteiro. end: vazio = 1 hora depois. Sem repetição. Devolve a confirmação com o id e avisa se bater com outro evento. Ações do usuário (\"pagar o aluguel\") são lembretes (add_reminder), não eventos.")
    def tool_add_event(title: str, start: str, end: str = "", location: str = "") -> str:
        return agenda.create_event(title, start, end, location)

    @server.tool(name="list_events", description="Lista os eventos da Google Agenda de start_day até end_day (inclusive), datas AAAA-MM-DD; end_day vazio é o mesmo dia. No máximo 31 dias.")
    def tool_list_events(start_day: str, end_day: str = "") -> str:
        return agenda.list_events(start_day, end_day)

    @server.tool(name="undo_event", description="Desfaz (apaga) um evento criado pela ALICE, pelo id que add_event devolveu. Recusa eventos criados pelo usuário.")
    def tool_undo_event(id: str) -> str:
        return agenda.undo_event(id)

# Só existe quando o Planner está configurado (PLANNER_API_URL); como no Telegram, só cria cartões
if planner.is_enabled():
    @server.tool(name="create_card", description="Cria um cartão no Planner (app de quadros de projetos). category é parte do nome de uma categoria do Planner; vazio vai para a categoria de entrada. description é opcional. Só cria: não edita, não move, não apaga.")
    def tool_create_card(title: str, category: str = "", description: str = "") -> str:
        return planner.create_card(title, category, description)

# Só existe quando o Codeforces está configurado (CF_HANDLE); o catálogo de gyms fica só na linha de comando
if cfpick.is_enabled():
    @server.tool(name="cf_pick", description="Sorteia o próximo problema de treino de ICPC (Codeforces ou gym) e devolve só o link; se já houver um em aberto, devolve esse. Use sempre que o usuário pedir um problema, em vez de escolher um. source: \"cf\", \"gym\" ou vazio para sortear.")
    def tool_cf_pick(source: str = "") -> str:
        return cfpick.as_tool_result(cfpick.pick, source)

    @server.tool(name="cf_record", description="Fecha o problema de treino em aberto. solved=True só se o usuário passou (AC) sem ver editorial nem solução; o AC é conferido no Codeforces.")
    def tool_cf_record(solved: bool) -> str:
        return cfpick.as_tool_result(cfpick.record, solved is True)

    @server.tool(name="cf_skip", description="Descarta o problema de treino em aberto sem contar como acerto nem falha.")
    def tool_cf_skip() -> str:
        return cfpick.as_tool_result(cfpick.skip)

    @server.tool(name="cf_status", description="Status do treino de ICPC: nível de cada escada, acertos recentes, tentativas na semana e revisões pendentes.")
    def tool_cf_status() -> str:
        return cfpick.as_tool_result(cfpick.status)

if __name__ == "__main__":
    # Quando executado diretamente (ex: via Claude Desktop ou terminal), roda em modo stdio
    server.run(transport="stdio")
