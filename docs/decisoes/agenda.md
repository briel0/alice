# Google Agenda (backlog, item 12)

**Status:** em andamento (código pronto em 07/12/2026; falta autorizar e ligar na VPS). Código em `src/agenda.py`.

## Contexto

A agenda pessoal do usuário mora no Google Calendar: é onde ficam repetição, notificação no celular e edição. O
Dojo já lê essa agenda pelo endereço secreto em iCal (card SEMANA). Faltava lançar compromissos pela conversa,
sem abrir o Calendar.

## Decisão

- **Escopo:** lançar compromissos pelo Telegram. Weekly reset com a agenda e migração dos lembretes ficam fora.
- **Autorização:** token próprio, só `calendar.events`, gerado por `scripts/agenda_autorizar.py` (mesmo fluxo do
  Gmail, função `autorizar` em `scripts/gmail_autorizar.py`) e guardado em `AGENDA_TOKEN_PATH`. Se vazar, não lê o
  e-mail; o token do Gmail continua só leitura. Descartados: um token com os dois escopos (revogar um derruba o
  outro, e o filtro passaria a carregar escrita); conta de serviço (assinar JWT com RSA exige dependência nova).
- **Grava direto**, repete na resposta a data exata e põe um botão **Desfazer** na própria mensagem. Descartado
  confirmar antes (um toque a mais toda vez, e no MCP não há botão).
- **Só cria.** Alterar ou cancelar um evento existente é com o usuário, no Calendar. Todo evento criado pela ALICE
  leva `extendedProperties.private.alice = "1"`; `undo_event` só apaga eventos com essa marca, então nem o botão
  nem o MCP apagam um evento do usuário. O id do evento é gerado aqui, então um pedido repetido não duplica.
- **Tipos:** compromisso com horário (sem fim, 1 hora; mais de 24 h é recusado como erro de data) e prazo de dia
  inteiro (`start` = AAAA-MM-DD; no Dojo vira a linha PRAZOS). Sem repetição: séries se criam no Calendar.
- **Lembrete ou evento:** uma entrada, dois destinos. O que acontece num horário com o usuário presente, ou um
  prazo, vai para a agenda (📅); ação do usuário ou "me lembra" é lembrete (⏰); na dúvida, a ALICE pergunta. A
  resposta sempre diz onde gravou. Sem aviso duplicado no Telegram para eventos: o Calendar já notifica.
  Descartados: tudo na agenda (perde feito/+1h/amanhã e enche a semana de ações) e tudo em lembretes (perde a
  semana visível).
- **Falta informação:** sem fim, 1 hora; dia sem hora, prazo; sem dia, pergunta.
- **Leitura:** `list_events(start_day, end_day)`, até 31 dias, e aviso de conflito ao criar (só eventos com
  horário; prazo não conflita). Avisa e cria mesmo assim.
- **Canais:** Telegram e MCP (`add_event`, `list_events`, `undo_event`). O MCP não carrega o `alice.env`, por
  isso o token fica no caminho padrão (`.cache/calendar-token.json`, dono `alice`, `600`), que bot e MCP leem.
- **Integração opcional:** sem o arquivo do token, as ferramentas e as regras do prompt não entram.

## Limites / próximos passos

- O card SEMANA do Dojo coleta de hora em hora: um evento novo leva até 1 h para aparecer lá (no Calendar, na
  hora). Incômodo anotado; resolver no Dojo.
- Depois de algumas semanas de uso: cancelar e mover uma ocorrência (com busca e confirmação por botão), e usar a
  agenda no weekly reset.
