"""World Boss: criação do evento, participação, fechamento com bots e
entrega do prêmio na vitória (só humanos, uma vez só)."""
import asyncio
import json
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from pandora import itens, worldboss

pytestmark = pytest.mark.usefixtures("xp_curva_fixa")

GUILD, JOGADOR, OUTRO = 1, 2, 3
_proximo_fonte_id = iter(range(1, 100_000))


@pytest.fixture(autouse=True)
def _ambiente(banco, monkeypatch):
    monkeypatch.setattr(banco.combate, "_popularidade_maxima_cache", None)
    # Busca binária do CP recomendado simula centenas de combates; aqui não importa.
    monkeypatch.setattr(worldboss, "cp_recomendado", lambda boss_tipo, dificuldade: 1000)
    monkeypatch.setattr(itens, "sortear_drop_raro", lambda bonus_percentual=0.0: None)


def _personagem(banco, dono, classe, categoria, popularidade=100):
    fonte_id = next(_proximo_fonte_id)
    banco.importar_personagens([{
        "fonte_id": fonte_id, "slug": f"p-{fonte_id}", "nome": f"Personagem {fonte_id}",
        "genero": "feminino", "popularidade": popularidade,
    }])
    with banco.conexao() as conn:
        personagem_id = conn.execute("SELECT id FROM colecao_personagens WHERE fonte_id = ?", (fonte_id,)).fetchone()["id"]
    banco.definir_classe_personagem(personagem_id, classe, categoria)
    assert banco.reivindicar(GUILD, personagem_id, dono)
    banco.combate._popularidade_maxima_cache = None
    return personagem_id


def _primeiro_da_lista(monkeypatch):
    monkeypatch.setattr(worldboss.random, "choice", lambda sequencia: list(sequencia)[0])


# --------------------------------------------------------------------------
# Criação
# --------------------------------------------------------------------------

def testar_iniciar_evento_abre_inscricoes_com_boss_e_dificuldade(banco, monkeypatch):
    _primeiro_da_lista(monkeypatch)
    evento = banco.worldboss_evento_por_id(worldboss.iniciar_evento(GUILD, 55))
    boss = worldboss.CATALOGO_BOSSES["dragao_anciao"]
    mult = worldboss.DIFICULDADES["facil"]["mult"]
    assert evento["status"] == "inscricoes"
    assert (evento["boss_tipo"], evento["dificuldade"]) == ("dragao_anciao", "facil")
    assert evento["boss_hp_maximo"] == evento["boss_hp_atual"] == pytest.approx(boss["hp"] * mult)
    assert evento["boss_atk_base"] == pytest.approx(boss["atk"] * mult)
    assert evento["cp_recomendado"] == 1000
    assert evento["inscricoes_fecham_em"] > datetime.now(timezone.utc).isoformat()
    assert banco.worldboss_evento_ativo(GUILD)["id"] == evento["id"]


def testar_chamado_forca_o_boss_uma_vez_so(banco, monkeypatch):
    _primeiro_da_lista(monkeypatch)
    banco.definir_worldboss_forcado(GUILD, "hidra")
    primeiro = banco.worldboss_evento_por_id(worldboss.iniciar_evento(GUILD, 55))
    segundo = banco.worldboss_evento_por_id(worldboss.iniciar_evento(GUILD, 55))
    assert primeiro["boss_tipo"] == "hidra"
    assert segundo["boss_tipo"] == "dragao_anciao"


# --------------------------------------------------------------------------
# Participação
# --------------------------------------------------------------------------

def testar_alternar_categoria_entra_troca_e_sai(banco, monkeypatch):
    _primeiro_da_lista(monkeypatch)
    dps = _personagem(banco, JOGADOR, "Guerreiro", "DPS", popularidade=50)
    tank = _personagem(banco, JOGADOR, "Paladino", "Tank", popularidade=5000)
    evento_id = worldboss.iniciar_evento(GUILD, 55)

    ok, _msg, personagem, cp = worldboss.alternar_categoria(evento_id, GUILD, JOGADOR, "DPS")
    assert ok and personagem["id"] == dps and cp > 0
    assert banco.worldboss_participante(evento_id, JOGADOR)["categoria"] == "DPS"

    ok, _msg, personagem, _cp = worldboss.alternar_categoria(evento_id, GUILD, JOGADOR, "Tank")
    participante = banco.worldboss_participante(evento_id, JOGADOR)
    assert ok and personagem["id"] == tank
    assert participante["categoria"] == "Tank"
    assert set(json.loads(participante["categorias_selecionadas"])) == {"DPS", "Tank"}
    assert len(banco.worldboss_participantes(evento_id)) == 1

    worldboss.alternar_categoria(evento_id, GUILD, JOGADOR, "DPS")
    ok, mensagem, _p, _cp = worldboss.alternar_categoria(evento_id, GUILD, JOGADOR, "Tank")
    assert ok and "saiu" in mensagem
    assert banco.worldboss_participante(evento_id, JOGADOR) is None


def testar_sem_personagem_da_categoria_nao_entra(banco, monkeypatch):
    _primeiro_da_lista(monkeypatch)
    _personagem(banco, JOGADOR, "Guerreiro", "DPS")
    evento_id = worldboss.iniciar_evento(GUILD, 55)
    ok, _msg, personagem, _cp = worldboss.alternar_categoria(evento_id, GUILD, JOGADOR, "Support")
    assert ok is False and personagem is None
    assert banco.worldboss_participante(evento_id, JOGADOR) is None


def testar_inscricao_recusada_depois_de_fechar(banco, monkeypatch):
    _primeiro_da_lista(monkeypatch)
    _personagem(banco, JOGADOR, "Guerreiro", "DPS")
    evento_id = worldboss.iniciar_evento(GUILD, 55)
    worldboss.alternar_categoria(evento_id, GUILD, JOGADOR, "DPS")
    assert worldboss.fechar_inscricoes(evento_id)[0] is True
    assert worldboss.alternar_categoria(evento_id, GUILD, OUTRO, "DPS")[0] is False


def testar_fechar_sem_ninguem_cancela(banco, monkeypatch):
    _primeiro_da_lista(monkeypatch)
    evento_id = worldboss.iniciar_evento(GUILD, 55)
    iniciou, motivo = worldboss.fechar_inscricoes(evento_id)
    assert iniciou is False and "cancelado" in motivo
    assert banco.worldboss_evento_por_id(evento_id)["status"] == "cancelado_sem_participantes"


def testar_fechar_com_humano_entra_dois_bots_e_inicia_combate(banco, monkeypatch):
    _primeiro_da_lista(monkeypatch)
    _personagem(banco, JOGADOR, "Guerreiro", "DPS")
    evento_id = worldboss.iniciar_evento(GUILD, 55)
    _ok, _msg, _p, cp = worldboss.alternar_categoria(evento_id, GUILD, JOGADOR, "DPS")

    assert worldboss.fechar_inscricoes(evento_id) == (True, None)
    participantes = banco.worldboss_participantes(evento_id)
    bots = [p for p in participantes if p["origem"] == "bot"]
    assert sorted(p["user_id"] for p in bots) == ["bot:1", "bot:2"]
    assert sorted(p["categoria"] for p in bots) == ["Support", "Tank"]
    assert all(p["cp"] == pytest.approx(cp) for p in bots)
    evento = banco.worldboss_evento_por_id(evento_id)
    assert evento["status"] == "em_combate"
    assert evento["time_hp_maximo"] == evento["time_hp_atual"] > 0


# --------------------------------------------------------------------------
# Prêmio
# --------------------------------------------------------------------------

def _scheduler_sem_discord():
    """Só o necessário para `_executar_e_postar_turno`: sem canal e sem
    guild (sem DM nem sorteio de 5 estrelas, que dependem do membro)."""
    scheduler = object.__new__(worldboss.SchedulerWorldBoss)
    scheduler.client = SimpleNamespace(get_channel=lambda _id: None, get_guild=lambda _id: None)
    return scheduler


def _evento_em_combate(banco, monkeypatch, humanos):
    _primeiro_da_lista(monkeypatch)
    evento_id = banco.worldboss_criar_evento(
        GUILD, None, "dragao_anciao", 1000.0, 10.0, {}, datetime.now(timezone.utc).isoformat(), dificuldade="facil",
    )
    for user_id in humanos:
        _personagem(banco, user_id, "Guerreiro", "DPS")
        worldboss.alternar_categoria(evento_id, GUILD, user_id, "DPS")
    assert worldboss.fechar_inscricoes(evento_id)[0] is True
    return evento_id


def _turno(evento_id):
    asyncio.run(_scheduler_sem_discord()._executar_e_postar_turno(evento_id))


def _saldos(banco, user_id):
    return (
        banco.saldo_wishards(GUILD, user_id),
        banco.saldo_soulstone(GUILD, user_id),
    )


def testar_vitoria_paga_cada_humano_e_nenhum_bot(banco, monkeypatch):
    evento_id = _evento_em_combate(banco, monkeypatch, [JOGADOR, OUTRO])
    _turno(evento_id)  # Boss com 1.000 de HP cai no 1º golpe

    assert banco.worldboss_evento_por_id(evento_id)["status"] == "vitoria"
    config = banco.obter_configuracao_colecao(GUILD)
    for user_id in (JOGADOR, OUTRO):
        bonus = banco.bonus_loot_colecao(GUILD, user_id)
        assert _saldos(banco, user_id) == (
            round(config["worldboss_recompensa_wishards"] * (1 + bonus)),
            round(config["worldboss_recompensa_soulstone"] * (1 + bonus)),
        )
    for bot in worldboss.BOT_SLOTS:
        assert _saldos(banco, bot) == (0, 0)
    with banco.conexao() as conn:
        n = conn.execute(
            "SELECT COUNT(*) AS n FROM colecao_wishards_ledger WHERE origem = 'worldboss_vitoria'",
        ).fetchone()["n"]
    assert n == 2


def testar_vitoria_nao_paga_duas_vezes(banco, monkeypatch):
    evento_id = _evento_em_combate(banco, monkeypatch, [JOGADOR])
    _turno(evento_id)
    depois_da_vitoria = _saldos(banco, JOGADOR)
    assert depois_da_vitoria[0] > 0

    _turno(evento_id)  # tick repetido (ex.: restart do bot) sobre evento já encerrado
    assert _saldos(banco, JOGADOR) == depois_da_vitoria
    assert banco.worldboss_eventos_com_turno_pendente("9999") == []


def testar_derrota_nao_paga_nada(banco, monkeypatch):
    evento_id = _evento_em_combate(banco, monkeypatch, [JOGADOR])
    with banco.conexao() as conn:
        conn.execute(
            "UPDATE colecao_worldboss_eventos SET boss_hp_atual = 1e12, boss_hp_maximo = 1e12, "
            "boss_atk_atual = 1e12, time_hp_atual = 1 WHERE id = ?",
            (evento_id,),
        )
    _turno(evento_id)
    assert banco.worldboss_evento_por_id(evento_id)["status"] == "derrota"
    assert _saldos(banco, JOGADOR) == (0, 0)
