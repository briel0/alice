# Backlog

Itens abertos, uma a três linhas cada: o que é, o estado e o próximo passo. O raciocínio (alternativas, motivos, histórico) fica em `docs/decisoes/`.

Regras: os números não mudam nem são reaproveitados (o código cita "item 14"); item concluído sai daqui, e se a decisão valer guardar, vira um arquivo em `docs/decisoes/`.

## Bugs e dívida técnica

2. Gemini síncrono, rodando em `asyncio.to_thread` (o event loop e os lembretes não travam). Migrar para `client.aio` é melhoria. Os updates são processados um por vez; só os botões dos lembretes (`block=False`) passam na frente.
3. `/tarefas` quebra se o arquivo passar de 4096 caracteres; `/hoje` é igual a `/tarefas`.
4. `guardrails.py` não conta nada desde que o caminho do Claude saiu (22/11/2026, issue #1): os contadores de `data/usage_tracker.json` ficam em zero. Decidir se passa a contar as chamadas ao Gemini ou se sai.
5. Registrar em cada mensagem de `data/historico.jsonl` o canal de origem (`telegram` ou `cli`).
23. Exercício fora do catálogo do Treinos: as séries vão para o INBOX e às vezes caem no exercício anterior ou num parecido. Cada caso custou uma migration no Treinos (skill `corrigir-treino`). Correção nas duas pontas: no Treinos, rota para criar exercício do usuário (o schema já tem `user_id`); na ALICE, quando `resolve` não achar, buscar apelidos parecidos (inverso/invertido, singular/plural), depois perguntar se é exercício novo e criar pela rota, nunca trocar por um parecido sem perguntar.

## Funcionalidades

8. Planner: ler os cartões existentes (por categoria e dentro de um cartão); hoje `src/planner.py` só cria. Marcado como prioridade em 31/10/2026.
9. Backup do banco do Planner: hoje só o snapshot da VM cobre. Avaliar `pg_dump` diário junto do `deploy/bin/alice-backup`, indo para o repositório privado de dados.
10. Gastos. Marcado como prioridade em 31/10/2026. Nada decidido (onde guardar, categorias, forma de pagamento, parcelas); começar pelo minimundo, uma decisão de cada vez. Fase 1: registrar pela conversa ("gastei 42,90 no iFood, almoço"). Fase 2: capturar pelas notificações do banco, usando o app Android e o Tailscale do item 14; valor e estabelecimento extraídos por código (a descrição de um Pix vem na notificação e não é confiável), nunca o texto bruto para o agente com ferramentas.
11. Treinos: responder "quanto peguei da última vez?" com só `exercise_history(exercício, n)`. Adiado: reavaliar depois de 2 ou 3 semanas de treinos registrados e tirar do backlog se o usuário não sentir falta.
12. Avisos proativos: MVP de lembretes avulsos em produção (`docs/decisoes/lembretes.md`). Próximos, nada decidido: lembretes recorrentes (campo `repetir` reservado); insistir quando ignorado (`resolvido_em`); avisos do treino de Codeforces (`cfpick.status`); inbox acumulado e tarefas paradas (cuidado com spam); prazos no texto das tarefas. Google Agenda: criar, ler e desfazer o que criou (`docs/decisoes/agenda.md`); falta autorizar e ligar na VPS.
13. Diário de decisões do usuário: `data/decisoes.md` (privado), com decisão, data, motivo e expectativa, gravado por uma ferramenta `add_decision`. Aos 30, 60 e 90 dias a ALICE pergunta se funcionou e anota a resposta junto. Depende do item 12. Criar o exemplo em `examples/`.
14. Filtro de notificações e e-mails (`docs/decisoes/filtro-notificacoes.md`): Gmail em produção, em modo sombra. Próximo: tirar do modo sombra; depois, o WhatsApp como segunda fonte (app Android + Tailscale) e a resposta com aprovação.
15. Knowledge base (`docs/decisoes/knowledge-base.md`): fase 1 com `data/kb/*.md` e busca por palavras. Não passa na frente dos itens 8 e 10.
16. Tailscale entre celular, PC e VPS: painel e Planner no celular sem túnel SSH, e transporte do item 14. Grátis no plano pessoal (confirmar limites); custa RAM na VM e exige verificação em duas etapas na conta.
17. Estética no Telegram (o bot só controla conteúdo e perfil). Por ordem de custo: foto, descrição e boas-vindas pelo BotFather; fundo escuro com âmbar no chat (do usuário); poucos emojis por assunto no prompt, partindo do `claude-mod/`; imagens no visual do Dojo. Mais tarde: figurinhas e Mini App (exige HTTPS; testar com o item 16). Emojis personalizados parecem exigir um nome de usuário da Fragment: confirmar.

## Ideias futuras (nada decidido)

6. Interface de voz no PC: microfone e alto-falante, com acesso às tarefas e memórias.
7. Depois de validar a voz no PC: Echo Dot ou hardware próprio (Alexa Skill, privacidade, custos, backend 24/7).
18. Front ou app próprio da ALICE, centralizando conversa e painel. Pontos de partida: o Dojo, o app Android do item 14 e o Tailscale do item 16. O Telegram continua funcionando.
19. Trocar o Gemini por um modelo aberto (Gemma ou parecido). A VM de 512 MB não roda modelo local; avaliar onde roda, se o ganho de privacidade vale, se aguenta ferramentas e áudio, e o custo. Trocar por partes, começando pelo classificador (sem ferramentas), com o modelo configurável por variável de ambiente.
20. Radar de novidades: resumo semanal, no máximo uns 5 itens, só com o que se aplica aos projetos e ao backlog, dizendo por que importa. Fase 1: changelogs do que o usuário já usa (Claude Code, Gemini, python-telegram-bot, Android/Kotlin, Tailscale). Reaproveita a estrutura do item 14 (coleta por código, classificação sem ferramentas). Depende do item 12.
21. "For you": recomendações a partir do estado do ecossistema (inbox parado, dias sem Codeforces), poucas e só quando houver o que dizer. A primeira (próximo treino) já está no Dojo desde 19/11/2026 (decisão 17 do `AGENTS.md` do Dojo). Falta decidir o canal (Telegram, item 12, ou interface própria, item 18) e o limite de itens.
