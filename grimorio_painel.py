# grimorio_painel.py
"""
Novo /grimorio (painel único, privado, com abas e confirmação de compra).

Substitui: /grimorio, /lojagrimorio, /comprargrimorio e /meugrimorio.
Os 4 nomes continuam existindo, mas todos abrem este painel.

Como usar (no FINAL do main.py, depois dos blocos do /painel e /staff,
antes do `if __name__ == "__main__":`):

    import grimorio_painel
    grimorio_painel.instalar(bot)

Preços vêm de `habilidades_disponiveis` (database.py): fonte única.
Aqui ficam só as categorias, emojis e descrições.
"""
import discord
from discord import app_commands
from types import SimpleNamespace

from database import (
    checar_saldo,
    alterar_saldo,
    buscar_habilidade_por_nome,
    verificar_usuario_tem_habilidade,
    adicionar_habilidade_usuario,
    pegar_habilidades_usuario_sync,
)

# ------------------------------------------------------------
# CONFIGURAÇÃO
# ------------------------------------------------------------
DONO_LOJA_ID = 1388935031942287380   # quem recebe o dinheiro das compras

ABAS = [
    ("iniciais", "Iniciais", "🃏"),
    ("medios", "Médios", "⚡"),
    ("avancados", "Avançados", "🌑"),
    ("meu", "Meu Grimório", "📚"),
]

CATEGORIAS = {
    "iniciais": ["Pirocinese", "Hidrocinese", "Geocinese", "Aerocinese", "Teletransporte"],
    "medios": [
        "Domínio da Eletricidade", "Controle das Temperaturas", "Hipnose", "Ilustrador Mágico",
        "Visionário", "Mediunidade", "Controle da Natureza", "Evolução", "Defesa Nível 1",
        "Defesa Nível 2", "Invisibilidade", "Indreskader", "Controlador da Areia", "Aura Explosiva",
    ],
    "avancados": [
        "Magia Negra", "Magia da Luz", "Defesa Nível 3", "Conjurador de Névoas", "Controle de Pragas",
        "Cura", "Ossos de Aço", "Thu'um", "Reversão",
    ],
}

# nome -> (emoji, descrição)
INFO = {
    "Pirocinese": ("🔥", "Controle do fogo. Dano: 1d12."),
    "Hidrocinese": ("💧", "Controle da água. Dano: 1d12."),
    "Geocinese": ("🌍", "Controle da terra. Dano: 1d12."),
    "Aerocinese": ("🌬️", "Controle do vento. Dano: 1d12."),
    "Teletransporte": ("✨", "Teleporta 3x por hora, até 3 locais/chats distantes."),
    "Domínio da Eletricidade": ("⚡", "Controle da eletricidade. Dano: 1d16."),
    "Controle das Temperaturas": ("🌡️", "Altera a temperatura do ambiente. Sem dano direto."),
    "Hipnose": ("🌀", "Controla o alvo por 5 turnos."),
    "Ilustrador Mágico": ("✏️", "Desenha objetos reais. 1 objeto a cada 5 minutos."),
    "Visionário": ("👁️", "Vê locais e portais futuros."),
    "Mediunidade": ("👻", "Ouve os mortos, evoca ecos do passado e acessa memórias ligadas a falecidos. Projeção astral."),
    "Controle da Natureza": ("🌿", "Controla plantas."),
    "Evolução": ("🔄", "Dobra o dano de todas as habilidades."),
    "Defesa Nível 1": ("🛡️", "Barreira azul. Resiste a 10 golpes."),
    "Defesa Nível 2": ("🛡️", "Barreira roxa. Resiste a 25 golpes."),
    "Invisibilidade": ("🫥", "Fica invisível por até 5 minutos, usos ilimitados."),
    "Indreskader": ("💀", "Causa dano interno."),
    "Controlador da Areia": ("🏜️", "Controla a areia para ataque e defesa."),
    "Aura Explosiva": ("💥", "Transforma objetos em bombas."),
    "Magia Negra": ("💜", "Invoca monstros, +50 HP, telecinese, entre outros."),
    "Magia da Luz": ("⭐", "Cura, luz que cega, projeção, +50 HP."),
    "Defesa Nível 3": ("🛡️", "Barreira vermelha. Resiste a 50 golpes."),
    "Conjurador de Névoas": ("🌫️", "Gases, teleportes e seres físicos."),
    "Controle de Pragas": ("🦠", "Epidemias com animais e microrganismos."),
    "Cura": ("❤️", "Cura HP e doenças não terminais."),
    "Ossos de Aço": ("🦴", "Duplica ossos como arma ou defesa."),
    "Thu'um": ("🐉", "Fogo, gelo e voo."),
    "Reversão": ("⏱️", "Reverte a matéria a um estado anterior. Habilidade especial."),
}

NOTAS = {
    "Magia Negra": "Também pode ser concedida como Poder de Mérito.",
    "Magia da Luz": "Também pode ser concedida como Poder de Mérito.",
    "Thu'um": "Requer coração de dragão e missão especial.",
    "Reversão": "Habilidade especial, concedida por missão.",
    "Nenhum poder pode ser trocado": "",
}

ST = {
    "tem": ("✅", "Já aprendida"),
    "ok": ("🟢", "Disponível"),
    "falta": ("💸", "Saldo insuficiente"),
    "missao": ("🔒", "Requer missão"),
}


# ------------------------------------------------------------
# UTILIDADES
# ------------------------------------------------------------
def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


def _fmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _preco(nome: str) -> int:
    hab = buscar_habilidade_por_nome(nome)
    return int(hab["preco"]) if hab else 0


def _preco_txt(preco: int) -> str:
    return "Requer missão" if preco == 0 else f"{_fmt(preco)} Mønters"


def _minhas(user) -> dict:
    """{nome_minusculo: nome_original} das habilidades do jogador."""
    try:
        return {str(h).strip().lower(): str(h).strip() for h in pegar_habilidades_usuario_sync(user)}
    except Exception as e:
        print(f"[GRIMORIO] Erro ao ler habilidades: {e}")
        return {}


def _status(nome: str, preco: int, saldo: int, minhas: dict) -> str:
    if nome.lower() in minhas:
        return "tem"
    if preco == 0:
        return "missao"
    if saldo < preco:
        return "falta"
    return "ok"


def _aba_de(nome: str) -> str:
    for aba, nomes in CATEGORIAS.items():
        if nome in nomes:
            return aba
    return "iniciais"


def _ficha(nome: str, preco: int, st: str, saldo: int) -> str:
    emoji, desc = INFO.get(nome, ("✨", "Sem descrição."))
    ico, lab = ST[st]
    if st == "falta":
        lab += f" (faltam {_fmt(preco - saldo)} Mønters)"
    texto = (f"## {emoji} {nome}\n{desc}\n\n"
             f"💰 **Preço:** {_preco_txt(preco)}\n"
             f"📌 **Situação:** {ico} {lab}")
    if NOTAS.get(nome):
        texto += f"\n-# {NOTAS[nome]}"
    return texto


def _lista_meu(minhas: dict) -> str:
    linhas, usados = [], set()
    for aba in ("iniciais", "medios", "avancados"):
        for n in CATEGORIAS[aba]:
            if n.lower() in minhas:
                emoji, desc = INFO.get(n, ("✨", ""))
                linhas.append(f"{emoji} **{n}** — {desc}")
                usados.add(n.lower())
    for chave, original in minhas.items():
        if chave not in usados:
            linhas.append(f"✨ **{original}**")
    return "\n".join(linhas)[:3500]


async def _publicar(i: discord.Interaction, titulo: str, sub: str, texto: str):
    """Posta um cartão público no canal (sem botões)."""
    await i.response.defer(ephemeral=True)
    c = discord.ui.Container(accent_colour=discord.Colour(0x7D3C98))
    c.add_item(discord.ui.TextDisplay(f"## {titulo}\n-# {sub}"))
    c.add_item(_sep())
    c.add_item(discord.ui.TextDisplay(texto[:3500]))
    v = discord.ui.LayoutView(timeout=None)
    v.add_item(c)
    await i.channel.send(view=v, allowed_mentions=discord.AllowedMentions.none())
    await i.followup.send("✅ Publicado no canal.", ephemeral=True)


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
            print(f"[GRIMORIO] Erro no botão: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


class _Sel(discord.ui.Select):
    def __init__(self, placeholder, opcoes, fn):
        super().__init__(placeholder=placeholder, options=opcoes)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction, self.values[0])
        except Exception as e:
            print(f"[GRIMORIO] Erro no menu: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


# ------------------------------------------------------------
# PAINEL
# ------------------------------------------------------------
class GrimorioLayout(discord.ui.LayoutView):
    def __init__(self, user, aba="iniciais", sel=None, confirmar=False, aviso=""):
        super().__init__(timeout=600)
        self.user_id = user.id
        self.aba = aba
        self.sel = sel

        saldo = checar_saldo(user)
        minhas = _minhas(user)
        B = discord.ButtonStyle

        c = discord.ui.Container(accent_colour=discord.Colour(0x7D3C98))
        c.add_item(discord.ui.TextDisplay(
            f"# 📖 Grimório\n-# 💰 Saldo: **{_fmt(saldo)}** Mønters · 📚 {len(minhas)} habilidades aprendidas"))

        nav = discord.ui.ActionRow()
        for chave, nome, emoji in ABAS:
            nav.add_item(_Btn(nome, emoji, B.primary if chave == aba else B.secondary,
                              lambda i, k=chave: self._ir_aba(i, k)))
        c.add_item(nav)
        c.add_item(_sep())

        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))
            c.add_item(_sep())

        if aba == "meu":
            self._montar_meu(c, user, minhas)
        else:
            self._montar_categoria(c, user, saldo, minhas, confirmar)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · nenhum poder pode ser trocado por outro, mesmo de valor igual."))
        self.add_item(c)

    # ---------- abas de categoria ----------
    def _montar_categoria(self, c, user, saldo, minhas, confirmar):
        B = discord.ButtonStyle
        nomes = CATEGORIAS[self.aba]
        if self.sel not in nomes:
            self.sel = None

        linhas, opcoes = [], []
        for n in nomes:
            emoji, _ = INFO.get(n, ("✨", ""))
            preco = _preco(n)
            ico, lab = ST[_status(n, preco, saldo, minhas)]
            linhas.append(f"{emoji} **{n}** — {_preco_txt(preco)} {ico}")
            opcoes.append(discord.SelectOption(
                label=n, value=n, emoji=emoji,
                description=f"{_preco_txt(preco)} · {lab}"[:100], default=(n == self.sel)))

        c.add_item(discord.ui.TextDisplay(
            "\n".join(linhas) + "\n-# 🟢 disponível · ✅ aprendida · 💸 falta saldo · 🔒 requer missão"))
        c.add_item(_sep())

        row = discord.ui.ActionRow()
        row.add_item(_Sel("Escolha uma habilidade para ver os detalhes...", opcoes, self._escolher))
        c.add_item(row)

        if not self.sel:
            return

        preco = _preco(self.sel)
        st = _status(self.sel, preco, saldo, minhas)
        c.add_item(_sep())
        c.add_item(discord.ui.TextDisplay(_ficha(self.sel, preco, st, saldo)))

        if confirmar and st == "ok":
            c.add_item(discord.ui.TextDisplay(
                f"⚠️ **Confirmar compra?**\nVocê vai gastar **{_fmt(preco)} Mønters** em **{self.sel}**. "
                f"Saldo depois: **{_fmt(saldo - preco)}**."))
            row = discord.ui.ActionRow()
            row.add_item(_Btn("Confirmar compra", "✅", B.success, self._comprar))
            row.add_item(_Btn("Cancelar", "✖️", B.secondary, self._cancelar))
            c.add_item(row)
            return

        row = discord.ui.ActionRow()
        row.add_item(_Btn("Comprar", "🛒", B.success, self._pedir_confirmacao, desligado=(st != "ok")))
        row.add_item(_Btn("Mostrar no canal", "📤", B.secondary, self._mostrar_ficha))
        c.add_item(row)

    # ---------- aba Meu Grimório ----------
    def _montar_meu(self, c, user, minhas):
        B = discord.ButtonStyle
        if not minhas:
            c.add_item(discord.ui.TextDisplay(
                "Você ainda não aprendeu nenhuma habilidade.\nAbra uma das abas de categoria para comprar a primeira."))
            return
        c.add_item(discord.ui.TextDisplay(f"## 📚 Suas habilidades ({len(minhas)})\n{_lista_meu(minhas)}"))
        c.add_item(_sep())
        row = discord.ui.ActionRow()
        row.add_item(_Btn("Publicar meu grimório", "📤", B.secondary, self._publicar_meu))
        c.add_item(row)

    # ---------- ações ----------
    async def _ir_aba(self, i: discord.Interaction, aba: str):
        await i.response.edit_message(view=GrimorioLayout(i.user, aba))

    async def _escolher(self, i: discord.Interaction, nome: str):
        await i.response.edit_message(view=GrimorioLayout(i.user, self.aba, nome))

    async def _pedir_confirmacao(self, i: discord.Interaction):
        await i.response.edit_message(view=GrimorioLayout(i.user, self.aba, self.sel, confirmar=True))

    async def _cancelar(self, i: discord.Interaction):
        await i.response.edit_message(view=GrimorioLayout(i.user, self.aba, self.sel))

    async def _comprar(self, i: discord.Interaction):
        nome = self.sel
        hab = buscar_habilidade_por_nome(nome) if nome else None
        if not hab or hab["preco"] == 0:
            aviso = "❌ Essa habilidade não pode ser comprada. Fale com um mestre."
        elif verificar_usuario_tem_habilidade(i.user, hab["nome"]):
            aviso = "ℹ️ Você já possui essa habilidade."
        elif checar_saldo(i.user) < hab["preco"]:
            aviso = "❌ Você não tem Mønters suficientes."
        else:
            # sem 'await' entre a checagem e a cobrança: não dá para comprar duas vezes ao mesmo tempo
            alterar_saldo(i.user, -hab["preco"])
            alterar_saldo(SimpleNamespace(id=DONO_LOJA_ID), hab["preco"])
            adicionar_habilidade_usuario(i.user, hab["nome"])
            aviso = f"✨ Você aprendeu **{hab['nome']}** por **{_fmt(hab['preco'])}** Mønters! Use com sabedoria."
        await i.response.edit_message(view=GrimorioLayout(i.user, self.aba, nome, aviso=aviso))

    async def _mostrar_ficha(self, i: discord.Interaction):
        nome = self.sel
        if not nome:
            return await i.response.send_message("Escolha uma habilidade primeiro.", ephemeral=True)
        emoji, desc = INFO.get(nome, ("✨", "Sem descrição."))
        texto = f"{desc}\n\n💰 **Preço:** {_preco_txt(_preco(nome))}"
        if NOTAS.get(nome):
            texto += f"\n-# {NOTAS[nome]}"
        await _publicar(i, f"{emoji} {nome}", f"Grimório de Habilidades · mostrado por {i.user.display_name}", texto)

    async def _publicar_meu(self, i: discord.Interaction):
        minhas = _minhas(i.user)
        if not minhas:
            return await i.response.send_message("Você ainda não tem habilidades.", ephemeral=True)
        await _publicar(i, f"📚 Grimório de {i.user.display_name}", f"{len(minhas)} habilidades aprendidas",
                        _lista_meu(minhas))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esse painel não é seu. Use `/grimorio`.", ephemeral=True)
            return False
        return True


# ------------------------------------------------------------
# INSTALAÇÃO DOS COMANDOS
# ------------------------------------------------------------
def instalar(bot):
    # remove as versões antigas antes de registrar as novas
    for nome in ("grimorio", "lojagrimorio", "comprargrimorio", "meugrimorio"):
        bot.tree.remove_command(nome)

    @bot.tree.command(name="grimorio", description="Abre o seu Grimório: veja, compre e consulte habilidades mágicas.")
    async def grimorio(interaction: discord.Interaction):
        await interaction.response.send_message(view=GrimorioLayout(interaction.user), ephemeral=True)

    @bot.tree.command(name="lojagrimorio", description="Atalho do Grimório. Pode abrir direto a ficha de uma habilidade.")
    @app_commands.describe(nome="Opcional: nome da habilidade que você quer ver")
    async def lojagrimorio(interaction: discord.Interaction, nome: str = None):
        aba, sel = "iniciais", None
        if nome:
            hab = buscar_habilidade_por_nome(nome)
            if hab:
                sel = hab["nome"]
                aba = _aba_de(sel)
        await interaction.response.send_message(view=GrimorioLayout(interaction.user, aba, sel), ephemeral=True)

    @bot.tree.command(name="comprargrimorio", description="Atalho do Grimório: comprar habilidades mágicas.")
    async def comprargrimorio(interaction: discord.Interaction):
        await interaction.response.send_message(view=GrimorioLayout(interaction.user), ephemeral=True)

    @bot.tree.command(name="meugrimorio", description="Veja as habilidades mágicas que você ou outra pessoa possui.")
    @app_commands.describe(usuario="Veja o grimório de outra pessoa (opcional)")
    async def meugrimorio(interaction: discord.Interaction, usuario: discord.User = None):
        if usuario is None or usuario.id == interaction.user.id:
            return await interaction.response.send_message(
                view=GrimorioLayout(interaction.user, "meu"), ephemeral=True)

        minhas = _minhas(usuario)
        if not minhas:
            return await interaction.response.send_message(
                f"{usuario.display_name} ainda não possui habilidades mágicas.", ephemeral=True)

        c = discord.ui.Container(accent_colour=discord.Colour(0x7D3C98))
        c.add_item(discord.ui.TextDisplay(f"## 📚 Grimório de {usuario.display_name}\n-# {len(minhas)} habilidades aprendidas"))
        c.add_item(_sep())
        c.add_item(discord.ui.TextDisplay(_lista_meu(minhas)))
        v = discord.ui.LayoutView(timeout=None)
        v.add_item(c)
        await interaction.response.send_message(view=v, ephemeral=True)
