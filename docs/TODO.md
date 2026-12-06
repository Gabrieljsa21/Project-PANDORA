# TODO - Project PANDORA

Só pendências. O histórico do que cada item implementou está no
`CHANGELOG.md` e em `docs/ARQUITETURA.md`.

## Decisões do usuário

### `andar_atual_torre` inflado (2026-09-06)

**Prioridade:** Alta | **Complexidade:** Baixa (manter) / Média (migrar)

Com o Power corrigido, o andar honesto da conta testada é cerca de 104,
mas `andar_atual_torre` segue em 398 (acumulado na época dos bugs de CP;
a Torre nunca reduz andar). Opções: (1) manter, e a conta só volta a
avançar quando o Power alcançar; (2) script que recalcula o andar de
todas as contas pelo Power real. A (1) é o comportamento de hoje.

### Nível de Progressão inflado em duas contas (2026-12-06)

**Prioridade:** Média | **Complexidade:** Baixa (manter) / Média (migrar)

Antes do piso de 150 XP (0.3.5), conta com pouca Cultura subia quase um
nível por XP. Duas das três contas estão nos níveis 6.976 e 3.947 (a
principal está no 223), e o nível alimenta rolls, claims e chance de
raridade. Mesma escolha da Torre: (1) manter, já que agora sobem no ritmo
certo; (2) recalcular o nível pelo XP total do ledger
(`colecao_xp_progressao_ledger`) com a regra atual.

### Duas personagens fora do catálogo (2026-09-06)

**Prioridade:** Baixa | **Complexidade:** Baixa

Gwendolyn Stacy (Spider-Gwen) e Shia Haulia não aparecem no catálogo com
nenhuma grafia. Decidir se vale adicionar à mão.

## Tarefas

### Desconto de Nível de Progressão nos outros custos (2026-09-06)

**Prioridade:** Baixa | **Complexidade:** Média

Hoje o desconto (`db.desconto_por_nivel_progressao`) vale só em
Treinamento Global e Potencial da Coleção. Falta: Loja (Comprar,
Garantir raridade, Upgrade de Rolls/Claims, `itens.custo_total_item`) e
Upar Nível/Afinidade, individual e em massa
(`torre.investir_nivel_em_massa`/`investir_afinidade_em_massa`). As
funções de custo são puras e rodam em loop na coleção inteira: calcular
o desconto uma vez fora do loop, nunca por personagem (N+1 de consulta
já causou "GAIA não respondeu a tempo").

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

## Roadmap

- **Andares da Torre gerados por IA:** motor de dificuldade determinístico,
  a GAIA escolhe blocos de um catálogo fechado de mecânicas e um validador
  confere. Hoje a Torre é fórmula geométrica de Power-alvo com rotação
  fixa de restrições.
- **Classes civis para a Cidade** (Ferreiro, Mercador...): só se fizer
  sentido; hoje as classes de combate já cobrem as funções.
