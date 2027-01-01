"""
droparloot.py — /droparloot (só Mestre)

O Mestre narra os inimigos; quando os jogadores vencem, ele usa:
    /droparloot item1 [item2 ... item5]
Os itens (só os que o bot/site reconhecem, com autocomplete) caem no chão do canal, no mesmo estilo do
/descartar: cada item ganha um botão "Pegar" e fica com quem clicar primeiro. Nada é tirado do inventário de
ninguém (o loot "nasce" do nada). Se a mochila de quem clicou estiver cheia, o item continua no chão.

Instalar no main.py:   import droparloot ; droparloot.instalar(bot)
"""
import asyncio
import time
import unicodedata

import discord
from discord import app_commands

from database import bancodedados, adicionar_item_inventario

MAX_ITENS = 5
TIMEOUT = 900            # 15 min, igual ao /descartar
_CACHE_SEG = 60
_cache = {"t": 0.0, "nomes": []}


def _norm(s):
    s = str(s or "").casefold().replace("æ", "ae").replace("œ", "oe")
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).strip()


# ----------------------------------------------------------------------------
# Catálogo: tudo o que o bot e o site reconhecem como item
# ----------------------------------------------------------------------------
def _montar_nomes():
    nomes = set()
    try:                                                   # a mesma lista que o bot manda ao site
        import ponte_economia
        for it in ponte_economia._montar_catalogo():
            if it.get("nome"):
                nomes.add(str(it["nome"]))
    except Exception as e:
        print(f"[DROPARLOOT] catálogo do site indisponível: {type(e).__name__}: {e}")
    for col in ("itens", "peixes"):                       # reforço direto do banco (inclui itens da Forja)
        try:
            for d in bancodedados[col].find({}, {"nome": 1}):
                if d.get("nome"):
                    nomes.add(str(d["nome"]))
        except Exception:
            pass
    try:                                                   # minérios, plantas, caça, madeira...
        from descobertas_catalogo import TODOS
        nomes.update(TODOS)
    except Exception:
        pass
    return sorted(nomes, key=_norm)


async def _catalogo():
    if not _cache["nomes"] or time.time() - _cache["t"] > _CACHE_SEG:
        nomes = await asyncio.to_thread(_montar_nomes)
        if nomes:
            _cache.update(t=time.time(), nomes=nomes)
    return _cache["nomes"]


def _resolver(texto, catalogo):
    """Nome digitado -> nome oficial do item (ou None se o bot não conhece)."""
    n = _norm(texto)
    for nome in catalogo:
        if _norm(nome) == n:
            return nome
    return None


# ----------------------------------------------------------------------------
# O loot no chão
# ----------------------------------------------------------------------------
class _Botao(discord.ui.Button):
    def __init__(self, idx, nome):
        super().__init__(label=f"Pegar {nome}"[:80], style=discord.ButtonStyle.green, row=idx)
        self.idx, self.nome = idx, nome

    async def callback(self, interaction: discord.Interaction):
        v = self.view
        if self.idx in v.tomados:                          # reserva síncrona: sem corrida entre dois cliques
            await interaction.response.send_message("Esse item já foi pego por alguém.", ephemeral=True)
            return
        v.tomados.add(self.idx)
        await interaction.response.defer()
        try:
            from inventario_guarda import cabe
            ok, msg = await asyncio.to_thread(cabe, bancodedados, interaction.user.id, [self.nome])
            if not ok:
                v.tomados.discard(self.idx)
                await interaction.followup.send(msg, ephemeral=True)
                return
            await asyncio.to_thread(adicionar_item_inventario, interaction.user, self.nome)
        except Exception as e:
            v.tomados.discard(self.idx)
            print(f"[DROPARLOOT] erro ao pegar {self.nome}: {type(e).__name__}: {e}")
            await interaction.followup.send("Não consegui entregar o item agora. Tente de novo.", ephemeral=True)
            return
        v.pegos[self.idx] = interaction.user.display_name
        self.disabled = True
        self.style = discord.ButtonStyle.secondary
        self.label = f"{self.nome} — {interaction.user.display_name}"[:80]
        await interaction.edit_original_response(embed=v.embed(), view=v)
        if len(v.tomados) == len(v.itens):
            v.stop()


class LootView(discord.ui.View):
    def __init__(self, itens):
        super().__init__(timeout=TIMEOUT)
        self.itens = list(itens)
        self.pegos = {}                                     # idx -> nome de quem pegou
        self.tomados = set()                                # idx reservados/pegos
        self.mensagem = None
        for i, nome in enumerate(self.itens):
            self.add_item(_Botao(i, nome))

    def embed(self, expirado=False):
        linhas = []
        for i, nome in enumerate(self.itens):
            if i in self.pegos:
                linhas.append(f"✅ **{nome}** — pego por {self.pegos[i]}")
            elif expirado:
                linhas.append(f"💨 **{nome}** — desapareceu")
            else:
                linhas.append(f"🎁 **{nome}** — no chão")
        if expirado:
            desc = "O tempo passou e o que sobrou do loot se perdeu.\n\n"
        else:
            desc = "Os inimigos tombaram e deixaram algo para trás.\nClique em **Pegar** — fica com quem for mais rápido!\n\n"
        return discord.Embed(title="💀 Loot no chão!", description=desc + "\n".join(linhas),
                             color=0x555555 if expirado else 0xFFAA00)

    async def on_timeout(self):
        for c in self.children:
            c.disabled = True
        if self.mensagem:
            try:
                await self.mensagem.edit(embed=self.embed(expirado=True), view=self)
            except Exception:
                pass


# ----------------------------------------------------------------------------
# Comando
# ----------------------------------------------------------------------------
async def _eh_mestre(interaction):
    try:
        import ponte_cenas
        return await ponte_cenas._eh_mestre(interaction)    # administrador OU Mestre cadastrado no site
    except Exception:
        return bool(getattr(interaction.user, "guild_permissions", None) and interaction.user.guild_permissions.administrator)


def instalar(bot):
    async def _sugerir(interaction: discord.Interaction, atual: str):
        try:
            busca = _norm(atual)
            return [app_commands.Choice(name=n[:100], value=n[:100])
                    for n in await _catalogo() if not busca or busca in _norm(n)][:25]
        except Exception:
            return []

    @bot.tree.command(name="droparloot", description="(Mestre) Derruba de 1 a 5 itens no chão para os jogadores pegarem.")
    @app_commands.guild_only()
    @app_commands.describe(item1="1º item do loot", item2="2º item (opcional)", item3="3º item (opcional)",
                           item4="4º item (opcional)", item5="5º item (opcional)")
    async def droparloot(interaction: discord.Interaction, item1: str, item2: str = None, item3: str = None,
                         item4: str = None, item5: str = None):
        if not await _eh_mestre(interaction):
            await interaction.response.send_message("❌ Só o Mestre usa o /droparloot.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        pedidos = [x.strip() for x in (item1, item2, item3, item4, item5) if x and x.strip()]
        catalogo = await _catalogo()
        itens, desconhecidos = [], []
        for p in pedidos:
            nome = _resolver(p, catalogo)
            (itens if nome else desconhecidos).append(nome or p)
        if desconhecidos:
            await interaction.followup.send(
                "❌ O bot não reconhece: " + ", ".join(f"**{d}**" for d in desconhecidos) +
                ".\nEscolha pelas sugestões que aparecem ao digitar.", ephemeral=True)
            return
        view = LootView(itens)
        try:
            view.mensagem = await interaction.channel.send(embed=view.embed(), view=view)
        except Exception as e:
            await interaction.followup.send(f"Não consegui postar o loot neste canal: {e}", ephemeral=True)
            return
        await interaction.followup.send(f"✅ Loot derrubado: {', '.join(itens)}.", ephemeral=True)

    for nome in ("item1", "item2", "item3", "item4", "item5"):
        droparloot.autocomplete(nome)(_sugerir)
