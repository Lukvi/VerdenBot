import random
import discord
from discord import app_commands, Embed, Interaction
from discord.ext import commands
from discord.ui import View, Button, Modal, TextInput

from database import (
    bancodedados, 
    usuarios, 
    inventarios_magia, 
    habilidades_disponiveis,
    adicionar_item_inventario
)

# -------------------------------------------------------------------
# 1. PERSISTÊNCIA NO MONGODB (ORIENTADA A PERSONAGEM)
# -------------------------------------------------------------------

pontos_alma_col = bancodedados["pontos_alma_personagens"]
regras_col = bancodedados["regras_rito"]
participantes_col = bancodedados["participantes_rito"]

def normalizar_nome(nome: str) -> str:
    return nome.strip()

def pegar_pontos_alma(usuario_id: int, nome_personagem: str) -> int:
    nome = normalizar_nome(nome_personagem)
    doc = pontos_alma_col.find_one({"discord_id": usuario_id, "nome_personagem": {"$regex": f"^{nome}$", "$options": "i"}})
    if doc:
        return doc.get("pontos", 0)
    return 0

def alterar_pontos_alma(usuario_id: int, nome_personagem: str, quantidade: int) -> int:
    nome = normalizar_nome(nome_personagem)
    atual = pegar_pontos_alma(usuario_id, nome)
    novo_saldo = max(0, atual + quantidade)
    
    pontos_alma_col.update_one(
        {"discord_id": usuario_id, "nome_personagem": nome},
        {"$set": {"pontos": novo_saldo}},
        upsert=True
    )
    return novo_saldo

def obter_regras_adicionadas() -> list:
    regras = regras_col.find({})
    return [r["texto"] for r in regras]

def adicionar_nova_regra(texto: str, autor_nome: str):
    regras_col.insert_one({"texto": texto, "autor": autor_nome})

# --- CRUD DE PERSONAGENS NO MONGODB ---

def obter_participantes() -> list:
    return list(participantes_col.find({}))

def obter_personagens_do_usuario(usuario_id: int) -> list:
    return list(participantes_col.find({"discord_id": usuario_id}))

def adicionar_participante(usuario_id: int, nome_personagem: str, status: str = "Em combate") -> bool:
    nome = normalizar_nome(nome_personagem)
    doc = participantes_col.find_one({"discord_id": usuario_id, "nome": {"$regex": f"^{nome}$", "$options": "i"}})
    if doc:
        return False
    
    participantes_col.insert_one({
        "discord_id": usuario_id,
        "nome": nome,
        "status": status
    })
    alterar_pontos_alma(usuario_id, nome, 0)
    return True

def remover_participante(usuario_id: int, nome_personagem: str) -> bool:
    nome = normalizar_nome(nome_personagem)
    res = participantes_col.delete_one({"discord_id": usuario_id, "nome": {"$regex": f"^{nome}$", "$options": "i"}})
    pontos_alma_col.delete_one({"discord_id": usuario_id, "nome_personagem": {"$regex": f"^{nome}$", "$options": "i"}})
    return res.deleted_count > 0

def atualizar_participante(usuario_id: int, nome_personagem: str, novo_status: str) -> bool:
    nome = normalizar_nome(nome_personagem)
    res = participantes_col.update_one(
        {"discord_id": usuario_id, "nome": {"$regex": f"^{nome}$", "$options": "i"}},
        {"$set": {"status": novo_status}}
    )
    return res.modified_count > 0

# -------------------------------------------------------------------
# 2. AUTO-COMPLETE HELPERS
# -------------------------------------------------------------------

async def autocomplete_personagens_usuario(interaction: Interaction, current: str) -> list[app_commands.Choice[str]]:
    personagens = obter_personagens_do_usuario(interaction.user.id)
    choices = []
    for p in personagens:
        if current.lower() in p["nome"].lower():
            choices.append(app_commands.Choice(name=p["nome"], value=p["nome"]))
    return choices[:25]

async def autocomplete_todos_personagens(interaction: Interaction, current: str) -> list[app_commands.Choice[str]]:
    personagens = obter_participantes()
    choices = []
    for p in personagens:
        if current.lower() in p["nome"].lower():
            choices.append(app_commands.Choice(name=p["nome"], value=p["nome"]))
    return choices[:25]

# -------------------------------------------------------------------
# 3. MODAL DE DECRETO
# -------------------------------------------------------------------

class DecretoModal(Modal, title="📜 Promulgar Novo Decreto"):
    def __init__(self, nome_personagem: str):
        super().__init__()
        self.nome_personagem = nome_personagem

    texto_regra = TextInput(
        label="Escreva a nova regra do Rito de Morke",
        style=discord.TextStyle.paragraph,
        placeholder="Ex: É proibido o uso de magias de fogo durante a noite nas ruínas...",
        required=True,
        max_length=300
    )

    async def on_submit(self, interaction: Interaction):
        regra_digitada = self.texto_regra.value
        autor = f"{self.nome_personagem} ({interaction.user.display_name})"
        
        adicionar_nova_regra(regra_digitada, autor)

        embed = Embed(
            title="🩸 NOVO DECRETO PROMULGADO!",
            description=(
                f" O personagem **{self.nome_personagem}** ({interaction.user.mention}) sacrificou **100 Pontos de Alma** e gravou uma nova lei permanente no Submundo:\n\n"
                f"> *\"{regra_digitada}\"*"
            ),
            color=0x8b0000
        )
        embed.set_footer(text="Esta regra agora faz parte dos Dogmas oficiais do Rito.")

        await interaction.response.send_message(embed=embed)

# -------------------------------------------------------------------
# 4. MÓDULO DO COG (GRUPO ÚNICO: /rito)
# -------------------------------------------------------------------

class RitoDeMorke(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    rito_grupo = app_commands.Group(name="rito", description="🩸 Sistema Completo do Rito de Morke.")

    # --- GERENCIAMENTO DE PERSONAGENS ---

    @rito_grupo.command(name="adicionar", description="➕ Inscreve um novo personagem no Rito de Morke.")
    @app_commands.describe(nome_personagem="Nome do Personagem", usuario="Dono do personagem (opcional)", status="Status inicial")
    async def rito_adicionar(self, interaction: Interaction, nome_personagem: str, usuario: discord.User = None, status: str = "Em combate"):
        target_user = usuario or interaction.user
        sucesso = adicionar_participante(target_user.id, nome_personagem, status)
        
        if sucesso:
            await interaction.response.send_message(f"🩸 O personagem **{nome_personagem}** (Pertencente a {target_user.mention}) foi inscrito no Rito de Morke como `{status}`!")
        else:
            await interaction.response.send_message(f"⚠️ O personagem **{nome_personagem}** já está registrado para {target_user.mention}.", ephemeral=True)

    @rito_grupo.command(name="remover", description="❌ Remove um personagem do Rito.")
    @app_commands.describe(nome_personagem="Nome do personagem a remover", usuario="Dono do personagem (opcional)")
    @app_commands.autocomplete(nome_personagem=autocomplete_todos_personagens)
    async def rito_remover(self, interaction: Interaction, nome_personagem: str, usuario: discord.User = None):
        target_user = usuario or interaction.user
        sucesso = remover_participante(target_user.id, nome_personagem)
        if sucesso:
            await interaction.response.send_message(f"💀 O personagem **{nome_personagem}** foi removido dos registros do Rito.")
        else:
            await interaction.response.send_message(f"⚠️ Não foi possível encontrar o personagem **{nome_personagem}** associado a esse usuário.", ephemeral=True)

    @rito_grupo.command(name="status", description="📝 Altera o status de combate de um personagem.")
    @app_commands.describe(nome_personagem="Nome do personagem", novo_status="Ex: Em combate, Ferido, Morto, Executado", usuario="Dono do personagem (opcional)")
    @app_commands.autocomplete(nome_personagem=autocomplete_todos_personagens)
    async def rito_status(self, interaction: Interaction, nome_personagem: str, novo_status: str, usuario: discord.User = None):
        target_user = usuario or interaction.user
        sucesso = atualizar_participante(target_user.id, nome_personagem, novo_status)
        if sucesso:
            await interaction.response.send_message(f"⚙️ O status do personagem **{nome_personagem}** foi atualizado para `{novo_status}`!")
        else:
            await interaction.response.send_message(f"⚠️ Personagem não encontrado ou nenhuma alteração realizada.", ephemeral=True)

    @rito_grupo.command(name="listar", description="💀 Lista todos os personagens participantes e seus status no Rito.")
    async def rito_listar(self, interaction: Interaction):
        participantes = obter_participantes()

        embed = Embed(
            title="💀 PARTICIPANTES DO RITO DE MORKE",
            description="Personagens arremessados nas ruínas do Submundo disputando o retorno:",
            color=0x8b0000
        )

        if not participantes:
            embed.description = "_Nenhum personagem inscrito no banco de dados ainda._\nUse `/rito adicionar` para registrar um."
            await interaction.response.send_message(embed=embed)
            return

        for p in participantes:
            pts = pegar_pontos_alma(p["discord_id"], p["nome"])
            
            alerta = ""
            if pts >= 80:
                alerta = " 🌌 *(Marcado no Céu!)*"
            elif pts >= 50:
                alerta = " ✨ *(Brilho Intenso - 100m)*"

            status = p.get("status", "Em combate")
            nome = p.get("nome", "Desconhecido")

            embed.add_field(
                name=f"🗡️ {nome} (<@{p['discord_id']}>)",
                value=f"• **Pontos de Alma:** `{pts}`{alerta}\n• **Status:** {status}",
                inline=False
            )

        await interaction.response.send_message(embed=embed)

    # --- CONSULTA & ECONOMIA ---

    @rito_grupo.command(name="saldo", description="🩸 Consulta a quantidade de Pontos de Alma de um personagem.")
    @app_commands.describe(nome_personagem="Nome do Personagem")
    @app_commands.autocomplete(nome_personagem=autocomplete_todos_personagens)
    async def rito_saldo(self, interaction: Interaction, nome_personagem: str):
        doc = participantes_col.find_one({"nome": {"$regex": f"^{normalizar_nome(nome_personagem)}$", "$options": "i"}})
        if not doc:
            await interaction.response.send_message(f"❌ Personagem **{nome_personagem}** não encontrado.", ephemeral=True)
            return

        dono_id = doc["discord_id"]
        pts = pegar_pontos_alma(dono_id, nome_personagem)

        status_maldicao = "Nenhum efeito ativo."
        if pts >= 80:
            status_maldicao = "🌌 **Marcado no Céu!** (Posição projetada na zona)"
        elif pts >= 50:
            status_maldicao = "✨ **Brilho Intenso!** (Revelado num raio de 100m)"

        embed = Embed(
            title="🩸 BALANÇO DE ALMAS DO PERSONAGEM",
            description=f"Personagem: **{doc['nome']}**\nJogador: <@{dono_id}>",
            color=0x8b0000
        )
        embed.add_field(name="Pontos de Alma Acumulados", value=f"`{pts} Pts`", inline=True)
        embed.add_field(name="Status de Combate", value=f"`{doc.get('status', 'Desconhecido')}`", inline=True)
        embed.add_field(name="Maldição da Abundância", value=status_maldicao, inline=False)

        await interaction.response.send_message(embed=embed)

    @rito_grupo.command(name="loja", description="🏬 Abre o Monólito de Trocas para um personagem específico.")
    @app_commands.describe(personagem="Escolha qual dos seus personagens usará a loja")
    @app_commands.autocomplete(personagem=autocomplete_personagens_usuario)
    async def rito_loja(self, interaction: Interaction, personagem: str):
        doc = participantes_col.find_one({"discord_id": interaction.user.id, "nome": {"$regex": f"^{normalizar_nome(personagem)}$", "$options": "i"}})
        if not doc:
            await interaction.response.send_message(f"❌ O personagem **{personagem}** não pertence a você ou não está registrado.", ephemeral=True)
            return

        nome_char = doc["nome"]
        saldo = pegar_pontos_alma(interaction.user.id, nome_char)
        
        embed = Embed(
            title="🏬 MONÔLITO DE MORKE — CATÁLOGO DE TROCAS",
            description=f"Comprando como: **{nome_char}**\nSaldo Atual: **{saldo} Pontos de Alma** 🩸\nEscolha um recurso para enviar ao inventário.",
            color=0x4a0e4e
        )
        
        embed.add_field(
            name="🩸 CONSUMÍVEIS TÁTICOS & CURA",
            value=(
                "• **Seringa de Adrenalina (8 Pts):** Restaura 2 HP no combate.\n"
                "• **Elixir do Mártir (24 Pts):** Cura 5 HP e expurga debuffs.\n"
                "• **Bálsamo Regenerativo (48 Pts):** Cura HP total."
            ),
            inline=False
        )

        embed.add_field(
            name="📡 SINALIZADORES & RASTREAMENTO",
            value=(
                "• **Sinalizador Éter (12 Pts):** Dispara feixe de luz para atração/emboscada.\n"
                "• **Visão dos Caçados (16 Pts):** Descobre a zona do alvo.\n"
                "• **Fumígeno de Fuga (24 Pts):** Oculta presença por 1 rodada."
            ),
            inline=False
        )

        embed.add_field(
            name="🗡️ ARSENAL DE EXECUÇÃO",
            value=(
                "• **Adaga de Obsidiana (32 Pts):** Lâmina leve que ignora defesas.\n"
                "• **Besta de Projéteis Sombra (60 Pts):** Crítico em emboscadas.\n"
                "• **Glaive do Algoz (100 Pts):** Ao matar com ela, ganha +25% de bônus de Pontos."
            ),
            inline=False
        )

        embed.add_field(
            name="🌀 TÁTICAS AVANÇADAS & LEIS SUPREMAS",
            value=(
                "• **Transposição de Zona (80 Pts):** Teletransporte imediato entre zonas.\n"
                "• **Decreto Supremo (100 Pts):** Crie uma nova regra permanente ao Rito."
            ),
            inline=False
        )

        class LojaMorkeView(View):
            def __init__(self, user_id, char_name):
                super().__init__(timeout=180)
                self.user_id = user_id
                self.char_name = char_name

            async def processar_compra(self, inter: Interaction, custo: int, item_nome: str):
                if inter.user.id != self.user_id:
                    await inter.response.send_message("Esta loja não é sua!", ephemeral=True)
                    return
                
                pts = pegar_pontos_alma(inter.user.id, self.char_name)
                if pts < custo:
                    await inter.response.send_message(f"❌ Pontos insuficientes para **{self.char_name}** ({pts}/{custo}).", ephemeral=True)
                    return

                alterar_pontos_alma(inter.user.id, self.char_name, -custo)
                adicionar_item_inventario(inter.user, item_nome)

                await inter.response.send_message(
                    f"✅ **{item_nome}** adquirido para **{self.char_name}** por **{custo} Pontos de Alma**!\n"
                    f"📦 O item foi adicionado ao seu **Inventário**.\n"
                    f"🩸 Saldo restante de {self.char_name}: **{pts - custo} Pts**.",
                    ephemeral=True
                )

            # --- LINHA 1: CURA ---
            @discord.ui.button(label="Adrenalina (8 Pts)", style=discord.ButtonStyle.success, row=0)
            async def buy_adrenalina(self, inter: Interaction, button: Button):
                await self.processar_compra(inter, 8, "Seringa de Adrenalina")

            @discord.ui.button(label="Elixir Mártir (24 Pts)", style=discord.ButtonStyle.success, row=0)
            async def buy_elixir(self, inter: Interaction, button: Button):
                await self.processar_compra(inter, 24, "Elixir do Mártir")

            @discord.ui.button(label="Bálsamo (48 Pts)", style=discord.ButtonStyle.success, row=0)
            async def buy_balsamo(self, inter: Interaction, button: Button):
                await self.processar_compra(inter, 48, "Bálsamo Regenerativo")

            # --- LINHA 2: UTILITÁRIOS ---
            @discord.ui.button(label="Sinalizador Éter (12 Pts)", style=discord.ButtonStyle.secondary, row=1)
            async def buy_sinalizador(self, inter: Interaction, button: Button):
                await self.processar_compra(inter, 12, "Sinalizador Éter")

            @discord.ui.button(label="Visão Caçados (16 Pts)", style=discord.ButtonStyle.secondary, row=1)
            async def buy_visao(self, inter: Interaction, button: Button):
                await self.processar_compra(inter, 16, "Visão dos Caçados")

            @discord.ui.button(label="Fumígeno Fuga (24 Pts)", style=discord.ButtonStyle.secondary, row=1)
            async def buy_fumigeno(self, inter: Interaction, button: Button):
                await self.processar_compra(inter, 24, "Fumígeno de Fuga")

            # --- LINHA 3: ARMAS ---
            @discord.ui.button(label="Adaga Obsidiana (32 Pts)", style=discord.ButtonStyle.danger, row=2)
            async def buy_adaga(self, inter: Interaction, button: Button):
                await self.processar_compra(inter, 32, "Adaga de Obsidiana")

            @discord.ui.button(label="Besta Sombra (60 Pts)", style=discord.ButtonStyle.danger, row=2)
            async def buy_besta(self, inter: Interaction, button: Button):
                await self.processar_compra(inter, 60, "Besta de Projéteis Sombra")

            @discord.ui.button(label="Glaive Algoz (100 Pts)", style=discord.ButtonStyle.danger, row=2)
            async def buy_glaive(self, inter: Interaction, button: Button):
                await self.processar_compra(inter, 100, "Glaive do Algoz")

            # --- LINHA 4: AVANÇADOS & LEIS ---
            @discord.ui.button(label="Transposição Zona (80 Pts)", style=discord.ButtonStyle.primary, row=3)
            async def buy_teleport(self, inter: Interaction, button: Button):
                await self.processar_compra(inter, 80, "Transposição de Zona")

            @discord.ui.button(label="Decreto Supremo (100 Pts)", style=discord.ButtonStyle.primary, row=3)
            async def buy_decreto(self, inter: Interaction, button: Button):
                if inter.user.id != self.user_id:
                    await inter.response.send_message("Esta loja não é sua!", ephemeral=True)
                    return
                
                pts = pegar_pontos_alma(inter.user.id, self.char_name)
                if pts < 100:
                    await inter.response.send_message(f"❌ **{self.char_name}** precisa de **100 Pontos de Alma** para promulgar um Decreto Supremo (Saldo: {pts}).", ephemeral=True)
                    return

                alterar_pontos_alma(inter.user.id, self.char_name, -100)
                adicionar_item_inventario(inter.user, "Decreto Supremo")

                await inter.response.send_modal(DecretoModal(self.char_name))

        await interaction.response.send_message(embed=embed, view=LojaMorkeView(interaction.user.id, nome_char))

    @rito_grupo.command(name="roleta", description="🎲 Gire a Roda dos Arcanos gastando pontos do personagem.")
    @app_commands.describe(personagem="Personagem que executará o giro")
    @app_commands.choices(tipo_giro=[
        app_commands.Choice(name="Giro Obscuro (20 Pontos) — Comum/Incomum", value="obscuro"),
        app_commands.Choice(name="Giro Profano (60 Pontos) — Incomum/Raro", value="profano"),
        app_commands.Choice(name="Giro Ancestral (140 Pontos) — Raro/Lendário", value="ancestral")
    ])
    @app_commands.autocomplete(personagem=autocomplete_personagens_usuario)
    async def rito_roleta(self, interaction: Interaction, personagem: str, tipo_giro: str):
        doc = participantes_col.find_one({"discord_id": interaction.user.id, "nome": {"$regex": f"^{normalizar_nome(personagem)}$", "$options": "i"}})
        if not doc:
            await interaction.response.send_message(f"❌ O personagem **{personagem}** não pertence a você.", ephemeral=True)
            return

        nome_char = doc["nome"]
        custos = {"obscuro": 20, "profano": 60, "ancestral": 140}
        custo = custos[tipo_giro]

        saldo = pegar_pontos_alma(interaction.user.id, nome_char)
        if saldo < custo:
            await interaction.response.send_message(
                f"❌ Pontos de Alma insuficientes para **{nome_char}**! Você precisa de **{custo} Pts** e possui **{saldo} Pts**.",
                ephemeral=True
            )
            return

        if tipo_giro == "obscuro":
            pool = [h for h in habilidades_disponiveis if 0 < h["preco"] <= 500]
        elif tipo_giro == "profano":
            pool = [h for h in habilidades_disponiveis if 500 < h["preco"] <= 1000]
        else:
            pool = [h for h in habilidades_disponiveis if h["preco"] > 1000 or h["preco"] == 0]

        if not pool:
            pool = habilidades_disponiveis

        habilidade_sorteada = random.choice(pool)
        nome_hab = habilidade_sorteada["nome"]

        alterar_pontos_alma(interaction.user.id, nome_char, -custo)

        inventarios_magia.insert_one({
            "discord_id": interaction.user.id,
            "nome_personagem": nome_char,
            "habilidade": nome_hab
        })

        embed = Embed(
            title="🎲 A RODA DOS MORTOS GIROU!",
            description=(
                f"O Monólito de Morke reage aos **{custo} Pontos de Alma** de **{nome_char}**...\n\n"
                f"✨ **Você conquistou:** `{nome_hab}`!\n"
                f"A habilidade foi vinculada diretamente ao seu Grimório."
            ),
            color=0x9400d3
        )
        embed.set_footer(text="Lembre-se: O limite da sua alma é de [3 a 5] magias ativas.")

        await interaction.response.send_message(embed=embed)

    # --- REGRAS & DECRETOS ---

    @rito_grupo.command(name="regras", description="📜 Exibe os Dogmas do Submundo e as Regras Decretadas.")
    async def rito_regras(self, interaction: Interaction):
        embed = Embed(
            title="🖤 O RITO DE MORKE — DOGMAS & LEIS",
            description=(
                "> *\"A vida é um privilégio exclusivo de quem possui fúria e uma insaciável Vontade de Existir.\"*\n\n"
                "⚖️ **OS DOGMAS INVIOLÁVEIS**\n"
                "• **A Restauração Limitada:** Apenas um número estrito de **[3] Sobreviventes** retornará.\n"
                "• **A Estagnação da Alma:** 1 dia sem ganhar ou perder Pontos de Alma = **Apagamento Definitivo**.\n"
                "• **Herança de Sangue:** Matar um participante concede 50% dos pontos dele + Bônus (+5 Almas Simples | +10 a +20 Almas Fortes).\n"
                "• **Maldição da Abundância:**\n"
                "  └ `50 Pts:` Revela presença num raio de 100m (sem furtividade).\n"
                "  └ `80 Pts:` Posição projetada continuamente no céu da zona.\n"
                "• **Legislação por Sangue:** Com `100 Pts`, decrete uma nova regra permanente ao Rito."
            ),
            color=0x2b2b2b
        )

        regras_extras = obter_regras_adicionadas()
        if regras_extras:
            texto_regras = "\n".join([f"📜 **Decreto {i+1}:** {r}" for i, r in enumerate(regras_extras)])
            embed.add_field(name="🩸 DECRETOS DOS SOBREVIVENTES (REGRAS ADICIONADAS)", value=texto_regras, inline=False)
        else:
            embed.add_field(name="🩸 DECRETOS DOS SOBREVIVENTES", value="_Nenhum decreto foi promulgado ainda com 100 Pontos._", inline=False)

        await interaction.response.send_message(embed=embed)

    @rito_grupo.command(name="decretar", description="📜 (Mestre/Jogador 100 Pts) Registra uma nova regra permanente.")
    @app_commands.describe(nome_personagem="Nome do Personagem que promulga", regra="Texto da regra decretada")
    @app_commands.autocomplete(nome_personagem=autocomplete_personagens_usuario)
    async def rito_decretar(self, interaction: Interaction, nome_personagem: str, regra: str):
        adicionar_nova_regra(regra, f"{nome_personagem} ({interaction.user.display_name})")
        await interaction.response.send_message(
            f"🩸 **NOVO DECRETO REGISTRADO POR {nome_personagem.upper()}!**\n> *\"{regra}\"*\n— Promulgado no Rito de Morke."
        )

    # --- ADMINISTRAÇÃO DO MESTRE ---

    @rito_grupo.command(name="pontos", description="⚙️ (Mestre) Adiciona ou remove Pontos de Alma de um personagem.")
    @app_commands.describe(nome_personagem="Nome do Personagem", quantidade="Quantidade (+ ou -)")
    @app_commands.autocomplete(nome_personagem=autocomplete_todos_personagens)
    async def rito_pontos(self, interaction: Interaction, nome_personagem: str, quantidade: int):
        doc = participantes_col.find_one({"nome": {"$regex": f"^{normalizar_nome(nome_personagem)}$", "$options": "i"}})
        if not doc:
            await interaction.response.send_message(f"❌ Personagem **{nome_personagem}** não foi encontrado.", ephemeral=True)
            return

        novo_total = alterar_pontos_alma(doc["discord_id"], doc["nome"], quantidade)
        await interaction.response.send_message(
            f"🩸 **{quantidade} Pontos de Alma** alterados para o personagem **{doc['nome']}**.\nNovo Saldo: **{novo_total} Pts**."
        )

async def setup(bot: commands.Bot):
    await bot.add_cog(RitoDeMorke(bot))