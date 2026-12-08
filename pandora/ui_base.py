# -*- coding: utf-8 -*-
"""Bases de `discord.ui.View`/`Modal` do PANDORA. Toda View e todo Modal
do pacote herdam daqui, pra que uma exceção num callback vire uma
mensagem pro jogador e uma linha no log, em vez de só "Esta interação
falhou" sem pista nenhuma."""
import asyncio

import aiohttp
import discord

from pandora.registro import log

# Falhas de envio ao Discord que não são bug do jogo: resposta de erro da API
# e queda de conexão (aiohttp/WinError 121 do Windows não herdam de
# `discord.HTTPException`).
ERROS_DE_REDE = (discord.HTTPException, aiohttp.ClientError, OSError, asyncio.TimeoutError)

MENSAGEM_ERRO_INTERACAO = (
    "Algo deu errado ao processar essa ação. Tente de novo; "
    "se continuar, avise quem cuida do bot."
)


async def avisar_erro_de_interacao(interaction, erro, origem):
    log.error(
        " [PANDORA] Erro em %s (user=%s)", origem, getattr(interaction.user, "id", "?"),
        exc_info=(type(erro), erro, erro.__traceback__),
    )
    try:
        if interaction.response.is_done():
            await interaction.followup.send(MENSAGEM_ERRO_INTERACAO, ephemeral=True)
        else:
            await interaction.response.send_message(MENSAGEM_ERRO_INTERACAO, ephemeral=True)
    except discord.HTTPException:
        pass  # interação expirada: o erro já está no log, não há mais onde avisar


async def enviar_sem_falhar(coro, contexto):
    """Aguarda uma edição ou envio ao Discord fora de uma interação (timeout
    de View, auto-coleta). Falha de rede vira aviso no log e devolve `None`,
    para não interromper o que vem depois."""
    try:
        return await coro
    except ERROS_DE_REDE as erro:
        log.warning(" [PANDORA] Falha ao enviar ao Discord (%s): %s", contexto, erro)
        return None


class ViewPandora(discord.ui.View):
    async def on_error(self, interaction, error, item):
        rotulo = getattr(item, "label", None) or getattr(item, "placeholder", None) or type(item).__name__
        await avisar_erro_de_interacao(interaction, error, f"{type(self).__name__} / {rotulo}")


class ModalPandora(discord.ui.Modal):
    async def on_error(self, interaction, error):
        await avisar_erro_de_interacao(interaction, error, type(self).__name__)
