# hp_painel.py
"""
Novo /hp (ficha de vida com barra colorida e botões de dano/cura).

Substitui: /hp, /removerhp e /adicionarhp. Os 3 nomes continuam existindo.
  /hp [pessoa]              -> ficha pública com barra de vida e botões
  /removerhp valor [alvo]   -> aplica o dano e mostra a ficha atualizada
  /adicionarhp valor [alvo] -> aplica a cura e mostra a ficha atualizada

Por enquanto QUALQUER pessoa pode dar dano/cura em qualquer outra (como era).
Para limitar depois, basta mexer em `PODE_MEXER` (mais abaixo).

Como usar (no FINAL do main.py, junto com os outros painéis,
antes do `if __name__ == "__main__":`):

    import hp_painel
    hp_painel.instalar(bot)
"""
import discord
from discord import app_commands

from database import vida, usuarios, pegar_inventario

try:
    from level_system import LEVEL_CONFIG
except Exception:  # segurança: se o import falhar, usa o padrão antigo
    LEVEL_CONFIG = {"hp_per_level": 5}

# ------------------------------------------------------------
# CONFIGURAÇÃO
# ------------------------------------------------------------
HP_RACA = {
    "Humano": 12, "Elfo Noturno": 13, "Elfo Cinzento": 11, "Norder": 8,
    "Centauro": 17, "Gedemand": 9, "Sereia": 12, "Fada": 7, "Tauren": 19,
    "Aerkeengel": 20, "Troll": 16, "Anão": 14, "Pandarino": 15, "Morto-Vivo": 3,
}

HP_CLASSE = {
    "Assassino": 5, "Bardo": 5, "Bruxo": 5, "Cartomante": 5, "Caçador": 5, "Druida": 12,
    "Feiticeiro": 6, "Forfatter": 5, "Golemante": 5, "Ladino": 10, "Paladino": 10,
    "Pirata": 5, "Monge": 8, "Xamã": 5, "Mago": 5, "Guerreiro": 11, "Sacerdote": 5,
}

# bônus de vida das roupas — conta UMA de cada peça, mesmo que o jogador tenha várias
BONUS_ROUPA = {
    "Vestido": 10, "Traje de Sereia": 10, "Túnica": 10,
    "Armadura Pesada": 30, "Armadura de Brutus": 15, "Manto Divino": 50,
}


def PODE_MEXER(quem: discord.abc.User, alvo: discord.abc.User) -> bool:
    """Quem pode dar dano/cura em quem. Hoje: todos. Exemplo de limite futuro:
    return any(r.name == "Staff" for r in getattr(quem, "roles", []))"""
    return True


# ------------------------------------------------------------
# DADOS
# ------------------------------------------------------------
def _calcular(membro: discord.Member):
    """Calcula o HP máximo a partir dos cargos, inventário e nível. None se faltar raça/classe."""
    cargos = [r.name for r in membro.roles]
    raca = next((r for r in cargos if r in HP_RACA), None)
    classe = next((r for r in cargos if r in HP_CLASSE), None)
    if not raca or not classe:
        return None

    try:
        inv = pegar_inventario(membro)
        nomes = set(inv.keys() if isinstance(inv, dict) else inv)
    except Exception as e:
        print(f"[HP] Erro ao ler inventário: {e}")
        nomes = set()
    try:   # vestes criadas pelo Mestre na Forja do site
        import ponte_economia
        forja = dict(ponte_economia.BONUS_FORJA)
    except Exception:
        forja = {}
    tabela = dict(forja)
    tabela.update(BONUS_ROUPA)
    pecas = {n: tabela[n] for n in nomes if n in tabela}
    extra = sum(pecas.values())
    forja_extra = sum(v for n, v in pecas.items() if n in forja and n not in BONUS_ROUPA)

    dados = usuarios.find_one({"discord_id": membro.id}) or {}
    nivel = dados.get("nivel", 1)
    hp_level = nivel * LEVEL_CONFIG.get("hp_per_level", 5)

    base = HP_RACA[raca] * HP_CLASSE[classe] + extra
    return {
        "raca": raca, "classe": classe, "pecas": pecas, "extra": extra,
        "nivel": nivel, "hp_level": hp_level, "base": base, "total": base + hp_level, "forja_extra": forja_extra,
    }


def _sincronizar(membro: discord.Member):
    """Recalcula o HP máximo, grava no banco e devolve a ficha (None se faltar raça/classe)."""
    calc = _calcular(membro)
    if calc is None:
        return None
    _id = str(membro.id)
    doc = vida.find_one({"_id": _id})
    if doc is None:
        vida.insert_one({"_id": _id, "hp_atual": calc["total"], "hp_total": calc["total"], "hp_base": calc["base"],
                         "forja_bonus": calc["forja_extra"]})
        calc["atual"] = calc["total"]
    else:
        calc["atual"] = max(0, min(doc.get("hp_atual", calc["total"]), calc["total"]))
        vida.update_one({"_id": _id}, {"$set": {
            "hp_total": calc["total"], "hp_atual": calc["atual"], "hp_base": calc["base"],
            "forja_bonus": calc["forja_extra"]}})
    return calc


def _ficha(alvo):
    """Ficha completa se der para calcular; senão usa o que está salvo no banco; senão None."""
    if isinstance(alvo, discord.Member):
        f = _sincronizar(alvo)
        if f:
            return f
    doc = vida.find_one({"_id": str(alvo.id)})
    if not doc:
        return None
    return {
        "raca": None, "classe": None, "pecas": {}, "extra": 0, "nivel": None, "hp_level": 0,
        "base": doc.get("hp_base", 0), "total": doc.get("hp_total", 0), "atual": doc.get("hp_atual", 0),
    }


def _aplicar(user_id: int, delta: int):
    """Soma delta ao HP de forma atômica (nunca abaixo de 0 nem acima do máximo). Devolve (antes, depois)."""
    _id = str(user_id)
    antes = vida.find_one({"_id": _id})
    if antes is None:
        return None
    vida.update_one({"_id": _id}, [{"$set": {"hp_atual": {"$max": [0, {"$min": [
        {"$ifNull": ["$hp_total", 0]},
        {"$add": [{"$ifNull": ["$hp_atual", 0]}, delta]},
    ]}]}}}])
    depois = vida.find_one({"_id": _id})
    return antes.get("hp_atual", 0), depois.get("hp_atual", 0)


def _barra(atual: int, total: int) -> str:
    if total <= 0:
        return "⬛" * 10
    cheios = round(atual / total * 10)
    if atual > 0:
        cheios = max(1, cheios)
    pct = atual / total
    cor = "🟩" if pct >= 0.6 else ("🟨" if pct >= 0.3 else "🟥")
    return cor * cheios + "⬛" * (10 - cheios)


def _cor(atual: int, total: int) -> discord.Colour:
    if atual <= 0:
        return discord.Colour(0x2B2D31)
    pct = atual / total if total else 0
    return discord.Colour(0x2ECC71 if pct >= 0.6 else (0xF1C40F if pct >= 0.3 else 0xE74C3C))


def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


async def _resolver(i: discord.Interaction, user):
    """Tenta transformar o usuário em Member (para ler cargos)."""
    if user is None:
        user = i.user
    if isinstance(user, discord.Member):
        return user
    if i.guild:
        m = i.guild.get_member(user.id)
        if m:
            return m
        try:
            return await i.guild.fetch_member(user.id)
        except Exception:
            pass
    return user


# ------------------------------------------------------------
# COMPONENTES
# ------------------------------------------------------------
class _Btn(discord.ui.Button):
    def __init__(self, label, estilo, fn):
        super().__init__(label=label, style=estilo)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction)
        except Exception as e:
            print(f"[HP] Erro no botão: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


class _ModalValor(discord.ui.Modal):
    def __init__(self, painel, sinal: int):
        super().__init__(title="Dano personalizado" if sinal < 0 else "Cura personalizada")
        self.painel = painel
        self.sinal = sinal
        self.valor = discord.ui.TextInput(label="Quanto de HP?", placeholder="Ex.: 12", max_length=5)
        self.add_item(self.valor)

    async def on_submit(self, interaction: discord.Interaction):
        try:
            n = int(self.valor.value.strip())
        except ValueError:
            return await interaction.response.send_message("❌ Digite um número inteiro.", ephemeral=True)
        if n <= 0:
            return await interaction.response.send_message("❌ O valor precisa ser maior que zero.", ephemeral=True)
        await self.painel._mudar(interaction, self.sinal * n)


# ------------------------------------------------------------
# PAINEL
# ------------------------------------------------------------
class HPLayout(discord.ui.LayoutView):
    def __init__(self, alvo, aviso: str = ""):
        super().__init__(timeout=900)
        self.alvo = alvo
        f = _ficha(alvo)
        B = discord.ButtonStyle

        if f is None:
            c = discord.ui.Container(accent_colour=discord.Colour(0x2B2D31))
            c.add_item(discord.ui.TextDisplay(
                f"# ❤️ {alvo.display_name}\nSem HP registrado. Use `/hp` para criar a ficha."))
            self.add_item(c)
            return

        atual, total = f["atual"], f["total"]
        pct = round(atual / total * 100) if total else 0

        c = discord.ui.Container(accent_colour=_cor(atual, total))
        c.add_item(discord.ui.TextDisplay(f"# ❤️ {alvo.display_name}"))

        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))

        detalhes = []
        if f["raca"]:
            detalhes.append(f"🧬 **Raça:** {f['raca']} · 🎭 **Classe:** {f['classe']}")
            if f["pecas"]:
                lista = ", ".join(f"{n} +{v}" for n, v in f["pecas"].items())
                detalhes.append(f"🛡️ **Armadura:** +{f['extra']} HP ({lista})")
            else:
                detalhes.append("🛡️ **Armadura:** nenhuma")
            detalhes.append(f"⭐ **Nível {f['nivel']}:** +{f['hp_level']} HP")
        if detalhes:
            c.add_item(discord.ui.TextDisplay("\n".join(detalhes)))
            c.add_item(_sep())

        estado = "\n☠️ **Caído!**" if atual <= 0 else ""
        c.add_item(discord.ui.TextDisplay(f"{_barra(atual, total)}\n## {atual}/{total} HP · {pct}%{estado}"))
        c.add_item(_sep())

        r1 = discord.ui.ActionRow()
        for n in (1, 5, 10):
            r1.add_item(_Btn(f"-{n}", B.danger, lambda i, n=n: self._mudar(i, -n)))
        r1.add_item(_Btn("-Outro", B.secondary, lambda i: i.response.send_modal(_ModalValor(self, -1))))
        c.add_item(r1)

        r2 = discord.ui.ActionRow()
        for n in (1, 5, 10):
            r2.add_item(_Btn(f"+{n}", B.success, lambda i, n=n: self._mudar(i, n)))
        r2.add_item(_Btn("+Outro", B.secondary, lambda i: i.response.send_modal(_ModalValor(self, 1))))
        c.add_item(r2)

        self.add_item(c)

    async def _mudar(self, i: discord.Interaction, delta: int):
        if not PODE_MEXER(i.user, self.alvo):
            return await i.response.send_message("❌ Você não tem permissão para mexer no HP de outras pessoas.",
                                                 ephemeral=True)
        membro = await _resolver(i, self.alvo)
        if isinstance(membro, discord.Member):
            _sincronizar(membro)  # garante o HP máximo atualizado antes de aplicar
        res = _aplicar(self.alvo.id, delta)
        if res is None:
            return await i.response.send_message("❌ Esse jogador ainda não tem HP registrado.", ephemeral=True)
        await i.response.edit_message(view=HPLayout(membro, aviso=_aviso(membro, i.user, delta, *res)))


def _aviso(alvo, autor, delta, antes, depois) -> str:
    nome = alvo.display_name
    if delta < 0:
        txt = f"💥 **{nome}** tomou **{antes - depois}** de dano (por {autor.display_name})."
        if depois == 0:
            txt += f"\n☠️ **{nome} caiu!**"
    else:
        if antes == depois:
            return f"ℹ️ **{nome}** já está com o HP cheio. Nenhuma cura aplicada."
        txt = f"💖 **{nome}** recuperou **{depois - antes}** de HP (por {autor.display_name})."
    return txt


async def _enviar(i: discord.Interaction, view):
    await i.response.send_message(view=view, allowed_mentions=discord.AllowedMentions.none())


# ------------------------------------------------------------
# INSTALAÇÃO DOS COMANDOS
# ------------------------------------------------------------
def instalar(bot):
    for nome in ("hp", "removerhp", "adicionarhp"):
        bot.tree.remove_command(nome)

    @bot.tree.command(name="hp", description="Veja a ficha de vida de você ou de outra pessoa.")
    @app_commands.describe(target="O usuário cujo HP você quer ver (opcional)")
    async def hp(interaction: discord.Interaction, target: discord.Member = None):
        alvo = target or interaction.user
        if _ficha(alvo) is None:
            return await interaction.response.send_message(
                "❌ Para calcular o HP é preciso ter um cargo de **raça** e um de **classe**.", ephemeral=True)
        await _enviar(interaction, HPLayout(alvo))

    async def _atalho(interaction, valor, alvo, sinal):
        if valor <= 0:
            return await interaction.response.send_message("❌ O valor precisa ser maior que zero.", ephemeral=True)
        membro = await _resolver(interaction, alvo)
        if not PODE_MEXER(interaction.user, membro):
            return await interaction.response.send_message("❌ Você não tem permissão para isso.", ephemeral=True)
        if _ficha(membro) is None:
            return await interaction.response.send_message(
                f"❌ {membro.display_name} ainda não tem HP registrado (precisa de cargo de raça e classe).",
                ephemeral=True)
        res = _aplicar(membro.id, sinal * valor)
        await _enviar(interaction, HPLayout(membro, aviso=_aviso(membro, interaction.user, sinal * valor, *res)))

    @bot.tree.command(name="removerhp", description="Dá dano em você ou em outro jogador.")
    @app_commands.describe(valor="Quanto de HP deseja remover", alvo="Quem receberá o dano (opcional)")
    async def removerhp(interaction: discord.Interaction, valor: int, alvo: discord.User = None):
        await _atalho(interaction, valor, alvo, -1)

    @bot.tree.command(name="adicionarhp", description="Cura você ou outro jogador.")
    @app_commands.describe(valor="Quanto de HP deseja recuperar", alvo="Quem receberá a cura (opcional)")
    async def adicionarhp(interaction: discord.Interaction, valor: int, alvo: discord.User = None):
        await _atalho(interaction, valor, alvo, 1)
