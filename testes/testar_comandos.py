import discord
from discord import app_commands

from pandora import comandos


def testar_registrar_monta_os_comandos_do_colecionador():
    arvore = app_commands.CommandTree(discord.Client(intents=discord.Intents.default()))
    comandos.registrar(arvore)
    nomes = {c.name for c in arvore.get_commands()}
    assert {"pandora", "wa", "loja", "pandora_admin"} <= nomes
    loja = arvore.get_command("loja")
    assert {"ver", "comprar", "garantir"} <= {c.name for c in loja.commands}
