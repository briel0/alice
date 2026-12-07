# Decisões

Um arquivo por assunto, com o raciocínio por trás do que foi feito ou decidido: o que se escolheu, o que se descartou e por quê. Só é lido quando alguém vai mexer naquele assunto; o `AGENTS.md` e o `docs/backlog.md` ficam curtos por causa disso.

| Arquivo | Assunto | Status |
|---|---|---|
| `filtro-notificacoes.md` | Filtro de notificações e e-mails (item 14) | Gmail em produção; WhatsApp decidido |
| `lembretes.md` | Avisos proativos e lembretes (item 12) | MVP em produção |
| `agenda.md` | Google Agenda: criar, ler e desfazer (item 12) | Em andamento |
| `confirmacao-de-gravacao.md` | Confirmação falsa de gravação (antigo item 22) | Corrigido |
| `knowledge-base.md` | Knowledge base (item 15) | Proposta |

## Formato

```markdown
# Assunto (backlog, item N)

**Status:** proposta | em andamento | em produção | corrigido | substituído por <arquivo>

## Contexto        (o problema, com datas)
## Decisão         (o que se escolheu; "Descartados: X (motivo)")
## Limites / próximos passos
```

- Decisão nova sobre um assunto existente entra no arquivo dele, com a data. Se ela troca uma anterior, edite a anterior para dizer o que vale agora, em vez de deixar as duas versões convivendo.
- Nada de dado pessoal: o repositório é público.
