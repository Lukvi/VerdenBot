import discord
from discord import ui

from database import (
    checar_saldo,
    alterar_saldo,
    adicionar_habilidade_usuario,
    verificar_usuario_tem_habilidade,
    buscar_habilidade_por_nome
)

# =========================
# CATEGORIAS
# =========================

CATEGORIAS = {
    "Iniciais": [
        "Pirocinese", "Hidrocinese", "Geocinese",
        "Aerocinese", "Teletransporte"
    ],
    "Médios": [
        "Domínio da Eletricidade", "Controle das Temperaturas",
        "Hipnose", "Ilustrador Mágico", "Visionário",
        "Mediunidade", "Controle da Natureza", "Evolução",
        "Defesa Nível 1", "Defesa Nível 2",
        "Invisibilidade", "Indreskader",
        "Controlador da Areia", "Aura Explosiva"
    ],
    "Avançados": [
        "Magia Negra", "Magia da Luz", "Defesa Nível 3",
        "Conjurador de Névoas", "Controle de Pragas",
        "Cura", "Ossos de Aço", "Thu'um", "Reversão"
    ]
}

# =========================
# SELECT DE MAGIAS
# =========================

class MagiaSelect(ui.Select):
    def __init__(self, user, categoria):
        self.user = user
        self.categoria = categoria

        options = []
        for nome in CATEGORIAS[categoria][:25]:
            habilidade = buscar_habilidade_por_nome(nome)
            if not habilidade:
                continue

            preco = habilidade["preco"]
            desc = "Requer missão" if preco == 0 else f"{preco} Mønters"

            options.append(
                discord.SelectOption(
                    label=habilidade["nome"],
                    description=desc,
                    value=habilidade["nome"]
                )
            )

        if not options:
            options.append(
                discord.SelectOption(
                    label="Nenhuma habilidade disponível",
                    value="none"
                )
            )

        super().__init__(
            placeholder="Escolha a habilidade",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.user.id:
            await interaction.response.send_message(
                "Isso não é para você.",
                ephemeral=True
            )
            return

        nome = self.values[0]
        if nome == "none":
            return

        habilidade = buscar_habilidade_por_nome(nome)

        if habilidade["preco"] == 0:
            await interaction.response.send_message(
                "Essa habilidade requer missão ou aprovação de um mestre.",
                ephemeral=True
            )
            return

        if verificar_usuario_tem_habilidade(self.user, habilidade["nome"]):
            await interaction.response.send_message(
                "Você já possui essa habilidade.",
                ephemeral=True
            )
            return

        saldo = checar_saldo(self.user)
        if saldo < habilidade["preco"]:
            await interaction.response.send_message(
                "Você não tem Mønters suficientes.",
                ephemeral=True
            )
            return

        dono = await interaction.client.fetch_user(1388935031942287380)

        alterar_saldo(self.user, -habilidade["preco"])
        alterar_saldo(dono, habilidade["preco"])
        adicionar_habilidade_usuario(self.user, habilidade["nome"])

        await interaction.response.edit_message(
            content=f"✨ Você aprendeu **{habilidade['nome']}**!",
            view=CategoriaView(self.user, self.categoria)
        )

# =========================
# VIEW DA CATEGORIA
# =========================

class CategoriaView(ui.View):
    def __init__(self, user, categoria):
        super().__init__(timeout=60)
        self.user = user
        self.categoria = categoria

        self.add_item(MagiaSelect(user, categoria))

    @ui.button(label="⬅️ Voltar às categorias", style=discord.ButtonStyle.secondary)
    async def voltar(self, interaction: discord.Interaction, _):
        if interaction.user.id != self.user.id:
            return

        await interaction.response.edit_message(
            content="📖 **Grimório — Escolha uma categoria**",
            view=GrimorioCompraView(self.user)
        )

# =========================
# VIEW PRINCIPAL
# =========================

class GrimorioCompraView(ui.View):
    def __init__(self, user):
        super().__init__(timeout=60)
        self.user = user

    @ui.button(label="🃏 Iniciais", style=discord.ButtonStyle.primary)
    async def iniciais(self, interaction, _):
        await self._abrir(interaction, "Iniciais")

    @ui.button(label="⚡ Médios", style=discord.ButtonStyle.primary)
    async def medios(self, interaction, _):
        await self._abrir(interaction, "Médios")

    @ui.button(label="🌑 Avançados", style=discord.ButtonStyle.danger)
    async def avancados(self, interaction, _):
        await self._abrir(interaction, "Avançados")

    async def _abrir(self, interaction, categoria):
        if interaction.user.id != self.user.id:
            return

        await interaction.response.edit_message(
            content=f"📖 **Grimório — {categoria}**",
            view=CategoriaView(self.user, categoria)
        )
