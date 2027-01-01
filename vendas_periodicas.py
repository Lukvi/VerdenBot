import discord
from discord.ext import tasks, commands
import asyncio
import random
from pymongo import MongoClient
from dotenv import load_dotenv
import os
from setup_itens import (
    peixes, itens_cidade_comuns, itens_cidade_raros, itens_cidade_valiosos,
    itens_floresta_comuns, itens_floresta_raros, itens_floresta_valiosos,
    itens_congelante_comuns, itens_congelante_raros, itens_congelante_valiosos,
    itens_deserto_comuns, itens_deserto_raros, itens_deserto_valiosos,
    itens_templo_comuns, itens_templo_raros, itens_templo_valiosos,
    itens_inferno_comuns, itens_inferno_raros, itens_inferno_valiosos,
    itens_agua_comuns, itens_agua_raros, itens_agua_valiosos,
    itens_pantano_comuns, itens_pantano_raros, itens_pantano_valiosos,
    itens_campos_comuns, itens_campos_raros, itens_campos_valiosos,
    itens_arena_comuns, itens_arena_raros, itens_arena_valiosos,
    itens_escola_magia_comuns, itens_escola_magia_raros, itens_escola_magia_valiosos
)
from setup_clientes import clientes_pedidos

load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
MONGO_URI = os.getenv("MONGODB_TOKEN")
CANAL_PEDIDOS = 1389410174254714982

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)  # Use commands.Bot para evitar travamentos

mongo = MongoClient(MONGO_URI)
db = mongo["economia"]
clientes = db["clientes_pedidos"]

colecoes_itens_python = {
    "peixes": peixes,
    "itens_cidade_comuns": itens_cidade_comuns,
    "itens_cidade_raros": itens_cidade_raros,
    "itens_cidade_valiosos": itens_cidade_valiosos,
    "itens_floresta_comuns": itens_floresta_comuns,
    "itens_floresta_raros": itens_floresta_raros,
    "itens_floresta_valiosos": itens_floresta_valiosos,
    "itens_congelante_comuns": itens_congelante_comuns,
    "itens_congelante_raros": itens_congelante_raros,
    "itens_congelante_valiosos": itens_congelante_valiosos,
    "itens_deserto_comuns": itens_deserto_comuns,
    "itens_deserto_raros": itens_deserto_raros,
    "itens_deserto_valiosos": itens_deserto_valiosos,
    "itens_templo_comuns": itens_templo_comuns,
    "itens_templo_raros": itens_templo_raros,
    "itens_templo_valiosos": itens_templo_valiosos,
    "itens_inferno_comuns": itens_inferno_comuns,
    "itens_inferno_raros": itens_inferno_raros,
    "itens_inferno_valiosos": itens_inferno_valiosos,
    "itens_agua_comuns": itens_agua_comuns,
    "itens_agua_raros": itens_agua_raros,
    "itens_agua_valiosos": itens_agua_valiosos,
    "itens_pantano_comuns": itens_pantano_comuns,
    "itens_pantano_raros": itens_pantano_raros,
    "itens_pantano_valiosos": itens_pantano_valiosos,
    "itens_campos_comuns": itens_campos_comuns,
    "itens_campos_raros": itens_campos_raros,
    "itens_campos_valiosos": itens_campos_valiosos,
    "itens_arena_comuns": itens_arena_comuns,
    "itens_arena_raros": itens_arena_raros,
    "itens_arena_valiosos": itens_arena_valiosos,
    "itens_escola_magia_comuns": itens_escola_magia_comuns,
    "itens_escola_magia_raros": itens_escola_magia_raros,
    "itens_escola_magia_valiosos": itens_escola_magia_valiosos,
}

from database import pegar_inventario, remover_item_inventario, alterar_saldo


@bot.event
async def on_ready():
    print(f"Bot conectado como {bot.user}")
    postar_pedidos.start()


class PedidoView(discord.ui.View):
    def __init__(self, cliente, item_nome, preco, mensagem: discord.Message):
        super().__init__(timeout=None)
        self.cliente = cliente
        self.item_nome = item_nome
        self.preco = preco
        self.mensagem = mensagem
        self.aceito = False

    @discord.ui.button(label="Aceitar Proposta", style=discord.ButtonStyle.green)
    async def aceitar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.aceito:
            await interaction.response.send_message(
                "❌ Alguém já aceitou este pedido.", ephemeral=True
            )
            return

        inventario = pegar_inventario(interaction.user)

        if self.item_nome not in inventario:
            await interaction.response.send_message(
                f"❌ Você não tem **{self.item_nome}** no seu inventário.", ephemeral=True
            )
            return

        self.aceito = True
        for item in self.children:
            item.disabled = True
        await self.mensagem.edit(view=self)

        view = ConfirmarVendaView(interaction.user, self.item_nome, self.preco)
        await interaction.response.send_message(
            f"Você tem certeza que deseja vender **{self.item_nome}** por **{self.preco} moedas**?",
            view=view,
            ephemeral=True,
        )


class ConfirmarVendaView(discord.ui.View):
    def __init__(self, usuario, item_nome, preco):
        super().__init__(timeout=60)
        self.usuario = usuario
        self.item_nome = item_nome
        self.preco = preco

    @discord.ui.button(label="Confirmar Venda", style=discord.ButtonStyle.green)
    async def confirmar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.usuario:
            await interaction.response.send_message("❌ Isso não é para você.", ephemeral=True)
            return

        inventario = pegar_inventario(interaction.user)

        if self.item_nome not in inventario:
            await interaction.response.send_message("❌ Você não tem mais o item.", ephemeral=True)
            return

        remover_item_inventario(interaction.user, self.item_nome)
        alterar_saldo(interaction.user, self.preco)

        await interaction.response.send_message(
            f"✅ Venda concluída! Você vendeu **{self.item_nome}** por **{self.preco} moedas**.",
            ephemeral=True,
        )


@tasks.loop(hours=1)
async def postar_pedidos():
    canal = bot.get_channel(CANAL_PEDIDOS)
    if canal is None:
        print("Canal de pedidos não encontrado.")
        return

    for _ in range(3):
        try:
            cliente_cursor = clientes.aggregate([{"$sample": {"size": 1}}])
            cliente = next(cliente_cursor, None)
            if cliente is None:
                print("Nenhum cliente encontrado.")
                continue
            nome_cliente = cliente.get("nome", "Alguém misterioso")

            nome_colecao = random.choice(list(colecoes_itens_python.keys()))
            lista_itens = colecoes_itens_python[nome_colecao]
            if not lista_itens:
                print(f"Nenhum item na lista Python {nome_colecao}, pulando.")
                continue

            item = random.choice(lista_itens)
            nome_item = item.get("nome", "item desconhecido")
            preco_base = item.get("preco", 100)
            preco = random.randint(int(preco_base * 0.9), int(preco_base * 1.1))

            mensagem_texto = (
                f"📦 **{nome_cliente}** está procurando por **{nome_item}** e oferece "
                f"**{preco} moedas**.\nQuem aceitará a proposta?"
            )

            mensagem = await canal.send(mensagem_texto)
            view = PedidoView(nome_cliente, nome_item, preco, mensagem)
            await mensagem.edit(view=view)

        except Exception as e:
            print(f"Erro ao postar pedido: {e}")
