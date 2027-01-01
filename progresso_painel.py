# progresso_painel.py
"""
Novo painel de progresso: Nível · Top Nível · Top Dinheiro · Perícias.

Substitui: /level, /top e /pericia. Os 3 nomes continuam existindo:
  /level [usuario]    -> aba Nível (de você ou de outra pessoa)
  /top [tipo]         -> aba Top Nível ou Top Dinheiro
  /pericia [jogador]  -> aba Perícias (de você ou de outra pessoa)

O painel é privado, com botão "Mostrar no canal" para publicar o que você está vendo.
Observação: o seletor "Hoje / Este mês / Sempre" do /top antigo não filtrava nada
(só mudava o título), por isso foi removido. O ranking é sempre "de todo o tempo".

Como usar (no FINAL do main.py, junto com os outros painéis,
antes do `if __name__ == "__main__":`):

    import progresso_painel
    progresso_painel.instalar(bot)

Os botões Nível, Perícias, Top Nível e Top Dinheiro do /painel já chamam esses
comandos pelo nome, então continuam funcionando sem mudança.
"""
import math
from collections import Counter

import discord
from discord import app_commands

from database import usuarios
from level_system import xp_status

COR = discord.Colour(0x4C9FF0)
POR_PAG = 10

ABAS = [
    ("nivel", "Nível", "📘"),
    ("top_nivel", "Top Nível", "🏆"),
    ("top_din", "Top Dinheiro", "💎"),
    ("pericias", "Perícias", "🎓"),
]

# perícia -> habilidade-chave
PERICIAS = {
    "Agilidade": "Destreza", "Lábia": "Carisma", "Intuição": "Sabedoria", "Intimidação": "Carisma",
    "Iniciativa": "Destreza", "Disfarce": "Carisma", "Sensibilidade à Magia": "Sabedoria",
    "Furtividade": "Destreza", "Percepção": "Sabedoria", "Sobrevivência": "Destreza",
    "Observação": "Carisma", "Raciocínio Rápido": "Sabedoria",
}

MEDALHAS = ["🥇", "🥈", "🥉"]


# ------------------------------------------------------------
# UTILIDADES
# ------------------------------------------------------------
def _fmt(n) -> str:
    try:
        return f"{int(n):,}".replace(",", ".")
    except Exception:
        return str(n)


def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


def _barra(p, t=20):
    cheio = int(max(0, min(100, p)) / 100 * t)
    return "▰" * cheio + "▱" * (t - cheio)


async def _nome(i: discord.Interaction, uid: int) -> str:
    if i.guild:
        m = i.guild.get_member(uid)
        if m:
            return m.display_name
    u = i.client.get_user(uid)
    if u:
        return u.display_name
    try:
        u = await i.client.fetch_user(uid)
        return u.display_name
    except Exception:
        return f"Jogador {uid}"


async def _resolver(i: discord.Interaction, uid: int):
    """Devolve um Member (precisamos dos cargos), ou User, ou None."""
    if i.guild:
        m = i.guild.get_member(uid)
        if m:
            return m
        try:
            return await i.guild.fetch_member(uid)
        except Exception:
            pass
    u = i.client.get_user(uid)
    if u:
        return u
    try:
        return await i.client.fetch_user(uid)
    except Exception:
        return None


def _posicao(tipo: str, doc: dict) -> int:
    if tipo == "level":
        n, x = doc.get("nivel", 1), doc.get("xp", 0)
        filtro = {"$or": [{"nivel": {"$gt": n}}, {"nivel": n, "xp": {"$gt": x}}]}
    else:
        filtro = {"monters": {"$gt": doc.get("monters", 0)}}
    return usuarios.count_documents(filtro) + 1


def _pericias_de(membro) -> tuple:
    """(lista de perícias, lista de habilidades com vantagem)."""
    cargos = {r.name.strip().lower() for r in getattr(membro, "roles", [])}
    suas = [p for p in PERICIAS if p.lower() in cargos]
    cont = Counter(PERICIAS[p] for p in suas)
    return suas, [h for h, q in cont.items() if q >= 2]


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
            print(f"[PROGRESSO] Erro no botão: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


class _UserSel(discord.ui.UserSelect):
    def __init__(self, fn, alvo=None):
        kw = {"default_values": [alvo]} if alvo is not None else {}
        super().__init__(placeholder="Ver outro jogador...", min_values=1, max_values=1, **kw)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction, self.values[0])
        except Exception as e:
            print(f"[PROGRESSO] Erro no seletor: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


# ------------------------------------------------------------
# MONTAGEM DOS DADOS (assíncrona) E DO PAINEL
# ------------------------------------------------------------
async def _construir(i: discord.Interaction, aba="nivel", alvo_id=None, pag=0):
    """Busca os dados da aba e devolve o painel pronto."""
    alvo_id = alvo_id or i.user.id
    ctx = {"aba": aba, "alvo_id": alvo_id, "pag": max(0, pag), "alvo": None,
           "titulo_pub": "", "texto_pub": "", "texto": "", "total_pag": 1, "tem_alvo": False}

    if aba in ("nivel", "pericias"):
        alvo = await _resolver(i, alvo_id) or i.user
        ctx["alvo"], ctx["tem_alvo"] = alvo, True

    # ---------- NÍVEL ----------
    if aba == "nivel":
        alvo = ctx["alvo"]
        s = xp_status(alvo)
        doc = usuarios.find_one({"discord_id": alvo.id}) or {"nivel": s["nivel"], "xp": s["xp"]}
        pos = _posicao("level", doc)
        total = usuarios.count_documents({"discord_id": {"$exists": True}})
        ctx["texto"] = (f"## Nível {s['nivel']}\n"
                        f"**XP:** {_fmt(s['xp'])}/{_fmt(s['xp_para_proximo'])} · {s['percent']}%\n"
                        f"`{_barra(s['percent'])}`\n\n"
                        f"🏆 **Posição no ranking:** #{pos} de {total}")
        ctx["titulo_pub"] = f"📘 Progresso de {alvo.display_name}"
        ctx["texto_pub"] = ctx["texto"]

    # ---------- RANKINGS ----------
    elif aba in ("top_nivel", "top_din"):
        tipo = "level" if aba == "top_nivel" else "dinheiro"
        ordem = [("nivel", -1), ("xp", -1)] if tipo == "level" else [("monters", -1)]
        base = {"discord_id": {"$exists": True}}
        total = usuarios.count_documents(base)
        total_pag = max(1, math.ceil(total / POR_PAG))
        pag = min(ctx["pag"], total_pag - 1)
        docs = list(usuarios.find(base, {"discord_id": 1, "nivel": 1, "xp": 1, "monters": 1})
                    .sort(ordem).skip(pag * POR_PAG).limit(POR_PAG))
        linhas = []
        for n, d in enumerate(docs):
            posicao = pag * POR_PAG + n + 1
            medalha = MEDALHAS[posicao - 1] if posicao <= 3 else f"**{posicao}.**"
            uid = int(d["discord_id"])
            valor = (f"Lvl {d.get('nivel', 1)} · {_fmt(d.get('xp', 0))} XP" if tipo == "level"
                     else f"{_fmt(d.get('monters', 0))} Mønters")
            voce = " ← você" if uid == i.user.id else ""
            linhas.append(f"{medalha} **{await _nome(i, uid)}** — `{valor}`{voce}")
        minha = usuarios.find_one({"discord_id": i.user.id})
        extra = ""
        if minha:
            extra = f"\n\n-# Sua posição: **#{_posicao(tipo, minha)}** de {total}"
        titulo = "🏆 Ranking de Nível" if tipo == "level" else "💎 Ranking de Dinheiro"
        ctx.update(pag=pag, total_pag=total_pag, titulo_pub=titulo,
                   texto="\n".join(linhas) or "Ninguém no ranking ainda.")
        ctx["texto"] += extra
        ctx["texto_pub"] = "\n".join(linhas) or "Ninguém no ranking ainda."
        ctx["titulo"] = titulo

    # ---------- PERÍCIAS ----------
    elif aba == "pericias":
        alvo = ctx["alvo"]
        if not hasattr(alvo, "roles"):
            ctx["texto"] = f"ℹ️ Não consegui ler os cargos de **{alvo.display_name}** (ele não está no servidor)."
        else:
            suas, vantagens = _pericias_de(alvo)
            if not suas:
                ctx["texto"] = f"**{alvo.display_name}** não possui nenhuma perícia registrada por cargos."
            else:
                lista = "\n".join(f"• **{p}** — {PERICIAS[p]}" for p in suas)
                if vantagens:
                    regra = "\n".join(
                        f"🎲 **Vantagem em {h}:** pode rolar **2d20, pegar o maior resultado e somar +2**."
                        for h in vantagens)
                else:
                    regra = ("🎲 Sem 2 ou mais perícias com a mesma habilidade-chave, então rola "
                             "**1d20 normalmente**.")
                ctx["texto"] = f"## Perícias ({len(suas)})\n{lista}\n\n{regra}"
        ctx["titulo_pub"] = f"🎓 Perícias de {alvo.display_name}"
        ctx["texto_pub"] = ctx["texto"]

    return ProgressoLayout(i.user, ctx)


class ProgressoLayout(discord.ui.LayoutView):
    def __init__(self, user, ctx: dict):
        super().__init__(timeout=600)
        self.user_id = user.id
        self.ctx = ctx
        aba = ctx["aba"]
        B = discord.ButtonStyle
        alvo = ctx["alvo"]

        c = discord.ui.Container(accent_colour=COR)
        if ctx["tem_alvo"] and alvo is not None:
            nome_aba = next(n for k, n, _ in ABAS if k == aba)
            c.add_item(discord.ui.Section(
                discord.ui.TextDisplay(f"# {alvo.display_name}\n-# Verden Af · {nome_aba}"),
                accessory=discord.ui.Thumbnail(alvo.display_avatar.url)))
        else:
            c.add_item(discord.ui.TextDisplay(f"# {ctx.get('titulo', '')}"))

        nav = discord.ui.ActionRow()
        for chave, nome, emoji in ABAS:
            nav.add_item(_Btn(nome, emoji, B.primary if chave == aba else B.secondary,
                              lambda i, k=chave: self._ir(i, aba=k, pag=0)))
        c.add_item(nav)
        c.add_item(_sep())
        c.add_item(discord.ui.TextDisplay(ctx["texto"][:3500]))
        c.add_item(_sep())

        if ctx["tem_alvo"]:
            r = discord.ui.ActionRow()
            r.add_item(_UserSel(lambda i, u: self._ir(i, alvo_id=u.id), alvo))
            c.add_item(r)

        if ctx["total_pag"] > 1:
            pag, tot = ctx["pag"], ctx["total_pag"]
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Anterior", "◀️", B.secondary, lambda i: self._ir(i, pag=pag - 1), desligado=pag <= 0))
            r.add_item(_Btn(f"{pag + 1}/{tot}", None, B.secondary, lambda i: self._ir(i), desligado=True))
            r.add_item(_Btn("Próxima", "▶️", B.secondary, lambda i: self._ir(i, pag=pag + 1), desligado=pag >= tot - 1))
            c.add_item(r)

        r = discord.ui.ActionRow()
        r.add_item(_Btn("Mostrar no canal", "📤", B.secondary, self._publicar))
        c.add_item(r)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
        self.add_item(c)

    async def _ir(self, i: discord.Interaction, **mud):
        est = dict(aba=self.ctx["aba"], alvo_id=self.ctx["alvo_id"], pag=self.ctx["pag"])
        est.update(mud)
        view = await _construir(i, **est)
        await i.response.edit_message(view=view)

    async def _publicar(self, i: discord.Interaction):
        await i.response.defer(ephemeral=True)
        c = discord.ui.Container(accent_colour=COR)
        c.add_item(discord.ui.TextDisplay(
            f"## {self.ctx['titulo_pub']}\n-# mostrado por {i.user.display_name}"))
        c.add_item(_sep())
        c.add_item(discord.ui.TextDisplay(self.ctx["texto_pub"][:3500]))
        v = discord.ui.LayoutView(timeout=None)
        v.add_item(c)
        await i.channel.send(view=v, allowed_mentions=discord.AllowedMentions.none())
        await i.followup.send("✅ Publicado no canal.", ephemeral=True)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esse painel não é seu. Use `/level`.", ephemeral=True)
            return False
        return True


# ------------------------------------------------------------
# INSTALAÇÃO DOS COMANDOS
# ------------------------------------------------------------
def instalar(bot):
    for nome in ("level", "top", "pericia"):
        bot.tree.remove_command(nome)

    @bot.tree.command(name="level", description="Veja seu nível e o de outros players.")
    @app_commands.describe(usuario="Escolha um usuário para ver o nível (opcional).")
    async def level_cmd(interaction: discord.Interaction, usuario: discord.Member = None):
        view = await _construir(interaction, "nivel", (usuario or interaction.user).id)
        await interaction.response.send_message(view=view, ephemeral=True)

    @bot.tree.command(name="top", description="Ranking de jogadores por level ou dinheiro.")
    @app_commands.describe(tipo="Escolha: level ou dinheiro.")
    @app_commands.choices(tipo=[app_commands.Choice(name="Nível", value="level"),
                                app_commands.Choice(name="Dinheiro", value="dinheiro")])
    async def top(interaction: discord.Interaction, tipo: str = "level"):
        aba = "top_din" if str(tipo).lower().strip() == "dinheiro" else "top_nivel"
        view = await _construir(interaction, aba)
        await interaction.response.send_message(view=view, ephemeral=True)

    @bot.tree.command(name="pericia", description="Mostra as perícias do jogador e sua habilidade-chave predominante.")
    @app_commands.describe(jogador="Mencione o jogador ou deixe em branco para você")
    async def pericia(interaction: discord.Interaction, jogador: discord.Member = None):
        view = await _construir(interaction, "pericias", (jogador or interaction.user).id)
        await interaction.response.send_message(view=view, ephemeral=True)

    # indexa no /painel (se o painel novo estiver instalado)
    try:
        import painel_jogador
        painel_jogador.registrar("perfil", "Nível", "⭐", comando="level", linha=0)
        painel_jogador.registrar("perfil", "Perícias", "🎓", comando="pericia", linha=0)
        painel_jogador.registrar("economia", "Top Nível", "🏆", comando="top", args=("level",), linha=1)
        painel_jogador.registrar("economia", "Top Dinheiro", "💎", comando="top", args=("dinheiro",), linha=1)
    except Exception as e:
        print(f"[PROGRESSO] Não indexei no /painel: {e}")
