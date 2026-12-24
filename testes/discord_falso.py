"""Interação do Discord de mentira, para clicar nas telas sem rede: guarda o
que cada callback mandou e confere os limites que a API do Discord recusa."""
import discord


class Mensagem:
    def __init__(self, content=None, embed=None, view=None):
        self.content, self.view = content, view
        self.embeds = [embed] if embed else []

    async def edit(self, **campos):
        for nome, valor in campos.items():
            if nome == "embed":
                self.embeds = [valor] if valor else []
            else:
                setattr(self, nome, valor)
        conferir_limites(self)


class Interacao:
    """`tela` é a última mensagem mandada ou editada; `modal`, o último aberto."""

    def __init__(self, user_id, valores=(), mensagem=None):
        self.user = type("Usuario", (), {"id": user_id, "display_name": f"Jogador {user_id}", "mention": f"<@{user_id}>"})()
        self.data = {"values": [str(v) for v in valores]}
        self.message = mensagem or Mensagem()
        self.tela, self.modal, self.adiada, self.enviadas = None, None, False, []
        self.response = self.followup = self

    def is_done(self):
        return self.adiada or self.tela is not None or self.modal is not None

    async def defer(self, **_campos):
        self.adiada = True

    def _mostrar(self, content=None, embed=None, view=None, **_campos):
        self.tela = Mensagem(content, embed, view)
        conferir_limites(self.tela)
        self.enviadas.append(self.tela)
        return self.tela

    async def send_message(self, content=None, **campos):
        return self._mostrar(content, **campos)

    async def edit_message(self, **campos):
        return self._mostrar(**campos)

    async def edit_original_response(self, **campos):
        return self._mostrar(**campos)

    async def send(self, content=None, **campos):
        return self._mostrar(content, **campos)

    async def send_modal(self, modal):
        for campo in (item.to_component_dict() for item in modal.children):
            assert len(campo["label"]) <= 45 and len(campo.get("value") or "") <= campo.get("max_length", 4000)
        self.modal = modal


def conferir_limites(mensagem):
    assert len(mensagem.content or "") <= 2000
    for embed in mensagem.embeds:
        assert len(embed) <= 6000 and len(embed.fields) <= 25 and len(embed.description or "") <= 4096
        assert all(1 <= len(c.name) <= 256 and 1 <= len(c.value) <= 1024 for c in embed.fields)
    if mensagem.view is None:
        return
    for item in mensagem.view.children:
        if isinstance(item, discord.ui.Select):
            assert 1 <= len(item.options) <= 25, item.placeholder
            assert len(item.placeholder or "") <= 150
            assert len({o.value for o in item.options}) == len(item.options)
            for opcao in item.options:
                assert 1 <= len(opcao.label) <= 100 and len(opcao.value) <= 100 and len(opcao.description or "") <= 100
        elif isinstance(item, discord.ui.Button):
            assert len(item.label or "") <= 80


def seletor(view):
    return next(i for i in view.children if isinstance(i, discord.ui.Select))


def botao(view, rotulo):
    return next(i for i in view.children if isinstance(i, discord.ui.Button) and i.label == rotulo)


async def clicar(item, user_id, *valores, mensagem=None):
    interacao = Interacao(user_id, valores, mensagem)
    await item.callback(interacao)
    return interacao
