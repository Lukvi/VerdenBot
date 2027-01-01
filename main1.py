print("TESTE: O ARQUIVO MAIN.PY COMEÇOU A EXECUTAR")
print("TESTE: INICIANDO IMPORTAÇÕES")
import discord
import dotenv
from discord.ext import commands
from dotenv import load_dotenv
load_dotenv()
from discord import app_commands
from discord.ui import View, Button
from database import bancodedados
from database import pegar_colecao_inventarios
import time
import random
from discord import app_commands, Interaction, Embed
from discord import ui, ButtonStyle
from discord.ext import tasks
import asyncio
from database import remover_item_inventario, db_logs
from collections import Counter
import level_system
import IA_System
from level_system import add_xp, xp_status, format_status_message
from discord.ext import tasks
from datetime import time
import rito_morke


print("TESTE: IMPORTAÇÕES CONCLUÍDAS")
# Classe do Bot que gerencia os Cogs e sincroniza os comandos Slash
class VerdenBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        try:
            await rito_morke.setup(self)
        except Exception as e:
            print(f"Aviso ao carregar rito_morke: {e}")
            
        await self.tree.sync()
        print("✅ Comandos Slash sincronizados com sucesso!")

# Criamos o bot principal aqui (não recrie a variável 'bot' em nenhum outro lugar)
bot = VerdenBot()

colecao = pegar_colecao_inventarios()

import os

from database import (
    checar_saldo,
    alterar_saldo,
    listar_itens_loja,
    buscar_item_por_nome,
    adicionar_item_inventario,
    pegar_inventario,
    buscar_habilidade_por_nome,
    verificar_usuario_tem_habilidade,
    adicionar_habilidade_usuario,
    pegar_habilidades_usuario_sync
)

load_dotenv()

intents = discord.Intents.default()

@bot.tree.command(name="limpar", description="Limpa TODAS as mensagens do VerdenBot.")
async def testar_limpeza(interaction: Interaction):
    await apagar_mensagens()
    await interaction.response.send_message("Mensagens limpas!")

@bot.event
async def on_ready():
    print(f"Bot conectado como {bot.user}")
    await bot.tree.sync()
    apagar_mensagens.start()


@tasks.loop(hours=1)
async def apagar_mensagens():
    print("Iniciando limpeza das mensagens do bot...")
    for guild in bot.guilds:
        for channel in guild.text_channels:
            try:
                perms = channel.permissions_for(guild.me)
                if not (perms.read_message_history and perms.manage_messages):
                    continue
                mensagens = await channel.history(limit=100).flatten()
                mensagens_do_bot = [m for m in mensagens if m.author == bot.user]
                if mensagens_do_bot:
                    await channel.delete_messages(mensagens_do_bot)
                    print(f"Apagadas {len(mensagens_do_bot)} mensagens em #{channel.name} ({guild.name})")
            except Exception as e:
                print(f"Erro ao limpar canal {channel.name} em {guild.name}: {e}")
    print("Limpeza concluída.")

@bot.tree.command(name="saldo", description="Veja o seu saldo ou o de outra pessoa.")
@app_commands.describe(usuario="A pessoa que você quer espionar 👀 (opcional)")
async def saldo(interaction: discord.Interaction, usuario: discord.User = None):
    alvo = usuario or interaction.user
    monters = checar_saldo(alvo)
    if alvo.id == interaction.user.id:
        await interaction.response.send_message(
            f"Você tem {monters} Mønters em sua carteira."
        )
    else:
        await interaction.response.send_message(
            f"{alvo.mention} tem {monters} Mønters em sua carteira."
        )

@bot.tree.command(name="pagamento", description="Faça um pagamento.")
@app_commands.describe(usuario="Quem vai receber o pagamento", valor="Quantidade de Mønters a enviar")
async def pagamento(interaction: discord.Interaction, usuario: discord.User, valor: int):
    monters = checar_saldo(interaction.user)  # REMOVA O await aqui

    if valor <= 0:
        await interaction.response.send_message("O valor precisa ser maior que zero.", ephemeral=True)
        return

    if monters >= valor:
        alterar_saldo(interaction.user, -valor)
        alterar_saldo(usuario, valor)
        await interaction.response.send_message(
            f"Pagamento de {valor} Mønters para {usuario.mention} efetuado com sucesso!"
        )
    else:
        await interaction.response.send_message(
            "Você não tem saldo suficiente para fazer essa transação.", ephemeral=True
        )

import discord
from discord import app_commands
from discord.ui import View, Button
from setup_itens import itens_comuns, vestes_comuns, bebidas_alcoólicas, PICARETAS, MINERIOS, ITENS_CRAFT  # importa suas listas do arquivo correto

class LojaView(View):
    def __init__(self, itens, por_pagina=10):
        super().__init__(timeout=60)
        self.itens = itens
        self.por_pagina = por_pagina
        self.pagina = 0
        self.total_paginas = (len(itens) - 1) // por_pagina + 1

        self.botao_anterior = Button(label="⬅️", style=discord.ButtonStyle.primary)
        self.botao_proximo = Button(label="➡️", style=discord.ButtonStyle.primary)

        self.botao_anterior.callback = self.ir_para_anterior
        self.botao_proximo.callback = self.ir_para_proximo

        self.add_item(self.botao_anterior)
        self.add_item(self.botao_proximo)

    def gerar_embed(self):
        embed = discord.Embed(
            title="🛒 Loja de Itens Disponíveis",
            description=f"Página {self.pagina + 1}/{self.total_paginas}",
            color=discord.Color.blue()
        )

        inicio = self.pagina * self.por_pagina
        fim = inicio + self.por_pagina
        grupo = self.itens[inicio:fim]

        for item in grupo:
            valor = item["descricao"]
            if len(valor) > 1024:
                valor = valor[:1021] + "..."
            embed.add_field(
                name=f"{item['nome']} — {item['preco']} Mønters",
                value=valor,
                inline=False
            )

        return embed

    async def ir_para_anterior(self, interaction: discord.Interaction):
        if self.pagina > 0:
            self.pagina -= 1
            await interaction.response.edit_message(embed=self.gerar_embed(), view=self)

    async def ir_para_proximo(self, interaction: discord.Interaction):
        if self.pagina < self.total_paginas - 1:
            self.pagina += 1
            await interaction.response.edit_message(embed=self.gerar_embed(), view=self)

@bot.tree.command(name="loja", description="Veja os itens disponíveis para compra.")
async def loja(interaction: discord.Interaction):
    # Junta só os itens que quer mostrar
    itens_para_loja = itens_comuns + vestes_comuns + itens_cura + bebidas_alcoólicas + PICARETAS 

    if not itens_para_loja:
        await interaction.response.send_message("A loja está vazia no momento.")
        return

    view = LojaView(itens_para_loja)
    embed = view.gerar_embed()

    await interaction.response.send_message(embed=embed, view=view)

from setup_itens import itens_comuns, vestes_comuns, itens_cura, bebidas_alcoólicas  # importe suas listas

def item_permitido(nome: str) -> dict | None:
    # Junta as duas listas
    lista_permitidos = itens_comuns + vestes_comuns + itens_cura + bebidas_alcoólicas
    # Busca o item pelo nome exato (case insensitive para evitar problemas)
    for item in lista_permitidos:
        if item["nome"].lower() == nome.lower():
            return item
    return None

@bot.tree.command(name="comprar", description="Compre um item da loja.")
@app_commands.describe(
    nome="Nome do item (não precisa ser exato)",
    quantidade="Quantidade que deseja comprar"
)
async def comprar(interaction: discord.Interaction, nome: str, quantidade: int = 1):
    # Normaliza para comparação
    nome_normalizado = nome.strip().lower()

    # Lista todos os itens permitidos
    todos_itens = listar_itens_loja()  # <-- Usa a sua função que retorna todos os itens disponíveis

    # Procura item mesmo sem nome exato
    item = None
    for it in todos_itens:
        if nome_normalizado in it["nome"].lower():
            item = it
            break

    if not item:
        await interaction.response.send_message(
            "Item não encontrado na loja. Tente escrever parte do nome.",
            ephemeral=True
        )
        return

    if quantidade < 1:
        await interaction.response.send_message("A quantidade precisa ser no mínimo 1.", ephemeral=True)
        return

    preco_total = item["preco"] * quantidade
    saldo = checar_saldo(interaction.user)

    if saldo < preco_total:
        await interaction.response.send_message(
            f"Você não tem Mønters suficientes. "
            f"({saldo} disponíveis, precisa de {preco_total})",
            ephemeral=True
        )
        return

    dono_loja_id = 1388935031942287380
    dono_loja = await bot.fetch_user(dono_loja_id)

    # Transações
    alterar_saldo(interaction.user, -preco_total)
    alterar_saldo(dono_loja, preco_total)

    # Adiciona os itens
    for _ in range(quantidade):
        adicionar_item_inventario(interaction.user, item["nome"])

    await interaction.response.send_message(
        f"Você comprou **{quantidade}x {item['nome']}** por **{preco_total} Mønters**!"
    )

from discord.ui import View, Button
from discord import Interaction

class InventarioView(View):
    def __init__(self, alvo, itens_nomes, colecao_peixes):
        super().__init__(timeout=120)  # Timeout após 2 minutos sem interação
        self.alvo = alvo
        self.itens_nomes = itens_nomes
        self.colecao_peixes = colecao_peixes

        # Contagem dos itens
        self.contagem = {}
        for nome in itens_nomes:
            self.contagem[nome] = self.contagem.get(nome, 0) + 1

        self.itens_lista = list(self.contagem.items())
        self.pagina_atual = 0
        self.itens_por_pagina = 5

        self.total_paginas = (len(self.itens_lista) - 1) // self.itens_por_pagina + 1

        # Desabilita o botão "←" se na primeira página
        self.botao_esquerda.disabled = self.pagina_atual == 0
        # Desabilita o botão "→" se na última página
        self.botao_direita.disabled = self.pagina_atual == self.total_paginas - 1

    def criar_embed(self):
        embed = discord.Embed(title=f"Inventário de {self.alvo.display_name}", color=discord.Color.green())
        texto = ""
        inicio = self.pagina_atual * self.itens_por_pagina
        fim = inicio + self.itens_por_pagina
        for nome, qtd in self.itens_lista[inicio:fim]:
            peixe = self.colecao_peixes.find_one({"nome": nome})
            if peixe:
                descricao = peixe.get("descricao", "Descrição não encontrada")
            else:
                item = buscar_item_por_nome(nome)
                descricao = item["descricao"] if item else "Descrição não encontrada"
            texto += f"**{nome}** x{qtd}\n_{descricao}_\n\n"
        embed.description = texto
        embed.set_footer(text=f"Página {self.pagina_atual + 1} de {self.total_paginas}")
        return embed

    @discord.ui.button(label="←", style=discord.ButtonStyle.secondary)
    async def botao_esquerda(self, interaction: Interaction, button: Button):
        if self.pagina_atual > 0:
            self.pagina_atual -= 1
            self.botao_esquerda.disabled = self.pagina_atual == 0
            self.botao_direita.disabled = False
            await interaction.response.edit_message(embed=self.criar_embed(), view=self)

    @discord.ui.button(label="→", style=discord.ButtonStyle.secondary)
    async def botao_direita(self, interaction: Interaction, button: Button):
        if self.pagina_atual < self.total_paginas - 1:
            self.pagina_atual += 1
            self.botao_direita.disabled = self.pagina_atual == self.total_paginas - 1
            self.botao_esquerda.disabled = False
            await interaction.response.edit_message(embed=self.criar_embed(), view=self)

@bot.tree.command(name="inventario", description="Veja os itens que você possui ou de outra pessoa.")
@app_commands.describe(usuario="Usuário para ver o inventário (opcional)")
async def inventario(interaction: discord.Interaction, usuario: discord.User = None):
    alvo = usuario or interaction.user
    itens_nomes = pegar_inventario(alvo)

    if not itens_nomes:
        await interaction.response.send_message(f"O inventário de {alvo.display_name} está vazio.", ephemeral=False)
        return

    colecao_peixes = bancodedados["peixes"]

    view = InventarioView(alvo, itens_nomes, colecao_peixes)
    embed = view.criar_embed()

    await interaction.response.send_message(embed=embed, view=view, ephemeral=False)

class GrimorioView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.current_page = "iniciais"

    async def update_embed(self, interaction: discord.Interaction):
        embed = get_grimorio_embed(self.current_page)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="🃏 Iniciais", style=discord.ButtonStyle.primary)
    async def iniciais(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page = "iniciais"
        await self.update_embed(interaction)

    @discord.ui.button(label="⚡ Médios", style=discord.ButtonStyle.primary)
    async def medios(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page = "medios"
        await self.update_embed(interaction)

    @discord.ui.button(label="🌑 Avançados", style=discord.ButtonStyle.primary)
    async def avancados(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page = "avancados"
        await self.update_embed(interaction)

def get_grimorio_embed(page: str) -> discord.Embed:
    embed = discord.Embed(title="📖 Grimório de Habilidades", color=discord.Color.purple())
    embed.set_footer(text="Nenhum poder pode ser trocado por outro, mesmo de valor igual.")

    if page == "iniciais":
        embed.description = "Use os poderes com sabedoria para evoluir sua história em Verden Af!"
        embed.add_field(name="🃏 Poderes Iniciais", value=(
            "🔥 **Pirocinese** — Controle do fogo. Dano: 1 a 2 acertos.\n"
            "💰 300 Mønters (Grátis para Jordinos)\n\n"
            "💧 **Hidrocinese** — Controle da água. Dano: 1 a 2 acertos.\n"
            "💰 300 Mønters (Grátis para Verooghnos)\n\n"
            "🌍 **Geocinese** — Controle da terra. Dano: 1 a 2 acertos.\n"
            "💰 300 Mønters (Grátis para Nagdaarinos)\n\n"
            "🌬️ **Aerocinese** — Controle do vento. Dano: 1 a 2 acertos.\n"
            "💰 300 Mønters (Grátis para Maarinos)\n\n"
            "✨ **Teletransporte** — Teleporta 3x por hora, até 3 locais/chats distantes.\n"
            "💰 500 Mønters"
        ), inline=False)

    elif page == "medios":
        embed.description = "Poderes médios — ideais para quem já trilha um caminho mágico mais sólido."
        embed.add_field(name="⚡ Poderes Médios (1/2)", value=(
            "⚡ **Domínio da Eletricidade** — Dano: 1 a 3 acertos.\n"
            "💰 600 Mønters\n\n"
            "🌡️ **Controle das Temperaturas** — Sem dano direto.\n"
            "💰 600 Mønters\n\n"
            "🌀 **Hipnose** — Controla alvo por 5 turnos.\n"
            "💰 700 Mønters\n\n"
            "✏️ **Ilustrador Mágico** — Desenha objetos reais, 1 por 5 min.\n"
            "💰 800 Mønters\n\n"
            "👁️ **Visionário** — Vê locais e portais futuros.\n"
            "💰 600 Mønters\n\n"
            "👻 **Mediunidade** — Permite ouvir os mortos, evocar ecos do passado e acessar memórias ligadas a falecidos. Projeção astral.\n"
            "💰 600 Mønters\n\n"
            "🌿 **Controle da Natureza** — Controla plantas.\n"
            "💰 500 Mønters"
        ), inline=False)

        embed.add_field(name="⚡ Poderes Médios (2/2)", value=(
            "🔄 **Evolução** — Dobra o dano de todas as habilidades.\n"
            "💰 900 Mønters\n\n"
            "🛡️ **Defesa Nível 1** — Barreira azul, 10 acertos.\n"
            "💰 400 Mønters\n\n"
            "🛡️ **Defesa Nível 2** — Barreira roxa, 25 acertos.\n"
            "💰 800 Mønters\n\n"
            "👻 **Invisibilidade** — Até 5 minutos, ilimitado.\n"
            "💰 800 Mønters\n\n"
            "💀 **Indreskader** — Dano interno.\n"
            "💰 800 Mønters\n\n"
            "🏜️ **Controlador da Areia** — Ataque/defesa.\n"
            "💰 900 Mønters\n\n"
            "💥 **Aura Explosiva** — Objetos viram bombas.\n"
            "💰 900 Mønters"
        ), inline=False)

    elif page == "avancados":
        embed.description = "Poderes avançados — domínio absoluto das forças mágicas."
        embed.add_field(name="🌑 Poderes Avançados", value=(
            "💜 **Magia Negra** — Invoca monstros, +50 HP, telecinese, entre outros.\n"
            "💰 10.000 Mønters / Poder de Mérito\n\n"
            "⭐ **Magia da Luz** — Cura, luz que cega, projeção, +50 HP.\n"
            "💰 10.000 Mønters / Poder de Mérito\n\n"
            "🛡️ **Defesa Nível 3** — Barreira vermelha, 50 acertos.\n"
            "💰 2.000 Mønters\n\n"
            "🌫️ **Conjurador de Névoas** — Gases, teleportes, seres físicos.\n"
            "💰 2.500 Mønters\n\n"
            "🦠 **Controle de Pragas** — Epidemias com animais e microrganismos.\n"
            "💰 1.500 Mønters\n\n"
            "❤️ **Cura** — HP e doenças não terminais.\n"
            "💰 1.200 Mønters\n\n"
            "💀 **Ossos de Aço** — Duplica ossos como arma/defesa.\n"
            "💰 1.200 Mønters\n\n"
            "🐉 **Thu'um** — Fogo, gelo, voo. Requer coração de dragão.\n"
            "💰 [Requer missão especial]\n\n"
            "⏱️ **Reversão** — Reversão de um estado anterior da matéria. Habilidade especial.\n"
            "💰 [Requer missão especial]\n\n"
        ), inline=False)

    return embed

@bot.tree.command(name="grimorio", description="Mostra todas as habilidades, seus preços e características.")
async def grimorio(interaction: discord.Interaction):
    embed = get_grimorio_embed("iniciais")
    view = GrimorioView()
    await interaction.response.send_message(embed=embed, view=view)

@bot.tree.command(name="lojagrimorio", description="Compre uma habilidade mágica.")
@app_commands.describe(nome="Nome exato da habilidade que deseja comprar")
async def lojagrimorio(interaction: discord.Interaction, nome: str):
    nome = nome.strip().lower()
    habilidade = buscar_habilidade_por_nome(nome)

    if not habilidade:
        await interaction.response.send_message("Habilidade não encontrada no grimório.", ephemeral=True)
        return

    if habilidade["preco"] == 0:
        await interaction.response.send_message("Essa habilidade não pode ser comprada. Consulte um mestre.", ephemeral=True)
        return

    if verificar_usuario_tem_habilidade(interaction.user, habilidade["nome"]):
        await interaction.response.send_message("Você já possui essa habilidade!", ephemeral=True)
        return

    saldo = checar_saldo(interaction.user)
    if saldo < habilidade["preco"]:
        await interaction.response.send_message("Você não tem Mønters suficientes para comprar essa habilidade.", ephemeral=True)
        return

    dono_do_dinheiro = await bot.fetch_user(1388935031942287380)

    alterar_saldo(interaction.user, -habilidade["preco"])
    alterar_saldo(dono_do_dinheiro, habilidade["preco"])
    adicionar_habilidade_usuario(interaction.user, habilidade["nome"])

    await interaction.response.send_message(
        f"✅ Você aprendeu **{habilidade['nome']}** por {habilidade['preco']} Mønters!\nUse com sabedoria."
    )
#---------------------------------------------------
from grimorio_ui import GrimorioCompraView

@bot.tree.command(
    name="comprargrimorio",
    description="Comprar habilidades mágicas pelo Grimório."
)
async def comprargrimorio(interaction: discord.Interaction):

    embed = discord.Embed(
        title="📖 Grimório",
        description="Escolha a categoria da habilidade.",
        color=discord.Color.purple()
    )

    await interaction.response.send_message(
        embed=embed,
        view=GrimorioCompraView(interaction.user),
        ephemeral=True
    )








@bot.tree.command(name="meugrimorio", description="Veja as habilidades mágicas que você ou outra pessoa possui.")
@app_commands.describe(usuario="Veja o grimório de outra pessoa (opcional)")
async def meugrimorio(interaction: discord.Interaction, usuario: discord.User = None):
    alvo = usuario or interaction.user

    habilidades = pegar_habilidades_usuario_sync(alvo)  # Sem await pois é síncrona

    if not habilidades:
        msg = "Você ainda não possui habilidades mágicas." if alvo == interaction.user else f"{alvo.display_name} ainda não possui habilidades mágicas."
        await interaction.response.send_message(msg, ephemeral=True)
        return

    embed = discord.Embed(title=f"Grimório de {alvo.display_name}", color=discord.Color.dark_purple())

    texto = ""
    for hab in habilidades:
        if isinstance(hab, dict) and 'nome' in hab and 'descricao' in hab:
            texto += f"**{hab['nome']}** — {hab['descricao']}\n\n"
        else:
            texto += f"• {str(hab)}\n"

    if not texto.strip():
        texto = "⚠️ Nenhuma descrição disponível para as habilidades encontradas."

    embed.description = texto.strip()

    await interaction.response.send_message(embed=embed)

    from discord.ui import View, Button

from discord.ui import View, Button
import discord
from discord import app_commands

@bot.tree.command(name="venderitem", description="Ofereça um item para outro jogador")
@app_commands.describe(destinatario="Quem vai receber a oferta", item="Nome do item", preco="Preço em Mønters (0 para doação)")
async def venderitem(interaction: discord.Interaction, destinatario: discord.User, item: str, preco: int):
    # Verificar se quem oferta tem o item no inventário
    inventario = pegar_inventario(interaction.user)
    if item not in inventario:
        await interaction.response.send_message("Você não possui esse item no seu inventário.", ephemeral=True)
        return

    if preco < 0:
        await interaction.response.send_message("Preço inválido.", ephemeral=True)
        return

    # View com botões
    class ConfirmaVenda(View):
        def __init__(self, destinatario: discord.User):
            super().__init__(timeout=60)
            self.destinatario = destinatario
            self.resposta = None

        @discord.ui.button(label="Aceitar", style=discord.ButtonStyle.green)
        async def aceitar(self, interaction: discord.Interaction, button: Button):
            if interaction.user != self.destinatario:
                await interaction.response.send_message("Você não pode responder por esse convite.", ephemeral=True)
                return
            self.resposta = True
            self.stop()

        @discord.ui.button(label="Recusar", style=discord.ButtonStyle.red)
        async def recusar(self, interaction: discord.Interaction, button: Button):
            if interaction.user != self.destinatario:
                await interaction.response.send_message("Você não pode responder por esse convite.", ephemeral=True)
                return
            self.resposta = False
            self.stop()

    view = ConfirmaVenda(destinatario)

    await interaction.response.send_message(
        f"{destinatario.mention}, {interaction.user.display_name} deseja "
        f"{'vender' if preco > 0 else 'dar'} o item **{item}** por {preco} Mønters. Aceita?",
        view=view
    )

    await view.wait()

    if view.resposta is None:
        await interaction.followup.send(f"{interaction.user.mention}, a oferta expirou sem resposta.", ephemeral=True)
        return

    if view.resposta:
        inventario = pegar_inventario(interaction.user)
        if item not in inventario:
            await interaction.followup.send("Você não tem mais esse item para vender.", ephemeral=True)
            return

        if preco > 0:
            saldo = checar_saldo(destinatario)
            if saldo < preco:
                await interaction.followup.send(f"{destinatario.display_name} não tem Mønters suficientes.", ephemeral=True)
                return

        colecao = bancodedados["inventarios"]
        colecao.update_one({"discord_id": interaction.user.id}, {"$pull": {"itens": item}})
        colecao.update_one({"discord_id": destinatario.id}, {"$push": {"itens": item}}, upsert=True)

        if preco > 0:
            alterar_saldo(destinatario, -preco)
            alterar_saldo(interaction.user, preco)

        await interaction.followup.send(f"✅ Transação concluída! {destinatario.display_name} agora tem o item **{item}**.")
        await destinatario.send(f"🎁 Você recebeu o item **{item}** de {interaction.user.display_name}.")
        await interaction.user.send(f"📤 Seu item **{item}** foi entregue a {destinatario.display_name} por {preco} Mønters.")
    else:
        await interaction.followup.send(f"{interaction.user.mention}, sua oferta foi recusada por {destinatario.display_name}.", ephemeral=True)

#---------------------------------------- SISTEMA DE PROCURA------------------------------------------------------------------
from setup_itens import itens_cidade_comuns, itens_cidade_raros, itens_cidade_valiosos, itens_floresta_comuns, itens_floresta_raros, itens_floresta_valiosos, itens_congelante_comuns, itens_congelante_raros, itens_congelante_valiosos, itens_deserto_comuns, itens_deserto_raros, itens_deserto_valiosos, itens_templo_comuns, itens_templo_raros, itens_templo_valiosos, itens_inferno_comuns, itens_inferno_raros, itens_inferno_valiosos, itens_agua_comuns, itens_agua_raros, itens_agua_valiosos, itens_pantano_comuns, itens_pantano_raros, itens_pantano_valiosos, itens_campos_comuns, itens_campos_raros, itens_campos_valiosos, itens_arena_comuns, itens_arena_raros, itens_arena_valiosos, itens_escola_magia_comuns, itens_escola_magia_raros, itens_escola_magia_valiosos
from setup_itens import mensagens_nada_arena, mensagens_nada_campos, mensagens_nada_pantano, mensagens_nada_agua, mensagens_nada_inferno, mensagens_nada_templo, mensagens_nada_deserto, mensagens_nada_congelante, mensagens_nada_floresta, nada_encontrado_mensagens_cidade, mensagens_nada_escola_magia

# Dicionário com ids dos canais agrupados por ambiente
CANAL_POR_AMBIENTE = {
    "cidade": {
        1220863432123748352, 1220868026300239945, 1220863487539019797, 1220864162322972743,
        1220864279675146280, 1220864691216187463, 1220864542712664076, 1220863921926307860,
        1220864590640971798, 1389074482546610268, 1220863203609804872, 1220864432230498425,
        1220864624837263380, 1220864724367839382, 1220864484084678687, 1220863570015813792,
        1220864642851541052, 1220863314796609667, 1389422675335577670, 1442162993734615164,
        1442163069173371006, 1442163092350963772, 1442163182876495882 
    },
    "natureza_fria": {
        1220863513912934451, 1220864051404341279, 1220864781142200390,
    },
    "floresta": {
        1220863741210656858, 1220864076738068642, 1220863536494940311,
        1220863701628751972, 1220864201925591241, 1220864858640351242, 1220863273302229033,
        1442163115562107051, 
    },
    "deserto": {1220864751819558952},
    "templo": {1220864113350017154, 1220863244730630145},
    "inferno": {1220864335975415828},
    "escola_magia": {1389422675335577670},
    "rio_mar_lagos": {
        1220863813201432747, 1220863961793167446, 1220863938766569472,
        1220863985604100097, 1388999808966201464, 1220863338897215589,
        1220863835922108537, 1220863776300077147, 1220864371400642650,
        1442164629387218984, 1442163047115391129, 1442163021823869040,
        1442163134814224495, 
    },
    "pantano": {
        1220864403738722464, 1220864819285201087, 1220864017048928378, 1220864670651650070,
    },
    "campos": {
        1220864307143770122, 1220863872433651824, 1220863908160733296, 1443007746919366758,
    },
    "arena": {1220864144979525742},
}

# Dicionário para controlar cooldowns por usuário
cooldowns = {}

# Tempo de espera entre usos do comando
COOLDOWN_SEGUNDOS = 15 * 60  # 15 minutos

def identificar_ambiente(canal_id: int) -> str:
    for ambiente, canais in CANAL_POR_AMBIENTE.items():
        if canal_id in canais:
            return ambiente
    return None

def escolher_item_por_ambiente(ambiente: str):
    dicionario_itens = {
        "cidade": itens_cidade_comuns + itens_cidade_raros + itens_cidade_valiosos,
        "floresta": itens_floresta_comuns + itens_floresta_raros + itens_floresta_valiosos,
        "natureza_fria": itens_congelante_comuns + itens_congelante_raros + itens_congelante_valiosos,
        "deserto": itens_deserto_comuns + itens_deserto_raros + itens_deserto_valiosos,
        "templo": itens_templo_comuns + itens_templo_raros + itens_templo_valiosos,
        "inferno": itens_inferno_comuns + itens_inferno_raros + itens_inferno_valiosos,
        "rio_mar_lagos": itens_agua_comuns + itens_agua_raros + itens_agua_valiosos,
        "pantano": itens_pantano_comuns + itens_pantano_raros + itens_pantano_valiosos,
        "campos": itens_campos_comuns + itens_campos_raros + itens_campos_valiosos,
        "escola_magia": itens_escola_magia_comuns + itens_escola_magia_raros + itens_escola_magia_valiosos,
        "arena": itens_arena_comuns + itens_arena_raros + itens_arena_valiosos
    }

    itens_do_ambiente = dicionario_itens.get(ambiente, [])
    itens_prob = [("Nada encontrado", 30, "nenhum", 0)]  # 30% de chance de não encontrar nada

    for item in itens_do_ambiente:
        nome = item.get("nome", "Item Desconhecido")
        peso = item.get("peso", 10)
        tipo = item.get("tipo", "item")
        valor = item.get("preco", 0)
        itens_prob.append((nome, peso, tipo, valor))

    total = sum(p[1] for p in itens_prob)
    r = random.uniform(0, total)
    acumulado = 0
    for nome, peso, tipo, valor in itens_prob:
        acumulado += peso
        if r <= acumulado:
            return nome, tipo, valor

    return "Nada encontrado", "nenhum", 0

@bot.tree.command(name="procurar", description="Procure por itens em seu ambiente atual.")
async def procurar(interaction: Interaction):
    user_id = interaction.user.id
    canal_id = interaction.channel.id
    agora = time.time()

    if user_id in cooldowns:
        tempo_passado = agora - cooldowns[user_id]
        if tempo_passado < COOLDOWN_SEGUNDOS:
            tempo_restante = int(COOLDOWN_SEGUNDOS - tempo_passado)
            minutos = tempo_restante // 60
            segundos = tempo_restante % 60
            await interaction.response.send_message(
                f"⏳ Você precisa esperar {minutos} minutos e {segundos} segundos para usar este comando novamente.",
                ephemeral=True
            )
            return

    ambiente = identificar_ambiente(canal_id)
    if not ambiente:
        await interaction.response.send_message(
            "⚠️ Ambiente não identificado para este canal. Não é possível procurar aqui.",
            ephemeral=True
        )
        return

    cooldowns[user_id] = agora

    item, tipo, valor = escolher_item_por_ambiente(ambiente)

    # ==== XP ALEATÓRIO AO PROCURAR ====
    xp_ganho = random.randint(3, 10)
    add_xp(interaction.user, xp_ganho, reason="Procurando loot")
    # ==================================


    if tipo == "nenhum":
        mensagens_por_ambiente = {
            "cidade": nada_encontrado_mensagens_cidade,
            "floresta": mensagens_nada_floresta,
            "natureza_fria": mensagens_nada_congelante,
            "deserto": mensagens_nada_deserto,
            "templo": mensagens_nada_templo,
            "inferno": mensagens_nada_inferno,
            "rio_mar_lagos": mensagens_nada_agua,
            "pantano": mensagens_nada_pantano,
            "campos": mensagens_nada_campos,
            "arena": mensagens_nada_arena,
            "escola_magia": mensagens_nada_escola_magia,
        }

        mensagens_nada = mensagens_por_ambiente.get(ambiente, [
            "Você procurou ao redor, mas não encontrou absolutamente nada.",
            "Nada de valor apareceu em sua busca.",
            "O ambiente está vazio neste momento.",
            "Você sentiu uma brisa, mas nada de interessante para pegar.",
            "As sombras esconderam qualquer coisa que pudesse estar aqui.",
            "Seu olhar varreu o local, mas a sorte não sorriu para você.",
            "O silêncio prevalece, e nada foi encontrado.",
            "Tudo que há por aqui está fora de alcance ou desapareceu.",
            "Nem mesmo um vestígio foi encontrado.",
            "Talvez da próxima vez a sorte esteja ao seu lado."
        ])

        embed = Embed(
            title="Nada encontrado...",
            description=random.choice(mensagens_nada),
            color=0x808080
        )
        await interaction.response.send_message(embed=embed)
        return


    if tipo == "moeda":
        alterar_saldo(interaction.user, valor)
        embed = Embed(
            title="Você encontrou moedas!",
            description=f"Você achou **{valor} Mønters** no chão.",
            color=0x00ff00
        )
    else:
        colecao_inventarios = bancodedados["inventarios"]
        filtro = {"discord_id": user_id}
        colecao_inventarios.update_one(filtro, {"$push": {"itens": item}}, upsert=True)
        embed = Embed(
            title="Você encontrou um item!",
            description=f"Você achou **{item}**.",
            color=0x00ff00
        )
        
    embed.add_field(name="XP ganho", value=f"+{xp_ganho} XP", inline=False)
    
    await interaction.response.send_message(embed=embed)


    #abaixo o sistema de descarte de itens

@bot.tree.command(name="descartar", description="Descarta um item ou uma quantia de Mønters no canal.")
@app_commands.describe(item="Nome do item a descartar ou 'moeda'", quantidade="Quantidade (obrigatória para moedas)")
async def descartar(interaction: Interaction, item: str, quantidade: int = 0):
    if item.lower() == "moeda" or item.lower() == "mønter":
        if quantidade <= 0:
            await interaction.response.send_message("Informe uma quantidade válida de Mønters para descartar.", ephemeral=True)
            return
        saldo = checar_saldo(interaction.user)
        if saldo < quantidade:
            await interaction.response.send_message("Você não tem Mønters suficientes.", ephemeral=True)
            return
        alterar_saldo(interaction.user, -quantidade)
    else:
        inventario = pegar_inventario(interaction.user)
        if item not in inventario:
            await interaction.response.send_message("Você não possui esse item no seu inventário.", ephemeral=True)
            return
        remover_item_inventario(interaction.user, item)

    class DropView(View):
        def __init__(self, item_nome, quantidade, tipo, descartante):
            super().__init__(timeout=900)
            self.item_nome = item_nome
            self.quantidade = quantidade
            self.tipo = tipo  # "moeda" ou "item"
            self.descartante = descartante
            self.pego = False
            self.mensagem = None

        @discord.ui.button(label="Pegar", style=discord.ButtonStyle.green)
        async def pegar(self, interaction: discord.Interaction, button: discord.ui.Button):
            if self.pego:
                await interaction.response.send_message("Esse item já foi pego por alguém.", ephemeral=True)
                return
            self.pego = True
            button.disabled = True
            if self.tipo == "item":
                adicionar_item_inventario(interaction.user, self.item_nome)
                content = f"Item **{self.item_nome}** foi pego por {interaction.user.display_name}!"
            else:
                alterar_saldo(interaction.user, self.quantidade)
                content = f"{interaction.user.display_name} pegou **{self.quantidade} Mønters**!"
            await interaction.response.edit_message(content=content, view=self)
            self.stop()

        async def on_timeout(self):
            for child in self.children:
                child.disabled = True
            if self.mensagem:
                await self.mensagem.edit(content=f"O descarte expirou e desapareceu.", view=self)

    tipo = "moeda" if item.lower() == "moeda" or item.lower() == "mønter" else "item"
    view = DropView(item, quantidade, tipo, interaction.user)

    embed = Embed(
        title="Algo foi descartado!",
        description=f"{interaction.user.display_name} descartou {'**'+str(quantidade)+' Mønters**' if tipo == 'moeda' else f'o item **{item}**'}.\nClique em **Pegar** para coletar!",
        color=0xFFAA00 if tipo == "moeda" else 0xFF0000
    )

    await interaction.response.send_message(embed=embed, view=view)
    view.mensagem = await interaction.original_response()


#abaixo sistema de pesca

# ========================== PESCA ==========================

import random
import asyncio
from discord import Embed, Interaction

# ======================================================
# PEIXES + PESOS (AMARRADOS – NÃO QUEBRA MAIS)
# ======================================================
PEIXES_COM_PESO = [
    ("Peixe Jhœt", 15),
    ("Peixe Dėll Ænder", 15),
    ("Peixe Oroke", 15),
    ("Peixe Leverkle", 15),
    ("Okdre Pixinil", 10),
    ("Okdre Turingui", 10),
    ("Okdre Quinronem", 15),
    ("Peixe Wæralhiquintus", 5),
]

PEIXES = [p[0] for p in PEIXES_COM_PESO]
PESOS = [p[1] for p in PEIXES_COM_PESO]

# ======================================================
# CORES DO MINIGAME
# ======================================================
CORES = {
    "vermelho": "🔴",
    "azul": "🔵",
    "verde": "🟢",
    "amarelo": "🟡",
    "roxo": "🟣",
    "laranja": "🟠",
}

# ======================================================
# CANAIS PERMITIDOS
# ======================================================
CANAL_PESCA = {
    1220863938766569472,
    1220863985604100097,
    1220864371400642650,
    1220863813201432747,
    1220863961793167446,
    1388999808966201464,
    1220863835922108537,
    1220863338897215589,
    1220863776300077147,
}

# ======================================================
# COMANDO /pescar
# ======================================================
@bot.tree.command(name="pescar", description="Tente pescar um peixe.")
async def pescar(interaction: Interaction):

    # -------------------------
    # CANAL
    # -------------------------
    if interaction.channel_id not in CANAL_PESCA:
        await interaction.response.send_message(
            "Este comando só pode ser usado em canais de pesca.",
            ephemeral=True
        )
        return

    # -------------------------
    # PROFISSÃO
    # -------------------------
    profissao_ativa = pegar_profissao_ativa(interaction.user)
    if profissao_ativa != "pescador":
        await interaction.response.send_message(
            "❌ Apenas **Pescadores** podem pescar.\nUse `/profissao` para trocar.",
            ephemeral=True
        )
        return

    # -------------------------
    # INVENTÁRIO
    # -------------------------
    user_id = interaction.user.id
    colecao = bancodedados["inventarios"]
    filtro = {"discord_id": user_id}

    inventario = colecao.find_one(filtro)
    if not inventario or "itens" not in inventario or "Vara de Pescar" not in inventario["itens"]:
        await interaction.response.send_message(
            "Você precisa de uma **Vara de Pescar**!",
            ephemeral=True
        )
        return

    # -------------------------
    # INÍCIO
    # -------------------------
    await interaction.response.send_message(
        f"{interaction.user.mention}, jogando a linha na água… 🎣",
        ephemeral=True
    )

    msg = await interaction.followup.send("Aguarde...", wait=True)

    qtd_rodadas = random.randint(1, 5)
    cores_possiveis = list(CORES.keys())

    for rodada in range(qtd_rodadas):
        cor = random.choice(cores_possiveis)
        emoji_correto = CORES[cor]

        await msg.edit(
            content=f"Rodada {rodada + 1}/{qtd_rodadas}\n"
                    f"Clique na cor **{cor}**!"
        )

        try:
            await msg.clear_reactions()
        except:
            pass

        for emoji in CORES.values():
            await msg.add_reaction(emoji)

        def check(reaction, user):
            return (
                user.id == user_id and
                reaction.message.id == msg.id and
                str(reaction.emoji) == emoji_correto
            )

        try:
            await bot.wait_for("reaction_add", timeout=3.0, check=check)
        except asyncio.TimeoutError:
            xp_ganho = random.randint(2, 5)

            add_xp(interaction.user, xp_ganho, reason="Falha em pesca")
            ganhar_xp_profissao(interaction.user, "pescador", xp_ganho)

            embed_fail = Embed(
                title="🎣 Pesca falhou!",
                description=f"O peixe escapou!\n\n**XP ganho:** +{xp_ganho}",
                color=0xFF0000
            )
            await interaction.followup.send(embed=embed_fail, ephemeral=True)
            return

    # -------------------------
    # SUCESSO
    # -------------------------
    peixe_pescado = random.choices(
    [p[0] for p in PEIXES_COM_PESO],
    weights=[p[1] for p in PEIXES_COM_PESO],
    k=1
)[0]


    colecao.update_one(
        filtro,
        {"$push": {"itens": peixe_pescado}},
        upsert=True
    )

    xp_por_raridade = {
        "Peixe Jhœt": 6,
        "Peixe Dėll Ænder": 7,
        "Peixe Oroke": 9,
        "Peixe Leverkle": 10,
        "Okdre Pixinil": 12,
        "Okdre Turingui": 14,
        "Okdre Quinronem": 18,
        "Peixe Wæralhiquintus": 30,
    }

    xp_ganho = xp_por_raridade.get(peixe_pescado, 8)

    add_xp(interaction.user, xp_ganho, reason="Pescaria")
    nivel_novo, upou = ganhar_xp_profissao(
        interaction.user,
        "pescador",
        xp_ganho
    )

    embed = Embed(
        title="🎣 Pesca bem-sucedida!",
        description=f"{interaction.user.mention} pescou **{peixe_pescado}**!",
        color=0x00FF00
    )
    embed.add_field(name="XP ganho", value=f"+{xp_ganho}", inline=False)

    if upou:
        embed.add_field(
            name="📈 Profissão",
            value=f"Pescador subiu para o **nível {nivel_novo}**!",
            inline=False
        )

    await interaction.followup.send(embed=embed)

    await apagar_2_mensagens_anteriores_do_bot_para_usuario(
        interaction.channel,
        interaction.user
    )

# ======================================================
# LIMPEZA DE MENSAGENS
# ======================================================
async def apagar_2_mensagens_anteriores_do_bot_para_usuario(channel, user):
    try:
        mensagens = [m async for m in channel.history(limit=100)]
        msgs = [
            m for m in mensagens
            if m.author == bot.user and user.mention in m.content
        ]

        if len(msgs) < 3:
            return

        for msg in msgs[1:3]:
            try:
                await msg.delete()
            except:
                pass

    except Exception as e:
        print(f"[DEBUG] Erro ao apagar mensagens: {e}")



#-------------------------------------------------------------------------------------#
#Sistema de HP

from pymongo import MongoClient
import os
import discord
from discord import app_commands
from database import vida, inventarios, usuarios, inventarios_magia, pegar_inventario

@bot.tree.command(name="hp", description="Veja seu HP total ou de outra pessoa no servidor.")
@app_commands.describe(target="O usuário cujo HP você quer ver (opcional)")
async def hp(interaction: discord.Interaction, target: discord.Member = None):
    usuario = target or interaction.user  # Se não tiver target, usa o próprio usuário
    roles = [role.name for role in usuario.roles]
    id_usuario = str(usuario.id)

    # ---- TABELAS DE HP BASE ----
    cvr = { "Humano": 12, "Elfo Noturno": 13, "Elfo Cinzento": 11, "Norder": 8,
            "Centauro": 17, "Gedemand": 9, "Sereia": 12, "Fada": 7, "Tauren": 19,
            "Aerkeengel": 20, "Troll": 16, "Anão": 14, "Pandarino": 15, "Morto-Vivo": 3 }

    cac = { "Assassino": 5, "Bardo": 5, "Bruxo": 5, "Cartomante": 5, "Caçador": 5, "Druida": 12,
            "Feiticeiro": 6, "Forfatter": 5, "Golemante": 5, "Ladino": 10, "Paladino": 10,
            "Pirata": 5, "Monge": 8, "Xamã": 5, "Mago": 5, "Guerreiro": 11, "Sacerdote": 5 }

    bonus_roupa = {
        "Vestido": 2, "Traje de Sereia": 2, "Túnica": 2, "Armadura Pesada": 5, "Armadura de Brutus": 15, "Manto Divino": 50
    }

    # ---- IDENTIFICAR RAÇA E CLASSE ----
    raca = next((r for r in roles if r in cvr), None)
    classe = next((r for r in roles if r in cac), None)

    if not raca or not classe:
        await interaction.response.send_message(
            "❌ Você precisa ter um cargo de **raça** e um de **classe** para calcular seu HP.",
            ephemeral=True
        )
        return

    cvr_valor = cvr[raca]
    cac_valor = cac[classe]

    # ---- HP BASE: RAÇA × CLASSE + ARMADURA ----
    inventario = pegar_inventario(usuario)
    hp_extra = sum(bonus_roupa.get(item, 0) for item in inventario)

    hp_base = cvr_valor * cac_valor + hp_extra

    # ---- PEGAR LEVEL ----
    dados_usuario = usuarios.find_one({"discord_id": usuario.id}) or {"nivel": 1}
    nivel_atual = dados_usuario.get("nivel", 1)

    # ---- HP POR LEVEL ----
    from level_system import LEVEL_CONFIG
    hp_gain = LEVEL_CONFIG.get("hp_per_level", 5)
    hp_level = nivel_atual * hp_gain

    # ---- HP TOTAL FINAL ----
    hp_total = hp_base + hp_level

    # ---- REGISTRO NO BANCO ----
    dados_vida = vida.find_one({"_id": id_usuario})

    if dados_vida is None:
        # cria o registro do zero
        vida.insert_one({
            "_id": id_usuario,
            "hp_atual": hp_total,
            "hp_total": hp_total,
            "hp_base": hp_base
        })
        hp_atual = hp_total
    else:
        # mantém hp_atual sem ultrapassar o novo máximo
        hp_atual = min(dados_vida.get("hp_atual", hp_total), hp_total)

        vida.update_one(
            {"_id": id_usuario},
            {"$set": {
                "hp_total": hp_total,
                "hp_atual": hp_atual,
                "hp_base": hp_base
            }}
        )

    # ---- RESPOSTA ----
    await interaction.response.send_message(
        f"🧬 Raça: **{raca}**\n"
        f"🎭 Classe: **{classe}**\n"
        f"🛡️ Armadura: **{hp_extra}** de bônus\n"
        f"⭐ Bônus por level ({nivel_atual}): **+{hp_level} HP**\n\n"
        f"❤️ HP atual: **{hp_atual}/{hp_total}**",
        ephemeral=False
    )

from discord import app_commands
import discord

@bot.tree.command(name="removerhp", description="Remove HP de você ou de outro jogador.")
@app_commands.describe(valor="Quanto de HP deseja remover", alvo="Quem receberá o dano (opcional)")
async def removerhp(interaction: discord.Interaction, valor: int, alvo: discord.User = None):
    usuario = alvo or interaction.user
    id_usuario = str(usuario.id)

    if valor <= 0:
        await interaction.response.send_message("❌ O valor para remover deve ser maior que zero.", ephemeral=True)
        return

    dados = vida.find_one({"_id": id_usuario})
    if dados is None:
        await interaction.response.send_message(f"❌ {usuario.display_name} ainda não tem HP registrado. Use /hp primeiro.", ephemeral=True)
        return

    hp_atual = dados.get("hp_atual", 0)
    hp_total = dados.get("hp_total", 0)

    novo_hp = max(hp_atual - valor, 0)

    vida.update_one({"_id": id_usuario}, {"$set": {"hp_atual": novo_hp}})

    if novo_hp == 0:
        mensagem = f"⚠️ {usuario.display_name} tomou {valor} de dano e está **morto**! HP: {novo_hp}/{hp_total}"
    else:
        mensagem = f"💥 {usuario.display_name} tomou {valor} de dano. HP agora: {novo_hp}/{hp_total}"

    await interaction.response.send_message(mensagem, ephemeral=False)

    from discord import app_commands
import discord

@bot.tree.command(name="adicionarhp", description="Adiciona HP a você ou a outro jogador.")
@app_commands.describe(valor="Quanto de HP deseja recuperar", alvo="Quem receberá a cura (opcional)")
async def adicionarhp(interaction: discord.Interaction, valor: int, alvo: discord.User = None):
    usuario = alvo or interaction.user
    id_usuario = str(usuario.id)

    if valor <= 0:
        await interaction.response.send_message("❌ O valor de HP deve ser maior que zero.", ephemeral=True)
        return

    dados = vida.find_one({"_id": id_usuario})
    if dados is None:
        await interaction.response.send_message(f"❌ {usuario.display_name} ainda não tem HP registrado. Use /hp primeiro.", ephemeral=True)
        return

    hp_atual = dados.get("hp_atual", 0)
    hp_total = dados.get("hp_total", 0)

    novo_hp = min(hp_atual + valor, hp_total)

    vida.update_one({"_id": id_usuario}, {"$set": {"hp_atual": novo_hp}})

    if hp_atual == novo_hp:
        mensagem = f"ℹ️ {usuario.display_name} já está com o HP cheio ({hp_atual}/{hp_total}). Nenhuma cura aplicada."
    else:
        mensagem = f"💖 {usuario.display_name} recuperou {valor} de HP. Agora está com {novo_hp}/{hp_total}."

    await interaction.response.send_message(mensagem, ephemeral=False)

# --- Sistema de uso de itens ---

curas = {
    "Erva Curativa": 3,
    "Fruto Selvagem": 1,
    "Flor Selvagem": 1,
    "Água Pura": 2,
    "Ovo de Pássaro": 1,
    "Cristal Místico": 1,
    "Poção de cura instantânea": 20,
    "Espeto de peixe": 5,
    "Cerveja Escarlate": 2,
    "Vinho Velho": 2,
    "Amuleto": 1,
    "Talismã": 1,
    "Carne Fresca": 3,
    "Fruto da Lua": 4,
    "Pó de Esmeralda": 5,
    "Fungo Azulado": 3,
    "Fruta Invernal": 1,
    "Cogumelo Branco": 1,
    "Água Gelada": 2,
    "Carne Congelada": 3,
    "Fungo de Neve": 4,
    "Água Morna": 1,
    "Cacto Pequeno": 1,
    "Fruto do Sol": 2,
    "Carne Seca": 3,
    "Água Benta Velha": 2,
    "Lágrima de Marine": 10,
    "Peixe Jhœt": 2,
    "Peixe Dėll Ænder": 3,
    "Peixe Oroke": 4,
    "Peixe Leverkle": 4,
    "Okdre Pixinil": 5,
    "Okdre Turingui": 5,
    "Okdre Quinronem": 5,
    "Peixe Wæralhiquintus": 15,
    "Cogumelo Comum": 1,
    "Semente de Planta": 1,
    "Baga Roxa": 1,
    "Fruto de Mangue": 4,
    "Peixe de Água Parada": 2,
    "Raiz Fibrosa": 1,
    "Folha de Samambaia": 1,
    "Erva Medicinal": 3,
    "Fruto Doce": 2,
    "Fruto Vermelho": 1,
    "Água Fresca": 2,
    "Fruto Encantado": 5,
    "Gema da Vida": 15,
    "Peixe Pequeno": 1,
    "Folha Aquática": 1,
    "Essência das Águas Eternas": 15,
    "Gema da Vida Eterna": 10,
    "Poção de Cura Pequena": 10,
    "Poção de Cura Média": 20,
    "Poção de Cura Grande": 35,
    "Erva Medicinal": 5,
    "Kit de Primeiros Socorros": 25,
    "Elixir Revigorante": 15,
# --- CONSUMÍVEIS TÁTICOS DO RITO DE MORKE ---
    "Seringa de Adrenalina": 2,
    "Elixir do Mártir": 5,
    "Bálsamo Regenerativo": 10000,
    }


import unicodedata

def normalize_name(s: str) -> str:
    """Normaliza string para comparação: remove acentos, espaços extras e deixa lowercase."""
    s = str(s or "").strip()
    s = unicodedata.normalize("NFKC", s)
    s = unicodedata.normalize("NFD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower()
    s = " ".join(s.split())
    return s

# Mapa normalizado das curas (coloque isso logo depois da variável 'curas')
curas_normalizadas = { normalize_name(k): v for k, v in curas.items() }


@bot.tree.command(name="usar", description="Usa um item do seu inventário, como uma cura.")
@app_commands.describe(
    nome="Nome do item que deseja usar",
    alvo="Jogador"
)
async def usar(interaction: discord.Interaction, nome: str, alvo: discord.Member | None = None):
    usuario = interaction.user

    # Nome normalizado
    nome_input = normalize_name(nome)

    # Inventário
    inventario = pegar_inventario(usuario)

    if isinstance(inventario, dict):
        inventario_lista = list(inventario.keys())
    else:
        inventario_lista = [str(item) for item in inventario]

    inventario_map = { normalize_name(item): item for item in inventario_lista }

    if nome_input not in inventario_map:
        await interaction.response.send_message(
            f"❌ Você não possui o item **{nome}** no seu inventário.",
            ephemeral=True
        )
        return

    item_real = inventario_map[nome_input]


# ============================================================
# ===================== RELÓGIO COMUNICADOR ===================
# ============================================================

    if nome_input in ["relogio comunicador", "relógio comunicador"]:
        from datetime import datetime
        agora = datetime.now().strftime("%H:%M")

        await interaction.response.send_message(
            f"🕒 Seu **Relógio Comunicador** brilha e mostra as horas:\n**{agora}**",
            ephemeral=False
        )
        return

# ============================================================
# ===================== FIM DO RELÓGIO =======================
# ============================================================

    # ===================== SISTEMA DE CURA ORIGINAL =====================

    if nome_input not in curas_normalizadas:
        await interaction.response.send_message(
            f"ℹ️ O item **{item_real}** não pode ser usado para curar.",
            ephemeral=True
        )
        return

    id_usuario = str(usuario.id)
    dados = vida.find_one({"_id": id_usuario})

    if dados is None:
        await interaction.response.send_message(
            "❌ Você ainda não tem HP registrado. Use /hp primeiro.",
            ephemeral=True
        )
        return

    hp_atual = dados.get("hp_atual", 0)
    hp_total = dados.get("hp_total", 0)

    if hp_atual >= hp_total:
        await interaction.response.send_message(
            "ℹ️ Seu HP já está cheio. Não é necessário usar esse item agora.",
            ephemeral=True
        )
        return

    valor_cura = curas_normalizadas[nome_input]
    novo_hp = min(hp_atual + valor_cura, hp_total)

    vida.update_one(
        {"_id": id_usuario},
        {"$set": {"hp_atual": novo_hp}}
    )

    remover_item_inventario(usuario, item_real)

    await interaction.response.send_message(
        f"💖 Você usou **{item_real}** e recuperou {novo_hp - hp_atual} de HP. "
        f"Agora está com {novo_hp}/{hp_total}.",
        ephemeral=False
    )


#-------------------------Chat de Lixeira---------------------------------------------------

import discord
import asyncio

# IDs (inteiros)
CANAL_ID = 1389281765671305378
MSG_NAO_APAGAR_ID = 1389281957590073414

async def limpar_canal_loop():
    """
    Loop contínuo:
    - espera 9 minutos
    - envia aviso "limpeza em 1 minuto"
    - espera 1 minuto
    - deleta mensagens recentes (exceto a protegida)
    - repete
    """
    await bot.wait_until_ready()
    print("[LIMPEZA] Loop de limpeza iniciado.")
    while not bot.is_closed():
        try:
            # espera 9 minutos antes do aviso
            await asyncio.sleep(9 * 60)

            # busca o canal (fetch garante mesmo sem cache)
            try:
                canal = await bot.fetch_channel(int(CANAL_ID))
            except Exception as e:
                print(f"[LIMPEZA] Canal não encontrado (fetch): {e}")
                # tenta de novo no próximo ciclo
                continue

            # avisa 1 minuto antes
            try:
                await canal.send("⚠️ Limpeza do canal em 1 minuto!")
                print("[LIMPEZA] Aviso enviado.")
            except discord.Forbidden:
                print("[LIMPEZA] Sem permissão para enviar mensagem no canal.")
            except Exception as e:
                print(f"[LIMPEZA] Erro ao enviar aviso: {e}")

            # espera 1 minuto
            await asyncio.sleep(60)

            # coleta mensagens recentes (até 200) e deleta, exceto a protegida
            try:
                mensagens = []
                async for msg in canal.history(limit=200):
                    if msg.id != int(MSG_NAO_APAGAR_ID):
                        mensagens.append(msg)

                # deleta uma a uma para evitar bulk e problemas de idade (>14 dias)
                deletados = 0
                for msg in mensagens:
                    try:
                        await msg.delete()
                        deletados += 1
                        await asyncio.sleep(0.2)  # pequeno delay pra não bater rate limit
                    except discord.Forbidden:
                        print("[LIMPEZA] Sem permissão para deletar mensagens.")
                        break
                    except discord.HTTPException as e:
                        print(f"[LIMPEZA] Falha ao deletar mensagem: {e}")
                        # continua com as próximas
                    except Exception as e:
                        print(f"[LIMPEZA] Erro inesperado ao deletar: {e}")

                print(f"[LIMPEZA] Limpeza concluída — {deletados} mensagens deletadas.")
            except Exception as e:
                print(f"[LIMPEZA] Erro ao coletar/deletar mensagens: {e}")

        except asyncio.CancelledError:
            # task foi cancelada (bot desligando), sair limpo
            print("[LIMPEZA] Loop cancelado.")
            return
        except Exception as e:
            print(f"[LIMPEZA] Erro no loop principal: {e}")
            # evita crash completo do loop — espera 30s antes de tentar de novo
            await asyncio.sleep(30)

# iniciar a task quando o bot estiver pronto
@bot.event
async def on_ready():
    # evita criar múltiplas tasks caso on_ready seja chamado várias vezes
    if not hasattr(bot, "limpeza_task") or bot.limpeza_task.done():
        bot.limpeza_task = asyncio.create_task(limpar_canal_loop())
        print("[LIMPEZA] Task de limpeza agendada.")
    print(f'🤖 Bot {bot.user} está online.')


#---------------------------------------------
# IDs dos canais a manter vivos
CANAIS_MANTER_VIVOS = [
    1389422675335577670,  # Substitua pelos seus
    1389353492573061284,
    1389352256494768148,
    1389074482546610268,
    1388556454176231555,

]

from discord.ext import tasks

@tasks.loop(hours=24)  # Roda a cada 2 dias
async def manter_canais_vivos():
    print("Enviando mensagens para manter canais vivos...")
    for canal_id in CANAIS_MANTER_VIVOS:
        canal = bot.get_channel(canal_id)
        if canal:
            try:
                await canal.send("| mensagem automática para evitar inatividade.")
                await asyncio.sleep(1)  # Pequena pausa entre envios
            except Exception as e:
                print(f"Erro ao enviar mensagem no canal {canal_id}: {e}")
    print("Mensagens de manutenção enviadas.")

@bot.event
async def on_ready():
    print(f'🤖 Bot {bot.user} tá on caraio.')
    #limpar_canal.start()
    #manter_canais_vivos.start()  # Adiciona isso para iniciar o loop | REMOVE O # PARA HABILITAR


@bot.tree.command(name="manter_canal_ativo", description="Força o bot a mandar mensagem nos canais para evitar inatividade.")
async def manter_canal_ativo(interaction: discord.Interaction):
    await interaction.response.send_message("✅ Enviando mensagens para manter os canais ativos...", ephemeral=True)
    enviados = 0
    for canal_id in CANAIS_MANTER_VIVOS:
        canal = bot.get_channel(canal_id)
        if canal:
            try:
                await canal.send("| mensagem automática para evitar inatividade.")
                enviados += 1
                await asyncio.sleep(1)
            except Exception as e:
                print(f"Erro ao enviar no canal {canal_id}: {e}")
    await interaction.followup.send(f"✅ Mensagens enviadas em {enviados} canais.", ephemeral=True)



#---------------------------------------------
# Mapeamento das perícias para suas habilidades-chave
pericias_para_habilidades = {
    "Agilidade": "Destreza",
    "Lábia": "Carisma",
    "Intuição": "Sabedoria",
    "Intimidação": "Carisma",
    "Iniciativa": "Destreza",
    "Disfarce": "Carisma",
    "Sensibilidade à Magia": "Sabedoria",
    "Furtividade": "Destreza",
    "Percepção": "Sabedoria",
    "Sobrevivência": "Destreza",
    "Observação": "Carisma",
    "Raciocínio Rápido": "Sabedoria"
}

@bot.tree.command(name="pericia", description="Mostra as perícias do jogador e sua habilidade-chave predominante.")
@app_commands.describe(jogador="Mencione o jogador ou deixe em branco para você")
async def pericia(interaction: Interaction, jogador: discord.Member = None):
    jogador = jogador or interaction.user

    # Normaliza os nomes dos cargos para lower e strip
    cargos = [role.name.strip().lower() for role in jogador.roles]

    # Encontra perícias cujos nomes (em lower) estejam nos cargos
    pericias_do_jogador = [p for p in pericias_para_habilidades if p.lower() in cargos]

    if not pericias_do_jogador:
        await interaction.response.send_message(
            f"**{jogador.display_name}** não possui nenhuma perícia registrada por cargos.",
            ephemeral=True
        )
        return

    habilidades = [pericias_para_habilidades[p] for p in pericias_do_jogador]
    contagem = Counter(habilidades)

    vantagem = [hab for hab, qtd in contagem.items() if qtd >= 2]

    if len(pericias_do_jogador) == 1:
        pericias_texto = pericias_do_jogador[0]
    elif len(pericias_do_jogador) == 2:
        pericias_texto = f"{pericias_do_jogador[0]} e {pericias_do_jogador[1]}"
    else:
        pericias_texto = ", ".join(pericias_do_jogador[:-1]) + f" e {pericias_do_jogador[-1]}"

    if vantagem:
        hab = vantagem[0]
        resposta = (
            f"O jogador **{jogador.display_name}** é perito em **{pericias_texto}**.\n"
            f"Portanto, em situações que exijam **{hab.lower()}**, poderá **rolar 2d20, pegar o maior resultado e somar +2**."
        )
    else:
        resposta = (
            f"O jogador **{jogador.display_name}** é perito em **{pericias_texto}**.\n"
            f"Contudo, como não possui 2 ou mais perícias com a mesma habilidade-chave, "
            f"poderá apenas **rolar 1d20 normalmente**."
        )

    await interaction.response.send_message(resposta)

#-----------------------------------------LVL E XP-------------------------------------------------

from level_system import add_xp, xp_status
import discord
from discord import app_commands

@bot.tree.command(name="adicionarxp", description="Adiciona XP para um jogador.")
@app_commands.describe(
    usuario="Quem vai receber XP",
    quantidade="Quantidade de XP"
)
async def addxp(interaction: discord.Interaction, usuario: discord.User, quantidade: int):

    if quantidade <= 0:
        await interaction.response.send_message("Coloque um valor maior que zero.", ephemeral=True)
        return

    resultado = add_xp(usuario, quantidade, reason=f"XP dado por {interaction.user.id}")
    status = xp_status(usuario)

    mensagem = (
        f"✨ **{usuario.mention} recebeu {quantidade} XP!**\n\n"
        f"**XP atual:** {status['xp']}/{status['xp_para_proximo']}\n"
        f"**Nível atual:** {status['nivel']}"
    )

    await interaction.response.send_message(mensagem)

    # --- AVISO AUTOMÁTICO DE LEVEL UP ---
    if resultado["leveled_up"]:
        await interaction.channel.send(
            f"🎉 **LEVEL UP!** {usuario.mention} subiu para o **level {resultado['nivel_after']}**!"
        )

    # --- REMOVER XP E LVL

from level_system import xp_status, get_profile, xp_for_next
import discord
from discord import app_commands
from database import usuarios

@bot.tree.command(name="removerxp", description="Remove XP de um jogador.")
@app_commands.describe(
    usuario="Quem vai perder XP",
    quantidade="Quantidade de XP"
)
async def removerxp(interaction: discord.Interaction, usuario: discord.User, quantidade: int):

    if quantidade <= 0:
        await interaction.response.send_message("Use um valor maior que zero.", ephemeral=True)
        return

    profile = get_profile(usuario)
    xp_atual = profile["xp"]
    nivel_atual = profile["nivel"]

    novo_xp = xp_atual - quantidade
    novo_nivel = nivel_atual

    # perder níveis se ficar negativo
    while novo_xp < 0 and novo_nivel > 1:
        novo_nivel -= 1
        novo_xp += xp_for_next(novo_nivel)

    # limitar para nunca ficar negativo
    novo_xp = max(novo_xp, 0)

    # salvar no banco
    usuarios.update_one(
        {"discord_id": usuario.id},
        {"$set": {"xp": novo_xp, "nivel": novo_nivel}}
    )

    await interaction.response.send_message(
        f"❌ {usuario.mention} perdeu **{quantidade} XP**.\n"
        f"Agora está com **{novo_xp} XP** no nível **{novo_nivel}**.",
        ephemeral=False
    )
# ========== CONSULTAR LEVEL ======

from level_system import xp_status
import discord
from discord import app_commands

def gerar_barra(percent: float, tamanho: int = 20):
    """Gera uma barra de progresso em texto."""
    cheio = int((percent / 100) * tamanho)
    vazio = tamanho - cheio
    return "▰" * cheio + "▱" * vazio


@bot.tree.command(name="level", description="Veja seu nível e o de outros players.")
@app_commands.describe(usuario="Escolha um usuário para ver o nível (opcional).")
async def level_cmd(interaction: discord.Interaction, usuario: discord.Member = None):
    # Se não escolher ninguém, ele mostra o próprio usuário
    alvo = usuario or interaction.user

    status = xp_status(alvo)

    nivel = status["nivel"]
    xp = status["xp"]
    xp_next = status["xp_para_proximo"]
    percent = status["percent"]

    barra = gerar_barra(percent)

    embed = discord.Embed(
        title=f"📘 Progresso de Nível — {alvo.display_name}",
        description=(
            f"**Nível:** `{nivel}`\n"
            f"**XP:** `{xp}/{xp_next}`\n"
            f"**Progresso:** `{percent}%`\n\n"
            f"`{barra}`"
        ),
        color=0x4C9FF0
    )

    embed.set_thumbnail(url=alvo.display_avatar.url)

    await interaction.response.send_message(embed=embed)

#=================VENDA DE ITEM=================

@bot.tree.command(name="vender", description="Venda um item do seu inventário de volta à loja.")
@app_commands.describe(nome="Parte do nome do item que deseja vender")
async def vender(interaction: discord.Interaction, nome: str):
    usuario = interaction.user
    nome_normalizado = nome.strip().lower()

    # Inventário do jogador
    inventario = pegar_inventario(usuario)

    if not inventario:
        await interaction.response.send_message("Seu inventário está vazio.", ephemeral=True)
        return

    # Procura item no inventário mesmo que o nome não esteja igual
    item_encontrado = None
    for item in inventario:
        if nome_normalizado in item.lower():
            item_encontrado = item
            break

    if not item_encontrado:
        await interaction.response.send_message(
            "Você não possui nenhum item com esse nome.",
            ephemeral=True
        )
        return

    # Busca o item no banco de dados
    item_db = buscar_item_por_nome(item_encontrado)
    if not item_db:
        await interaction.response.send_message(
            "Esse item não existe no banco de dados de itens.",
            ephemeral=True
        )
        return

    preco = item_db["preco"]  # valor integral, como você pediu

    # Remove o item do inventário
    remover_item_inventario(usuario, item_encontrado)

    # Adiciona o dinheiro ao jogador
    alterar_saldo(usuario, preco)

    await interaction.response.send_message(
        f"💰 Você vendeu **{item_encontrado}** por **{preco} Mønters**!"
    )

#============ MISSOES ==========================================

import random
import discord
from discord.ext import tasks
from datetime import datetime, timedelta, timezone, time as dtime


# ========================
# CONFIGURAÇÃO
# ========================

CANAL_MISSOES_ID = 1220864228924325980
TIMEZONE_BRASIL = timezone(timedelta(hours=-3))

# ========================
# ESTADO
# ========================

missoes_ativas = {}
contador_missao_id = 1

# ========================
# LOCAIS
# ========================

LOCAIS = [
    "Jord", "Flerin", "Nagdaar", "Veroogh", "Møntainezz",
    "Sancarib", "Norona", "Ilhabela", "Tortuga", "Sodom",
    "Manari", "Bahabas", "Barba d'ouro",
    "Villaes Praianas", "Verfaeg", "Hejury", "Hjam", "Rodi",
    "Okse", "Geerd", "Hyjnottir", "Juttok", "Suttbahr",
    "Floresta Morke", "Floresta Grøn", "Floresta Kartoffel",
    "Floresta Brottus", "Campos Malditos", "Campos Sussurrantes",
    "Pântano Kapenge", "Pântano Palusfor", "Pântano Gødland", "Pântano Verlaaf",
    "Rio Kejne", "Rio Dash", "Rio Údrio", "Rio Maariz",
    "Rio Mak", "Rio Real", "Lago Ged",
    "Deserto Yettus", "Koold"
]

# ========================
# MISSÕES
# ========================

MISSOES_N1 = [
    "Uma patrulha militar desapareceu em [LOCAL] enquanto escoltava uma carga importante. Os jogadores precisam encontrá-los e descobrir se foi emboscada ou se a carga foi roubada.",
    "Em [LOCAL], uma caixa trancada foi deixada na porta de uma loja e ninguém quer abrir. A guilda dos comerciantes contrata os jogadores para descobrir o que tem dentro e quem deixou a caixa ali.",
    "Um curandeiro em [LOCAL] está cobrando caro e prometendo cura instantânea. As pessoas ficam piores. Os jogadores precisam descobrir se ele é incompetente ou se está envenenando a população de propósito.",
    "Um bando de saqueadores está atacando caravanas perto de [LOCAL]. Os jogadores são contratados para escoltar uma caravana e eliminar a ameaça.",
    "Um duelista vem desafiando guerreiros em [LOCAL] e ganhando todos os combates. Ele está roubando as armas dos derrotados. Os jogadores devem derrotá-lo e recuperar as armas roubadas.",
    "Uma dançarina sedutora tem cativado multidões em [LOCAL] enquanto seu amante batedor de carteiras as rouba sem piedade.",
    "Uma jovem forfatter está desenhando um temível dragão vermelho nas pedras da calçada próxima, e alguns moradores juram ter visto o dragão se mover. O que acontecerá quando ela terminar?",
    "Um alquimista em [LOCAL] vende poções de 'sorte' que transformam os compradores em estátuas vivas. Os jogadores devem impedir a venda em massa e recuperar os frascos antes que a cidade se torne um museu de gente paralisada.",
    "Um paladino desapareceu enquanto investigava um templo antigo em [LOCAL]. A guilda religiosa contrata os jogadores para encontrá-lo e descobrir o que o deteve nas profundezas.",
    "Um dos pássaros mensageiros do Rei foi abatido perto de [LOCAL] com documentos diplomáticos entre Jord e Veroogh. Os jogadores devem recuperar a carta e garantir que o selo permaneça inviolado.",
    "Em [LOCAL], pessoas têm sumido misteriosamente durante as apresentações de um bardo hipnotizante. Os jogadores precisam descobrir se ele é um ladrão de almas ou se há algo mais sinistro sob o palco.",
    "Uma sereia em [LOCAL] está roubando as joias de pescadores em vez de matá-los. A guilda dos pescadores contrata os jogadores para capturá-la e recuperar os itens roubados.",
    "O capitão da guarda de [LOCAL] desapareceu após investigar uma série de assassinatos. Os jogadores devem encontrá-lo e evitar que a cidade mergulhe no caos absoluto.",
    "Caixas registradoras em [LOCAL] estão sendo esvaziadas sem sinais de arrombamento. Os jogadores devem descobrir o método do ladrão invisível e impedir o próximo golpe antes do fechamento da feira.",
    "Uma bebida popular em [LOCAL] está causando desmaios em massa. Os jogadores precisam identificar quem está envenenando os barris e interromper a distribuição imediatamente.",
    "Um ingrediente raro e vital para uma cura foi roubado de um laboratório em [LOCAL]. Os jogadores devem rastrear o ladrão e recuperar a substância antes que seja tarde demais.",
    "Uma família rica em [LOCAL] está subornando uma testemunha crucial para ocultar um crime. Os jogadores precisam impedir a transação e garantir que a verdade chegue ao tribunal.",
    "O rio que abastece [LOCAL] foi subitamente poluído por uma fonte desconhecida. Os jogadores devem subir a correnteza para localizar a origem da contaminação e interrompê-la.",
    "Um caçador experiente desapareceu nas proximidades de [LOCAL]. Os jogadores devem encontrá-lo e descobrir se ele se tornou a caça de algo inominável.",
    "Um assassino doppelganger mundialmente famoso é contratado para matar os membros de uma família. Os jogadores são contratados para impedi-lo."
]

MISSOES_N2 = [
    "Um ladrão fugindo da lei se esconde em uma mansão ocupada por duas irmãs em [LOCAL], mas acaba morto pelas proprietárias, que são cultistas. A guilda dos ladrões contrata os jogadores para invadir a mansão e recuperar o item que o falecido havia roubado.",
    "Um mago que ficou preso em outro plano por anos retorna a [LOCAL] e descobre que seus pertences foram vendidos. Ele contrata os jogadores para rastrear e recuperar suas anotações de feitiços espalhadas pela região.",
    "Os jogadores são contratados para recuperar um item valioso no porão inundado de um estabelecimento em [LOCAL], que foi tomado por um enxame de criaturas raivosas e famintas.",
    "Um sacerdote em [LOCAL] abriu acidentalmente um portal durante um ritual e agora criaturas sombrias surgem à noite. Os jogadores precisam fechar o portal e descobrir o que o clérigo realmente pretendia invocar.",
    "Influenciados por uma entidade, faunos de [LOCAL] quebraram um pacto ancestral e atacaram os elfos. Os jogadores devem investigar a traição e tentar reatar a amizade entre as raças antes que a guerra se espalhe.",
    "Mineradores em [LOCAL] desapareceram após encontrar uma caverna subterrânea fora dos mapas. Os jogadores devem descer ao labirinto, enfrentar armadilhas antigas e resgatar os sobreviventes.",
    "Um assassino invisível está aterrorizando [LOCAL] sem deixar rastros. A guilda local contrata os jogadores para identificar o culpado e impedir o próximo ataque antes que o pânico tome a cidade.",
    "Uma prisão em [LOCAL] está à beira de uma rebelião sangrenta. Os jogadores devem entrar no complexo, conter os detentos e descobrir quem está organizando a fuga em massa.",
    "Um acusado de traição será julgado em [LOCAL], mas uma facção planeja executá-lo antes do veredito. Os jogadores precisam garantir que o julgamento ocorra sem interrupções ou assassinatos.",
    "Um lobo de proporções anormais está dizimando o gado em [LOCAL]. Os jogadores devem caçar a fera e descobrir se ela é apenas um animal selvagem ou se está sendo controlada por alguém.",
    "Uma praga desconhecida está apodrecendo as plantações de [LOCAL] da noite para o dia. Os jogadores precisam investigar a origem da doença — seja ela natural ou mística — e salvar a colheita.",
    "O herdeiro de uma família nobre desapareceu em [LOCAL], mas a guarda não pode ser acionada para evitar escândalos. Os jogadores devem resgatar o jovem e descobrir a motivação por trás do sequestro.",
    "Um bando de mercenários tomou o controle de um vilarejo em [LOCAL]. Os jogadores precisam organizar a resistência dos moradores e liderar o contra-ataque para recuperar o local.",
    "O príncipe de [LOCAL] busca ajuda para fugir de um casamento arranjado. Os jogadores devem decidir se auxiliam na fuga ou se impedem o plano para garantir a estabilidade política do reino.",
    "As guildas de [LOCAL] estão conspirando para derrubar o governo. Os jogadores precisam infiltrar-se nas reuniões secretas, identificar o manipulador e evitar que a cidade mergulhe no caos da revolução."
]



# ========================
# FUNÇÕES
# ========================

def proximo_encerramento():
    agora = datetime.now(TIMEZONE_BRASIL)

    encerramento = datetime.combine(
        agora.date() + timedelta(days=1),
        dtime(hour=14, minute=59),
        tzinfo=TIMEZONE_BRASIL
    )

    return encerramento


def criar_missao(nivel):
    global contador_missao_id

    local = random.choice(LOCAIS)
    texto_base = random.choice(MISSOES_N1 if nivel == 1 else MISSOES_N2)

    missao = {
        "id": contador_missao_id,
        "nivel": nivel,
        "local": local,
        "texto": texto_base.replace("[LOCAL]", local),
        "status": "ativa",
        "mensagem_id": None,
        "expires_at": proximo_encerramento()
    }

    missoes_ativas[contador_missao_id] = missao
    contador_missao_id += 1
    return missao


def formatar_missao(missao):
    cor = "🟢" if missao["nivel"] == 1 else "🔴"
    recompensa = "50 Mønters" if missao["nivel"] == 1 else "150 Mønters"
    xp = "100 XP" if missao["nivel"] == 1 else "300 XP"
    validade = missao["expires_at"].strftime("%d/%m às %H:%M")

    return (
        "═══════════════════════════════\n"
        "📜 **MURAL DE MISSÕES — VERDEN**\n"
        "═══════════════════════════════\n"
        f"{cor} **Nível {missao['nivel']} • Registro #{missao['id']}**\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📍 **Local:** {missao['local']}\n\n"
        f"{missao['texto']}\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 **Recompensa:** {recompensa}\n"
        f"✨ **Experiência:** {xp}\n"
        f"⏳ **Válida até:** {validade}\n\n"
        "📌 **Status:** _Em aberto_\n"
        "═══════════════════════════════"
    )


def formatar_missao_encerrada(missao):
    return (
        "═══════════════════════════════\n"
        "📜 **MISSÃO ENCERRADA — VERDEN**\n"
        "═══════════════════════════════\n"
        f"⚫ **Registro #{missao['id']}**\n"
        "━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📍 **Local:** {missao['local']}\n\n"
        "📜 Avaliada e encerrada pelo Administrador.\n\n"
        "📌 **Status:** _Encerrada_\n"
        "═══════════════════════════════"
    )


async def postar_missao(canal, missao):
    msg = await canal.send(formatar_missao(missao))
    missao["mensagem_id"] = msg.id


# ========================
# SLASH COMMANDS
# ========================

@bot.tree.command(name="debug_missao", description="Gera missões no mural")
async def debug_missao(interaction: discord.Interaction):
    canal = bot.get_channel(CANAL_MISSOES_ID)
    if not canal:
        await interaction.response.send_message("Canal não encontrado.", ephemeral=True)
        return

    for nivel in (1, 1, 2):
        missao = criar_missao(nivel)
        await postar_missao(canal, missao)

    await interaction.response.send_message("Missões publicadas no mural.", ephemeral=True)


@bot.tree.command(name="encerrar_missao", description="Encerra uma missão pelo ID")
async def encerrar_missao(interaction: discord.Interaction, missao_id: int):
    missao = missoes_ativas.get(missao_id)

    if not missao:
        await interaction.response.send_message("Missão não encontrada.", ephemeral=True)
        return

    if missao["status"] == "encerrada":
        await interaction.response.send_message("Essa missão já foi encerrada.", ephemeral=True)
        return

    canal = bot.get_channel(CANAL_MISSOES_ID)
    mensagem = await canal.fetch_message(missao["mensagem_id"])

    missao["status"] = "encerrada"
    await mensagem.edit(content=formatar_missao_encerrada(missao))

    await interaction.response.send_message(
        f"Missão {missao_id} encerrada no mural.",
        ephemeral=True
    )



# ========================
# GERAR MISSÕES DIÁRIAS
# ========================

async def gerar_missoes():
    """Encerra missões antigas e gera novas automaticamente no canal."""
    canal = bot.get_channel(CANAL_MISSOES_ID)
    if not canal:
        print("Canal de missões não encontrado.")
        return

    # ====== Encerrar missões antigas (IDs 1, 2 e 3) ======
    for missao_id in [1, 2, 3]:
        missao = missoes_ativas.get(missao_id)
        if missao and missao["status"] == "ativa":
            try:
                mensagem = await canal.fetch_message(missao["mensagem_id"])
                missao["status"] = "encerrada"
                await mensagem.edit(content=formatar_missao_encerrada(missao))
                print(f"⚫ Missão {missao_id} encerrada automaticamente")
            except Exception as e:
                print(f"❌ Não foi possível encerrar a missão {missao_id}: {e}")

    # ====== Gerar novas missões ======
    for nivel in (1, 1, 2):
        missao = criar_missao(nivel)
        await postar_missao(canal, missao)

    print("🔁 Novas missões diárias geradas com sucesso")



# ========================
# LOOP DIÁRIO
# ========================

from discord.ext import tasks

HORA_ROTACAO = 15  # horário que as missões devem ser postadas
MINUTO_ROTACAO = 00

ultima_execucao = None

@tasks.loop(minutes=1)
async def loop_diario_missoes():
    global ultima_execucao

    agora = datetime.now(TIMEZONE_BRASIL)
    hoje = agora.date()

    # Evita rodar mais de uma vez por dia
    if ultima_execucao == hoje:
        return

    horario_alvo = datetime.combine(
        hoje,
        dtime(hour=HORA_ROTACAO, minute=MINUTO_ROTACAO),
        tzinfo=TIMEZONE_BRASIL
    )

    # Se ainda não chegou no horário, sai
    if agora < horario_alvo:
        return

    # Hora de gerar as missões
    await gerar_missoes()
    ultima_execucao = hoje


@loop_diario_missoes.before_loop
async def antes_do_loop():
    await bot.wait_until_ready()
    print("🟢 Loop diário de missões pronto para iniciar")


# ========================
# SETUP HOOK
# ========================

async def setup_hook():
    if not loop_diario_missoes.is_running():
        loop_diario_missoes.start()
        print("🟢 Loop diário de missões iniciado")

#bot.setup_hook = setup_hook












#=====================================================================

import discord
import time
from discord.ext import tasks
from level_system import add_xp

import time
import asyncio

import time
from discord.ext import tasks

# ============================================================
# =========== SISTEMA DE XP POR ATIVIDADE (ESTILO ARCANE) =====
# ============================================================

# Jogadores ativos: user_id -> timestamp da última mensagem
atividade = {}

# Guarda o último canal onde cada user falou
# { user_id : channel_id }
ultimo_canal = {}

# Quanto tempo a pessoa é considerada "ativa" (em segundos)
TEMPO_ATIVO = 10

# XP concedido por ciclo
XP_ATIVIDADE = 5

# Cada ciclo dura (em segundos)
INTERVALO = 10


# -------------------------
# 1) Detecta atividade
# -------------------------
@bot.event
async def on_message(message):
    if message.author.bot:
        return

    user_id = str(message.author.id)

    # Marca como ativo
    atividade[user_id] = time.time()

    # Salva o último canal usado
    ultimo_canal[user_id] = message.channel.id



# -------------------------
# 2) Loop que dá XP aos ativos
# -------------------------
@tasks.loop(seconds=INTERVALO)
async def dar_xp_atividade():
    agora = time.time()

    for user_id, ultimo_tempo in list(atividade.items()):
        if agora - ultimo_tempo <= TEMPO_ATIVO:
            try:
                user = await bot.fetch_user(int(user_id))
                resultado = add_xp(
                    user,
                    XP_ATIVIDADE,
                    reason="atividade"
                )

                print(f"[XP] {user} recebeu +{XP_ATIVIDADE} XP por atividade.")

                # -------- LEVEL UP --------
                if resultado and resultado.get("leveled_up"):
                    nivel = resultado["nivel_after"]
                    print(f"[LEVEL UP] {user} subiu para {nivel}!")

                    # Envia no último canal onde ele falou
                    if user_id in ultimo_canal:
                        canal = bot.get_channel(ultimo_canal[user_id])
                        if canal:
                            await canal.send(
                                f"🎉 **LEVEL UP!** {user.mention} alcançou o **nível {nivel}**!"
                            )

            except Exception as e:
                print("Erro ao dar XP por atividade:", e)

        else:
            del atividade[user_id]


# -------------------------
# 3) Inicia o loop quando o bot ligar
# -------------------------
@bot.event
async def on_ready():
    if not dar_xp_atividade.is_running():
        dar_xp_atividade.start()

    print("[ATIVIDADE] Sistema de XP por atividade iniciado.")






#=======================================================

# ============================================================
# =============== IMPORTS NECESSÁRIOS (ADICIONE) ===============
# ============================================================

import discord
from discord import app_commands
from datetime import datetime, timedelta

# ============================================================
# =============== VIEW DE BOTÕES (TEMPO + PAGINAÇÃO) =========
# ============================================================

class TopView(discord.ui.View):
    def __init__(self, autor_id, tipo, dados, tempo, pagina, por_pagina):
        super().__init__(timeout=60)
        self.autor_id = autor_id
        self.tipo = tipo
        self.dados = dados
        self.tempo = tempo
        self.pagina = pagina
        self.por_pagina = por_pagina

    async def atualizar(self, interaction):
        embed = gerar_embed_top(
            self.tipo, 
            self.dados,
            self.tempo,
            self.pagina,
            self.por_pagina,
            bot
        )
        await interaction.response.edit_message(embed=embed, view=self)

    # -------------------------
    # Botões de Tempo
    # -------------------------

    @discord.ui.button(label="Hoje", style=discord.ButtonStyle.gray)
    async def hoje(self, interaction, button):
        if interaction.user.id != self.autor_id: return
        self.tempo = "hoje"
        self.pagina = 1
        await self.atualizar(interaction)

    @discord.ui.button(label="Semana", style=discord.ButtonStyle.gray)
    async def semana(self, interaction, button):
        if interaction.user.id != self.autor_id: return
        self.tempo = "semana"
        self.pagina = 1
        await self.atualizar(interaction)

    @discord.ui.button(label="Mês", style=discord.ButtonStyle.gray)
    async def mes(self, interaction, button):
        if interaction.user.id != self.autor_id: return
        self.tempo = "mes"
        self.pagina = 1
        await self.atualizar(interaction)

    @discord.ui.button(label="Sempre", style=discord.ButtonStyle.gray)
    async def sempre(self, interaction, button):
        if interaction.user.id != self.autor_id: return
        self.tempo = "todo_tempo"
        self.pagina = 1
        await self.atualizar(interaction)

# ============================================================
# =================== SISTEMA DE RANKING /top ================
# ============================================================

import discord
from discord import app_commands

# ------------------------------------------------------------
# VIEW COM BOTÕES + MENU DE TEMPO
# ------------------------------------------------------------

class TopView(discord.ui.View):
    def __init__(self, autor_id, tipo, dados, tempo, pagina, por_pagina, bot):
        super().__init__(timeout=120)
        self.autor_id = autor_id
        self.tipo = tipo
        self.dados = dados
        self.tempo = tempo
        self.pagina = pagina
        self.por_pagina = por_pagina
        self.bot = bot

    async def atualizar(self, interaction):
        embed = await gerar_embed_top(
            self.tipo, self.dados, self.tempo, self.pagina, self.por_pagina, self.bot
        )
        await interaction.response.edit_message(embed=embed, view=self)

    # ===================== SELECT DE TEMPO =====================
    @discord.ui.select(
        placeholder="Escolha o período...",
        options=[
            discord.SelectOption(label="Hoje", value="hoje", emoji="🌅"),
            discord.SelectOption(label="Este mês", value="mes", emoji="🗓️"),
            discord.SelectOption(label="Sempre", value="todo_tempo", emoji="🌌"),
        ]
    )
    async def escolher_tempo(self, interaction, select):
        if interaction.user.id != self.autor_id:
            return

        self.tempo = select.values[0]
        self.pagina = 1
        await self.atualizar(interaction)

    # ==================== BOTÃO ANTERIOR ======================
    @discord.ui.button(label="◀️", style=discord.ButtonStyle.blurple)
    async def anterior(self, interaction, button):
        if interaction.user.id != self.autor_id:
            return
        if self.pagina > 1:
            self.pagina -= 1
            await self.atualizar(interaction)

    # ====================== BOTÃO PRÓXIMO ======================
    @discord.ui.button(label="▶️", style=discord.ButtonStyle.blurple)
    async def proxima(self, interaction, button):
        if interaction.user.id != self.autor_id:
            return
        total_paginas = (len(self.dados) - 1) // self.por_pagina + 1
        if self.pagina < total_paginas:
            self.pagina += 1
            await self.atualizar(interaction)


# ============================================================
# ==================== GERAR EMBED DO TOP ====================
# ============================================================

async def gerar_embed_top(tipo, dados, tempo, pagina, por_pagina, bot):

    # recortes de página
    inicio = (pagina - 1) * por_pagina
    fim = inicio + por_pagina
    page = dados[inicio:fim]

    # cores especiais para top 1/2/3
    cores = [
        discord.Color.gold(), 
        discord.Color.from_rgb(192, 192, 192),
        discord.Color.from_rgb(205, 127, 50)
    ]

    cor_embed = cores[pagina-1] if pagina <= 3 else discord.Color.blurple()

    embed = discord.Embed(
        title=f"🏆 Ranking: {tipo.title()} — {tempo.replace('_',' ').title()}",
        color=cor_embed
    )

    descricao = ""
    pos = inicio + 1
    medalhas = ["🥇", "🥈", "🥉"]

    # Função pra pegar ID real
    def extrair_uid(doc):
        raw = doc.get("_id")
        try:
            return int(raw)
        except:
            pass
        if "discord_id" in doc:
            try:
                return int(doc["discord_id"])
            except:
                pass
        return None

    # Função para buscar o usuário (cache + API)
    async def pegar_usuario(uid):
        user = bot.get_user(uid)
        if user:
            return user
        try:
            user = await bot.fetch_user(uid)
            return user
        except:
            return None

    for d in page:

        uid = extrair_uid(d)
        if not uid:
            continue

        user = await pegar_usuario(uid)
        nome = user.name if user else f"Usuário {uid}"
        avatar = user.avatar.url if user and user.avatar else None

        medalha = medalhas[pos-1] if pos <= 3 else f"**{pos}.**"

        # info mostrada
        if tipo == "level":
            linha = f"Lvl {d.get('nivel',0)} — {d.get('xp',0)} XP"
        else:
            linha = f"{d.get('monters',0)} Mønters"

        descricao += f"{medalha} **{nome}** — `{linha}`\n"
        if avatar:
            descricao += f"[⠀]({avatar})\n"

        pos += 1

    embed.description = descricao
    embed.set_footer(text=f"Página {pagina}")

    # thumbnail do líder
    lider_id = extrair_uid(dados[0])
    if lider_id:
        leader = await pegar_usuario(lider_id)
        if leader and leader.avatar:
            embed.set_thumbnail(url=leader.avatar.url)

    return embed


# ============================================================
# ========================= COMANDO /top ======================
# ============================================================

@bot.tree.command(name="top", description="Ranking de jogadores por level ou dinheiro.")
@app_commands.describe(tipo="Escolha: level ou dinheiro.")
async def top(interaction: discord.Interaction, tipo: str):

    tipo = tipo.lower().strip()
    if tipo not in ["level", "dinheiro"]:
        await interaction.response.send_message("❌ Use: level ou dinheiro.", ephemeral=True)
        return

    # coleta geral
    docs = list(usuarios.find())

    if tipo == "level":
        docs.sort(key=lambda x: (x.get("nivel",0), x.get("xp",0)), reverse=True)
    else:
        docs.sort(key=lambda x: x.get("monters",0), reverse=True)

    # página inicial = "sempre"
    embed = await gerar_embed_top(tipo, docs, "todo_tempo", 1, 10, bot)
    view = TopView(interaction.user.id, tipo, docs, "todo_tempo", 1, 10, bot)

    await interaction.response.send_message(embed=embed, view=view)


#===================================NPC======================

# ================================
# SISTEMA DE NPC / BOSS (CORRIGIDO)
# ================================

import discord
import asyncio
from discord import app_commands, Interaction
from datetime import datetime
from database import bancodedados

# Coleção de NPCs
npcs = bancodedados["npcs"]

# -------------------------------
# FUNÇÕES AUXILIARES
# -------------------------------

def normalizar_nome(nome: str) -> str:
    return nome.strip().lower().replace(" ", "_")

def buscar_npc(nome: str):
    return npcs.find_one({"_id": normalizar_nome(nome)})

def criar_npc(nome: str, hp: int):
    npc_id = normalizar_nome(nome)
    npcs.insert_one({
        "_id": npc_id,
        "nome": nome,
        "hp_total": hp,
        "hp_atual": hp,
        "ativo": True,
        "criado_em": datetime.utcnow().isoformat()
    })

def atualizar_hp_npc(npc_id: str, novo_hp: int):
    npcs.update_one(
        {"_id": npc_id},
        {"$set": {"hp_atual": max(0, novo_hp)}}
    )

# -------------------------------
# COMANDO /npc criar
# -------------------------------

@bot.tree.command(name="npc_criar", description="Cria um NPC/Boss")
@app_commands.describe(nome="Nome do boss", hp="HP total do boss")
async def npc_criar(interaction: Interaction, nome: str, hp: int):
    if hp <= 0:
        await interaction.response.send_message("❌ HP precisa ser maior que zero.", ephemeral=True)
        return

    try:
        npc = await asyncio.to_thread(buscar_npc, nome)
        if npc:
            await interaction.response.send_message("❌ Já existe um NPC com esse nome.", ephemeral=True)
            return

        await asyncio.to_thread(criar_npc, nome, hp)

        await interaction.response.send_message(
            f"🐉 **{nome}** surgiu com **{hp} HP**."
        )

    except Exception as e:
        await interaction.response.send_message("❌ Erro ao acessar o banco de dados.", ephemeral=True)
        print(e)

# -------------------------------
# COMANDO /npc deletar
# -------------------------------

@bot.tree.command(name="npc_deletar", description="Deleta um NPC após a luta")
@app_commands.describe(nome="Nome do NPC")
async def npc_deletar(interaction: Interaction, nome: str):
    try:
        npc = await asyncio.to_thread(buscar_npc, nome)
        if not npc:
            await interaction.response.send_message("❌ NPC não encontrado.", ephemeral=True)
            return

        await asyncio.to_thread(npcs.delete_one, {"_id": npc["_id"]})

        await interaction.response.send_message(
            f"🗑️ NPC **{npc['nome']}** removido do banco de dados."
        )

    except Exception as e:
        await interaction.response.send_message("❌ Erro ao acessar o banco de dados.", ephemeral=True)
        print(e)

# -------------------------------
# COMANDO /npc status
# -------------------------------

@bot.tree.command(name="npc_status", description="Mostra o status do NPC")
@app_commands.describe(nome="Nome do NPC")
async def npc_status(interaction: Interaction, nome: str):
    try:
        npc = await asyncio.to_thread(buscar_npc, nome)
        if not npc:
            await interaction.response.send_message("❌ NPC não encontrado.", ephemeral=True)
            return

        hp_atual = npc["hp_atual"]
        hp_total = npc["hp_total"]
        porcentagem = int((hp_atual / hp_total) * 100)

        barras = int(porcentagem / 10)
        barra = "█" * barras + "░" * (10 - barras)

        await interaction.response.send_message(
            f"👹 **{npc['nome']}**\n"
            f"❤️ HP: **{hp_atual}/{hp_total}**\n"
            f"`{barra}` **{porcentagem}%**"
        )

    except Exception as e:
        await interaction.response.send_message("❌ Erro ao acessar o banco de dados.", ephemeral=True)
        print(e)

# -------------------------------
# COMANDO /npc removerhp
# -------------------------------

@bot.tree.command(name="npc_removerhp", description="Remove HP de um NPC")
@app_commands.describe(nome="Nome do NPC", valor="Quantidade de HP")
async def npc_removerhp(interaction: Interaction, nome: str, valor: int):
    if valor <= 0:
        await interaction.response.send_message("❌ Valor inválido.", ephemeral=True)
        return

    try:
        npc = await asyncio.to_thread(buscar_npc, nome)
        if not npc:
            await interaction.response.send_message("❌ NPC não encontrado.", ephemeral=True)
            return

        novo_hp = npc["hp_atual"] - valor
        await asyncio.to_thread(atualizar_hp_npc, npc["_id"], novo_hp)

        if novo_hp <= 0:
            await interaction.response.send_message(f"☠️ **{npc['nome']}** foi derrotado!")
        else:
            await interaction.response.send_message(
                f"💥 **{npc['nome']}** recebeu **{valor} de dano**.\n"
                f"❤️ HP atual: **{novo_hp}/{npc['hp_total']}**"
            )

    except Exception as e:
        await interaction.response.send_message("❌ Erro ao acessar o banco de dados.", ephemeral=True)
        print(e)

# -------------------------------
# COMANDO /npc adicionarhp
# -------------------------------

@bot.tree.command(name="npc_adicionarhp", description="Adiciona HP a um NPC")
@app_commands.describe(nome="Nome do NPC", valor="Quantidade de HP")
async def npc_adicionarhp(interaction: Interaction, nome: str, valor: int):
    if valor <= 0:
        await interaction.response.send_message("❌ Valor inválido.", ephemeral=True)
        return

    try:
        npc = await asyncio.to_thread(buscar_npc, nome)
        if not npc:
            await interaction.response.send_message("❌ NPC não encontrado.", ephemeral=True)
            return

        novo_hp = min(npc["hp_atual"] + valor, npc["hp_total"])
        await asyncio.to_thread(atualizar_hp_npc, npc["_id"], novo_hp)

        await interaction.response.send_message(
            f"✨ **{npc['nome']}** recuperou **{valor} HP**.\n"
            f"❤️ HP atual: **{novo_hp}/{npc['hp_total']}**"
        )

    except Exception as e:
        await interaction.response.send_message("❌ Erro ao acessar o banco de dados.", ephemeral=True)
        print(e)

#====================== SAY

from discord import app_commands, Interaction

@bot.tree.command(name="say", description="O bot repete a mensagem que você escrever.")
@app_commands.describe(mensagem="A mensagem que o bot vai falar")
async def say(interaction: Interaction, mensagem: str):
    # Resposta invisível (o comando do usuário some)
    await interaction.response.send_message(
        "🗣️ Mensagem enviada.",
        ephemeral=True
    )

    # Mensagem pública do bot
    await interaction.followup.send(mensagem)

#==========================MINERAÇÃO==================================

#==========================MINERAÇÃO==================================

import random
import asyncio
from discord import Embed, Interaction

from setup_itens import MINERIOS, PICARETAS

# SISTEMA DE PROFISSÕES
from profissoes_sistema import (
    pegar_profissao_ativa,
    pegar_nivel,
    ganhar_xp_profissao,
    bonus_profissao
)

MINERIOS_NOME = [m["nome"] for m in MINERIOS]
PESOS = [25, 20, 20, 15, 10, 4, 3, 2, 1, 2, 1, 2]

CANAL_MINERACAO = {
    1462208628047089674,
    1462209706641854614,
    1462209875743477781,
    1462210237481357413,
}

# -------------------------
# MINIGAME
# -------------------------

MINIGAME = [
    {"dica": "O minério é frágil. Não precisa de força excessiva.", "opcoes": ["Bater forte", "Bater preciso", "Bater rápido"], "resposta": 2},
    {"dica": "O minério é duro e resistente. Precisa de força, mas com cuidado.", "opcoes": ["Bater suave", "Bater forte", "Bater aleatório"], "resposta": 2},
    {"dica": "Você precisa extrair rápido antes que a caverna desabe.", "opcoes": ["Bater devagar", "Bater preciso", "Bater rápido"], "resposta": 3},
    {"dica": "O minério está em uma parede alta. É melhor bater com precisão.", "opcoes": ["Bater forte", "Bater preciso", "Bater rápido"], "resposta": 2},
    {"dica": "O minério é muito sensível. Se bater forte, ele quebra.", "opcoes": ["Bater forte", "Bater suave", "Bater rápido"], "resposta": 2},

    # -------------------------
    # DIFICULDADE MÉDIA
    # -------------------------
    {"dica": "O minério está com rachaduras. Precisa de golpes repetidos e leves.", "opcoes": ["Bater forte", "Bater suave", "Bater rápido"], "resposta": 2},
    {"dica": "A parede é escorregadia. Se bater rápido, você perde o controle.", "opcoes": ["Bater rápido", "Bater preciso", "Bater suave"], "resposta": 2},
    {"dica": "O minério é duro, mas tem um ponto fraco. A precisão é essencial.", "opcoes": ["Bater forte", "Bater aleatório", "Bater preciso"], "resposta": 3},
    {"dica": "A vibração da caverna está alta. Melhor bater devagar e com calma.", "opcoes": ["Bater rápido", "Bater devagar", "Bater forte"], "resposta": 2},
    {"dica": "O minério está preso em uma fenda estreita. Golpes largos não funcionam.", "opcoes": ["Bater preciso", "Bater forte", "Bater rápido"], "resposta": 1},

    # -------------------------
    # DIFICULDADE ALTA
    # -------------------------
    {"dica": "Você sente que o minério reage ao ritmo. Siga o ritmo do coração: lento.", "opcoes": ["Bater rápido", "Bater suave", "Bater preciso"], "resposta": 2},
    {"dica": "O minério é quente. Golpes rápidos espalham o calor e quebram a ferramenta.", "opcoes": ["Bater rápido", "Bater forte", "Bater suave"], "resposta": 3},
    {"dica": "O minério está coberto por uma camada fina. Um golpe forte quebra tudo.", "opcoes": ["Bater forte", "Bater suave", "Bater preciso"], "resposta": 2},
    {"dica": "A superfície é irregular. Você precisa de precisão, mas sem força excessiva.", "opcoes": ["Bater forte", "Bater preciso", "Bater suave"], "resposta": 2},
    {"dica": "O minério vibra com frequência alta. Se bater rápido, ele se solta com facilidade.", "opcoes": ["Bater rápido", "Bater preciso", "Bater forte"], "resposta": 1},

    # -------------------------
    # DIFICULDADE EXTREMA
    # -------------------------
    {"dica": "Há cristais no minério. Um golpe forte pode destruir o cristal e a sua picareta.", "opcoes": ["Bater forte", "Bater preciso", "Bater suave"], "resposta": 2},
    {"dica": "O minério parece ser mágico. Ele reage a força bruta com explosão.", "opcoes": ["Bater forte", "Bater rápido", "Bater suave"], "resposta": 3},
    {"dica": "Você precisa extrair com perfeição. Apenas um golpe no ponto certo.", "opcoes": ["Bater preciso", "Bater forte", "Bater rápido"], "resposta": 1},
    {"dica": "O minério está grudado. Só sai com repetição e calma.", "opcoes": ["Bater rápido", "Bater suave", "Bater preciso"], "resposta": 2},
]


# Multiplicador e chance de quebrar por picareta
PICARETA_STATS = {
    "Picareta de Cobre": {"mult": 1.05, "quebra": 8},
    "Picareta de Ferro": {"mult": 1.1, "quebra": 7},
    "Picareta de Prata": {"mult": 1.15, "quebra": 6},
    "Picareta de Ouro": {"mult": 1.2, "quebra": 5},
    "Picareta de Obsidiana": {"mult": 1.25, "quebra": 4},
    "Picareta de Topázio": {"mult": 1.3, "quebra": 4},
    "Picareta de Safira": {"mult": 1.35, "quebra": 3},
    "Picareta de Ametista": {"mult": 1.4, "quebra": 3},
    "Picareta de Esmeralda": {"mult": 1.45, "quebra": 2},
    "Picareta de Rubi": {"mult": 1.5, "quebra": 2},
    "Picareta de Diamante": {"mult": 1.6, "quebra": 1},
}

# Chance de falhar mesmo acertando (20%)
CHANCE_FALHA_ACERTO = 20

def achar_picareta(itens):
    """
    Retorna a primeira picareta encontrada no inventário (qualquer item com 'Picareta' no nome).
    """
    for item in itens:
        if "Picareta" in item:
            return item
    return None


# ===================================================================
# COMANDO /MINERAR
# ===================================================================
@bot.tree.command(name="minerar", description="Tente minerar um minério.")
async def minerar(interaction: Interaction):

    # -------------------------
    # BLOQUEIO DE PROFISSÃO
    # -------------------------
    if pegar_profissao_ativa(interaction.user) != "minerador":
        await interaction.response.send_message(
            "❌ Apenas **Mineradores** podem minerar.\nUse `/profissao` para trocar.",
            ephemeral=True
        )
        return

    if interaction.channel_id not in CANAL_MINERACAO:
        await interaction.response.send_message(
            "Este comando só pode ser usado em canais de mineração.",
            ephemeral=True
        )
        return

    # bônus do minerador
    bonus = bonus_profissao(interaction.user, "minerador")

    user_id = interaction.user.id
    colecao = bancodedados["inventarios"]
    filtro = {"discord_id": user_id}

    inventario = colecao.find_one(filtro)
    if not inventario or "itens" not in inventario:
        await interaction.response.send_message(
            "Você não tem itens no inventário.",
            ephemeral=True
        )
        return

    picareta = achar_picareta(inventario["itens"])
    if not picareta:
        await interaction.response.send_message(
            "Você precisa de uma Picareta para minerar!",
            ephemeral=True
        )
        return

    stats = PICARETA_STATS.get(picareta, {"mult": 1.0, "quebra": 10})

    # bônus reais do minerador
    mult_final = stats["mult"] + (bonus["extra"] * 0.05)
    quebra_final = max(1, stats["quebra"] - bonus["extra"])

    await interaction.response.send_message(
        f"{interaction.user.mention}, você entrou na mina.",
        ephemeral=True
    )

    msg = await interaction.followup.send("Iniciando minigame...")

    rodada = random.choice(MINIGAME)
    dica = rodada["dica"]
    opcoes = rodada["opcoes"]
    resposta_correta = rodada["resposta"]

    texto = (
        f"**Dica:** {dica}\n\n"
        f"1️⃣ {opcoes[0]}\n"
        f"2️⃣ {opcoes[1]}\n"
        f"3️⃣ {opcoes[2]}"
    )

    await msg.edit(content=texto)
    await msg.add_reaction("1️⃣")
    await msg.add_reaction("2️⃣")
    await msg.add_reaction("3️⃣")

    def check(reaction, user):
        return (
            user.id == user_id and
            reaction.message.id == msg.id and
            str(reaction.emoji) in ["1️⃣", "2️⃣", "3️⃣"]
        )

    try:
        reaction, _ = await bot.wait_for("reaction_add", timeout=8.0, check=check)
    except asyncio.TimeoutError:
        await falha_mineracao(interaction, filtro, colecao, picareta, quebra_final)
        return

    escolha = {"1️⃣": 1, "2️⃣": 2, "3️⃣": 3}[str(reaction.emoji)]

    if escolha != resposta_correta or random.randint(1, 100) <= CHANCE_FALHA_ACERTO:
        await falha_mineracao(interaction, filtro, colecao, picareta, quebra_final)
        return

    # -------------------------
    # SUCESSO
    # -------------------------
    qtd_base = 1 + bonus["extra"]
    qtd_final = max(1, int(qtd_base * mult_final))

    minerios = random.choices(
        MINERIOS_NOME,
        weights=[p + bonus["qualidade"] for p in PESOS],
        k=qtd_final
    )

    for m in minerios:
        colecao.update_one(filtro, {"$push": {"itens": m}}, upsert=True)

    xp_ganho = sum(random.randint(5, 10) for _ in minerios)
    add_xp(interaction.user, xp_ganho, reason="Mineração")

    nivel_novo, upou = ganhar_xp_profissao(interaction.user, "minerador", 5)


    embed = Embed(
        title="⛏️ Mineração bem-sucedida!",
        description=f"{interaction.user.mention} encontrou **{', '.join(minerios)}**!",
        color=0x00FF00
    )
    embed.add_field(name="XP", value=f"+{xp_ganho}", inline=False)

    if upou:
        embed.add_field(
            name="✨ Profissão",
            value=f"Minerador subiu para o nível {nivel_novo}!",
            inline=False
        )

    await interaction.followup.send(embed=embed)
    await apagar_2_mensagens_anteriores_do_bot_para_usuario(
        interaction.channel,
        interaction.user
    )


# ===================================================================
# FALHA
# ===================================================================
async def falha_mineracao(interaction, filtro, colecao, picareta, chance_quebra):
    xp_ganho = random.randint(2, 5)
    add_xp(interaction.user, xp_ganho, reason="Falha em mineração")

    if random.randint(1, 100) <= chance_quebra:
        colecao.update_one(filtro, {"$pull": {"itens": picareta}})
        desc = f"Sua **{picareta} quebrou**!"
    else:
        desc = "Você não conseguiu extrair o minério."

    embed = Embed(
        title="⛏️ Mineração falhou!",
        description=f"{desc}\n\nXP ganho: +{xp_ganho}",
        color=0xFF0000
    )

    await interaction.followup.send(embed=embed, ephemeral=True)

# ========== PROFISSÕES ==========

from profissoes_sistema import (
    PROFISSOES,
    pegar_profissao_ativa,
    pegar_nivel,
    trocar_profissao
)


from ui_profissoes import ProfissaoView
from profissoes_sistema import pegar_profissao_ativa, pegar_nivel, PROFISSOES

@bot.tree.command(name="profissao", description="Veja ou troque sua profissão")
async def profissao(interaction: discord.Interaction):
    user = interaction.user

    ativa = pegar_profissao_ativa(user)

    if ativa:
        nivel = pegar_nivel(user, ativa)
        texto = (
            f"🧰 Profissão atual: **{PROFISSOES[ativa]}**\n"
            f"📈 Proficiência: **Nível {nivel}/15**\n\n"
            "Deseja trocar de profissão?"
        )
    else:
        texto = (
            "❓ Você ainda não escolheu uma profissão.\n"
            "Selecione uma abaixo:"
        )

    await interaction.response.send_message(
        texto,
        view=ProfissaoView(),
        ephemeral=True
    )

#=============================================================================

from crafting_sistema import RECEITAS
from crafting_ui import CraftView
from profissoes_sistema import pegar_profissao_ativa, pegar_nivel



@bot.tree.command(name="criar", description="Criar itens através da sua profissão")
async def craftar(interaction: discord.Interaction):
    user = interaction.user
    profissao = pegar_profissao_ativa(user)

    if not profissao:
        await interaction.response.send_message(
            "Você não possui uma profissão ativa.",
            ephemeral=True
        )
        return

    nivel = pegar_nivel(user, profissao)

    receitas_disponiveis = [
        r for r in RECEITAS
        if r["profissao"] == profissao and nivel >= r["nivel_min"]
    ]

    if not receitas_disponiveis:
        await interaction.response.send_message(
            "Você ainda não possui receitas disponíveis para criar.",
            ephemeral=True
        )
        return

    view = CraftView(user, receitas_disponiveis)

    await interaction.response.send_message(
        "**🛠️ Mesa de Criação**\nEscolha o item que deseja criar:",
        view=view,
        ephemeral=True
    )

import discord
from discord import app_commands
from IA_System import interagir_com_npc

import asyncio
import discord
from discord import app_commands


@bot.tree.command(name="interagir")
@app_commands.describe(
    npc="Nome do NPC",
    mensagem="Cole aqui exatamente o que seu personagem disse no chat.",
)
async def interagir(interaction: discord.Interaction, npc: str, mensagem: str):

    # 1. Ganha tempo extra no Discord (mostra "O bot está pensando..." no chat)
    await interaction.response.defer()

    # 2. Executa a função da IA em uma thread separada para não travar o bot
    resposta = await asyncio.to_thread(
        interagir_com_npc,
        player_id=str(interaction.user.id),
        npc_id=npc,
        mensagem_jogador=mensagem,
    )

    # 3. Envia a resposta final quando a IA terminar de gerar
    await interaction.followup.send(resposta)

@bot.tree.command(name="reset_npc", description="Reseta o histórico de conversa e o humor de um NPC.")
@app_commands.describe(npc="Escolha o NPC para resetar a memória (deixe em branco para todos)")
@app_commands.choices(npc=[
    app_commands.Choice(name="Mercador Sombrio", value="mercador"),
    app_commands.Choice(name="Guarda da Cidade", value="guarda"),
    app_commands.Choice(name="Velho Misterioso", value="velho"),
    app_commands.Choice(name="Taverneiro", value="taverneiro"),
    app_commands.Choice(name="VerdenBot", value="teste"),
])
async def reset_npc(interaction: discord.Interaction, npc: str = None):
    await interaction.response.defer(ephemeral=True) # Resposta visível só para quem usou
    
    # Chama a função de reset no IA_System
    sucesso = await asyncio.to_thread(IA_System.resetar_memoria_npc, interaction.user, npc)
    
    if npc:
        nome_exibicao = IA_System.NPCS.get(npc, {}).get("nome", npc)
        await interaction.followup.send(f"🧹 A memória de **{nome_exibicao}** sobre você foi completamente apagada!", ephemeral=False)
    else:
        await interaction.followup.send("🧹 A memória de **todos os NPCs** sobre você foi resetada!", ephemeral=False)



# ============================================================
# ============ SISTEMA DE PRESENÇA: /id, /off, /players ======
# ============================================================
import asyncio
import time as _time
from datetime import datetime as _dt, timezone as _tz
import discord
from discord import app_commands
from discord.ext import tasks
from pymongo.errors import DuplicateKeyError

presenca_col = bancodedados["presenca"]

try:
    presenca_col.create_index("user_id", unique=True)
    presenca_col.create_index("player_id", unique=True)
except Exception as e:
    print(f"[PRESENCA] Erro ao criar índices: {e}")

# Cache em memória de quem está OFFLINE (evita consultar o banco a cada mensagem)
offline_ids = set()
try:
    for _d in presenca_col.find({"status": "OFFLINE"}, {"user_id": 1}):
        offline_ids.add(_d["user_id"])
except Exception as e:
    print(f"[PRESENCA] Erro ao carregar offline: {e}")

# Painéis /players que estão sendo atualizados ao vivo
PAINEIS = {}
DURACAO_PAINEL = 30 * 60  # 30 minutos


def _fmt_id(num: int) -> str:
    return f"#{num:04d}"


def _agora():
    return _dt.now(_tz.utc).replace(tzinfo=None)


def _ts(dt) -> int:
    return int(dt.replace(tzinfo=_tz.utc).timestamp())


# ---------------- MODAL DE REGISTRO / ALTERAÇÃO ----------------
class IdModal(discord.ui.Modal, title="Registrar ID de Jogador"):
    def __init__(self):
        super().__init__()
        self.numero = discord.ui.TextInput(
            label="Escolha um número para o seu ID",
            placeholder="Ex: 842",
            min_length=1,
            max_length=6,
            required=True,
        )
        self.add_item(self.numero)

    async def on_submit(self, interaction: discord.Interaction):
        txt = self.numero.value.strip()
        if not txt.isdigit() or int(txt) <= 0:
            await interaction.response.send_message(
                "❌ Digite apenas um número maior que zero.", ephemeral=True
            )
            return

        num = int(txt)
        uid = interaction.user.id

        existente = presenca_col.find_one({"player_id": num})
        if existente and existente["user_id"] != uid:
            await interaction.response.send_message(
                f"❌ O ID **{_fmt_id(num)}** já está em uso. Escolha outro.", ephemeral=True
            )
            return

        try:
            presenca_col.update_one(
                {"user_id": uid},
                {
                    "$set": {"player_id": num, "last_activity": _agora()},
                    "$setOnInsert": {"status": "ONLINE", "offline_since": None},
                },
                upsert=True,
            )
        except DuplicateKeyError:
            await interaction.response.send_message(
                f"❌ O ID **{_fmt_id(num)}** acabou de ser escolhido por outra pessoa.", ephemeral=True
            )
            return

        await interaction.response.send_message(
            f"✅ Seu ID de jogador agora é **{_fmt_id(num)}**.\n"
            f"Use `/off` quando for sair do RPG para proteger seu personagem.",
            ephemeral=True,
        )


class IdView(discord.ui.View):
    def __init__(self, user_id: int, label: str):
        super().__init__(timeout=120)
        self.user_id = user_id
        self.botao.label = label

    @discord.ui.button(label="Registrar ID", style=discord.ButtonStyle.primary, emoji="🆔")
    async def botao(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Isso não é para você.", ephemeral=True)
            return
        await interaction.response.send_modal(IdModal())


# ---------------- /id ----------------
@bot.tree.command(name="id", description="Veja, registre ou altere o seu ID de jogador.")
async def id_cmd(interaction: discord.Interaction):
    dados = presenca_col.find_one({"user_id": interaction.user.id})

    if not dados:
        await interaction.response.send_modal(IdModal())
        return

    off = dados.get("status") == "OFFLINE"
    status_txt = "🔴 **OFFLINE** (protegido)" if off else "🟢 **ONLINE**"
    desc = f"## {_fmt_id(dados['player_id'])}\nSituação: {status_txt}"
    if off and dados.get("offline_since"):
        desc += f"\nOffline desde <t:{_ts(dados['offline_since'])}:R>"

    embed = discord.Embed(
        title="🆔 Seu ID de Jogador",
        description=desc,
        color=0xE74C3C if off else 0x2ECC71,
    )
    await interaction.response.send_message(
        embed=embed, view=IdView(interaction.user.id, "Alterar ID"), ephemeral=True
    )


# ---------------- /off ----------------
@bot.tree.command(name="off", description="Declare desconexão segura: seu personagem fica protegido.")
async def off_cmd(interaction: discord.Interaction):
    uid = interaction.user.id
    dados = presenca_col.find_one({"user_id": uid})

    if not dados:
        await interaction.response.send_message(
            "⚠️ Você precisa **registrar um ID** antes de usar o `/off`.\n"
            "Clique no botão abaixo para escolher o seu.",
            view=IdView(uid, "Registrar ID"),
            ephemeral=True,
        )
        return

    if dados.get("status") == "OFFLINE":
        await interaction.response.send_message(
            "ℹ️ Você já está **OFFLINE** e protegido.", ephemeral=True
        )
        return

    presenca_col.update_one(
        {"user_id": uid},
        {"$set": {"status": "OFFLINE", "offline_since": _agora()}},
    )
    offline_ids.add(uid)

    embed = discord.Embed(
        title="📴 SISTEMA DE PRESENÇA",
        description=(
            f"## 🔴 OFFLINE\n"
            f"# PLAYER {_fmt_id(dados['player_id'])}\n"
            f"**OFF**\n\n"
            f"Player {_fmt_id(dados['player_id'])} offline. "
        ),
        color=0xE74C3C,
    )
    await interaction.response.send_message(embed=embed)


# ---------------- RETORNO AUTOMÁTICO (qualquer mensagem) ----------------
async def _presenca_on_message(message: discord.Message):
    if message.author.bot or message.guild is None:
        return

    uid = message.author.id
    if uid not in offline_ids:
        return

    offline_ids.discard(uid)
    dados = presenca_col.find_one_and_update(
        {"user_id": uid, "status": "OFFLINE"},
        {"$set": {"status": "ONLINE", "offline_since": None, "last_activity": _agora()}},
    )
    if not dados:
        return

    embed = discord.Embed(
        title="📶 SISTEMA DE PRESENÇA",
        description=(
            f"## 🟢 ONLINE\n"
            f"# PLAYER {_fmt_id(dados['player_id'])}\n"
            f"**RETORNOU AO RPG**\n\n"
            f"O jogador {_fmt_id(dados['player_id'])} está novamente ativo. "
            f"Sua proteção de desconexão foi encerrada."
        ),
        color=0x2ECC71,
    )
    try:
        await message.channel.send(embed=embed)
    except Exception as e:
        print(f"[PRESENCA] Erro ao avisar retorno: {e}")

# listener separado: não conflita com os on_message que você já tem
bot.add_listener(_presenca_on_message, "on_message")


# ---------------- /players (painel em tempo real) ----------------
def _contar():
    on = presenca_col.count_documents({"status": "ONLINE"})
    off = presenca_col.count_documents({"status": "OFFLINE"})
    return on, off


def _embed_players(on: int, off: int, expirado: bool = False) -> discord.Embed:
    embed = discord.Embed(
        title="🌍 VERDEN RPG — PLAYERS",
        description=(
            f"## 🟢 {on}\n**ONLINE** — jogadores ativos\n\n"
            f"## 🔴 {off}\n**OFFLINE** — jogadores protegidos\n\n"
            f"Total de jogadores registrados: **{on + off}**"
        ),
        color=0x95A5A6 if expirado else 0x3498DB,
    )
    if expirado:
        embed.set_footer(text="Painel encerrado. Use /players para abrir outro.")
    else:
        embed.set_footer(text="🔄 Atualiza automaticamente")
    return embed


@tasks.loop(seconds=10)
async def _atualizar_paineis():
    if not PAINEIS:
        return

    on, off = await asyncio.to_thread(_contar)
    agora = _time.time()

    for mid, p in list(PAINEIS.items()):
        msg = bot.get_partial_messageable(p["canal"]).get_partial_message(mid)
        try:
            if agora > p["expira"]:
                await msg.edit(embed=_embed_players(on, off, expirado=True))
                del PAINEIS[mid]
            elif p["ultimo"] != (on, off):
                await msg.edit(embed=_embed_players(on, off))
                p["ultimo"] = (on, off)
        except discord.NotFound:
            PAINEIS.pop(mid, None)
        except Exception as e:
            print(f"[PRESENCA] Erro ao atualizar painel: {e}")


@bot.tree.command(name="players", description="Mostra quantos jogadores estão online e offline (/off).")
async def players_cmd(interaction: discord.Interaction):
    on, off = await asyncio.to_thread(_contar)
    await interaction.response.send_message(embed=_embed_players(on, off))
    msg = await interaction.original_response()

    PAINEIS[msg.id] = {
        "canal": interaction.channel_id,
        "expira": _time.time() + DURACAO_PAINEL,
        "ultimo": (on, off),
    }
    if not _atualizar_paineis.is_running():
        _atualizar_paineis.start()

# ============================================================
# ======== /roubar, /reputacao, /rolar (menu de dados) =======
# ============================================================
import re
import random
import time as _time
import discord
from discord import app_commands
from level_system import get_profile
from database import usuarios, checar_saldo, alterar_saldo

# ---------------- AJUSTES ----------------
COOLDOWN_ROUBO = 30 * 60       # tempo entre tentativas de roubo
IMUNIDADE_ROUBO = 15 * 60      # tempo que a vítima fica imune depois de ser roubada
SALDO_MINIMO_ALVO = 20         # não dá pra roubar quem tem menos que isso
ROUBO_PERCENT = (5, 15)        # % do saldo da vítima que pode ser levado
ROUBO_TETO = 500               # máximo de Mønters por roubo
MULTA_FALHA = (20, 50)         # multa paga à vítima se o ladrão for pego

_roubo_cd = {}
_roubado_em = {}


def _esta_offline(uid: int) -> bool:
    # usa o set do sistema de /off (se o bloco anterior não existir, ninguém é offline)
    return uid in globals().get("offline_ids", set())


# ============================================================
# ======================= REPUTAÇÃO ==========================
# ============================================================
# Reputação = (nível × 10) + rep_bonus (ações, roubos, ajustes da staff)
TITULOS_REP = [
    (-99999, "Infame", "🩸"),
    (0, "Desconhecido", "👤"),
    (50, "Conhecido", "🗣️"),
    (150, "Respeitado", "🛡️"),
    (300, "Renomado", "⭐"),
    (500, "Lendário", "👑"),
    (800, "Mito de Verden", "🌟"),
]


def _rep_total(perfil: dict) -> int:
    return perfil.get("nivel", 1) * 10 + perfil.get("rep_bonus", 0)


def _titulo_rep(total: int):
    idx = 0
    for i, (minimo, _, _) in enumerate(TITULOS_REP):
        if total >= minimo:
            idx = i
    return idx


def _barra_rep(atual, minimo, maximo, tamanho=15):
    if maximo <= minimo:
        return "▰" * tamanho
    pct = max(0, min(1, (atual - minimo) / (maximo - minimo)))
    cheio = int(pct * tamanho)
    return "▰" * cheio + "▱" * (tamanho - cheio)


@bot.tree.command(name="reputacao", description="Veja a reputação sua ou de outro jogador.")
@app_commands.describe(jogador="Jogador para consultar (opcional)")
async def reputacao(interaction: discord.Interaction, jogador: discord.Member = None):
    alvo = jogador or interaction.user
    perfil = get_profile(alvo)
    nivel = perfil.get("nivel", 1)
    bonus = perfil.get("rep_bonus", 0)
    total = _rep_total(perfil)

    idx = _titulo_rep(total)
    _, titulo, emoji = TITULOS_REP[idx]

    if idx + 1 < len(TITULOS_REP):
        prox_min, prox_nome, _ = TITULOS_REP[idx + 1]
        barra = _barra_rep(total, TITULOS_REP[idx][0], prox_min)
        progresso = f"`{barra}`\nFaltam **{prox_min - total}** pontos para **{prox_nome}**."
    else:
        progresso = "`▰▰▰▰▰▰▰▰▰▰▰▰▰▰▰`\nVocê alcançou o topo da fama."

    embed = discord.Embed(
        title=f"{emoji} Reputação — {alvo.display_name}",
        description=f"## {titulo}\n**{total}** pontos de reputação\n\n{progresso}",
        color=0x9B59B6 if total >= 0 else 0x992D22,
    )
    embed.add_field(name="⭐ Pelo nível", value=f"{nivel} × 10 = **{nivel * 10}**", inline=True)
    embed.add_field(name="🎭 Por ações", value=f"**{bonus:+d}**", inline=True)
    embed.set_thumbnail(url=alvo.display_avatar.url)
    embed.set_footer(text="Subir de nível aumenta a reputação. Roubar a diminui.")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="reputacao_ajustar", description="(Staff) Soma ou subtrai reputação de um jogador.")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(jogador="Quem vai ser ajustado", valor="Positivo soma, negativo subtrai", motivo="Motivo (opcional)")
async def reputacao_ajustar(interaction: discord.Interaction, jogador: discord.Member, valor: int, motivo: str = None):
    get_profile(jogador)  # garante o documento
    usuarios.update_one({"discord_id": jogador.id}, {"$inc": {"rep_bonus": valor}})
    perfil = get_profile(jogador)
    txt = f"✅ Reputação de {jogador.mention} ajustada em **{valor:+d}**. Total agora: **{_rep_total(perfil)}**."
    if motivo:
        txt += f"\n📝 Motivo: {motivo}"
    await interaction.response.send_message(txt)


# ============================================================
# ============ /roubar com BAÚ (inventário clicável) =========
# ============================================================
import math
from collections import Counter

SLOTS_POR_PAGINA = 20          # 4 fileiras x 5 botões (limite do Discord)
BONUS_ITEM_DIFICULDADE = 10    # roubar item é X% mais difícil que roubar dinheiro


def _emoji_item(nome: str) -> str:
    n = nome.lower()
    mapa = [
        (("peixe", "okdre"), "🐟"), (("picareta",), "⛏️"), (("poção", "pocao", "elixir"), "🧪"),
        (("espada", "adaga", "machado", "arco", "lança"), "⚔️"), (("armadura", "manto", "túnica", "vestido", "traje"), "🛡️"),
        (("carne", "espeto"), "🍖"), (("fruto", "fruta", "baga", "cogumelo", "fungo"), "🍎"),
        (("erva", "folha", "flor", "raiz", "semente"), "🌿"), (("cerveja", "vinho", "água", "agua"), "🍺"),
        (("gema", "cristal", "pó", "esmeralda", "rubi", "safira", "diamante", "ametista", "topázio", "obsidiana"), "💎"),
        (("ouro", "prata", "ferro", "cobre", "minério"), "🪨"), (("vara",), "🎣"),
        (("relógio", "relogio"), "⌚"), (("amuleto", "talismã"), "📿"),
    ]
    for chaves, emoji in mapa:
        if any(c in n for c in chaves):
            return emoji
    return "📦"


class _SlotItem(discord.ui.Button):
    def __init__(self, nome, qtd, row):
        super().__init__(
            label=f"{nome[:55]} x{qtd}", emoji=_emoji_item(nome),
            style=discord.ButtonStyle.secondary, row=row,
        )
        self.nome = nome

    async def callback(self, interaction: discord.Interaction):
        await self.view.tentar(interaction, "item", self.nome)


class _SlotVazio(discord.ui.Button):
    def __init__(self, row):
        super().__init__(emoji="⬛", style=discord.ButtonStyle.secondary, disabled=True, row=row)


class _BtnNav(discord.ui.Button):
    def __init__(self, emoji, delta, desabilitado):
        super().__init__(emoji=emoji, style=discord.ButtonStyle.primary, disabled=desabilitado, row=4)
        self.delta = delta

    async def callback(self, interaction: discord.Interaction):
        v = self.view
        if interaction.user.id != v.ladrao.id:
            await interaction.response.send_message("Esse baú não é seu.", ephemeral=True)
            return
        v.pagina += self.delta
        v.montar()
        await interaction.response.edit_message(embed=v.embed(), view=v)


class _BtnDinheiro(discord.ui.Button):
    def __init__(self, saldo):
        super().__init__(label=f"{saldo} Mønters", emoji="💰", style=discord.ButtonStyle.success,
                         disabled=saldo <= 0, row=4)

    async def callback(self, interaction: discord.Interaction):
        await self.view.tentar(interaction, "dinheiro")


class _BtnFechar(discord.ui.Button):
    def __init__(self):
        super().__init__(emoji="✖️", style=discord.ButtonStyle.danger, row=4)

    async def callback(self, interaction: discord.Interaction):
        v = self.view
        if interaction.user.id != v.ladrao.id:
            await interaction.response.send_message("Esse baú não é seu.", ephemeral=True)
            return
        v.usado = True
        v.stop()
        await interaction.response.edit_message(
            content="🏃 Você desistiu e se afastou em silêncio.", embed=None, view=None
        )


class BauView(discord.ui.View):
    def __init__(self, ladrao, alvo, itens, saldo, chance):
        super().__init__(timeout=90)
        self.ladrao = ladrao
        self.alvo = alvo
        self.saldo = saldo
        self.chance = chance
        self.slots = sorted(Counter(itens).items())
        self.pagina = 0
        self.usado = False
        self.inter = None
        self.montar()

    @property
    def total_paginas(self):
        return max(1, math.ceil(len(self.slots) / SLOTS_POR_PAGINA))

    def montar(self):
        self.clear_items()
        base = self.pagina * SLOTS_POR_PAGINA
        for i in range(SLOTS_POR_PAGINA):
            idx, row = base + i, i // 5
            if idx < len(self.slots):
                nome, qtd = self.slots[idx]
                self.add_item(_SlotItem(nome, qtd, row))
            else:
                self.add_item(_SlotVazio(row))
        self.add_item(_BtnNav("◀️", -1, self.pagina == 0))
        self.add_item(_BtnNav("▶️", +1, self.pagina >= self.total_paginas - 1))
        self.add_item(_BtnDinheiro(self.saldo))
        self.add_item(_BtnFechar())

    def embed(self):
        total_itens = sum(q for _, q in self.slots)
        e = discord.Embed(
            title=f"🧰 Baú de {self.alvo.display_name}",
            description=(
                f"💰 **{self.saldo} Mønters** na carteira\n"
                f"📦 **{total_itens}** itens ({len(self.slots)} tipos)\n\n"
                f"Clique em **um** slot para tentar roubar **1 unidade**.\n"
                f"Você só tem **uma tentativa**."
            ),
            color=0x8B5A2B,
        )
        e.set_thumbnail(url=self.alvo.display_avatar.url)
        e.set_footer(
            text=f"Chance: dinheiro {self.chance}% • item {max(10, self.chance - BONUS_ITEM_DIFICULDADE)}% "
                 f"• Página {self.pagina + 1}/{self.total_paginas}"
        )
        return e

    async def on_timeout(self):
        if self.inter and not self.usado:
            try:
                await self.inter.edit_original_response(
                    content="⏳ Você demorou demais e o baú foi fechado.", embed=None, view=None
                )
            except Exception:
                pass

    async def _finalizar(self, interaction, texto_privado, embed_publico):
        self.usado = True
        self.stop()
        await interaction.response.edit_message(content=texto_privado, embed=None, view=None)
        try:
            await interaction.channel.send(content=self.alvo.mention, embed=embed_publico)
        except Exception:
            await interaction.followup.send(embed=embed_publico)

    async def tentar(self, interaction: discord.Interaction, tipo: str, nome: str = None):
        if interaction.user.id != self.ladrao.id:
            await interaction.response.send_message("Esse baú não é seu.", ephemeral=True)
            return
        if self.usado:
            await interaction.response.send_message("Você já fez a sua tentativa.", ephemeral=True)
            return

        # a situação pode ter mudado enquanto o baú estava aberto
        if _esta_offline(self.alvo.id):
            self.usado = True
            self.stop()
            await interaction.response.edit_message(
                content=f"🛡️ {self.alvo.display_name} declarou desconexão segura. O baú está protegido.",
                embed=None, view=None,
            )
            return

        agora = _time.time()
        chance = self.chance if tipo == "dinheiro" else max(10, self.chance - BONUS_ITEM_DIFICULDADE)
        col = bancodedados["inventarios"]
        sucesso = random.randint(1, 100) <= chance
        ladrao, alvo = self.ladrao, self.alvo

        if sucesso:
            if tipo == "dinheiro":
                saldo_atual = checar_saldo(alvo)
                if saldo_atual <= 0:
                    self.usado = True
                    self.stop()
                    await interaction.response.edit_message(content="🪙 A carteira já estava vazia.", embed=None, view=None)
                    return
                pct = random.randint(*ROUBO_PERCENT) / 100
                valor = max(1, min(int(saldo_atual * pct), ROUBO_TETO))
                alterar_saldo(alvo, -valor)
                alterar_saldo(ladrao, valor)
                butim = f"**{valor} Mønters**"
            else:
                doc = col.find_one({"discord_id": alvo.id}) or {}
                original = list(doc.get("itens", []))
                if nome not in original:
                    self.usado = True
                    self.stop()
                    await interaction.response.edit_message(
                        content="❌ Esse item não está mais com a vítima.", embed=None, view=None
                    )
                    return
                nova = list(original)
                nova.remove(nome)  # tira só UMA unidade
                res = col.update_one({"discord_id": alvo.id, "itens": original}, {"$set": {"itens": nova}})
                if res.modified_count == 0:
                    self.usado = True
                    self.stop()
                    await interaction.response.edit_message(
                        content="❌ O baú mudou na hora do furto. Tentativa perdida.", embed=None, view=None
                    )
                    return
                col.update_one({"discord_id": ladrao.id}, {"$push": {"itens": nome}}, upsert=True)
                butim = f"**{nome}**"

            usuarios.update_one({"discord_id": ladrao.id}, {"$inc": {"rep_bonus": -2}})
            _roubado_em[alvo.id] = agora
            emb = discord.Embed(
                title="🗡️ Roubo bem-sucedido!",
                description=f"{ladrao.mention} furtou {butim} de {alvo.mention} sem ser notado.",
                color=0x2ECC71,
            )
            emb.set_footer(text=f"Chance de sucesso: {chance}% • Reputação: -2")
            await self._finalizar(interaction, f"✅ Você roubou {butim}!", emb)
        else:
            saldo_ladrao = checar_saldo(ladrao)
            multa = min(saldo_ladrao, random.randint(*MULTA_FALHA))
            if multa > 0:
                alterar_saldo(ladrao, -multa)
                alterar_saldo(alvo, multa)
            usuarios.update_one({"discord_id": ladrao.id}, {"$inc": {"rep_bonus": -3}})
            emb = discord.Embed(
                title="🚨 Pego em flagrante!",
                description=(
                    f"{ladrao.mention} tentou arrombar o baú de {alvo.mention}, mas foi descoberto!\n"
                    f"Pagou **{multa} Mønters** de indenização."
                ),
                color=0xE74C3C,
            )
            emb.set_footer(text=f"Chance de sucesso: {chance}% • Reputação: -3")
            await self._finalizar(interaction, "🚨 Você foi pego!", emb)


@bot.tree.command(name="roubar", description="Abra o inventário de outro jogador e tente roubar algo.")
@app_commands.describe(jogador="Quem você quer roubar")
async def roubar(interaction: discord.Interaction, jogador: discord.Member):
    ladrao = interaction.user
    agora = _time.time()

    if jogador.bot or jogador.id == ladrao.id:
        await interaction.response.send_message("❌ Alvo inválido.", ephemeral=True)
        return

    if _esta_offline(ladrao.id):
        await interaction.response.send_message(
            "📴 Você está **OFFLINE**. Mande uma mensagem no chat para voltar antes de roubar alguém.",
            ephemeral=True,
        )
        return

    if _esta_offline(jogador.id):
        await interaction.response.send_message(
            f"🛡️ {jogador.display_name} declarou **desconexão segura** e está protegido. Não dá para roubá-lo.",
            ephemeral=True,
        )
        return

    ultimo = _roubo_cd.get(ladrao.id, 0)
    if agora - ultimo < COOLDOWN_ROUBO:
        falta = int(COOLDOWN_ROUBO - (agora - ultimo))
        await interaction.response.send_message(
            f"⏳ Os guardas estão de olho em você. Espere **{falta // 60}min {falta % 60}s**.",
            ephemeral=True,
        )
        return

    if agora - _roubado_em.get(jogador.id, 0) < IMUNIDADE_ROUBO:
        await interaction.response.send_message(
            f"🛡️ {jogador.display_name} foi roubado há pouco e está de guarda alta.", ephemeral=True
        )
        return

    doc = bancodedados["inventarios"].find_one({"discord_id": jogador.id}) or {}
    itens = list(doc.get("itens", []))
    saldo = checar_saldo(jogador)

    if not itens and saldo < SALDO_MINIMO_ALVO:
        await interaction.response.send_message(
            f"🪙 {jogador.display_name} não tem nada que valha o risco.", ephemeral=True
        )
        return

    # abrir o baú já conta como a tentativa (evita "espiar" sem custo)
    _roubo_cd[ladrao.id] = agora

    nivel_ladrao = get_profile(ladrao).get("nivel", 1)
    nivel_alvo = get_profile(jogador).get("nivel", 1)
    chance = max(15, min(75, 45 + (nivel_ladrao - nivel_alvo) * 2))

    view = BauView(ladrao, jogador, itens, saldo, chance)
    await interaction.response.send_message(embed=view.embed(), view=view, ephemeral=True)
    view.inter = interaction


# ============================================================
# =========================== /rolar =========================
# ============================================================
def _D(nome, qtd, faces, mod, modo, uso):
    return {"tipo": "dado", "nome": nome, "qtd": qtd, "faces": faces, "mod": mod, "modo": modo, "uso": uso}


def _P(pericia, uso):
    hab = pericias_para_habilidades.get(pericia, "?")
    return {"tipo": "pericia", "nome": f"Teste de {pericia}", "pericia": pericia, "uso": f"[{hab}] {uso}"}


ROLAGENS = {
    "⚔️ Combate": [
        _D("Ataque / Acerto", 1, 20, 0, "soma", "Golpes, tiros e feitiços ofensivos comuns. Quanto maior, melhor."),
        _D("Ataque com Vantagem", 2, 20, 0, "maior", "Alvo desprevenido, cercado ou em clara desvantagem. Fica o MAIOR dos dois dados."),
        _D("Ataque com Desvantagem", 2, 20, 0, "menor", "Atacante ferido, cego ou em terreno ruim. Fica o MENOR dos dois dados."),
        _D("Iniciativa", 1, 20, 0, "soma", "Define a ordem dos turnos no começo do combate. Quem tem a perícia Iniciativa usa a aba de Testes."),
        _D("Esquiva", 1, 20, 0, "soma", "Escapar de um ataque, projétil ou ataque em área."),
        _D("Defesa / Bloqueio", 1, 20, 0, "soma", "Aparar um golpe com arma, escudo ou barreira."),
        _D("Ataque Mágico", 1, 20, 0, "soma", "Habilidades do Grimório que precisam acertar o alvo."),
        _D("Resistir a Efeito", 1, 20, 0, "soma", "Resistir a Hipnose, veneno, medo ou outros efeitos negativos."),
        _D("Fuga", 1, 20, 0, "soma", "Tentar escapar de uma luta. O narrador define a dificuldade."),
    ],
    "🎓 Perícias": [
        {"tipo": "auto", "nome": "Minha perícia (automático)", "uso": "O bot lê seus cargos: 2+ perícias com a mesma habilidade-chave = 2d20 (maior) +2; 1 perícia = 1d20; nenhuma = 1d30."},
        _D("Perícia aplicável", 1, 20, 0, "soma", "Ação ligada a uma das suas perícias, sem sinergia."),
        _D("Perícia com sinergia", 2, 20, 2, "maior", "2 ou mais perícias com a mesma habilidade-chave: 2d20, maior resultado, +2."),
        _D("Sem perícia", 1, 30, 0, "soma", "Ação sem perícia aplicável. Precisa tirar acima de 15."),
    ],
    "🧭 Testes de Perícia": [
        _P("Agilidade", "Correr, saltar, escalar e se mover com rapidez."),
        _P("Lábia", "Convencer, negociar, enganar e barganhar."),
        _P("Intuição", "Perceber mentiras, intenções e que algo está errado."),
        _P("Intimidação", "Amedrontar ou pressionar alguém."),
        _P("Iniciativa", "Agir primeiro e reagir a emboscadas."),
        _P("Disfarce", "Assumir outra identidade com roupas, voz e postura."),
        _P("Sensibilidade à Magia", "Sentir magia, auras, portais e itens encantados."),
        _P("Furtividade", "Se mover sem ser notado, esconder-se, furtar."),
        _P("Percepção", "Notar detalhes, sons, armadilhas e perigos."),
        _P("Sobrevivência", "Rastrear, achar comida e água, se orientar na natureza."),
        _P("Observação", "Analisar pessoas e cenas, notar sinais importantes."),
        _P("Raciocínio Rápido", "Improvisar soluções e reagir a imprevistos."),
    ],
    "🎲 Dados Básicos": [
        _D("d4", 1, 4, 0, "soma", "Efeitos pequenos, dano muito leve."),
        _D("d6", 1, 6, 0, "soma", "Dado clássico: sorteios simples, decisões rápidas."),
        _D("d8", 1, 8, 0, "soma", "Sorteios com 8 opções ou dano médio."),
        _D("d10", 1, 10, 0, "soma", "Sorteios com 10 opções."),
        _D("d12", 1, 12, 0, "soma", "Sorteios com 12 opções ou dano alto."),
        _D("d20", 1, 20, 0, "soma", "O dado principal do RPG: testes e ações em geral."),
        _D("d30", 1, 30, 0, "soma", "Testes sem perícia (precisa passar de 15)."),
        _D("d100", 1, 100, 0, "soma", "Porcentagem: chances, eventos e tabelas."),
        _D("2d6", 2, 6, 0, "soma", "Soma de dois d6: resultados concentrados no meio."),
        _D("3d6", 3, 6, 0, "soma", "Soma de três d6: resultados bem previsíveis."),
        _D("2d20 (maior)", 2, 20, 0, "maior", "Vantagem geral: dois dados, fica o maior."),
        _D("2d20 (menor)", 2, 20, 0, "menor", "Desvantagem geral: dois dados, fica o menor."),
    ],
    "💥 Dano e Cura": [
        _D("Dano leve", 1, 4, 0, "soma", "Golpes fracos, quedas pequenas, arranhões."),
        _D("Dano médio", 1, 6, 0, "soma", "Armas comuns e armadilhas simples."),
        _D("Dano pesado", 1, 8, 0, "soma", "Armas pesadas e magias ofensivas."),
        _D("Dano brutal", 1, 12, 0, "soma", "Golpes devastadores e criaturas grandes."),
        _D("Cura leve", 1, 4, 0, "soma", "Curativos, primeiros socorros."),
        _D("Cura média", 1, 8, 0, "soma", "Poções e habilidade de Cura."),
    ],
    "🍀 Sorte e Narrativa": [
        _D("Cara ou Coroa", 1, 2, 0, "soma", "1 = Cara, 2 = Coroa. Decisões binárias."),
        _D("Teste de Sorte", 1, 100, 0, "soma", "Narrador define o limite (ex.: 50 ou menos é sorte)."),
        _D("Evento Aleatório", 1, 100, 0, "soma", "Rolar em tabelas de encontros e eventos."),
        _D("Sorte (vantagem)", 2, 20, 0, "maior", "Quando o destino está a seu favor."),
        _D("Azar (desvantagem)", 2, 20, 0, "menor", "Quando o destino está contra você."),
        _D("Reação de NPC", 2, 6, 0, "soma", "2-4 hostil · 5-9 neutro · 10-12 amigável (sugestão)."),
        _D("Quem fala primeiro?", 1, 6, 0, "soma", "Desempate rápido entre jogadores."),
    ],
}


def _formula_txt(qtd, faces, mod=0, modo="soma"):
    t = f"{qtd}d{faces}"
    if mod:
        t += f"{mod:+d}"
    if modo == "maior":
        t += " (maior)"
    elif modo == "menor":
        t += " (menor)"
    return t


def _formula_item(r):
    if r["tipo"] == "dado":
        return _formula_txt(r["qtd"], r["faces"], r["mod"], r["modo"])
    if r["tipo"] == "pericia":
        return "conforme sua perícia"
    return "automático"


def _rolar_dados(qtd, faces, mod, modo):
    dados = [random.randint(1, faces) for _ in range(qtd)]
    if modo == "maior":
        base = max(dados)
    elif modo == "menor":
        base = min(dados)
    else:
        base = sum(dados)
    return dados, base, base + mod


def _resolver(r, membro):
    """Devolve (qtd, faces, mod, modo, nota) conforme a regra de perícias de Verden Af."""
    if r["tipo"] == "dado":
        return r["qtd"], r["faces"], r["mod"], r["modo"], ""

    cargos = [x.name.strip().lower() for x in getattr(membro, "roles", [])]
    minhas = [p for p in pericias_para_habilidades if p.lower() in cargos]
    contagem = Counter(pericias_para_habilidades[p] for p in minhas)

    if r["tipo"] == "pericia":
        pericia = r["pericia"]
        tem = pericia in minhas
        hab = pericias_para_habilidades.get(pericia)
        sinergia = tem and contagem.get(hab, 0) >= 2
    else:  # auto
        tem = bool(minhas)
        sinergia = any(q >= 2 for q in contagem.values())

    if sinergia:
        return 2, 20, 2, "maior", "🎓 Sinergia de perícias: 2d20, maior resultado, +2."
    if tem:
        return 1, 20, 0, "soma", "🎓 Perícia aplicável: 1d20 normal."
    return 1, 30, 0, "soma", "❔ Sem perícia aplicável: 1d30, precisa tirar **acima de 15**."


def _embed_rolagem(titulo, user, qtd, faces, mod, modo, dados, final, nota=""):
    dados_txt = " · ".join(f"**{d}**" for d in dados)
    desc = f"{user.mention} rolou `{_formula_txt(qtd, faces, mod, modo)}`\n\n🎲 Dados: {dados_txt}"
    if modo in ("maior", "menor") and qtd > 1:
        desc += f"\nFicou o **{'maior' if modo == 'maior' else 'menor'}**."
    if mod:
        desc += f"\nBônus: **{mod:+d}**"
    desc += f"\n\n# Resultado: {final}"
    if faces == 30 and qtd == 1:
        desc += "\n" + ("✅ Passou de 15!" if final > 15 else "❌ Não passou de 15.")
    if nota:
        desc += f"\n\n{nota}"
    return discord.Embed(title=f"🎲 {titulo}", description=desc, color=0xF1C40F)


class _CatSelect(discord.ui.Select):
    def __init__(self, atual):
        opcoes = [discord.SelectOption(label=c, value=c, default=(c == atual)) for c in ROLAGENS]
        super().__init__(placeholder="Escolha a categoria...", options=opcoes, row=0)

    async def callback(self, interaction: discord.Interaction):
        view = self.view
        if interaction.user.id != view.user_id:
            await interaction.response.send_message("Esse menu não é seu. Use `/rolar` para abrir o seu.", ephemeral=True)
            return
        view.cat = self.values[0]
        view.montar()
        await interaction.response.edit_message(embed=view.embed(), view=view)


class _RolarSelect(discord.ui.Select):
    def __init__(self, cat):
        opcoes = [
            discord.SelectOption(label=r["nome"][:100], description=_formula_item(r)[:100], value=str(i))
            for i, r in enumerate(ROLAGENS[cat])
        ]
        super().__init__(placeholder="🎲 Escolha uma rolagem para executar agora", options=opcoes, row=1)

    async def callback(self, interaction: discord.Interaction):
        view = self.view
        if interaction.user.id != view.user_id:
            await interaction.response.send_message("Esse menu não é seu. Use `/rolar` para abrir o seu.", ephemeral=True)
            return

        r = ROLAGENS[view.cat][int(self.values[0])]
        qtd, faces, mod, modo, nota = _resolver(r, interaction.user)
        dados, _, final = _rolar_dados(qtd, faces, mod, modo)
        emb = _embed_rolagem(r["nome"], interaction.user, qtd, faces, mod, modo, dados, final, nota)

        await interaction.response.defer()
        try:
            await interaction.channel.send(embed=emb)  # resultado público no canal
        except Exception:
            await interaction.followup.send(embed=emb)


class _RolarView(discord.ui.View):
    def __init__(self, user_id, cat="⚔️ Combate"):
        super().__init__(timeout=300)
        self.user_id = user_id
        self.cat = cat
        self.montar()

    def montar(self):
        self.clear_items()
        self.add_item(_CatSelect(self.cat))
        self.add_item(_RolarSelect(self.cat))

    def embed(self):
        linhas = [f"**{r['nome']}** · `{_formula_item(r)}`\n└ {r['uso']}" for r in ROLAGENS[self.cat]]
        e = discord.Embed(
            title=f"🎲 Rolagens — {self.cat}",
            description="\n\n".join(linhas),
            color=0xF1C40F,
        )
        e.set_footer(text="Os usos são sugestões: o narrador tem a palavra final. Escolha abaixo para rolar.")
        return e


@bot.tree.command(name="rolar", description="Menu de rolagens do RPG (ou rola uma fórmula direto, ex.: 2d20+3).")
@app_commands.describe(formula="Opcional: rola direto uma fórmula como 1d20, 2d20+3 ou 4d6")
async def rolar(interaction: discord.Interaction, formula: str = None):
    if formula:
        m = re.fullmatch(r"(\d{1,2})d(\d{1,4})([+-]\d{1,4})?", formula.replace(" ", "").lower())
        if not m:
            await interaction.response.send_message(
                "❌ Fórmula inválida. Exemplos: `1d20`, `2d20+3`, `4d6`. Ou use `/rolar` sem nada para abrir o menu.",
                ephemeral=True,
            )
            return
        qtd, faces, mod = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)
        if not (1 <= qtd <= 20) or faces < 2:
            await interaction.response.send_message("❌ Use de 1 a 20 dados, com pelo menos 2 lados.", ephemeral=True)
            return
        dados, _, final = _rolar_dados(qtd, faces, mod, "soma")
        await interaction.response.send_message(
            embed=_embed_rolagem("Rolagem livre", interaction.user, qtd, faces, mod, "soma", dados, final)
        )
        return

    view = _RolarView(interaction.user.id)
    await interaction.response.send_message(embed=view.embed(), view=view, ephemeral=True)
    
# ============================================================
# ====== /painel e /staff — CÓDIGO COMPLETO (V2, abas) =======
# ============================================================
import asyncio
import discord
from discord import app_commands
from collections import Counter as _Cnt
from datetime import datetime as _dt_pn
from level_system import add_xp, xp_status, get_profile, xp_for_next

if not hasattr(discord.ui, "LayoutView"):
    raise RuntimeError("Atualize o discord.py: pip install -U discord.py (precisa da 2.6 ou mais nova)")


# ------------------------------------------------------------
# utilidades comuns
# ------------------------------------------------------------
def _pn_sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


def _pn_barra(p, t=14):
    cheio = int(max(0, min(100, p)) / 100 * t)
    return "▰" * cheio + "▱" * (t - cheio)


def _pn_num(txt, padrao=None):
    try:
        return int(str(txt).replace("+", "").replace(" ", ""))
    except Exception:
        return padrao


def _pn_dados(user):
    """Reúne os dados do jogador. Cada parte falha sozinha, sem derrubar o painel."""
    g = globals()
    d = {"id": "Não registrado", "status": "—", "hp": "—", "nivel": "—", "xp": "—", "pct": 0,
         "saldo": "—", "prof": "Nenhuma", "rep": "—", "itens": 0, "magias": []}
    try:
        col = g.get("presenca_col")
        r = col.find_one({"user_id": user.id}) if col is not None else None
        if r:
            d["id"] = f"#{r['player_id']:04d}"
            d["status"] = "🔴 OFFLINE" if r.get("status") == "OFFLINE" else "🟢 ONLINE"
    except Exception:
        pass
    try:
        v = vida.find_one({"_id": str(user.id)})
        if v and "hp_total" in v:
            d["hp"] = f"{v.get('hp_atual', 0)}/{v['hp_total']}"
    except Exception:
        pass
    try:
        s = xp_status(user)
        d["nivel"], d["xp"], d["pct"] = s["nivel"], f"{s['xp']}/{s['xp_para_proximo']}", s["percent"]
    except Exception:
        pass
    try:
        d["saldo"] = checar_saldo(user)
    except Exception:
        pass
    try:
        a = pegar_profissao_ativa(user)
        if a:
            d["prof"] = f"{PROFISSOES.get(a, a)} · nível {pegar_nivel(user, a)}"
    except Exception:
        pass
    try:
        if "_rep_total" in g:
            t = g["_rep_total"](get_profile(user))
            d["rep"] = f"{g['TITULOS_REP'][g['_titulo_rep'](t)][1]} ({t})"
    except Exception:
        pass
    try:
        d["itens"] = len(pegar_inventario(user))
    except Exception:
        pass
    try:
        d["magias"] = list(pegar_habilidades_usuario_sync(user))
    except Exception:
        pass
    return d


def _pn_itens(user):
    inv = pegar_inventario(user)
    if isinstance(inv, dict):
        return dict(inv)
    return dict(_Cnt(inv))


# ============================================================
# ======================== /painel ===========================
# ============================================================
PN_ABAS = [
    ("perfil", "Perfil", "🧬"), ("economia", "Economia", "💰"), ("magia", "Magia", "📖"),
    ("atividades", "Atividades", "⚒️"), ("social", "Social", "🎭"),
]

PN_NPCS = [("Mercador Sombrio", "mercador"), ("Guarda da Cidade", "guarda"),
           ("Velho Misterioso", "velho"), ("Taverneiro", "taverneiro"), ("VerdenBot", "teste")]


async def _pn_call(i, cmd, *args):
    """Executa um comando real do bot a partir de um botão."""
    c = bot.tree.get_command(cmd)
    if c is None:
        if not i.response.is_done():
            await i.response.send_message(f"⚠️ `/{cmd}` não está instalado neste bot.", ephemeral=True)
        return
    try:
        await c.callback(i, *args)
    except Exception as e:
        print(f"[PAINEL] /{cmd}: {e}")
        if not i.response.is_done():
            await i.response.send_message("❌ Não consegui executar essa ação agora.", ephemeral=True)


def _pn_run(cmd, *args):
    async def h(i):
        await _pn_call(i, cmd, *args)
    return h


class _PnModal(discord.ui.Modal):
    def __init__(self, titulo, campos, acao):
        super().__init__(title=titulo[:45])
        self.acao, self.inputs = acao, {}
        for chave, label, ph in campos:
            ti = discord.ui.TextInput(label=label, placeholder=ph, required=True, max_length=300)
            self.add_item(ti)
            self.inputs[chave] = ti

    async def on_submit(self, interaction: discord.Interaction):
        await self.acao(interaction, {k: t.value.strip() for k, t in self.inputs.items()})


class _PnItemSelect(discord.ui.Select):
    def __init__(self, itens, acao):
        ops = [discord.SelectOption(label=f"{n[:80]} x{q}", value=n[:100]) for n, q in list(itens.items())[:25]]
        super().__init__(placeholder="Escolha o item...", options=ops)
        self.acao = acao

    async def callback(self, interaction: discord.Interaction):
        await self.acao(interaction, self.values[0])


class _PnEscolhaView(discord.ui.View):
    def __init__(self, item):
        super().__init__(timeout=120)
        self.add_item(item)


class _PnUserSel(discord.ui.UserSelect):
    def __init__(self, texto, acao):
        super().__init__(placeholder=texto)
        self.acao = acao

    async def callback(self, interaction: discord.Interaction):
        await self.acao(interaction, self.values[0])


async def _pn_abrir_itens(i, titulo, acao):
    itens = _pn_itens(i.user)
    if not itens:
        return await i.response.send_message("🎒 Seu inventário está vazio.", ephemeral=True)
    extra = "\n-# Mostrando os 25 primeiros tipos de item." if len(itens) > 25 else ""
    await i.response.send_message(f"{titulo}{extra}", view=_PnEscolhaView(_PnItemSelect(itens, acao)), ephemeral=True)


# ---------- ações dos botões ----------
async def _h_comprar(i):
    async def go(mi, v):
        await _pn_call(mi, "comprar", v["nome"], max(1, _pn_num(v["qtd"], 1)))
    await i.response.send_modal(_PnModal("Comprar item", [
        ("nome", "Nome do item (pode ser parte)", "Ex.: Vara"), ("qtd", "Quantidade", "1")], go))


async def _h_vender(i):
    async def go(ii, nome):
        await _pn_call(ii, "vender", nome)
    await _pn_abrir_itens(i, "💰 **Qual item você quer vender à loja?**", go)


async def _h_usar(i):
    async def go(ii, nome):
        await _pn_call(ii, "usar", nome, None)
    await _pn_abrir_itens(i, "🧪 **Qual item você quer usar?**", go)


async def _h_descartar(i):
    async def go(ii, nome):
        await _pn_call(ii, "descartar", nome, 0)
    await _pn_abrir_itens(i, "🗑️ **Qual item você quer jogar no chão?**", go)


async def _h_descartar_moeda(i):
    async def go(mi, v):
        await _pn_call(mi, "descartar", "moeda", _pn_num(v["q"], 0))
    await i.response.send_modal(_PnModal("Descartar Mønters", [("q", "Quantos Mønters?", "Ex.: 50")], go))


async def _h_pagar(i):
    async def escolhido(ii, alvo):
        async def go(mi, v):
            await _pn_call(mi, "pagamento", alvo, _pn_num(v["q"], 0))
        await ii.response.send_modal(_PnModal(f"Pagar {alvo.display_name}", [("q", "Quantos Mønters?", "Ex.: 100")], go))
    await i.response.send_message("💸 **Para quem você quer pagar?**",
                                  view=_PnEscolhaView(_PnUserSel("Escolha o jogador...", escolhido)), ephemeral=True)


class _PnOfertaView(discord.ui.View):
    def __init__(self, user):
        super().__init__(timeout=180)
        self.dest = None
        self.item = None
        v = self

        async def pick_user(ii, alvo):
            v.dest = alvo
            await ii.response.defer()

        async def pick_item(ii, nome):
            v.item = nome
            await ii.response.defer()

        self.add_item(_PnUserSel("1) Para quem?", pick_user))
        self.add_item(_PnItemSelect(_pn_itens(user), pick_item))

    @discord.ui.button(label="Definir preço e enviar", emoji="📤", style=discord.ButtonStyle.success, row=2)
    async def enviar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.dest or not self.item:
            return await interaction.response.send_message("Escolha o jogador **e** o item primeiro.", ephemeral=True)

        async def go(mi, v):
            await _pn_call(mi, "venderitem", self.dest, self.item, max(0, _pn_num(v["q"], 0)))
        await interaction.response.send_modal(_PnModal("Preço da oferta", [("q", "Preço em Mønters (0 = doação)", "0")], go))


async def _h_oferta(i):
    if not _pn_itens(i.user):
        return await i.response.send_message("🎒 Seu inventário está vazio.", ephemeral=True)
    await i.response.send_message("📤 **Oferecer um item a outro jogador**\nEscolha o jogador e o item.",
                                  view=_PnOfertaView(i.user), ephemeral=True)


class _PnNpcSel(discord.ui.Select):
    def __init__(self):
        super().__init__(placeholder="Escolha com quem falar...",
                         options=[discord.SelectOption(label=n, value=v) for n, v in PN_NPCS])

    async def callback(self, ii: discord.Interaction):
        npc = self.values[0]

        async def go(mi, v):
            await _pn_call(mi, "interagir", npc, v["m"])
        await ii.response.send_modal(_PnModal("Falar com o NPC", [("m", "O que seu personagem diz?", "Escreva a fala")], go))


async def _h_npc(i):
    await i.response.send_message("🗣️ **Com quem você quer falar?**", view=_PnEscolhaView(_PnNpcSel()), ephemeral=True)


PN_BOTOES = {
    "perfil": [
        [("HP", "❤️", _pn_run("hp")), ("Nível", "⭐", _pn_run("level")), ("Reputação", "🎭", _pn_run("reputacao")),
         ("Perícias", "🎓", _pn_run("pericia")), ("Profissão", "🧰", _pn_run("profissao"))],
        [("Meu ID", "🆔", _pn_run("id")), ("Ficar OFF", "📴", _pn_run("off"))],
    ],
    "economia": [
        [("Saldo", "💰", _pn_run("saldo")), ("Inventário", "🎒", _pn_run("inventario")), ("Loja", "🛒", _pn_run("loja")),
         ("Top Nível", "🏆", _pn_run("top", "level")), ("Top Dinheiro", "💎", _pn_run("top", "dinheiro"))],
        [("Comprar", "🛍️", _h_comprar), ("Vender", "💱", _h_vender),
         ("Pagar jogador", "💸", _h_pagar), ("Oferecer item", "🤝", _h_oferta)],
    ],
    "magia": [
        [("Meu Grimório", "📖", _pn_run("meugrimorio")), ("Comprar Magia", "🔮", _pn_run("comprargrimorio")),
         ("Ver Grimório", "📚", _pn_run("grimorio"))],
    ],
    "atividades": [
        [("Procurar", "🔍", _pn_run("procurar")), ("Pescar", "🎣", _pn_run("pescar")), ("Minerar", "⛏️", _pn_run("minerar")),
         ("Criar", "🛠️", _pn_run("criar")), ("Usar item", "🧪", _h_usar)],
        [("Descartar item", "🗑️", _h_descartar), ("Descartar Mønters", "🪙", _h_descartar_moeda)],
    ],
    "social": [
        [("Rolar Dados", "🎲", _pn_run("rolar")), ("Players", "👥", _pn_run("players")), ("Falar com NPC", "🗣️", _h_npc)],
    ],
}


def _pn_conteudo(aba, user, d):
    if aba == "perfil":
        return (
            f"**🆔 ID** {d['id']}  ·  {d['status']}\n"
            f"**❤️ Vida** {d['hp']}\n"
            f"**⭐ Nível** {d['nivel']}  ·  {d['xp']} XP\n`{_pn_barra(d['pct'])}`\n"
            f"**🧰 Profissão** {d['prof']}\n"
            f"**🎭 Reputação** {d['rep']}"
        )
    if aba == "economia":
        return f"## 💰 {d['saldo']} Mønters\n🎒 **{d['itens']}** itens no inventário"
    if aba == "magia":
        if d["magias"]:
            return f"**{len(d['magias'])}** habilidades aprendidas:\n" + "\n".join(f"• {m}" for m in d["magias"][:15])
        return "Você ainda não aprendeu nenhuma habilidade mágica."
    if aba == "atividades":
        return "Escolha uma atividade. Pescar e minerar exigem a profissão e o canal certos."
    return "Role dados, veja quem está online, converse com NPCs ou tente a sorte roubando alguém."


class _PnAba(discord.ui.Button):
    def __init__(self, chave, nome, emoji, atual):
        super().__init__(label=nome, emoji=emoji,
                         style=discord.ButtonStyle.primary if atual else discord.ButtonStyle.secondary)
        self.chave = chave

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.edit_message(view=_PnLayout(interaction.user, self.chave))


class _PnAcao(discord.ui.Button):
    def __init__(self, nome, emoji, handler):
        super().__init__(label=nome, emoji=emoji, style=discord.ButtonStyle.secondary)
        self.handler = handler

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.handler(interaction)
        except Exception as e:
            print(f"[PAINEL] Erro: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


class _PnRoubarSelect(discord.ui.UserSelect):
    def __init__(self):
        super().__init__(placeholder="🗡️ Roubar alguém: escolha o jogador...")

    async def callback(self, interaction: discord.Interaction):
        await _pn_call(interaction, "roubar", self.values[0])


class _PnLayout(discord.ui.LayoutView):
    def __init__(self, user, aba="perfil"):
        super().__init__(timeout=600)
        self.user_id = user.id
        d = _pn_dados(user)
        nome_aba = next(n for k, n, _ in PN_ABAS if k == aba)
        emoji_aba = next(e for k, _, e in PN_ABAS if k == aba)

        c = discord.ui.Container(accent_colour=discord.Colour(0x6C3483))
        c.add_item(discord.ui.Section(
            discord.ui.TextDisplay(f"# {user.display_name}\n-# VERDEN AF · {emoji_aba} {nome_aba}"),
            accessory=discord.ui.Thumbnail(user.display_avatar.url),
        ))

        nav = discord.ui.ActionRow()
        for k, n, e in PN_ABAS:
            nav.add_item(_PnAba(k, n, e, k == aba))
        c.add_item(nav)
        c.add_item(_pn_sep())
        c.add_item(discord.ui.TextDisplay(_pn_conteudo(aba, user, d)))
        c.add_item(_pn_sep())

        for fileira in PN_BOTOES[aba]:
            row = discord.ui.ActionRow()
            for nome, emoji, handler in fileira:
                row.add_item(_PnAcao(nome, emoji, handler))
            c.add_item(row)

        if aba == "social":
            row = discord.ui.ActionRow()
            row.add_item(_PnRoubarSelect())
            c.add_item(row)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · clique na aba atual para atualizar os dados"))
        self.add_item(c)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esse painel não é seu. Use `/painel`.", ephemeral=True)
            return False
        return True


@bot.tree.command(name="painel", description="Abre o seu painel de jogador.")
async def painel(interaction: discord.Interaction):
    await interaction.response.send_message(view=_PnLayout(interaction.user), ephemeral=True)


# ============================================================
# ========================== /staff ==========================
# ============================================================
STAFF_ROLE_IDS = set()   # IDs de cargos de moderador que também podem usar o painel


def _eh_staff(user) -> bool:
    p = getattr(user, "guild_permissions", None)
    if p and p.administrator:
        return True
    return any(r.id in STAFF_ROLE_IDS for r in getattr(user, "roles", []))


async def _st_err(i, msg):
    await i.response.send_message(f"❌ {msg}", ephemeral=True)


async def _a_xp_add(i, alvo, v):
    q = _pn_num(v["q"])
    if not q or q <= 0:
        return await _st_err(i, "Digite um número maior que zero.")
    r = add_xp(alvo, q, reason=f"XP dado por staff {i.user.id}")
    st = xp_status(alvo)
    await i.response.send_message(f"✨ {alvo.mention} recebeu **{q} XP**. Nível **{st['nivel']}** · {st['xp']}/{st['xp_para_proximo']}.")
    if r["leveled_up"]:
        await i.channel.send(f"🎉 **LEVEL UP!** {alvo.mention} subiu para o **nível {r['nivel_after']}**!")


async def _a_xp_rem(i, alvo, v):
    q = _pn_num(v["q"])
    if not q or q <= 0:
        return await _st_err(i, "Digite um número maior que zero.")
    p = get_profile(alvo)
    xp, nivel = p["xp"] - q, p["nivel"]
    while xp < 0 and nivel > 1:
        nivel -= 1
        xp += xp_for_next(nivel)
    xp = max(xp, 0)
    usuarios.update_one({"discord_id": alvo.id}, {"$set": {"xp": xp, "nivel": nivel}})
    await i.response.send_message(f"📉 {alvo.mention} perdeu **{q} XP**. Agora: **{xp} XP**, nível **{nivel}**.")


async def _mexer_hp(i, alvo, v, sinal):
    q = _pn_num(v["q"])
    if not q or q <= 0:
        return await _st_err(i, "Digite um número maior que zero.")
    d = vida.find_one({"_id": str(alvo.id)})
    if not d:
        return await _st_err(i, f"{alvo.display_name} ainda não tem HP registrado (precisa usar `/hp`).")
    atual, total = d.get("hp_atual", 0), d.get("hp_total", 0)
    novo = max(0, atual - q) if sinal < 0 else min(total, atual + q)
    vida.update_one({"_id": str(alvo.id)}, {"$set": {"hp_atual": novo}})
    if sinal < 0:
        txt = f"💥 {alvo.mention} tomou **{q}** de dano. HP: **{novo}/{total}**" + (" ☠️ **morto!**" if novo == 0 else "")
    else:
        txt = f"💖 {alvo.mention} recuperou HP. Agora: **{novo}/{total}**"
    await i.response.send_message(txt)


async def _a_hp_add(i, alvo, v):
    await _mexer_hp(i, alvo, v, +1)


async def _a_hp_rem(i, alvo, v):
    await _mexer_hp(i, alvo, v, -1)


async def _a_money_add(i, alvo, v):
    q = _pn_num(v["q"])
    if not q or q <= 0:
        return await _st_err(i, "Digite um número maior que zero.")
    alterar_saldo(alvo, q)
    await i.response.send_message(f"💰 {alvo.mention} recebeu **{q} Mønters**. Saldo: **{checar_saldo(alvo)}**.")


async def _a_money_rem(i, alvo, v):
    q = _pn_num(v["q"])
    if not q or q <= 0:
        return await _st_err(i, "Digite um número maior que zero.")
    q = min(q, checar_saldo(alvo))
    alterar_saldo(alvo, -q)
    await i.response.send_message(f"💸 {alvo.mention} perdeu **{q} Mønters**. Saldo: **{checar_saldo(alvo)}**.")


async def _a_rep(i, alvo, v):
    q = _pn_num(v["q"])
    if not q:
        return await _st_err(i, "Digite um número (positivo soma, negativo subtrai).")
    get_profile(alvo)
    usuarios.update_one({"discord_id": alvo.id}, {"$inc": {"rep_bonus": q}})
    txt = f"🎭 Reputação de {alvo.mention} ajustada em **{q:+d}**."
    if v.get("motivo"):
        txt += f"\n📝 {v['motivo']}"
    await i.response.send_message(txt)


async def _forcar(i, alvo, ficar_off):
    col = globals().get("presenca_col")
    if col is None:
        return await _st_err(i, "O sistema de presença (`/id` e `/off`) não foi instalado.")
    d = col.find_one({"user_id": alvo.id})
    if not d:
        return await _st_err(i, f"{alvo.display_name} não registrou um ID.")
    off = globals().get("offline_ids")
    if ficar_off:
        col.update_one({"user_id": alvo.id}, {"$set": {"status": "OFFLINE", "offline_since": _dt_pn.utcnow()}})
        if off is not None:
            off.add(alvo.id)
        await i.response.send_message(f"📴 **PLAYER #{d['player_id']:04d}** foi colocado em **OFFLINE** pela staff.")
    else:
        col.update_one({"user_id": alvo.id}, {"$set": {"status": "ONLINE", "offline_since": None}})
        if off is not None:
            off.discard(alvo.id)
        await i.response.send_message(f"📶 **PLAYER #{d['player_id']:04d}** foi colocado em **ONLINE** pela staff.")


async def _a_off(i, alvo, v):
    await _forcar(i, alvo, True)


async def _a_on(i, alvo, v):
    await _forcar(i, alvo, False)


async def _a_npc_criar(i, alvo, v):
    hp = _pn_num(v["hp"])
    if not hp or hp <= 0:
        return await _st_err(i, "HP precisa ser maior que zero.")
    if buscar_npc(v["nome"]):
        return await _st_err(i, "Já existe um NPC com esse nome.")
    criar_npc(v["nome"], hp)
    await i.response.send_message(f"🐉 **{v['nome']}** surgiu com **{hp} HP**.")


async def _a_npc_status(i, alvo, v):
    npc = buscar_npc(v["nome"])
    if not npc:
        return await _st_err(i, "NPC não encontrado.")
    pct = int(npc["hp_atual"] / npc["hp_total"] * 100)
    barra = "█" * (pct // 10) + "░" * (10 - pct // 10)
    await i.response.send_message(f"👹 **{npc['nome']}**\n❤️ HP: **{npc['hp_atual']}/{npc['hp_total']}**\n`{barra}` **{pct}%**")


async def _a_npc_dano(i, alvo, v):
    q, npc = _pn_num(v["q"]), buscar_npc(v["nome"])
    if not npc:
        return await _st_err(i, "NPC não encontrado.")
    if not q or q <= 0:
        return await _st_err(i, "Valor inválido.")
    novo = npc["hp_atual"] - q
    atualizar_hp_npc(npc["_id"], novo)
    if novo <= 0:
        await i.response.send_message(f"☠️ **{npc['nome']}** foi derrotado!")
    else:
        await i.response.send_message(f"💥 **{npc['nome']}** recebeu **{q}** de dano.\n❤️ HP: **{novo}/{npc['hp_total']}**")


async def _a_npc_cura(i, alvo, v):
    q, npc = _pn_num(v["q"]), buscar_npc(v["nome"])
    if not npc:
        return await _st_err(i, "NPC não encontrado.")
    if not q or q <= 0:
        return await _st_err(i, "Valor inválido.")
    novo = min(npc["hp_atual"] + q, npc["hp_total"])
    atualizar_hp_npc(npc["_id"], novo)
    await i.response.send_message(f"✨ **{npc['nome']}** recuperou HP.\n❤️ HP: **{novo}/{npc['hp_total']}**")


async def _a_npc_del(i, alvo, v):
    npc = buscar_npc(v["nome"])
    if not npc:
        return await _st_err(i, "NPC não encontrado.")
    npcs.delete_one({"_id": npc["_id"]})
    await i.response.send_message(f"🗑️ NPC **{npc['nome']}** removido.", ephemeral=True)


async def _a_missoes_gerar(i, alvo, v):
    await i.response.defer(ephemeral=True)
    await gerar_missoes()
    await i.followup.send("✅ Novas missões publicadas no mural.", ephemeral=True)


async def _a_missao_fim(i, alvo, v):
    mid = _pn_num(v["id"])
    m = missoes_ativas.get(mid)
    if not m:
        return await _st_err(i, "Missão não encontrada (o registro some quando o bot reinicia).")
    if m["status"] == "encerrada":
        return await _st_err(i, "Essa missão já foi encerrada.")
    try:
        msg = await bot.get_channel(CANAL_MISSOES_ID).fetch_message(m["mensagem_id"])
        m["status"] = "encerrada"
        await msg.edit(content=formatar_missao_encerrada(m))
    except Exception as e:
        return await _st_err(i, f"Não consegui editar a mensagem: {e}")
    await i.response.send_message(f"✅ Missão **#{mid}** encerrada.", ephemeral=True)


async def _a_say(i, alvo, v):
    await i.response.send_message("🗣️ Mensagem enviada.", ephemeral=True)
    await i.channel.send(v["texto"], allowed_mentions=discord.AllowedMentions(everyone=False))


async def _a_manter(i, alvo, v):
    await i.response.defer(ephemeral=True)
    n = 0
    for cid in CANAIS_MANTER_VIVOS:
        canal = bot.get_channel(cid)
        if canal:
            try:
                await canal.send("| mensagem automática para evitar inatividade.")
                n += 1
                await asyncio.sleep(1)
            except Exception as e:
                print(f"[STAFF] Canal {cid}: {e}")
    await i.followup.send(f"✅ Mensagens enviadas em {n} canais.", ephemeral=True)


class _StaffModal(discord.ui.Modal):
    def __init__(self, titulo, campos, acao):
        super().__init__(title=titulo[:45])
        self.acao = acao
        self.inputs = {}
        for chave, label, ph, longo, obrig in campos:
            ti = discord.ui.TextInput(
                label=label, placeholder=ph, required=obrig,
                style=discord.TextStyle.paragraph if longo else discord.TextStyle.short,
                max_length=1900 if longo else 100)
            self.add_item(ti)
            self.inputs[chave] = ti

    async def on_submit(self, interaction: discord.Interaction):
        if not _eh_staff(interaction.user):
            return await _st_err(interaction, "Sem permissão.")
        try:
            await self.acao(interaction, {k: t.value.strip() for k, t in self.inputs.items()})
        except Exception as e:
            print(f"[STAFF] Erro: {e}")
            if not interaction.response.is_done():
                await _st_err(interaction, "Erro ao executar a ação.")


_QTD = [("q", "Quantidade", "Ex.: 50", False, True)]
_NOME = [("nome", "Nome do NPC", "Ex.: Dragão Vermelho", False, True)]

# (rótulo, emoji, ação, precisa de alvo, título do modal, campos)
ST_ABAS = [
    ("jogador", "Jogador", "👤", [
        ("+ XP", "✨", _a_xp_add, True, "Dar XP", _QTD),
        ("− XP", "📉", _a_xp_rem, True, "Remover XP", _QTD),
        ("+ HP", "💖", _a_hp_add, True, "Curar HP", _QTD),
        ("− HP", "💥", _a_hp_rem, True, "Causar dano", _QTD),
        ("+ Mønters", "💰", _a_money_add, True, "Dar Mønters", _QTD),
        ("− Mønters", "💸", _a_money_rem, True, "Remover Mønters", _QTD),
        ("Reputação", "🎭", _a_rep, True, "Ajustar reputação",
         [("q", "Valor (+ ou −)", "Ex.: -5", False, True), ("motivo", "Motivo (opcional)", "", False, False)]),
        ("Forçar OFF", "📴", _a_off, True, None, None),
        ("Forçar ON", "📶", _a_on, True, None, None),
    ]),
    ("npcs", "NPCs", "🐉", [
        ("Criar", "🐉", _a_npc_criar, False, "Criar NPC / Boss",
         [("nome", "Nome", "Ex.: Dragão Vermelho", False, True), ("hp", "HP total", "Ex.: 500", False, True)]),
        ("Status", "👹", _a_npc_status, False, "Status do NPC", _NOME),
        ("Dano", "⚔️", _a_npc_dano, False, "Dano no NPC", _NOME + _QTD),
        ("Curar", "✨", _a_npc_cura, False, "Curar NPC", _NOME + _QTD),
        ("Deletar", "🗑️", _a_npc_del, False, "Deletar NPC", _NOME),
    ]),
    ("servidor", "Servidor", "🛠️", [
        ("Gerar missões", "📜", _a_missoes_gerar, False, None, None),
        ("Encerrar missão", "⚫", _a_missao_fim, False, "Encerrar missão", [("id", "ID da missão", "Ex.: 4", False, True)]),
        ("Falar como bot", "🗣️", _a_say, False, "Falar como o bot",
         [("texto", "Mensagem", "O bot envia isso neste canal", True, True)]),
        ("Manter canais", "🔔", _a_manter, False, None, None),
    ]),
]


class _StAba(discord.ui.Button):
    def __init__(self, owner_id, chave, nome, emoji, atual, alvo):
        super().__init__(label=nome, emoji=emoji,
                         style=discord.ButtonStyle.danger if atual else discord.ButtonStyle.secondary)
        self.owner_id, self.chave, self.alvo = owner_id, chave, alvo

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.edit_message(view=_StLayout(self.owner_id, self.chave, self.alvo))


class _StSelect(discord.ui.UserSelect):
    def __init__(self, owner_id, aba, alvo):
        kw = {"default_values": [alvo]} if alvo else {}
        super().__init__(placeholder="👤 Escolha o jogador alvo...", **kw)
        self.owner_id, self.aba = owner_id, aba

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.edit_message(view=_StLayout(self.owner_id, self.aba, self.values[0]))


class _StAcao(discord.ui.Button):
    def __init__(self, alvo, rotulo, emoji, acao, precisa, titulo, campos):
        super().__init__(label=rotulo, emoji=emoji,
                         style=discord.ButtonStyle.primary if precisa else discord.ButtonStyle.secondary)
        self.alvo, self.acao, self.precisa, self.titulo, self.campos = alvo, acao, precisa, titulo, campos

    async def callback(self, interaction: discord.Interaction):
        if self.precisa and self.alvo is None:
            return await _st_err(interaction, "Escolha primeiro um jogador no seletor.")
        if self.campos:
            async def _go(i, v):
                await self.acao(i, self.alvo, v)
            return await interaction.response.send_modal(_StaffModal(self.titulo, self.campos, _go))
        try:
            await self.acao(interaction, self.alvo, {})
        except Exception as e:
            print(f"[STAFF] Erro: {e}")
            if not interaction.response.is_done():
                await _st_err(interaction, "Erro ao executar a ação.")


class _StLayout(discord.ui.LayoutView):
    def __init__(self, user_id, aba="jogador", alvo=None):
        super().__init__(timeout=900)
        self.user_id = user_id
        nome_aba = next(n for k, n, _, _ in ST_ABAS if k == aba)

        c = discord.ui.Container(accent_colour=discord.Colour(0xC0392B))
        c.add_item(discord.ui.TextDisplay(f"# 🛡️ Painel Staff\n-# VERDEN AF · {nome_aba}"))

        nav = discord.ui.ActionRow()
        for k, n, e, _ in ST_ABAS:
            nav.add_item(_StAba(user_id, k, n, e, k == aba, alvo))
        c.add_item(nav)
        c.add_item(_pn_sep())

        if aba == "jogador":
            if alvo:
                d = _pn_dados(alvo)
                c.add_item(discord.ui.Section(
                    discord.ui.TextDisplay(
                        f"## {alvo.display_name}\n"
                        f"🆔 {d['id']} · {d['status']}\n"
                        f"❤️ {d['hp']}  ·  ⭐ nível {d['nivel']} ({d['xp']} XP)\n"
                        f"💰 {d['saldo']} Mønters  ·  🎭 {d['rep']}"),
                    accessory=discord.ui.Thumbnail(alvo.display_avatar.url)))
            else:
                c.add_item(discord.ui.TextDisplay("Escolha um jogador abaixo para ver os dados e agir sobre ele."))
            row = discord.ui.ActionRow()
            row.add_item(_StSelect(user_id, aba, alvo))
            c.add_item(row)
            c.add_item(_pn_sep())
        elif aba == "npcs":
            c.add_item(discord.ui.TextDisplay("Cada botão pede o nome do NPC/Boss em uma janela."))
            c.add_item(_pn_sep())
        else:
            c.add_item(discord.ui.TextDisplay("Missões do mural e utilidades do servidor."))
            c.add_item(_pn_sep())

        acoes = next(a for k, _, _, a in ST_ABAS if k == aba)
        botoes = [_StAcao(alvo, *a) for a in acoes]
        for i in range(0, len(botoes), 5):
            row = discord.ui.ActionRow()
            for b in botoes[i:i + 5]:
                row.add_item(b)
            c.add_item(row)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · clique na aba atual para atualizar · resultados saem neste canal"))
        self.add_item(c)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id or not _eh_staff(interaction.user):
            await _st_err(interaction, "Esse painel é da staff. Use `/staff` se você tiver permissão.")
            return False
        return True


@bot.tree.command(name="staff", description="Abre o painel de administração da staff.")
@app_commands.default_permissions(administrator=True)
@app_commands.guild_only()
async def staff_cmd(interaction: discord.Interaction):
    if not _eh_staff(interaction.user):
        return await _st_err(interaction, "Você não tem permissão para usar o painel da staff.")
    await interaction.response.send_message(view=_StLayout(interaction.user.id), ephemeral=True)
    







# ========== INICIAR BOT ==========



@bot.event
async def on_ready():
    await bot.change_presence(
        status=discord.Status.online,
        activity=discord.Game(name="Verden AF | /painel")
    )

    print("========== TESTE DE ACESSO AO SERVIDOR ==========")
    print(f"Bot: {bot.user}")
    print(f"ID do bot: {bot.user.id}")
    print(f"Servidores na memória: {len(bot.guilds)}")

    servidor_id = 1220826115296202875

    try:
        servidor = await bot.fetch_guild(servidor_id)

        print("RESULTADO: ACESSO CONFIRMADO!")
        print(f"Nome do servidor: {servidor.name}")
        print(f"ID: {servidor.id}")

    except discord.NotFound:
        print("RESULTADO: SERVIDOR NÃO ENCONTRADO (404).")

    except discord.Forbidden:
        print("RESULTADO: ACESSO NEGADO (403).")

    except Exception as erro:
        print(f"RESULTADO: ERRO {type(erro).__name__}: {erro}")

    print("=================================================")

    if not dar_xp_atividade.is_running():
        dar_xp_atividade.start()

    if not hasattr(bot, "limpeza_task") or bot.limpeza_task.done():
        bot.limpeza_task = asyncio.create_task(limpar_canal_loop())



        # ========== EXECUTAR VERDENBOT ==========
if __name__ == "__main__":
    token = os.getenv("BOT_TOKEN")

    if not token:
        raise RuntimeError("ERRO: BOT_TOKEN não encontrado no arquivo .env!")

    print("--- INICIANDO VERDENBOT ---")
    print("🌐 Conectando aos servidores do Discord...")

    bot.run(token)