# TODO - Project PANDORA

Só pendências. O histórico do que cada item implementou está no
`CHANGELOG.md` e em `docs/ARQUITETURA.md`.

## Tarefas

### Ver ao vivo o que só foi testado por script (2026-08-29 a 2026-11-10)

**Prioridade:** Média | **Complexidade:** Baixa

Estas telas foram validadas por script ou por cópia do banco, sem clique
no Discord. Item que o uso já confirmou sai da lista; problema encontrado
vira tarefa própria. Preço cobrado, tetos, limite de 25 opções, navegação,
escolha de série e auto-coleta têm teste automático desde a 0.5.2; falta
ver a aparência e a resposta no Discord.

- **Base 0.3.0:** `/pandora` e cada botão do hub, `/merge`, ⭐ num roll
  favorita, compras debitando certo, log com `[ERIS]`/`[PANDORA]`.
- **Cidade:** "💰 Upar Construção" (preço por faixa, bônus atualizando na
  hora), dropdown com no máximo 25 níveis e teto subindo de 50 para 100,
  tela de cada área (marcos e "📊 Detalhes do cálculo"), área sem upgrade
  já em Lv1, "📈 Progressão" antes de "🔄 Atualizar".
- **Loja:** "🏗️ Upgrade de Construção" fora da lista de compra; busca por
  nome em "Comprar".
- **Favoritas (💖 Waifus):** navegação ◀️/▶️ e dropdown de slot,
  "💪 Fortalecer" por patamar com custo acumulado, Fortalecimento que
  persiste ao trocar a personagem, Ascensão.
- **Séries Favoritas:** bônus com Afinidade, select único de slot,
  desambiguação de nome, troca sem cooldown, compra de slot.
- **Navegador de Série:** posição/bloco/busca em série com mais de 25,
  Maximizar Nível/Afinidade só da série, Comprar Tudo, classe revelada na
  compra, card reeditado depois da ação.
- **🔍 Personagem (0.5.2):** o card abrindo, com "🔄 Atualizar" na última
  linha; posição, blocos de 25, busca por nome e número.
- **Perfil:** Favoritos e Wishlist, Auto-claim/Ranking/Conquistas, limiares
  das 17 conquistas fazendo sentido numa conta desenvolvida.
- **Troca:** valor de loja e mínimo do bot.
- **Wishlist:** remoção de vários itens de uma vez.
- **Auto-coleta por usuário:** rola no :50/:55 gastando a cota real, e
  nada acontece se a pessoa já rolou antes.
- **World Boss (0.5.2):** o chefe aparecendo no canal às 10h, 14h, 18h ou 22h
  depois de reiniciar o ERIS; XP da vitória em "📈 Progressão", imagem da 5★.
- **Desconto de Progressão (0.4.0):** preço com desconto igual ao cobrado em
  Comprar, Garantir, itens, Upgrade de rolls/claims, Upar Nível/Afinidade
  e Comprar Tudo da série.
- **Busca (0.4.0):** `/personagem Shia Haulia` e a busca da Loja pelo nome
  original.

### Conquista "Desejo Realizado" parada desde a fusão da Wishlist

**Prioridade:** Média | **Complexidade:** Baixa

`db.metricas_colecionador` conta as obtidas na tabela antiga
`colecao_wishlist`, que não recebe mais nada; a Wishlist de hoje grava em
`colecao_favoritas`. Trocar a fonte pagaria marcos atrasados, e favorito
marcado depois da posse passaria a contar. Decidir o que vale como "obtida
da Wishlist" antes de mudar.

## Roadmap

- **Andares da Torre gerados por IA:** motor de dificuldade determinístico,
  a GAIA escolhe blocos de um catálogo fechado de mecânicas e um validador
  confere. Hoje a Torre é fórmula geométrica de Power-alvo com rotação
  fixa de restrições. Escopo proposto para a primeira versão, à espera do
  aval do usuário: o Power-alvo continua na fórmula; a GAIA escolhe só o
  nome do andar e uma ou duas mecânicas de um catálogo de cerca de dez; o
  validador simula o andar e recusa o que passar da faixa de vitória atual;
  o andar gerado fica gravado e igual para todos; sem GAIA ou com recusa,
  vale a rotação de hoje. Começa em um andar a cada dez.
- **Classes civis para a Cidade** (Ferreiro, Mercador...): só se fizer
  sentido; hoje as classes de combate já cobrem as funções.
