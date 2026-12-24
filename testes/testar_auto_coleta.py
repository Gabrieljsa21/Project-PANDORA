"""Auto-coleta por usuário: gasta a cota real, deixa de fora quem já rolou e
não perde os lotes já enviados quando a rede cai no meio."""
import asyncio
from types import SimpleNamespace

import pytest

from pandora import auto_colecionador, gacha

pytestmark = pytest.mark.usefixtures("xp_curva_fixa")

GUILD, JOGADOR = 1, 2
ROLLS, CLAIMS = 25, 2


class _Mensagem:
    def __init__(self, canal, identificador):
        self.channel, self.id = canal, identificador

    async def add_reaction(self, _emoji):
        pass

    async def edit(self, **_campos):
        pass


class _Canal:
    """Guarda os envios; `falhar_em` são os números de envio que caem."""

    def __init__(self, falhar_em=()):
        self.id, self.envios, self.falhar_em = 55, 0, set(falhar_em)

    async def send(self, *_args, **_campos):
        self.envios += 1
        if self.envios in self.falhar_em:
            raise OSError(121, "O período de tempo limite do semáforo expirou")
        return _Mensagem(self, self.envios)


@pytest.fixture
def jogo(banco, monkeypatch):
    async def sem_classificar(_personagem):
        return True, None

    monkeypatch.setattr(gacha, "revelar_classe", sem_classificar)
    monkeypatch.setattr(gacha.random, "random", lambda: 0.99)
    banco.definir_configuracao_colecao(GUILD, "rolls_por_ciclo", ROLLS)
    banco.definir_configuracao_colecao(GUILD, "max_rolls_por_comando", ROLLS)
    banco.definir_configuracao_colecao(GUILD, "claims_por_ciclo", CLAIMS)
    banco.importar_personagens([{
        "fonte_id": n, "slug": f"p-{n}", "nome": f"Personagem {n}", "serie": "Série Teste",
        "genero": "feminino", "popularidade": n,
    } for n in range(1, 401)])
    banco.definir_auto_colecionar(GUILD, JOGADOR, True)
    return banco


def _montar(canal):
    membro = SimpleNamespace(id=JOGADOR, display_name="Jogador", mention="@Jogador", bot=False)
    guild = SimpleNamespace(
        id=GUILD, name="Servidor", system_channel=canal, get_channel=lambda _id: canal, get_member=lambda _id: membro,
    )
    auto = object.__new__(auto_colecionador.AutoColecionadorUsuarios)
    auto.client = SimpleNamespace(guilds=[guild], get_guild=lambda _id: guild)
    auto._pendentes = {}
    return auto


def _restantes(banco):
    config = banco.obter_configuracao_colecao(GUILD)
    limite_rolls = gacha._limite_rolls_atual(GUILD, JOGADOR, config)
    limite_claims = gacha._limite_claims_atual(GUILD, JOGADOR, config)
    return (
        limite_rolls, banco.rolls_disponiveis(GUILD, JOGADOR, limite_rolls, config["ciclo_rolls_minutos"]),
        limite_claims, banco.claims_disponiveis(GUILD, JOGADOR, limite_claims, config["ciclo_claims_minutos"]),
    )


def testar_cota_intocada_rola_tudo_e_gasta_os_claims_nas_mais_populares(jogo):
    async def rodar():
        auto = _montar(_Canal())
        await auto._rodar_tiros()
        pendentes, = auto._pendentes.values()
        assert _restantes(jogo)[1] == 0
        await auto._decidir_claims()
        return pendentes

    pendentes = asyncio.run(rodar())
    _limite, _rolls, limite_claims, claims = _restantes(jogo)
    assert claims == 0
    minhas = [p["popularidade"] for p in jogo.colecao_do_usuario(GUILD, JOGADOR)]
    populares = sorted({i["personagem"]["popularidade"] for i in pendentes}, reverse=True)
    assert sorted(minhas, reverse=True) == populares[:limite_claims]


def testar_quem_ja_rolou_fica_de_fora_sem_gastar_nada(jogo):
    assert gacha.rolar_varios(GUILD, JOGADOR, "ma", 1)[0]
    antes = _restantes(jogo)
    canal = _Canal()

    async def rodar():
        auto = _montar(canal)
        await auto._rodar_tiros()
        await auto._decidir_claims()
        return auto

    assert asyncio.run(rodar())._pendentes == {}
    assert canal.envios == 0 and _restantes(jogo) == antes
    assert jogo.colecao_do_usuario(GUILD, JOGADOR) == []


def testar_queda_de_rede_no_meio_nao_perde_os_claims(jogo):
    async def rodar():
        # 1º card, 1ª mensagem de botões (depois de 10 cards) e um card do 2º lote.
        auto = _montar(_Canal(falhar_em={1, 11, 15}))
        await auto._rodar_tiros()
        assert auto._pendentes[(str(GUILD), str(JOGADOR))]
        await auto._decidir_claims()

    asyncio.run(rodar())
    _limite, _rolls, limite_claims, claims = _restantes(jogo)
    assert claims == 0 and len(jogo.colecao_do_usuario(GUILD, JOGADOR)) == limite_claims
