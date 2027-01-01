# carteira_painel.py
"""
Nova carteira: painel privado para ver o saldo e pagar outros jogadores.

Substitui: /saldo e /pagamento. Os 2 nomes continuam existindo:
  /carteira                    -> painel (saldo + pagar)
  /saldo [pessoa]              -> seu saldo abre o painel; o de outra pessoa aparece só para você (sem ping)
  /pagamento usuario valor     -> abre o painel já preenchido, só falta confirmar

Todo pagamento concluído gera um recibo público curto no canal (sem ping).
Sem histórico de transações, como combinado.

Como usar (no FINAL do main.py, junto com os outros painéis,
antes do `if __name__ == "__main__":`):

    import carteira_painel
    carteira_painel.instalar(bot)
"""
import discord
from discord import app_commands

from database import checar_saldo, alterar_saldo

COR = discord.Colour(0x2ECC71)
ATALHOS = (10, 50, 100, 500)


def _fmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


def _erro_destino(user, destino) -> str:
    """Devolve o motivo de o pagamento ser inválido, ou '' se estiver ok."""
    if destino is None:
        return ""
    if destino.bot:
        return "❌ Não dá para pagar um bot."
    if destino.id == user.id:
        return "❌ Você não pode pagar a si mesmo."
    return ""


# ------------------------------------------------------------
# COMPONENTES
# ------------------------------------------------------------
class _Btn(discord.ui.Button):
    def __init__(self, label, emoji, estilo, fn, desligado=False):
        super().__init__(label=label, emoji=emoji, style=estilo, disabled=desligado)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction)
        except Exception as e:
            print(f"[CARTEIRA] Erro no botão: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


class _UserSel(discord.ui.UserSelect):
    def __init__(self, fn, destino=None):
        kwargs = {}
        if destino is not None:
            kwargs["default_values"] = [destino]
        super().__init__(placeholder="Escolha quem vai receber...", min_values=1, max_values=1, **kwargs)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction, self.values[0])
        except Exception as e:
            print(f"[CARTEIRA] Erro no seletor: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


class _ModalValor(discord.ui.Modal, title="Valor do pagamento"):
    def __init__(self, painel):
        super().__init__()
        self.painel = painel
        self.valor = discord.ui.TextInput(label="Quantos Mønters?", placeholder="Ex.: 250", max_length=9)
        self.add_item(self.valor)

    async def on_submit(self, interaction: discord.Interaction):
        bruto = self.valor.value.strip().replace(".", "").replace(",", "")
        if not bruto.isdigit() or int(bruto) <= 0:
            return await interaction.response.send_message("❌ Digite um número inteiro maior que zero.", ephemeral=True)
        await self.painel._ir(interaction, valor=int(bruto))


# ------------------------------------------------------------
# PAINEL
# ------------------------------------------------------------
class CarteiraLayout(discord.ui.LayoutView):
    def __init__(self, user, destino=None, valor=0, confirmar=False, aviso=""):
        super().__init__(timeout=600)
        self.user = user
        self.user_id = user.id
        self.destino = destino
        self.valor = max(0, int(valor or 0))

        saldo = checar_saldo(user)
        erro = _erro_destino(user, destino)
        pode = destino is not None and not erro and 0 < self.valor <= saldo
        B = discord.ButtonStyle

        c = discord.ui.Container(accent_colour=COR)
        c.add_item(discord.ui.TextDisplay(f"# 💰 Carteira\n## {_fmt(saldo)} Mønters"))
        c.add_item(_sep())

        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))
            c.add_item(_sep())

        # ---------- resumo do pagamento ----------
        c.add_item(discord.ui.TextDisplay("### 💸 Pagar alguém"))
        if destino is None:
            resumo = "👤 Escolha quem vai receber o pagamento."
        else:
            resumo = f"👤 **Para:** {destino.mention}\n💸 **Valor:** {_fmt(self.valor)} Mønters"
            if erro:
                resumo += f"\n{erro}"
            elif self.valor <= 0:
                resumo += "\n-# Defina o valor nos botões abaixo."
            elif self.valor > saldo:
                resumo += f"\n💸 Faltam **{_fmt(self.valor - saldo)}** Mønters."
            else:
                resumo += f"\n🟢 Saldo depois: **{_fmt(saldo - self.valor)}** Mønters"
        c.add_item(discord.ui.TextDisplay(resumo))

        # ---------- confirmação ----------
        if confirmar and pode:
            c.add_item(discord.ui.TextDisplay(
                f"⚠️ **Confirmar pagamento?**\nVocê vai enviar **{_fmt(self.valor)} Mønters** para "
                f"**{destino.display_name}**. Isso não pode ser desfeito."))
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Confirmar pagamento", "✅", B.success, self._pagar))
            r.add_item(_Btn("Cancelar", "✖️", B.secondary, lambda i: self._ir(i)))
            c.add_item(r)
            c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
            self.add_item(c)
            return

        c.add_item(_sep())

        # ---------- seletor de destinatário ----------
        r = discord.ui.ActionRow()
        r.add_item(_UserSel(lambda i, u: self._ir(i, destino=u), destino))
        c.add_item(r)

        # ---------- botões de valor ----------
        r = discord.ui.ActionRow()
        for n in ATALHOS:
            r.add_item(_Btn(f"+{n}", None, B.secondary, lambda i, n=n: self._ir(i, valor=self.valor + n)))
        r.add_item(_Btn("Outro valor", "✏️", B.secondary, lambda i: i.response.send_modal(_ModalValor(self))))
        c.add_item(r)

        r = discord.ui.ActionRow()
        r.add_item(_Btn("Pagar", "💸", B.success, lambda i: self._ir(i, confirmar=True), desligado=not pode))
        r.add_item(_Btn("Zerar valor", "🔄", B.secondary, lambda i: self._ir(i, valor=0), desligado=(self.valor == 0)))
        c.add_item(r)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
        self.add_item(c)

    async def _ir(self, i: discord.Interaction, **mudancas):
        est = dict(destino=self.destino, valor=self.valor)
        est.update(mudancas)
        await i.response.edit_message(view=CarteiraLayout(i.user, **est))

    async def _pagar(self, i: discord.Interaction):
        destino, valor = self.destino, self.valor
        erro = _erro_destino(i.user, destino)
        if destino is None or erro:
            return await self._ir(i, aviso=erro or "❌ Escolha um destinatário.")
        if valor <= 0:
            return await self._ir(i, aviso="❌ O valor precisa ser maior que zero.")
        if checar_saldo(i.user) < valor:
            return await self._ir(i, aviso="❌ Você não tem saldo suficiente.")

        # sem 'await' entre a checagem e a transferência: não dá para pagar duas vezes ao mesmo tempo
        alterar_saldo(i.user, -valor)
        alterar_saldo(destino, valor)

        aviso = f"✅ Pagamento de **{_fmt(valor)} Mønters** enviado para **{destino.display_name}**!"
        await i.response.edit_message(view=CarteiraLayout(i.user, aviso=aviso))

        # recibo público (sem notificar ninguém)
        try:
            rc = discord.ui.Container(accent_colour=COR)
            rc.add_item(discord.ui.TextDisplay(
                f"💸 **{i.user.display_name}** pagou **{_fmt(valor)} Mønters** para {destino.mention}."))
            v = discord.ui.LayoutView(timeout=None)
            v.add_item(rc)
            await i.channel.send(view=v, allowed_mentions=discord.AllowedMentions.none())
        except Exception as e:
            print(f"[CARTEIRA] Não consegui postar o recibo: {e}")
            await i.followup.send("ℹ️ O pagamento foi feito, mas não consegui postar o recibo no canal.", ephemeral=True)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esse painel não é seu. Use `/carteira`.", ephemeral=True)
            return False
        return True


# ------------------------------------------------------------
# INSTALAÇÃO DOS COMANDOS
# ------------------------------------------------------------
def instalar(bot):
    for nome in ("saldo", "pagamento"):
        bot.tree.remove_command(nome)

    @bot.tree.command(name="carteira", description="Abre a sua carteira: veja o saldo e pague outros jogadores.")
    async def carteira(interaction: discord.Interaction):
        await interaction.response.send_message(view=CarteiraLayout(interaction.user), ephemeral=True)

    @bot.tree.command(name="saldo", description="Veja o seu saldo ou o de outra pessoa.")
    @app_commands.describe(usuario="A pessoa que você quer espionar 👀 (opcional)")
    async def saldo(interaction: discord.Interaction, usuario: discord.User = None):
        if usuario is None or usuario.id == interaction.user.id:
            return await interaction.response.send_message(view=CarteiraLayout(interaction.user), ephemeral=True)
        c = discord.ui.Container(accent_colour=COR)
        c.add_item(discord.ui.TextDisplay(
            f"# 💰 Carteira de {usuario.display_name}\n## {_fmt(checar_saldo(usuario))} Mønters"))
        v = discord.ui.LayoutView(timeout=None)
        v.add_item(c)
        await interaction.response.send_message(view=v, ephemeral=True)

    @bot.tree.command(name="pagamento", description="Faça um pagamento (abre a carteira já preenchida).")
    @app_commands.describe(usuario="Quem vai receber o pagamento", valor="Quantidade de Mønters a enviar")
    async def pagamento(interaction: discord.Interaction, usuario: discord.User, valor: int):
        if valor <= 0:
            return await interaction.response.send_message("❌ O valor precisa ser maior que zero.", ephemeral=True)
        await interaction.response.send_message(
            view=CarteiraLayout(interaction.user, destino=usuario, valor=valor, confirmar=True), ephemeral=True)
