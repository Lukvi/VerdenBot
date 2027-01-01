import discord
from discord.ui import View, Select
from profissoes_sistema import PROFISSOES, trocar_profissao, pegar_nivel


class ProfissaoSelect(Select):
    def __init__(self):
        options = []

        for key, nome in PROFISSOES.items():
            options.append(
                discord.SelectOption(
                    label=nome,
                    value=key,
                    description=f"Tornar-se {nome}"
                )
            )

        super().__init__(
            placeholder="Escolha sua profissão...",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        escolha = self.values[0]

        trocar_profissao(interaction.user, escolha)
        nivel = pegar_nivel(interaction.user, escolha)

        await interaction.response.edit_message(
            content=f"🔄 Você agora é **{PROFISSOES[escolha]}** (Nível {nivel})",
            view=None
        )


class ProfissaoView(View):
    def __init__(self):
        super().__init__(timeout=60)
        self.add_item(ProfissaoSelect())
