"""Torre: andar só avança na vitória, derrota nunca pune, recompensa
creditada e Power da Party comparado com o alvo do andar."""
import pytest

from pandora import torre

pytestmark = pytest.mark.usefixtures("xp_curva_fixa")

GUILD, JOGADOR = 1, 2
_proximo_fonte_id = iter(range(1, 100_000))


@pytest.fixture(autouse=True)
def _sem_cache_de_popularidade(banco, monkeypatch):
    """O Power Base usa a maior popularidade do catálogo, cacheada no módulo."""
    monkeypatch.setattr(banco.combate, "_popularidade_maxima_cache", None)


def _personagem_na_party(banco, posicao, popularidade):
    fonte_id = next(_proximo_fonte_id)
    banco.importar_personagens([{
        "fonte_id": fonte_id, "slug": f"p-{fonte_id}", "nome": f"Personagem {fonte_id}",
        "genero": "feminino", "popularidade": popularidade,
    }])
    with banco.conexao() as conn:
        personagem_id = conn.execute("SELECT id FROM colecao_personagens WHERE fonte_id = ?", (fonte_id,)).fetchone()["id"]
    assert banco.reivindicar(GUILD, personagem_id, JOGADOR)
    banco.definir_posicao_equipe(GUILD, JOGADOR, "party", posicao, personagem_id)
    return personagem_id


def _montar_party(banco, popularidades):
    ids = [_personagem_na_party(banco, posicao, pop) for posicao, pop in enumerate(popularidades, start=1)]
    banco.combate._popularidade_maxima_cache = None
    return ids


def _power_atual(guild_id=GUILD, user_id=JOGADOR):
    ok, _erro, contexto = torre.preview_andar(guild_id, user_id)
    assert ok
    return contexto["power_total"]


def _alvo_fixo(monkeypatch, alvo):
    monkeypatch.setattr(torre, "power_alvo_andar", lambda andar: alvo)


def _sem_restricao(monkeypatch):
    monkeypatch.setattr(torre, "restricao_andar", lambda andar: None)


def testar_party_vazia_nao_tenta_nem_muda_nada(banco):
    ok, erro, contexto = torre.tentar_andar(GUILD, JOGADOR)
    assert ok is False and "vazia" in erro and contexto is None
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 1
    assert banco.saldo_wishards(GUILD, JOGADOR) == 0


def testar_preview_nao_credita_nem_avanca(banco, monkeypatch):
    _montar_party(banco, [100, 200])
    _alvo_fixo(monkeypatch, 1)
    ok, _erro, contexto = torre.preview_andar(GUILD, JOGADOR)
    assert ok and contexto["venceu"] is True
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 1
    assert banco.saldo_wishards(GUILD, JOGADOR) == 0


def testar_vitoria_avanca_andar_e_credita_recompensa(banco, monkeypatch):
    _montar_party(banco, [100, 200, 300])
    power = _power_atual()
    _alvo_fixo(monkeypatch, power)  # empate vence (`>=`)

    ok, erro, contexto = torre.tentar_andar(GUILD, JOGADOR)
    assert (ok, erro) == (True, None)
    assert contexto["venceu"] is True
    recompensa_esperada = torre.recompensa_andar(1, banco.bonus_loot_colecao(GUILD, JOGADOR))
    assert contexto["recompensa"] == recompensa_esperada
    assert contexto["novo_andar"] == 2
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 2
    assert banco.saldo_wishards(GUILD, JOGADOR) == recompensa_esperada


def testar_derrota_nao_avanca_nem_paga(banco, monkeypatch):
    _montar_party(banco, [100, 200, 300])
    _alvo_fixo(monkeypatch, _power_atual() + 1)

    ok, _erro, contexto = torre.tentar_andar(GUILD, JOGADOR)
    assert ok is True
    assert contexto["venceu"] is False
    assert "recompensa" not in contexto
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 1
    assert banco.saldo_wishards(GUILD, JOGADOR) == 0


def testar_derrota_depois_de_subir_nunca_reduz_o_andar(banco, monkeypatch):
    _sem_restricao(monkeypatch)
    _montar_party(banco, [100, 200])
    power = _power_atual()
    _alvo_fixo(monkeypatch, power)
    torre.tentar_andar(GUILD, JOGADOR)
    torre.tentar_andar(GUILD, JOGADOR)
    saldo = banco.saldo_wishards(GUILD, JOGADOR)
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 3

    _alvo_fixo(monkeypatch, power * 10)
    for _ in range(3):
        assert torre.tentar_andar(GUILD, JOGADOR)[2]["venceu"] is False
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 3
    assert banco.saldo_wishards(GUILD, JOGADOR) == saldo


def testar_power_da_party_decide_o_resultado(banco, monkeypatch):
    _sem_restricao(monkeypatch)
    _montar_party(banco, [10, 20])
    power_fraca = _power_atual()
    _personagem_na_party(banco, 3, 20)
    power_forte = _power_atual()
    assert power_forte > power_fraca

    _alvo_fixo(monkeypatch, (power_fraca + power_forte) / 2)
    banco.remover_posicao_equipe(GUILD, JOGADOR, "party", 3)
    assert torre.tentar_andar(GUILD, JOGADOR)[2]["venceu"] is False
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 1

    _personagem_na_party(banco, 3, 20)
    contexto = torre.tentar_andar(GUILD, JOGADOR)[2]
    assert contexto["venceu"] is True
    assert contexto["power_total"] == pytest.approx(power_forte)
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 2


def testar_power_da_party_soma_os_membros(banco):
    _montar_party(banco, [50, 500, 5000])
    _ok, _erro, contexto = torre.preview_andar(GUILD, JOGADOR)
    assert contexto["power_total"] == pytest.approx(
        torre.calcular_power_party(contexto["membros"], GUILD, JOGADOR)[0],
    )
    assert len(contexto["membros"]) == 3
    assert contexto["power_total"] >= sum(m["power"] for m in contexto["membros"])


def testar_restricao_descumprida_perde_mesmo_com_power_sobrando(banco, monkeypatch):
    _montar_party(banco, [100, 200])  # nenhuma classe: não conta como Tank
    banco.avancar_andar_torre(GUILD, JOGADOR)
    assert torre.restricao_andar(2) == "min_tank"
    _alvo_fixo(monkeypatch, 1)

    contexto = torre.tentar_andar(GUILD, JOGADOR)[2]
    assert contexto["restricao_ok"] is False
    assert contexto["venceu"] is False
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 2
    assert banco.saldo_wishards(GUILD, JOGADOR) == 0


def testar_subir_max_para_no_primeiro_andar_perdido_e_paga_cada_andar(banco, monkeypatch):
    _sem_restricao(monkeypatch)
    _montar_party(banco, [100, 200, 300])
    power = _power_atual()
    # Andares 1 a 3 cabem no Power; o 4 não.
    monkeypatch.setattr(torre, "power_alvo_andar", lambda andar: power if andar <= 3 else power + 1)

    resumo = torre.subir_max(GUILD, JOGADOR)
    bonus = banco.bonus_loot_colecao(GUILD, JOGADOR)
    esperado = sum(torre.recompensa_andar(andar, bonus) for andar in (1, 2, 3))
    assert resumo["andares_subidos"] == 3
    assert resumo["motivo_parada"] == "power_insuficiente"
    assert resumo["recompensa_total"] == esperado
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 4
    assert banco.saldo_wishards(GUILD, JOGADOR) == esperado
    with banco.conexao() as conn:
        linhas = conn.execute(
            "SELECT referencia FROM colecao_wishards_ledger WHERE origem = 'torre_andar' ORDER BY id",
        ).fetchall()
    assert [r["referencia"] for r in linhas] == ["1", "2", "3"]


def testar_subir_max_sem_vitoria_nao_muda_nada(banco, monkeypatch):
    _sem_restricao(monkeypatch)
    _montar_party(banco, [100])
    _alvo_fixo(monkeypatch, _power_atual() + 1)
    resumo = torre.subir_max(GUILD, JOGADOR)
    assert resumo["andares_subidos"] == 0
    assert banco.andar_atual_torre(GUILD, JOGADOR) == 1
    assert banco.saldo_wishards(GUILD, JOGADOR) == 0
