import discord
from discord import ui
from crafting_sistema import executar_craft

class CraftSelect(ui.Select):
    def __init__(self, user, receitas):
        self.user = user
        self.receitas = receitas

        options = [
            discord.SelectOption(
                label=r["nome"],
                description=f"Nível mínimo: {r['nivel_min']} | {r['categoria']}",
                value=r["nome"]
            )
            for r in receitas
        ]

        super().__init__(
            placeholder="Escolha o item para criar",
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

        receita = next(r for r in self.receitas if r["nome"] == self.values[0])
        view = ConfirmCraftView(self.user, receita)

        texto = (
            f"**Confirmar Criação**\n\n"
            f"Item: **{receita['nome']}**\n"
            f"Categoria: {receita['categoria']}\n"
            f"Nível mínimo: {receita['nivel_min']}\n\n"
            f"Materiais necessários:\n"
        )

        for item, qtd in receita["materiais"].items():
            texto += f"- {item} x{qtd}\n"

        await interaction.response.edit_message(content=texto, view=view)


class ConfirmCraftView(ui.View):
    def __init__(self, user, receita):
        super().__init__(timeout=60)
        self.user = user
        self.receita = receita

    @ui.button(label="Confirmar Craft", style=discord.ButtonStyle.green)
    async def confirmar(self, interaction: discord.Interaction, button: ui.Button):
        if interaction.user.id != self.user.id:
            await interaction.response.send_message(
                "Isso não é para você.",
                ephemeral=True
            )
            return

        # 🔒 trava o botão imediatamente
        button.disabled = True
        await interaction.response.edit_message(view=self)

        resultado, info = executar_craft(self.user, self.receita)

        # ❌ erro real (não tinha material, nível, profissão, etc)
        if resultado == "erro":
            await interaction.edit_original_response(
                content=f"❌ **Não foi possível criar**\n{info}",
                view=None
            )
            return

        # ✅ sucesso
        if resultado == "sucesso":
            texto = (
                f"✅ **Criação realizada com sucesso!**\n"
                f"Item criado: **{self.receita['nome']}**\n"
                f"Qualidade: **{info}**"
            )
        # 🎲 falha legítima (materiais existiam e foram consumidos)
        else:
            texto = (
                "❌ **A criação falhou.**\n"
                "Os materiais foram consumidos durante a tentativa."
            )

        await interaction.edit_original_response(content=texto, view=None)


class CraftView(ui.View):
    def __init__(self, user, receitas):
        super().__init__(timeout=120)
        self.add_item(CraftSelect(user, receitas))
