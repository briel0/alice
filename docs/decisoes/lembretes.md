# Avisos proativos e lembretes (backlog, item 12)

**Status:** MVP em produção desde 17/11/2026 (lembretes avulsos, "me lembra amanhã às 9h"). Código em `src/reminders.py`.

## Como funciona

Loop asyncio no processo do bot (a cada 30 s) lê `data/lembretes.json` e manda os vencidos com os botões ✅ Feito / ⏰ +1h / 📅 Amanhã 9h.

- Lembretes criados pelo Gemini ou pelo MCP (`add_reminder`, `list_reminders`, `cancel_reminder`). O LLM converte a data em ISO com fuso, o código valida (futuro, com fuso) e a resposta repete a data absoluta.
- Sem hora dita: 9h (tarde 14h, noite 20h).
- `/lembretes` lista com botão de cancelar.
- Atrasados (bot fora do ar) saem todos, marcados, agrupados se forem mais de 3.
- Commit em `data/.git` só na criação e no cancelamento.

## Descartados

- `JobQueue` do python-telegram-bot: APScheduler a mais na RAM, jobs só em memória.
- Timer do systemd: um processo por disparo, e os botões voltariam ao bot de qualquer jeito.
- SQLite, por enquanto: a interface de `src/reminders.py` permite trocar, agora que o filtro (item 14) trouxe um banco.
