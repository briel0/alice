# Knowledge base (backlog, item 15)

**Status:** proposta, não implementada. Não passa na frente dos itens 8 e 10.

Conteúdo maior que as memórias vivas, consultado sob demanda em vez de entrar inteiro no prompt (`memorias_vivas.md` continua com os fatos curtos sobre o usuário). Falta decidir o que será guardado: notas e anotações de estudo cabem na fase 1; PDFs, livros ou centenas de documentos exigem extração de texto e embeddings.

## Fase 1

Arquivos em `data/kb/*.md` (privado, já coberto pelo backup), com exemplo genérico em `examples/`, e `src/kb.py` com `search_notes(query)` (busca por palavras, reaproveitando `storage.normalize`), `read_note(name)` e `add_note(title, content)` (cria sem sobrescrever). Mesmas ferramentas no Telegram e no MCP. Sem dependência nova.

## Fase 2, só se a busca por palavras falhar na prática

Embeddings pela API do Gemini, com pgvector num schema separado no Postgres da VPS (confirmar se a extensão pode ser instalada na instância; incluir o schema no `pg_dump` do item 9). Os `.md` continuam sendo a fonte da verdade e o índice pode ser recriado. Nada de modelo local nem de serviço dedicado de vetores, por causa da RAM.

## Conteúdo externo

PDF, página e e-mail não são confiáveis: ficam fora da fase 1 e, quando entrarem, passam antes por uma chamada sem ferramentas, como no filtro (item 14). O trecho consultado vai para o Gemini, então documentos sensíveis ficam de fora ou com acesso restrito.
