"""Desconto de Nível de Progressão: vale na Loja, nos upgrades e em Upar
Nível/Afinidade, sem baixar o XP ganho. E o envio tolerante a falha de rede
das Views."""
import asyncio

import aiohttp
import pytest

from pandora import itens, torre
from pandora.ui_base import enviar_sem_falhar

pytestmark = pytest.mark.usefixtures("xp_curva_fixa")

GUILD, JOGADOR = 1, 2
NIVEL_DESCONTO_MAXIMO = 1000  # 1000 // 20 * 0,5% = 25%, o teto


def _definir_nivel(banco, nivel):
    with banco.conexao() as conn:
        conn.execute(
            "INSERT INTO colecao_progressao (guild_id, user_id, nivel) VALUES (?, ?, ?) "
            "ON CONFLICT(guild_id, user_id) DO UPDATE SET nivel = excluded.nivel",
            (str(GUILD), str(JOGADOR), nivel),
        )


def _criar_personagem(banco, raridade, fonte_id):
    banco.importar_personagens([{
        "fonte_id": fonte_id, "slug": f"p-{fonte_id}", "nome": f"Personagem {fonte_id}", "serie": "Série Teste",
        "genero": "feminino", "popularidade": 10,
    }])
    with banco.conexao() as conn:
        conn.execute("UPDATE colecao_personagens SET raridade = ? WHERE fonte_id = ?", (raridade, fonte_id))
        return conn.execute("SELECT id FROM colecao_personagens WHERE fonte_id = ?", (fonte_id,)).fetchone()["id"]


def testar_aplicar_desconto_arredonda_e_nunca_zera():
    from pandora import db
    assert db.aplicar_desconto(1000, 0.25) == 750
    assert db.aplicar_desconto(1000, 0.0) == 1000
    assert db.aplicar_desconto(1, 0.25) == 1
    assert db.aplicar_desconto(0, 0.25) == 0


def testar_conta_nova_paga_preco_cheio(banco):
    assert banco.desconto_da_conta(GUILD, JOGADOR) == 0
    assert banco.preco_loja(5, banco.desconto_da_conta(GUILD, JOGADOR)) == banco.PRECOS_LOJA[5]


def testar_upgrade_de_rolls_cobra_com_desconto(banco):
    _definir_nivel(banco, NIVEL_DESCONTO_MAXIMO)
    cheio = banco.custo_total_upgrade_rolls_ate(0, 2)
    banco.creditar_wishards(GUILD, JOGADOR, cheio, "teste")
    ok, _mensagem = banco.comprar_upgrade_rolls_ate(GUILD, JOGADOR, 2)
    assert ok
    assert banco.saldo_wishards(GUILD, JOGADOR) == cheio - round(cheio * 0.75)


def testar_garantia_cobra_com_desconto(banco):
    _definir_nivel(banco, NIVEL_DESCONTO_MAXIMO)
    banco.creditar_wishards(GUILD, JOGADOR, 10_000, "teste")
    ok, _mensagem = banco.comprar_garantia(GUILD, JOGADOR, 5)
    assert ok
    assert banco.saldo_wishards(GUILD, JOGADOR) == 10_000 - round(banco.PRECOS_GARANTIA[5] * 0.75)


def testar_garantia_sem_saldo_nao_grava(banco):
    ok, _mensagem = banco.comprar_garantia(GUILD, JOGADOR, 5)
    assert not ok
    assert banco.saldo_wishards(GUILD, JOGADOR) == 0


def testar_item_da_loja_cobra_com_desconto(banco):
    _definir_nivel(banco, NIVEL_DESCONTO_MAXIMO)
    item = next(iter(itens.ITENS_LOJA))
    cheio = itens.custo_total_item(GUILD, JOGADOR, item, 3, desconto=0.0)
    assert itens.custo_total_item(GUILD, JOGADOR, item, 3) == round(cheio * 0.75)


def testar_upar_nivel_cobra_com_desconto_e_xp_pelo_preco_cheio(banco, monkeypatch):
    _definir_nivel(banco, NIVEL_DESCONTO_MAXIMO)
    personagem_id = _criar_personagem(banco, 5, 9001)
    assert banco.reivindicar(GUILD, personagem_id, JOGADOR)
    cheio = banco.custo_total_ate_nivel(5, 1, 10)
    banco.creditar_wishards(GUILD, JOGADOR, cheio, "teste")
    xp_creditado = []
    monkeypatch.setattr(banco.colecao, "creditar_xp_progressao", lambda _g, _u, xp, *_a: xp_creditado.append(xp))
    ok, _mensagem = banco.subir_nivel_ate(GUILD, JOGADOR, personagem_id, 10)
    assert ok
    assert banco.saldo_wishards(GUILD, JOGADOR) == cheio - round(cheio * 0.75)
    assert xp_creditado == [cheio // 5]


def testar_investir_em_massa_le_o_desconto_uma_vez(banco, monkeypatch):
    _definir_nivel(banco, NIVEL_DESCONTO_MAXIMO)
    for fonte_id in (9101, 9102, 9103):
        assert banco.reivindicar(GUILD, _criar_personagem(banco, 3, fonte_id), JOGADOR)
    banco.creditar_wishards(GUILD, JOGADOR, 1_000_000, "teste")
    chamadas = []
    original = banco.desconto_da_conta

    def contar(*args):
        chamadas.append(args)
        return original(*args)

    monkeypatch.setattr(banco, "desconto_da_conta", contar)
    monkeypatch.setattr(banco.colecao, "desconto_da_conta", contar)
    gasto, detalhes = torre.investir_nivel_em_massa(GUILD, JOGADOR, 1_000_000)
    assert len(detalhes) == 3
    assert gasto == 3 * round(banco.custo_total_ate_nivel(3, 1, 10) * 0.75)
    assert len(chamadas) == 1


def testar_envio_tolerante_engole_queda_de_conexao():
    async def cai():
        raise aiohttp.ClientOSError(22, "O tempo limite do semáforo expirou")

    async def responde():
        return "ok"

    assert asyncio.run(enviar_sem_falhar(cai(), "teste")) is None
    assert asyncio.run(enviar_sem_falhar(responde(), "teste")) == "ok"


def testar_envio_tolerante_nao_esconde_bug():
    async def bug():
        raise KeyError("x")

    with pytest.raises(KeyError):
        asyncio.run(enviar_sem_falhar(bug(), "teste"))
