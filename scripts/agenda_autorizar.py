"""Autoriza a ALICE a criar e ler eventos da Google Agenda (escopo calendar.events). Roda uma vez, no PC.

Uso:
    uv run python scripts/agenda_autorizar.py caminho/do/client_secret.json [saida.json]

Usa o mesmo cliente OAuth ("App para computador") do Gmail, mas gera um token separado, só com
calendar.events: se ele vazar, não dá acesso ao e-mail, e o token do Gmail continua só leitura. O script abre o
navegador, você aceita só a agenda, e ele grava client_id, client_secret e refresh_token em saida.json (padrão:
.cache/calendar-token.json, fora do Git). Depois copie para a VPS (AGENDA_TOKEN_PATH) e apague a cópia do PC.

A API do Google Calendar precisa estar ativada no projeto do Google Cloud (passo a passo em deploy/README.md).
Só biblioteca padrão. Não imprime o token.
"""
from gmail_autorizar import autorizar

ESCOPO = "https://www.googleapis.com/auth/calendar.events"

if __name__ == "__main__":
    autorizar(ESCOPO, ".cache/calendar-token.json", __doc__)
