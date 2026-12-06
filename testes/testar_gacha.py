"""Gacha: sorteio de raridade, limite de rolls, claim (coleção e saldo) e
cards de reação pendentes. Tudo no banco temporário da fixture `banco`."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from pandora import gacha

pytestmark = pytest.mark.usefixtures("xp_curva_fixa")

GUILD, JOGADOR, OUTRO = 1, 2, 3
_proximo_fonte_id = iter(range(1, 100_000))


def _criar_personagem(banco, raridade, nome=None, genero="feminino", popularidade=10):
    fonte_id = next(_proximo_fonte_id)
    nome = nome or f"Personagem {fonte_id}"
    banco.importar_personagens([{
        "fonte_id": fonte_id, "slug": f"p-{fonte_id}", "nome": nome, "serie": "Série Teste",
        "genero": genero, "popularidade": popularidade,
    }])
    with banco.conexao() as conn:
        conn.execute("UPDATE colecao_personagens SET raridade = ? WHERE fonte_id = ?", (raridade, fonte_id))
        return conn.execute("SELECT id FROM colecao_personagens WHERE fonte_id = ?", (fonte_id,)).fetchone()["id"]


def _usuario(user_id):
    return SimpleNamespace(id=user_id)


def _sem_wishlist(monkeypatch):
    """Roll comum: a chance de Wishlist nunca dispara."""
    monkeypatch.setattr(gacha.random, "random", lambda: 0.99)


# --------------------------------------------------------------------------
# Sorteio de raridade
# --------------------------------------------------------------------------

def testar_pesos_com_bonus_somam_sempre_o_mesmo():
    total = sum(gacha._PESOS_RARIDADE.values())
    for pontos in range(0, 41):
        pesos = gacha._pesos_raridade_com_bonus(pontos)
        assert sum(pesos.values()) == total
        assert all(peso >= 0 for peso in pesos.values())


def testar_bonus_sai_do_tier_comum_e_vai_para_4_e_5_estrelas():
    pesos = gacha._pesos_raridade_com_bonus(10)
    assert pesos == {1: 40, 2: 30, 3: 15, 4: 12, 5: 3}
    assert gacha._pesos_raridade_com_bonus(0) is gacha._PESOS_RARIDADE


def testar_sorteio_usa_os_pesos_com_bonus(banco, monkeypatch):
    _criar_personagem(banco, 1)
    recebidos = {}

    def choices_falso(populacao, weights, k):
        recebidos.update(zip(populacao, weights))
        return [1]

    monkeypatch.setattr(gacha.random, "choices", choices_falso)
    gacha._sortear_raridade_com_candidatos(GUILD, None, True, pontos_bonus_raridade=10)
    assert recebidos == gacha._pesos_raridade_com_bonus(10)


def testar_raridade_minima_nunca_entrega_tier_abaixo(banco, monkeypatch):
    comuns = {_criar_personagem(banco, 1) for _ in range(5)}
    rara = _criar_personagem(banco, 5)

    def nao_deve_sortear_tier(*_args, **_kwargs):
        raise AssertionError("raridade mínima não pode cair no sorteio ponderado")

    monkeypatch.setattr(gacha.random, "choices", nao_deve_sortear_tier)
    for _ in range(20):
        sorteada = gacha._sortear_raridade_com_candidatos(GUILD, None, True, raridade_minima=3)
        assert sorteada == rara
        assert sorteada not in comuns


def testar_raridade_minima_sem_candidato_cai_no_sorteio_normal(banco, monkeypatch):
    comum = _criar_personagem(banco, 1)
    monkeypatch.setattr(gacha.random, "choices", lambda populacao, weights, k: [1])
    assert gacha._sortear_raridade_com_candidatos(GUILD, None, True, raridade_minima=5) == comum


def testar_tier_sorteado_vazio_cai_para_o_mais_comum(banco, monkeypatch):
    comum = _criar_personagem(banco, 1)
    _criar_personagem(banco, 5)
    monkeypatch.setattr(gacha.random, "choices", lambda populacao, weights, k: [4])
    assert gacha._sortear_raridade_com_candidatos(GUILD, None, True) == comum


# --------------------------------------------------------------------------
# Limite de rolls
# --------------------------------------------------------------------------

def testar_roll_entrega_so_o_que_sobra_no_ciclo(banco, monkeypatch):
    _sem_wishlist(monkeypatch)
    for _ in range(3):
        _criar_personagem(banco, 1)
    banco.definir_configuracao_colecao(GUILD, "rolls_por_ciclo", 4)
    limite = gacha._limite_rolls_atual(GUILD, JOGADOR)

    ok, resultados = gacha.rolar_varios(GUILD, JOGADOR, "wa", quantidade=0)
    assert ok is True
    assert len(resultados) == limite

    ok, mensagem = gacha.rolar_varios(GUILD, JOGADOR, "wa", quantidade=1)
    assert ok is False
    assert "rolls desse ciclo" in mensagem


def testar_roll_respeita_maximo_por_comando(banco, monkeypatch):
    _sem_wishlist(monkeypatch)
    _criar_personagem(banco, 1)
    banco.definir_configuracao_colecao(GUILD, "rolls_por_ciclo", 50)
    banco.definir_configuracao_colecao(GUILD, "max_rolls_por_comando", 3)
    ok, resultados = gacha.rolar_varios(GUILD, JOGADOR, "wa", quantidade=10)
    assert ok is True
    assert len(resultados) == 3


def testar_roll_de_genero_filtra_candidatos(banco, monkeypatch):
    _sem_wishlist(monkeypatch)
    feminina = _criar_personagem(banco, 1, genero="feminino")
    _criar_personagem(banco, 1, genero="masculino")
    ok, resultados = gacha.rolar_varios(GUILD, JOGADOR, "wa", quantidade=5)
    assert ok is True
    assert {r["id"] for r in resultados} == {feminina}


# --------------------------------------------------------------------------
# Claim
# --------------------------------------------------------------------------

def testar_claim_vai_para_colecao_e_credita_recompensa(banco):
    personagem = banco.personagem_por_id(_criar_personagem(banco, 3))
    ok, erro, recompensa, saldo = gacha._processar_claim_economia(GUILD, personagem, _usuario(JOGADOR))
    assert (ok, erro) == (True, None)
    assert recompensa == banco.valor_base_wishards(3)
    assert saldo == recompensa == banco.saldo_wishards(GUILD, JOGADOR)
    assert banco.dono_do_personagem(GUILD, personagem["id"]) == str(JOGADOR)
    assert [p["id"] for p in banco.colecao_do_usuario(GUILD, JOGADOR)] == [personagem["id"]]
    assert banco.afinidade(GUILD, JOGADOR, personagem["id"]) == 1


def testar_claim_de_personagem_com_dono_nao_paga_nem_gasta_claim(banco):
    banco.definir_configuracao_colecao(GUILD, "claims_por_ciclo", 5)
    personagem = banco.personagem_por_id(_criar_personagem(banco, 2))
    assert gacha._processar_claim_economia(GUILD, personagem, _usuario(JOGADOR))[0] is True

    config = banco.obter_configuracao_colecao(GUILD)
    limite = gacha._limite_claims_atual(GUILD, OUTRO, config)
    antes = banco.claims_disponiveis(GUILD, OUTRO, limite, config["ciclo_claims_minutos"])
    ok, erro, recompensa, _saldo = gacha._processar_claim_economia(GUILD, personagem, _usuario(OUTRO))
    assert ok is False and "já tem dono" in erro and recompensa is None
    assert banco.claims_disponiveis(GUILD, OUTRO, limite, config["ciclo_claims_minutos"]) == antes
    assert banco.saldo_wishards(GUILD, OUTRO) == 0
    assert banco.dono_do_personagem(GUILD, personagem["id"]) == str(JOGADOR)


def testar_mesmo_jogador_nao_reivindica_duas_vezes(banco):
    banco.definir_configuracao_colecao(GUILD, "claims_por_ciclo", 5)
    personagem = banco.personagem_por_id(_criar_personagem(banco, 2))
    gacha._processar_claim_economia(GUILD, personagem, _usuario(JOGADOR))
    saldo = banco.saldo_wishards(GUILD, JOGADOR)
    assert gacha._processar_claim_economia(GUILD, personagem, _usuario(JOGADOR))[0] is False
    assert banco.saldo_wishards(GUILD, JOGADOR) == saldo
    assert len(banco.colecao_do_usuario(GUILD, JOGADOR)) == 1


def testar_claim_bloqueado_quando_acabam_os_claims(banco):
    banco.definir_configuracao_colecao(GUILD, "claims_por_ciclo", 1)
    assert gacha._limite_claims_atual(GUILD, JOGADOR) == 1
    primeira, segunda = (banco.personagem_por_id(_criar_personagem(banco, 1)) for _ in range(2))
    assert gacha._processar_claim_economia(GUILD, primeira, _usuario(JOGADOR))[0] is True
    ok, erro, _recompensa, _saldo = gacha._processar_claim_economia(GUILD, segunda, _usuario(JOGADOR))
    assert ok is False and "já usou seu claim" in erro
    assert banco.dono_do_personagem(GUILD, segunda["id"]) is None


def testar_dois_claims_simultaneos_com_um_claim_pegam_uma_so(banco, monkeypatch):
    banco.definir_configuracao_colecao(GUILD, "claims_por_ciclo", 1)
    assert gacha._limite_claims_atual(GUILD, JOGADOR) == 1
    primeira, segunda = (banco.personagem_por_id(_criar_personagem(banco, 1)) for _ in range(2))

    reivindicar_original = banco.reivindicar
    disparou = []

    def reivindicar_com_clique_no_meio(guild_id, personagem_id, user_id):
        # Simula o 2º clique chegando entre a checagem e o consumo do 1º.
        if not disparou:
            disparou.append(True)
            gacha._processar_claim_economia(GUILD, segunda, _usuario(JOGADOR))
        return reivindicar_original(guild_id, personagem_id, user_id)

    monkeypatch.setattr(banco, "reivindicar", reivindicar_com_clique_no_meio)
    gacha._processar_claim_economia(GUILD, primeira, _usuario(JOGADOR))
    assert len(banco.colecao_do_usuario(GUILD, JOGADOR)) == 1


def testar_claim_em_conta_nova_nao_dispara_dezenas_de_niveis(banco, monkeypatch, xp_curva_fixa):
    from pandora import cidade

    monkeypatch.setattr(banco.colecao, "xp_necessario_nivel", xp_curva_fixa)
    # Conta sem Cidade produz 0 de Cultura (o valor real, só que sem as
    # ~13 conexões por nível que deixam o teste lento).
    monkeypatch.setattr(cidade, "taxa_xp_progressao_por_hora", lambda guild_id, user_id: 0.0)
    personagem = banco.personagem_por_id(_criar_personagem(banco, 3))
    gacha._processar_claim_economia(GUILD, personagem, _usuario(JOGADOR))
    assert banco.progressao_conta(GUILD, JOGADOR)["nivel"] <= 2


def testar_xp_por_nivel_usa_seis_horas_de_cultura_acima_do_piso(banco, monkeypatch):
    from pandora import cidade

    monkeypatch.setattr(cidade, "taxa_xp_progressao_por_hora", lambda guild_id, user_id: 0.0)
    assert banco.xp_necessario_nivel(500, GUILD, JOGADOR) == banco.colecao.XP_BASE_NIVEL_PROGRESSAO
    monkeypatch.setattr(cidade, "taxa_xp_progressao_por_hora", lambda guild_id, user_id: 351.0)
    assert banco.xp_necessario_nivel(500, GUILD, JOGADOR) == 2106


def testar_reencontro_sobe_afinidade_e_paga_o_dono(banco):
    personagem = banco.personagem_por_id(_criar_personagem(banco, 2))
    gacha._processar_claim_economia(GUILD, personagem, _usuario(JOGADOR))
    saldo = banco.saldo_wishards(GUILD, JOGADOR)
    resultado = gacha._resolver_resultado(GUILD, JOGADOR, personagem)
    assert resultado["resultado_tipo"] == "reencontro"
    assert resultado["afinidade"] == 2
    assert banco.saldo_wishards(GUILD, JOGADOR) == saldo + banco.valor_base_wishards(2) * 2


def testar_roll_de_terceiro_paga_metade_ao_dono_e_nada_a_quem_rolou(banco):
    personagem = banco.personagem_por_id(_criar_personagem(banco, 3))
    gacha._processar_claim_economia(GUILD, personagem, _usuario(JOGADOR))
    saldo_dono = banco.saldo_wishards(GUILD, JOGADOR)
    resultado = gacha._resolver_resultado(GUILD, OUTRO, personagem)
    assert resultado["resultado_tipo"] == "terceiro"
    assert banco.saldo_wishards(GUILD, JOGADOR) == saldo_dono + banco.valor_base_wishards(3) // 2
    assert banco.saldo_wishards(GUILD, OUTRO) == 0
    assert banco.afinidade(GUILD, JOGADOR, personagem["id"]) == 1


# --------------------------------------------------------------------------
# Cards pendentes
# --------------------------------------------------------------------------

def _iso(delta_segundos):
    return (datetime.now(timezone.utc) + timedelta(seconds=delta_segundos)).isoformat()


def _contar_cards(banco):
    with banco.conexao() as conn:
        return conn.execute("SELECT COUNT(*) AS n FROM colecao_cards_pendentes").fetchone()["n"]


def _inserir_card_direto(banco, message_id, personagem_id, emoji, expira_em):
    with banco.conexao() as conn:
        conn.execute(
            "INSERT INTO colecao_cards_pendentes (message_id, emoji, guild_id, personagem_id, acao, expira_em) "
            "VALUES (?, ?, ?, ?, 'claim', ?)",
            (str(message_id), emoji, str(GUILD), personagem_id, expira_em),
        )


def testar_registrar_cards_apaga_os_vencidos(banco):
    personagem_id = _criar_personagem(banco, 1)
    for message_id in range(100, 110):
        _inserir_card_direto(banco, message_id, personagem_id, "⚪", _iso(-60))
    assert _contar_cards(banco) == 10

    banco.registrar_cards_pendentes(GUILD, 999, personagem_id, [("⚪", "claim"), ("⭐", "favoritar")], _iso(900))
    with banco.conexao() as conn:
        restantes = conn.execute("SELECT message_id, emoji FROM colecao_cards_pendentes ORDER BY emoji").fetchall()
    assert sorted((r["message_id"], r["emoji"]) for r in restantes) == sorted([("999", "⚪"), ("999", "⭐")])


def testar_registrar_cards_mantem_os_ainda_validos(banco):
    personagem_id = _criar_personagem(banco, 1)
    _inserir_card_direto(banco, 50, personagem_id, "⚪", _iso(600))
    banco.registrar_cards_pendentes(GUILD, 51, personagem_id, [("⚪", "claim")], _iso(900))
    assert _contar_cards(banco) == 2


def testar_card_pendente_acha_pela_mensagem_e_emoji(banco):
    personagem_id = _criar_personagem(banco, 1)
    banco.registrar_cards_pendentes(GUILD, 777, personagem_id, [("⚪", "claim"), ("⭐", "favoritar")], _iso(900))

    card = banco.card_pendente_por_mensagem(777, "⭐")
    assert card["personagem_id"] == personagem_id
    assert card["acao"] == "favoritar"
    assert card["guild_id"] == str(GUILD)
    assert banco.card_pendente_por_mensagem(777, "⚪")["acao"] == "claim"
    assert banco.card_pendente_por_mensagem(777, "🔥") is None
    assert banco.card_pendente_por_mensagem(778, "⚪") is None


def testar_card_vencido_nao_e_achado(banco):
    personagem_id = _criar_personagem(banco, 1)
    _inserir_card_direto(banco, 300, personagem_id, "⚪", _iso(-1))
    assert banco.card_pendente_por_mensagem(300, "⚪") is None
    assert _contar_cards(banco) == 0


def testar_remover_card_tira_todos_os_emojis_da_mensagem(banco):
    personagem_id = _criar_personagem(banco, 1)
    banco.registrar_cards_pendentes(GUILD, 400, personagem_id, [("⚪", "claim"), ("⭐", "favoritar")], _iso(900))
    banco.remover_card_pendente(400)
    assert banco.card_pendente_por_mensagem(400, "⚪") is None
    assert banco.card_pendente_por_mensagem(400, "⭐") is None


def testar_cards_pendentes_some_quem_ja_tem_dono(banco):
    livre = _criar_personagem(banco, 1, popularidade=5)
    reivindicada = _criar_personagem(banco, 1, popularidade=50)
    banco.registrar_cards_pendentes(GUILD, 500, livre, [("⚪", "claim"), ("⭐", "favoritar")], _iso(900))
    banco.registrar_cards_pendentes(GUILD, 501, reivindicada, [("⚪", "claim")], _iso(900))
    banco.reivindicar(GUILD, reivindicada, JOGADOR)
    pendentes = banco.cards_pendentes(GUILD)
    assert [(message_id, p["id"]) for message_id, p in pendentes] == [("500", livre)]
