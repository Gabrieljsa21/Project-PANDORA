"""Telas do jogo clicadas por uma interação de mentira: preço mostrado igual
ao cobrado, tetos, limite de 25 opções, clique repetido e escolha de série."""
import asyncio

import pytest

from discord_falso import Interacao, botao, clicar, seletor
from pandora import cidade, gacha, itens, paineis
from pandora.paineis import comum, equipe
from pandora.paineis import series as telas_series

pytestmark = pytest.mark.usefixtures("xp_curva_fixa")

GUILD, JOGADOR = 1, 2
SALDO = 50_000_000
AREAS = itens.AREAS_CONSTRUCAO


@pytest.fixture(autouse=True)
def _ambiente(banco, monkeypatch):
    """Conta com o desconto máximo (25%) e saldo para tudo. O XP ganho não
    sobe o nível no meio do teste, e nenhuma classe é pedida à GAIA."""
    async def sem_classificar(_personagem):
        return True, None

    monkeypatch.setattr(gacha, "revelar_classe", sem_classificar)
    monkeypatch.setattr(cidade, "atualizar_snapshot_bonus", lambda *_a: None)
    with banco.conexao() as conn:
        conn.execute(
            "INSERT INTO colecao_progressao (guild_id, user_id, nivel) VALUES (?, ?, 1000)", (str(GUILD), str(JOGADOR)),
        )
    banco.creditar_wishards(GUILD, JOGADOR, SALDO, "teste")
    banco.creditar_soulstone(GUILD, JOGADOR, SALDO, "teste")


def _saldo(banco):
    return banco.saldo_wishards(GUILD, JOGADOR)


def _personagens(banco, quantidade, serie="Série Teste", raridade=3, dono=None):
    with banco.conexao() as conn:
        base = conn.execute("SELECT COALESCE(MAX(fonte_id), 0) AS n FROM colecao_personagens").fetchone()["n"]
    fontes = range(base + 1, base + 1 + quantidade)
    banco.importar_personagens([{
        "fonte_id": f, "slug": f"p-{f}", "nome": f"Personagem {f}", "serie": serie,
        "genero": "feminino", "popularidade": 100_000 - f,
    } for f in fontes])
    with banco.conexao() as conn:
        conn.execute("UPDATE colecao_personagens SET raridade = ? WHERE fonte_id > ?", (raridade, base))
        ids = [linha["id"] for linha in conn.execute("SELECT id FROM colecao_personagens WHERE fonte_id > ? ORDER BY fonte_id", (base,))]
    if dono is not None:
        for personagem_id in ids:
            assert banco.reivindicar(GUILD, personagem_id, dono)
    return ids


async def _escolher(tela, valor):
    return await clicar(seletor(tela.view), JOGADOR, valor, mensagem=tela)


async def _confirmar(tela, vezes=1):
    sim = botao(tela.view, "Sim, confirmar")
    return await asyncio.gather(*(clicar(sim, JOGADOR, mensagem=tela) for _ in range(vezes)))


def _texto(tela):
    return tela.content or tela.embeds[0].description


# --------------------------------------------------------------------------
# Preço mostrado = preço cobrado, uma vez só mesmo com clique repetido
# --------------------------------------------------------------------------

_COMPRAS_EM_LOTE = ["Treinamento da Coleção", "Maestria da Coleção", *(d["nome"] for d in itens.ITENS_LOJA.values())]


@pytest.mark.parametrize("rotulo", _COMPRAS_EM_LOTE)
def testar_loja_cobra_o_que_mostra_e_ignora_clique_repetido(banco, rotulo):
    async def rodar():
        loja = paineis.ViewLoja(GUILD, JOGADOR)
        abertura = await clicar(botao(loja, rotulo), JOGADOR)
        view = abertura.tela.view
        opcoes = seletor(view).options
        assert len(opcoes) == 25
        escolha = await _escolher(abertura.tela, opcoes[19].value)
        preco = view.custo_exibido
        assert preco > 0 and banco.fmt_numero(preco) in opcoes[19].description
        assert banco.fmt_numero(preco) in escolha.tela.content
        await _confirmar(escolha.tela, vezes=3)
        assert SALDO - _saldo(banco) == preco

    asyncio.run(rodar())


def testar_garantir_cobra_o_que_mostra(banco):
    async def rodar():
        loja = paineis.ViewLoja(GUILD, JOGADOR)
        garantir = next(b for b in loja.children if "Garantir" in (b.label or ""))
        tela = (await clicar(garantir, JOGADOR)).tela
        escolha = await _escolher(tela, 5)
        preco = banco.preco_garantia(5, 0.25)
        assert preco < banco.PRECOS_GARANTIA[5] and banco.fmt_numero(preco) in escolha.tela.content
        await _confirmar(escolha.tela, vezes=2)
        assert SALDO - _saldo(banco) == preco

    asyncio.run(rodar())


def testar_item_que_encareceu_com_a_tela_aberta_nao_cobra(banco):
    chave = next(iter(itens.ITENS_LOJA))

    async def rodar():
        fluxo = equipe._fluxo_comprar_item_view(GUILD, str(JOGADOR), chave)
        abertura = Interacao(JOGADOR)
        await fluxo(abertura)
        escolha = await _escolher(abertura.tela, 1)
        assert itens.comprar_item(GUILD, JOGADOR, chave, 20)[0]  # outra tela comprou antes
        antes = _saldo(banco)
        resposta, = await _confirmar(escolha.tela)
        assert "Nada foi cobrado" in resposta.tela.content
        assert _saldo(banco) == antes and banco.quantidade_item(GUILD, JOGADOR, chave) == 20

    asyncio.run(rodar())


@pytest.mark.parametrize("rotulo, moeda, campo", [
    ("Upar Nível", "saldo_wishards", "Nível"), ("Aumentar Afinidade", "saldo_soulstone", "Afinidade"),
])
def testar_card_da_personagem_cobra_o_que_mostra(banco, rotulo, moeda, campo):
    _personagens(banco, 1, raridade=5, dono=JOGADOR)
    saldo = getattr(banco, moeda)

    async def rodar():
        card = await paineis._ViewNivel.criar(GUILD, str(JOGADOR))
        embed = card.montar_embed()
        anunciado = next(c.value for c in embed.fields if c.name == campo)
        tela = (await clicar(botao(card, rotulo), JOGADOR)).tela
        opcoes = seletor(tela.view).options
        # O "próximo" do card é o mesmo preço da primeira opção da lista.
        proximo = opcoes[0].description.removeprefix("Custo total: ")
        assert proximo in anunciado
        assert opcoes[-1].value == "10"
        antes = saldo(GUILD, JOGADOR)
        escolha = await _escolher(tela, 10)
        preco = tela.view.custo_exibido
        assert banco.fmt_numero(preco) in _texto(escolha.tela)
        await _confirmar(escolha.tela, vezes=2)
        assert antes - saldo(GUILD, JOGADOR) == preco
        assert "máxim" in next(c.value for c in card.montar_embed().fields if c.name == campo)
        assert botao(card, rotulo).disabled

    asyncio.run(rodar())


def testar_comprar_tudo_resume_o_valor_debitado(banco):
    ids = _personagens(banco, 3, raridade=4)

    async def rodar():
        navegador = await telas_series._ViewNavegarSerie.criar(GUILD, JOGADOR, "Série Teste")
        tela = (await clicar(botao(navegador, "Comprar Tudo"), JOGADOR)).tela
        preco = 3 * banco.preco_loja(4, 0.25)
        assert banco.fmt_numero(preco) in tela.content
        confirmar = botao(tela.view, "Confirmar")
        primeira, segunda = await asyncio.gather(clicar(confirmar, JOGADOR), clicar(confirmar, JOGADOR))
        assert segunda.tela is None
        assert f"por {banco.fmt_numero(preco)} WiShards" in primeira.tela.content
        assert SALDO - _saldo(banco) == preco
        assert all(banco.dono_do_personagem(GUILD, i) == str(JOGADOR) for i in ids)

    asyncio.run(rodar())


# --------------------------------------------------------------------------
# Construção: teto, 25 opções e tela desatualizada
# --------------------------------------------------------------------------

async def _abrir_construcao(fluxo, area):
    abertura = Interacao(JOGADOR)
    await fluxo(GUILD, str(JOGADOR))(abertura)
    return (await _escolher(abertura.tela, area)).tela


def testar_teto_de_construcao_sobe_de_50_para_100_so_com_todas_as_areas(banco):
    for area in AREAS[:-1]:
        banco.subir_construcao(GUILD, JOGADOR, area, 50)
    ultima = AREAS[-1]
    banco.subir_construcao(GUILD, JOGADOR, ultima, 40)
    assert banco.teto_atual_construcao(GUILD, JOGADOR) == 50

    async def rodar():
        abertura = Interacao(JOGADOR)
        await equipe._fluxo_upar_construcao_direto(GUILD, str(JOGADOR))(abertura)
        assert [o.value for o in seletor(abertura.tela.view).options] == [ultima]
        tela = (await _escolher(abertura.tela, ultima)).tela
        assert [int(o.value) for o in seletor(tela.view).options] == list(range(41, 51))
        await _confirmar((await _escolher(tela, 50)).tela)

    asyncio.run(rodar())
    assert banco.teto_atual_construcao(GUILD, JOGADOR) == 100


def testar_construcao_cobra_o_que_mostra_com_25_opcoes(banco):
    async def rodar():
        tela = await _abrir_construcao(equipe._fluxo_upar_construcao_direto, AREAS[0])
        assert len(seletor(tela.view).options) == 25
        escolha = await _escolher(tela, 12)
        preco = tela.view.custo_exibido
        assert preco == itens.custo_total_construcao(0, 12)
        await _confirmar(escolha.tela, vezes=3)
        assert SALDO - _saldo(banco) == preco
        assert banco.nivel_construcao(GUILD, JOGADOR, AREAS[0]) == 12

    asyncio.run(rodar())


@pytest.mark.parametrize("fluxo", [equipe._fluxo_upar_construcao_direto, equipe._fluxo_usar_upgrade_construcao])
def testar_construcao_com_tela_velha_nao_gasta(banco, fluxo):
    banco.adicionar_item(GUILD, JOGADOR, "upgrade_construcao", 30)

    async def rodar():
        escolha = await _escolher(await _abrir_construcao(fluxo, AREAS[0]), 3)
        banco.subir_construcao(GUILD, JOGADOR, AREAS[0], 10)  # subiu por outra tela
        resposta, = await _confirmar(escolha.tela)
        assert "Nada foi gasto" in resposta.tela.content

    asyncio.run(rodar())
    assert banco.nivel_construcao(GUILD, JOGADOR, AREAS[0]) == 10
    assert _saldo(banco) == SALDO and banco.quantidade_item(GUILD, JOGADOR, "upgrade_construcao") == 30


def testar_cancelar_depois_de_confirmar_nao_responde_de_novo():
    chamadas = []

    async def confirmar(_interacao):
        chamadas.append("sim")
        await asyncio.sleep(0)

    async def rodar():
        view = comum._ViewConfirmar(confirmar)
        _sim, nao = await asyncio.gather(
            clicar(botao(view, "Sim, confirmar"), JOGADOR), clicar(botao(view, "Cancelar"), JOGADOR),
        )
        assert nao.tela is None and nao.adiada

    asyncio.run(rodar())
    assert chamadas == ["sim"]


# --------------------------------------------------------------------------
# Navegação acima de 25 e escolha de série
# --------------------------------------------------------------------------

@pytest.mark.parametrize("tela", ["card", "serie"])
def testar_navegacao_e_busca_passam_de_25(banco, tela):
    ids = _personagens(banco, 60, dono=JOGADOR if tela == "card" else None)

    async def rodar():
        if tela == "card":
            view, modal = await paineis._ViewNivel.criar(GUILD, str(JOGADOR)), comum._ModalBuscarPosicaoOuNome
        else:
            view = await telas_series._ViewNavegarSerie.criar(GUILD, JOGADOR, "Série Teste")
            modal = telas_series._ModalBuscarPosicaoOuNomeSerie
        await view._ir_bloco_seguinte(Interacao(JOGADOR))
        assert view._indice_global == 25 and len(view._select.options) == 25
        for texto, esperado in (("60", 59), ("999", 59), (f"Personagem {60 - 7}", None)):
            busca = modal(view)
            busca.consulta_texto._value = texto
            interacao = Interacao(JOGADOR)
            await busca.on_submit(interacao)
            assert interacao.tela.view is view
            if esperado is not None:
                assert view._indice_global == esperado and len(view._select.options) == 10
            else:
                assert view.personagem["nome"] == texto
        assert len(ids) == view._total == 60

    asyncio.run(rodar())


def _enviar_serie(view, texto, serie_atual=None):
    async def rodar():
        modal = telas_series._ModalDefinirSerieFavorita(view, 1, serie_atual)
        modal.serie._value = texto
        interacao = Interacao(JOGADOR)
        await modal.on_submit(interacao)
        return interacao
    return rodar()


def _serie_do_slot(banco):
    return next(i["serie"] for i in telas_series.series_favoritas.listar(GUILD, str(JOGADOR)) if i["slot"] == 1)


def testar_serie_ambigua_abre_lista_e_so_grava_a_escolhida(banco):
    for numero in range(30):
        _personagens(banco, 1, serie=f"Naruto {numero:02d}")
    _personagens(banco, 1, serie="Bleach")

    async def rodar():
        view = await telas_series._ViewSeriesFavoritas.criar(GUILD, JOGADOR)
        await _enviar_serie(view, "bleach")
        assert _serie_do_slot(banco) == "Bleach"  # nome exato entra direto

        ambigua = await _enviar_serie(view, "naruto")
        opcoes = seletor(ambigua.tela.view).options
        assert len(opcoes) == 25 and _serie_do_slot(banco) == "Bleach"
        await _escolher(ambigua.tela, opcoes[3].value)
        assert _serie_do_slot(banco) == opcoes[3].label

        nenhuma = await _enviar_serie(view, "xyzxyz")
        assert "Nenhuma série" in nenhuma.tela.content and _serie_do_slot(banco) == opcoes[3].label

        await _enviar_serie(view, "")
        assert _serie_do_slot(banco) is None

    asyncio.run(rodar())


def testar_slot_com_serie_de_nome_longo_abre_o_modal(banco):
    longa = "Uma série de nome comprido " * 6
    longa = longa.strip()
    _personagens(banco, 1, serie=longa)

    async def rodar():
        view = await telas_series._ViewSeriesFavoritas.criar(GUILD, JOGADOR)
        banco.definir_serie_favorita(GUILD, str(JOGADOR), 1, longa)
        await view._atualizar()
        clique = await clicar(seletor(view), JOGADOR, 1)
        assert clique.modal.serie.default == longa[:100]
        # Reenviar o texto cortado oferece a série certa.
        reenvio = await _enviar_serie(view, longa[:100])
        await _escolher(reenvio.tela, 0)
        assert _serie_do_slot(banco) == longa

    asyncio.run(rodar())


def testar_series_completas_conta_so_serie_ativa_inteira(banco):
    _personagens(banco, 3, serie="Completa", dono=JOGADOR)
    _personagens(banco, 2, serie="Incompleta", dono=JOGADOR)
    _personagens(banco, 1, serie="Incompleta")
    _personagens(banco, 2, serie="De ninguém")
    assert banco.metricas_colecionador(GUILD, JOGADOR)["series_completas"] == 1
