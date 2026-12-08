# TODO - Project PANDORA

Só pendências. O histórico do que cada item implementou está no
`CHANGELOG.md` e em `docs/ARQUITETURA.md`.

## Tarefas

### Ver ao vivo o que só foi testado por script (2026-08-29 a 2026-11-10)

**Prioridade:** Média | **Complexidade:** Baixa

Estas telas foram validadas por script ou por cópia do banco, sem clique
no Discord. Item que o uso já confirmou sai da lista; problema encontrado
vira tarefa própria.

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
- **🔍 Personagem:** posição, blocos de 25, busca por nome e número.
- **Perfil:** Favoritos e Wishlist, Auto-claim/Ranking/Conquistas, limiares
  das 17 conquistas fazendo sentido numa conta desenvolvida.
- **Troca:** valor de loja e mínimo do bot.
- **Wishlist:** remoção de vários itens de uma vez.
- **Auto-coleta por usuário:** rola no :50/:55 gastando a cota real, e
  nada acontece se a pessoa já rolou antes.
- **World Boss:** XP da vitória em "📈 Progressão", imagem da 5★.
- **Desconto de Progressão (0.4.0):** preço com desconto igual ao cobrado em
  Comprar, Garantir, itens, Upgrade de rolls/claims, Upar Nível/Afinidade
  e Comprar Tudo da série.
- **Busca (0.4.0):** `/personagem Shia Haulia` e a busca da Loja pelo nome
  original.

## Roadmap

- **Andares da Torre gerados por IA:** motor de dificuldade determinístico,
  a GAIA escolhe blocos de um catálogo fechado de mecânicas e um validador
  confere. Hoje a Torre é fórmula geométrica de Power-alvo com rotação
  fixa de restrições.
- **Classes civis para a Cidade** (Ferreiro, Mercador...): só se fizer
  sentido; hoje as classes de combate já cobrem as funções.
