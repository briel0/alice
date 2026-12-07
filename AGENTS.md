# AGENTS.md

Instruções para agentes de IA (Claude Code, Codex, Antigravity etc.) trabalhando neste repositório.

## O que é

**ALICE**: bot de Telegram que atua como **assistente pessoal**. Recebe texto/áudio, raciocina com Gemini e mantém tarefas em Markdown. Também expõe o mesmo estado por um servidor MCP.

## Repositório público + dados privados (regra principal)

Este repositório é **público** e contém só código genérico. Tudo que é pessoal vive em `data/`, que é ignorada pelo git e tem seu próprio repositório **privado**.

- **Nunca** coloque dado pessoal no código, nos docs, nos testes ou em mensagens de commit: nomes de pessoas, empresas, faculdade, rotina, tarefas reais, IPs, IDs de Telegram, caminhos da máquina do dono.
- O que é específico do dono vai em arquivos de `data/` (`perfil.md`, `diretrizes.md`, `blueprint.md`), nunca em constantes do código. O código se refere a ele como "o usuário"; o nome vem de `USER_NAME`.
- Exemplos genéricos desses arquivos ficam em `examples/`. Se mudar o formato de um arquivo de `data/`, atualize o exemplo.
- Nunca rode `git add -f` em nada de `data/`.
- Antes de commitar, confira o diff procurando dados pessoais.

## Stack e comandos

- Python >= 3.14, gerenciado com `uv` (venv em `.venv/`)
- `python-telegram-bot` (async), `google-genai`, `python-dotenv`, `mcp`, `rich`
- Instalar deps: `uv sync`
- Rodar o bot: `uv run python main.py` (requer `.env`, ver `.env.example`)
- CLI: `uv run python -m src.cli` · MCP: `uv run python -m src.mcp_server`
- Checagem rápida de imports: `uv run python -c "import src.bot, src.mcp_server"`
- Testes: `uv run pytest` (`tests/test_reminders.py`, `tests/test_notificacoes.py`, que inclui o teste da fronteira do filtro, e `tests/test_agent.py`, que cobre a checagem de gravação de `docs/decisoes/confirmacao-de-gravacao.md`). Não há linter. O `claude-mod/` tem testes próprios (`claude plugin test claude-mod`).

## Estrutura

```
main.py            ponto de entrada (chama src.bot.run_bot)
src/config.py      variáveis de ambiente e paths
src/bot.py         handlers do Telegram (texto, voz, comandos)
src/agent.py       prompt genérico, chamadas ao Gemini e ferramentas
src/storage.py     tarefas.md: leitura, edições de uma linha e auto-commit em data/.git
src/mcp_server.py  servidor MCP (stdio)
src/cli.py         CLI no terminal
src/guardrails.py  limites diários de uso
src/history.py     histórico da conversa (data/historico.jsonl)
src/planner.py     cliente da API do Planner (opcional): só cria cartões
src/treinos.py     cliente da API do Treinos (opcional): registra e tira exercícios do treino do dia, grava peso
src/cfpick.py      sorteio de problemas do Codeforces para treino de ICPC (opcional, CF_HANDLE); estado em data/cfpick/, cache em .cache/
src/notificacoes/  filtro de e-mails (item 14): Gmail só leitura, regras, classificador sem ferramentas, alertas e resumos; nunca importa o agente
scripts/           utilitários de linha de comando (gmail_autorizar.py e agenda_autorizar.py: OAuth, uma vez no PC)
src/reminders.py   lembretes avulsos em data/lembretes.json (bot e MCP escrevem, com trava em .cache/); o bot envia os vencidos
src/agenda.py      Google Agenda (opcional, token em AGENDA_TOKEN_PATH): cria, lista e desfaz só o que criou
tests/             testes pytest
examples/          modelos genéricos dos arquivos de data/
deploy/            serviço systemd, wrappers e backup para rodar numa VM
claude-mod/        identidade visual da ALICE dentro do Claude Code
```


## Convenções

- Código e comentários em português, como o código existente. Mensagens de commit no estilo Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`).
- Imports absolutos a partir de `src` (`from src.config import ...`).
- Mantenha simples. Não adicione frameworks, camadas ou features que não foram pedidas.
- Configuração nova vai em `src/config.py` lida do `.env`, e a chave correspondente vai em `.env.example`.
- Integrações opcionais (Planner, Treinos, Codeforces, Agenda) só entram nas ferramentas e no prompt quando estão configuradas (`PLANNER_API_URL`, `TREINOS_API_URL`, `CF_HANDLE`, o arquivo de `AGENDA_TOKEN_PATH`).
- O catálogo de gyms do Codeforces (`gym-discover`) só é montado pela linha de comando: é demorado e nunca vira ferramenta do Gemini.
- O agente do Telegram só edita tarefas linha a linha (`add_task`, `complete_task`, `move_task`, `remove_task`). Não devolva ao Gemini uma ferramenta que reescreva o arquivo inteiro; reescrita completa só existe no MCP (`update_tasks`).

## Segurança

- Nunca commite `.env`, tokens, chaves ou `.pem`. Nunca leia nem exiba o conteúdo do `.env`.
- Não edite `data/tarefas.md` manualmente sem pedido explícito: é o estado do bot.

## Trabalho com vários agentes ao mesmo tempo

Mais de um agente pode estar operando neste diretório simultaneamente.

- Antes de editar, rode `git status` e confira se o arquivo não tem mudanças não commitadas de outro agente.
- Evite editar o mesmo arquivo que outro agente; se precisar, avise o dono do repositório.
- Faça commits pequenos e focados, só quando o dono pedir, adicionando arquivos específicos (`git add <arquivo>`), nunca `git add -A`/`git add .`.

## Skills do projeto

Skills ficam em `.agents/skills/` (fonte única; `.claude/skills/` só aponta para lá). Se sua ferramenta não as descobrir sozinha, leia o `SKILL.md` correspondente quando a tarefa casar:

- `project-health` — checagem do estado do projeto, problemas de arquitetura e próximos passos. Use quando pedirem avaliação, health check, "o que falta" ou próximos passos.
- `corrigir-treino` — audita um treino registrado (API do Treinos × conversa × INBOX) e corrige séries perdidas, confirmações fantasmas e exercícios fora do catálogo. Use quando pedirem para analisar, conferir ou corrigir um treino.

## Backlog e decisões

- `docs/backlog.md`: itens abertos, numerados. Leia quando a tarefa for "o que falta" ou mexer num item.
- `docs/decisoes/`: o porquê de cada assunto (alternativas descartadas, motivos, datas). Leia o arquivo do assunto antes de mudar o que ele cobre.

## Manter a documentação curta

Este arquivo é carregado em toda sessão; cada linha custa contexto.

- Aqui entra só o que vale para qualquer tarefa: regras, comandos, estrutura, convenções. Mantenha abaixo de ~8 KB.
- Backlog: uma a três linhas por item. O raciocínio vai para `docs/decisoes/<assunto>.md`, não para o item.
- Item concluído sai do backlog no mesmo commit da correção; o git guarda o histórico.
- Decisão que substitui outra edita a anterior, em vez de acumular as duas.
- Se uma instrução daqui ficou errada, corrija no mesmo commit em que o código mudou.
