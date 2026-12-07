# Confirmação de gravação que não aconteceu (antigo item 22 do backlog)

**Status:** corrigido em 22/11/2026. Teste em `tests/test_agent.py`.

## Contexto

A ALICE confirmava gravações de treino que não aconteceram. Em 19/11/2026 ela respondeu "Registrei mais 1 série de Leg press 45° (total de 4 séries)", mas a API do Treinos tinha só 3. Em 17/11/2026 já tinha confirmado 3 séries de rosca martelo e só a primeira chegou à API. As duas vezes foram "mais uma série".

Causa confirmada no `data/historico.jsonl`: a primeira série foi gravada, e nas seguintes o modelo respondeu "Registrei mais 1 série… (total de N)" sem chamar `log_exercise`, contando o total pela conversa. A ferramenta já devolvia o total certo.

## Decisão

Em `_process_with_gemini` (`src/agent.py`): se a resposta afirma uma gravação (`CLAIMS_WRITE`: "registrei", "anotei", "adicionei" etc., sem "não" antes) e nenhuma ferramenta de `WRITE_TOOLS` rodou naquela mensagem, a resposta volta uma vez ao modelo com um aviso do sistema para ele chamar a ferramenta ou responder sem afirmar. Se insistir, o usuário recebe "nada foi gravado", nunca a confirmação falsa.

- Rodadas de ferramenta esgotadas mostram o que as ferramentas de gravação devolveram, em vez do antigo "Feito" genérico.
- O prompt do treino diz que uma série igual à anterior é uma série nova e que o total vem da ferramenta.
- Vale para qualquer ferramenta que grava (tarefas, lembretes, cartões).

## Limite conhecido

A checagem olha se alguma ferramenta de gravação rodou, não se foi a certa: um `add_memory` na mesma mensagem deixaria passar um "registrei a série" falso.
