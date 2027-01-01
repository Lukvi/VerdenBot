# painel_jogador.py
"""
Novo /painel (painel do jogador) com INDEXAÇÃO AUTOMÁTICA de comandos.

Como usar (no FINAL do main.py, DEPOIS dos outros `instalar`, antes do
`if __name__ == "__main__":`):

    import painel_jogador
    painel_jogador.instalar(bot, globals())

O segundo argumento (`globals()` do main.py) deixa o painel:
  * usar a `_pn_dados` que já existe (ID, HP, nível, saldo, profissão, reputação...);
  * trazer as abas que o main.py já adicionou por conta própria (Personagens,
    Procurado, Avisos... qualquer chave de `_TAB_EXTRA`), mantendo o nome e o emoji de `PN_ABAS`;
  * trocar o `_PnLayout` antigo pelo novo, para que os botões dessas abas que
    "recarregam o painel" continuem no visual novo.
Se não passar nada, o painel usa uma versão básica (só saldo, HP e inventário).

------------------------------------------------------------------------
COMO INDEXAR UM COMANDO NOVO NO PAINEL (para os próximos que criarmos)
------------------------------------------------------------------------
Um botão que abre um comando já instalado:

    painel_jogador.registrar("economia", "Meu botão", "🛒", comando="loja")
    painel_jogador.registrar("economia", "Top Nível", "🏆", comando="top", args=("level",))

Um botão com lógica própria (função async que recebe a interaction):

    async def minha_acao(i): ...
    painel_jogador.registrar("atividades", "Fazer X", "⚒️", handler=minha_acao)

Uma aba nova (até 10 abas):

    painel_jogador.registrar_aba("guilda", "Guilda", "🏰", conteudo="Texto ou função(user, dados)->str")
    painel_jogador.registrar("guilda", "Entrar", "🚪", comando="guilda_entrar")

Um menu de seleção extra numa aba (ex.: escolher um jogador):

    painel_jogador.registrar_seletor("social", lambda user: MeuSelect())

Regras úteis:
  * Se o comando não estiver instalado no bot, o botão some sozinho (não quebra nada).
  * Registrar o mesmo botão duas vezes só substitui o anterior (seguro em recarga).
  * Cada linha tem no máximo 5 botões; linhas novas são criadas sozinhas.
  * Cada módulo novo pode chamar `registrar(...)` dentro do próprio `instalar(bot)`.
"""
import discord
from collections import Counter

from database import vida, checar_saldo, pegar_inventario

COR = discord.Colour(0x6C3483)
LIMITE_COMPONENTES = 38   # o Discord aceita 40 por mensagem; deixamos folga

_BOT = None
_DADOS = None


# ============================================================
# REGISTRO (a "indexação")
# ============================================================
_ABAS: dict = {}       # chave -> {"nome", "emoji", "conteudo"}
_ACOES: dict = {}      # chave -> [ {rotulo, emoji, comando, args, handler, linha} ]
_SELETORES: dict = {}  # chave -> [ fabrica(user) -> Select ]


_INICIAL = False


def _garantir():
    """Carrega o catálogo inicial uma única vez (antes de qualquer registro novo)."""
    global _INICIAL
    if not _INICIAL:
        _INICIAL = True
        _catalogo_inicial()


def registrar_aba(chave: str, nome: str, emoji: str, conteudo=None):
    """Cria (ou atualiza) uma aba. `conteudo` pode ser texto ou função(user, dados) -> texto."""
    _garantir()
    _ABAS[chave] = {"nome": nome, "emoji": emoji, "conteudo": conteudo}
    _ACOES.setdefault(chave, [])
    _SELETORES.setdefault(chave, [])


def registrar_aba_externa(chave: str, nome: str, emoji: str, construtor):
    """Aba cujo conteúdo e botões são montados por uma função própria:
    construtor(user) -> (texto, thumbnail_url_ou_None, linhas)
    onde `linhas` é uma lista de listas de componentes (Button/Select) prontos."""
    _garantir()
    _ABAS[chave] = {"nome": nome, "emoji": emoji, "conteudo": None, "externa": construtor}
    _ACOES.setdefault(chave, [])
    _SELETORES.setdefault(chave, [])


_MAIN: dict = {}


def _sincronizar_main():
    """Traz para o painel as abas que o main.py registrou em `_TAB_EXTRA` (com nome/emoji de `PN_ABAS`)."""
    extras = _MAIN.get("_TAB_EXTRA") or {}
    info = {k: (n, e) for k, n, e in (_MAIN.get("PN_ABAS") or [])}
    for chave, fn in extras.items():
        if chave in _ABAS and _ABAS[chave].get("externa") is fn:
            continue
        nome, emoji = info.get(chave, (chave.title(), "📌"))
        registrar_aba_externa(chave, nome, emoji, fn)


def registrar(aba: str, rotulo: str, emoji: str, comando: str = None, args: tuple = (),
              handler=None, linha: int = None):
    """Adiciona um botão. Use `comando` (nome do slash command) OU `handler` (async def f(interaction))."""
    _garantir()
    if aba not in _ABAS:
        raise ValueError(f"Aba '{aba}' não existe. Crie antes com registrar_aba().")
    if not comando and not handler:
        raise ValueError("Informe `comando` ou `handler`.")
    lista = _ACOES[aba]
    entrada = {"rotulo": rotulo, "emoji": emoji, "comando": comando, "args": tuple(args),
               "handler": handler, "linha": linha}
    for n, e in enumerate(lista):
        if e["rotulo"] == rotulo:
            lista[n] = entrada
            return
    lista.append(entrada)


def registrar_seletor(aba: str, fabrica):
    """Adiciona um menu de seleção (uma linha própria) à aba. `fabrica(user)` devolve o Select."""
    _garantir()
    if aba not in _ABAS:
        raise ValueError(f"Aba '{aba}' não existe.")
    if fabrica not in _SELETORES[aba]:
        _SELETORES[aba].append(fabrica)


# ============================================================
# UTILIDADES
# ============================================================
def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


def _barra(p, t=14):
    cheio = int(max(0, min(100, p)) / 100 * t)
    return "▰" * cheio + "▱" * (t - cheio)


def _num(txt, padrao=None):
    try:
        return int(str(txt).replace("+", "").replace(" ", "").replace(".", ""))
    except Exception:
        return padrao


def _dados_basicos(user) -> dict:
    d = {"id": "—", "status": "—", "hp": "—", "nivel": "—", "xp": "—", "pct": 0,
         "saldo": "—", "prof": "—", "rep": "—", "itens": 0, "magias": []}
    try:
        v = vida.find_one({"_id": str(user.id)})
        if v and "hp_total" in v:
            d["hp"] = f"{v.get('hp_atual', 0)}/{v['hp_total']}"
    except Exception:
        pass
    try:
        d["saldo"] = checar_saldo(user)
    except Exception:
        pass
    try:
        d["itens"] = len(pegar_inventario(user))
    except Exception:
        pass
    return d


def _dados(user) -> dict:
    base = _dados_basicos(user)
    if _DADOS is not None:
        try:
            base.update(_DADOS(user))
        except Exception as e:
            print(f"[PAINEL] Erro nos dados do jogador: {e}")
    return base


def _fmt(n):
    try:
        return f"{int(n):,}".replace(",", ".")
    except Exception:
        return str(n)


async def _chamar(i: discord.Interaction, cmd: str, *args):
    """Executa um comando real do bot a partir de um botão."""
    c = _BOT.tree.get_command(cmd)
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


def _executar_comando(cmd, args):
    async def h(i):
        await _chamar(i, cmd, *args)
    return h


# ============================================================
# FLUXOS COM LÓGICA PRÓPRIA (oferecer item, falar com NPC, roubar)
# ============================================================
NPCS = [("Mercador Sombrio", "mercador"), ("Guarda da Cidade", "guarda"),
        ("Velho Misterioso", "velho"), ("Taverneiro", "taverneiro"), ("VerdenBot", "teste")]


def _itens_inv(user) -> dict:
    inv = pegar_inventario(user)
    return dict(inv) if isinstance(inv, dict) else dict(Counter(inv))


class _Modal(discord.ui.Modal):
    def __init__(self, titulo, campos, acao):
        super().__init__(title=titulo[:45])
        self.acao, self.inputs = acao, {}
        for chave, label, ph in campos:
            ti = discord.ui.TextInput(label=label, placeholder=ph, required=True, max_length=300)
            self.add_item(ti)
            self.inputs[chave] = ti

    async def on_submit(self, interaction: discord.Interaction):
        await self.acao(interaction, {k: t.value.strip() for k, t in self.inputs.items()})


class _ItemSelect(discord.ui.Select):
    def __init__(self, itens, acao, placeholder="Escolha o item..."):
        ops = [discord.SelectOption(label=f"{n[:80]} x{q}", value=n[:100]) for n, q in list(itens.items())[:25]]
        super().__init__(placeholder=placeholder, options=ops)
        self.acao = acao

    async def callback(self, interaction: discord.Interaction):
        await self.acao(interaction, self.values[0])


class _UserSel(discord.ui.UserSelect):
    def __init__(self, texto, acao):
        super().__init__(placeholder=texto)
        self.acao = acao

    async def callback(self, interaction: discord.Interaction):
        await self.acao(interaction, self.values[0])


class _EscolhaView(discord.ui.View):
    def __init__(self, item):
        super().__init__(timeout=120)
        self.add_item(item)


class _OfertaView(discord.ui.View):
    def __init__(self, user):
        super().__init__(timeout=180)
        self.dest = None
        self.item = None

        async def pick_user(ii, alvo):
            self.dest = alvo
            await ii.response.defer()

        async def pick_item(ii, nome):
            self.item = nome
            await ii.response.defer()

        self.add_item(_UserSel("1) Para quem?", pick_user))
        self.add_item(_ItemSelect(_itens_inv(user), pick_item, "2) Qual item?"))

    @discord.ui.button(label="Definir preço e enviar", emoji="📤", style=discord.ButtonStyle.success, row=2)
    async def enviar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not self.dest or not self.item:
            return await interaction.response.send_message("Escolha o jogador **e** o item primeiro.", ephemeral=True)

        async def go(mi, v):
            await _chamar(mi, "venderitem", self.dest, self.item, max(0, _num(v["q"], 0)))
        await interaction.response.send_modal(
            _Modal("Preço da oferta", [("q", "Preço em Mønters (0 = doação)", "0")], go))


async def _h_oferta(i: discord.Interaction):
    if not _itens_inv(i.user):
        return await i.response.send_message("🎒 Seu inventário está vazio.", ephemeral=True)
    await i.response.send_message("📤 **Oferecer um item a outro jogador**\nEscolha o jogador e o item.",
                                  view=_OfertaView(i.user), ephemeral=True)


class _NpcSel(discord.ui.Select):
    def __init__(self):
        super().__init__(placeholder="Escolha com quem falar...",
                         options=[discord.SelectOption(label=n, value=v) for n, v in NPCS])

    async def callback(self, ii: discord.Interaction):
        npc = self.values[0]

        async def go(mi, v):
            await _chamar(mi, "interagir", npc, v["m"])
        await ii.response.send_modal(
            _Modal("Falar com o NPC", [("m", "O que seu personagem diz?", "Escreva a fala")], go))


async def _h_npc(i: discord.Interaction):
    await i.response.send_message("🗣️ **Com quem você quer falar?**", view=_EscolhaView(_NpcSel()), ephemeral=True)


class _RoubarSelect(discord.ui.UserSelect):
    def __init__(self):
        super().__init__(placeholder="🗡️ Roubar alguém: escolha o jogador...")

    async def callback(self, interaction: discord.Interaction):
        await _chamar(interaction, "roubar", self.values[0])


# ============================================================
# CONTEÚDO PADRÃO DE CADA ABA
# ============================================================
def _c_perfil(user, d):
    return (f"**🆔 ID** {d['id']}  ·  {d['status']}\n"
            f"**❤️ Vida** {d['hp']}\n"
            f"**⭐ Nível** {d['nivel']}  ·  {d['xp']} XP\n`{_barra(d['pct'])}`\n"
            f"**🧰 Profissão** {d['prof']}\n"
            f"**🎭 Reputação** {d['rep']}")


def _c_economia(user, d):
    return f"## 💰 {_fmt(d['saldo'])} Mønters\n🎒 **{d['itens']}** itens no inventário"


def _c_magia(user, d):
    if d["magias"]:
        return f"**{len(d['magias'])}** habilidades aprendidas:\n" + "\n".join(f"• {m}" for m in d["magias"][:15])
    return "Você ainda não aprendeu nenhuma habilidade mágica."


def _c_atividades(user, d):
    return "Escolha uma atividade. Pescar e minerar exigem a profissão e o canal certos."


def _c_social(user, d):
    return "Role dados, veja quem está online, converse com NPCs ou tente a sorte roubando alguém."


# ============================================================
# CATÁLOGO INICIAL (o que já existe hoje)
# ============================================================
def _catalogo_inicial():
    registrar_aba("perfil", "Perfil", "🧬", _c_perfil)
    registrar_aba("economia", "Economia", "💰", _c_economia)
    registrar_aba("magia", "Magia", "📖", _c_magia)
    registrar_aba("atividades", "Atividades", "⚒️", _c_atividades)
    registrar_aba("social", "Social", "🎭", _c_social)

    # --- Perfil ---
    registrar("perfil", "HP", "❤️", comando="hp", linha=0)
    registrar("perfil", "Nível", "⭐", comando="level", linha=0)
    registrar("perfil", "Reputação", "🎭", comando="reputacao", linha=0)
    registrar("perfil", "Perícias", "🎓", comando="pericia", linha=0)
    registrar("perfil", "Profissão", "🧰", comando="profissao", linha=0)
    registrar("perfil", "Meu ID", "🆔", comando="id", linha=1)
    registrar("perfil", "Ficar OFF", "📴", comando="off", linha=1)

    # --- Economia ---
    registrar("economia", "Carteira", "💰", comando="carteira", linha=0)
    registrar("economia", "Mercado", "🛒", comando="loja", linha=0)
    registrar("economia", "Inventário", "🎒", comando="inventario", linha=0)
    registrar("economia", "Vender", "💱", comando="vender", linha=0)
    registrar("economia", "Oferecer item", "🤝", handler=_h_oferta, linha=0)
    registrar("economia", "Top Nível", "🏆", comando="top", args=("level",), linha=1)
    registrar("economia", "Top Dinheiro", "💎", comando="top", args=("dinheiro",), linha=1)

    # --- Magia ---
    registrar("magia", "Grimório", "📚", comando="grimorio", linha=0)
    registrar("magia", "Meu Grimório", "📖", comando="meugrimorio", linha=0)

    # --- Atividades ---
    registrar("atividades", "Procurar", "🔍", comando="procurar", linha=0)
    registrar("atividades", "Pescar", "🎣", comando="pescar", linha=0)
    registrar("atividades", "Minerar", "⛏️", comando="minerar", linha=0)
    registrar("atividades", "Criar", "🛠️", comando="criar", linha=0)
    registrar("atividades", "Usar item", "🧪", comando="usar", linha=1)
    registrar("atividades", "Descartar", "🗑️", comando="descartar", linha=1)

    # --- Social ---
    registrar("social", "Rolar Dados", "🎲", comando="rolar", linha=0)
    registrar("social", "Players", "👥", comando="players", linha=0)
    registrar("social", "Falar com NPC", "🗣️", handler=_h_npc, linha=0)
    registrar_seletor("social", lambda user: _RoubarSelect())


# ============================================================
# PAINEL
# ============================================================
class _Aba(discord.ui.Button):
    def __init__(self, chave, nome, emoji, atual):
        super().__init__(label=nome, emoji=emoji,
                         style=discord.ButtonStyle.primary if atual else discord.ButtonStyle.secondary)
        self.chave = chave

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.edit_message(view=PainelLayout(interaction.user, self.chave))


class _Acao(discord.ui.Button):
    def __init__(self, rotulo, emoji, handler):
        super().__init__(label=rotulo, emoji=emoji, style=discord.ButtonStyle.secondary)
        self.handler = handler

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.handler(interaction)
        except Exception as e:
            print(f"[PAINEL] Erro: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


def _linhas_da_aba(aba: str):
    """Agrupa os botões visíveis em linhas de até 5. Esconde comandos que não estão instalados."""
    por_linha: dict = {}
    for e in _ACOES.get(aba, []):
        if e["comando"] and _BOT.tree.get_command(e["comando"]) is None:
            continue
        if e["linha"] is not None:
            por_linha.setdefault(e["linha"], []).append(e)
        else:
            k = max(por_linha) if por_linha else 0
            por_linha.setdefault(k, [])
            if len(por_linha[k]) >= 5:
                k += 1
                por_linha.setdefault(k, [])
            por_linha[k].append(e)
    linhas = []
    for k in sorted(por_linha):
        itens = por_linha[k]
        for n in range(0, len(itens), 5):   # linhas com mais de 5 viram duas
            linhas.append(itens[n:n + 5])
    return linhas


class PainelLayout(discord.ui.LayoutView):
    def __init__(self, user, aba=None):
        super().__init__(timeout=600)
        self.user_id = user.id
        _sincronizar_main()
        chaves = list(_ABAS)
        if aba not in _ABAS:
            aba = chaves[0]
        info = _ABAS[aba]
        d = _dados(user) if not info.get("externa") else {}

        c = discord.ui.Container(accent_colour=COR)
        c.add_item(discord.ui.Section(
            discord.ui.TextDisplay(f"# {user.display_name}\n-# VERDEN AF · {info['emoji']} {info['nome']}"),
            accessory=discord.ui.Thumbnail(user.display_avatar.url)))
        usados = 4   # container + section (3) — o resto é somado abaixo

        for n in range(0, len(chaves), 4):
            nav = discord.ui.ActionRow()
            for k in chaves[n:n + 4]:
                nav.add_item(_Aba(k, _ABAS[k]["nome"], _ABAS[k]["emoji"], k == aba))
            c.add_item(nav)
            usados += 1 + len(nav.children)

        c.add_item(_sep())

        # ---- aba montada por uma função externa (Personagens, Procurado, Avisos...) ----
        if info.get("externa"):
            try:
                texto, thumb, linhas = info["externa"](user)
            except Exception as e:
                print(f"[PAINEL] Erro na aba externa {aba}: {e}")
                texto, thumb, linhas = "❌ Não consegui carregar esta aba agora.", None, []
            if thumb and str(thumb).startswith("http"):
                c.add_item(discord.ui.Section(discord.ui.TextDisplay(texto[:3500]),
                                              accessory=discord.ui.Thumbnail(thumb)))
            else:
                c.add_item(discord.ui.TextDisplay(texto[:3500]))
            c.add_item(_sep())
            for linha in linhas:
                row = discord.ui.ActionRow()
                for comp in linha:
                    row.add_item(comp)
                c.add_item(row)
            c.add_item(discord.ui.TextDisplay("-# Painel privado · clique na aba atual para atualizar os dados"))
            self.add_item(c)
            return

        cont = info["conteudo"]
        try:
            texto = cont(user, d) if callable(cont) else (cont or "")
        except Exception as e:
            print(f"[PAINEL] Erro no conteúdo da aba {aba}: {e}")
            texto = ""
        if texto:
            c.add_item(discord.ui.TextDisplay(texto[:1800]))
            usados += 1
        c.add_item(_sep())
        usados += 3   # dois separadores + rodapé

        seletores = []
        for fab in _SELETORES.get(aba, []):
            try:
                seletores.append(fab(user))
            except Exception as e:
                print(f"[PAINEL] Erro ao criar seletor: {e}")
        usados += 2 * len(seletores)

        for linha in _linhas_da_aba(aba):
            if usados + 1 + len(linha) > LIMITE_COMPONENTES:
                print(f"[PAINEL] Aba '{aba}' cheia: alguns botões não couberam. Crie uma aba nova.")
                break
            row = discord.ui.ActionRow()
            for e in linha:
                h = e["handler"] or _executar_comando(e["comando"], e["args"])
                row.add_item(_Acao(e["rotulo"], e["emoji"], h))
            c.add_item(row)
            usados += 1 + len(linha)

        for s in seletores:
            row = discord.ui.ActionRow()
            row.add_item(s)
            c.add_item(row)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · clique na aba atual para atualizar os dados"))
        self.add_item(c)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esse painel não é seu. Use `/painel`.", ephemeral=True)
            return False
        return True


# ============================================================
# INSTALAÇÃO
# ============================================================
def instalar(bot, main: dict = None, dados=None):
    """`main`: o `globals()` do main.py (recomendado). Dele saem a `_pn_dados`, as abas extras
    (`_TAB_EXTRA` + `PN_ABAS`) e o `_PnLayout` antigo, que é trocado pelo novo.
    `dados`: alternativa — passe só a função `_pn_dados`."""
    global _BOT, _DADOS, _MAIN
    _BOT = bot
    if callable(main) and dados is None:   # compatibilidade: instalar(bot, _pn_dados)
        main, dados = None, main
    _MAIN = main if isinstance(main, dict) else {}
    _DADOS = dados or _MAIN.get("_pn_dados")
    _garantir()
    _sincronizar_main()
    if _MAIN:
        # os botões das abas antigas chamam `_PnLayout(user, aba)` para recarregar o painel
        _MAIN["_PnLayout"] = PainelLayout

    bot.tree.remove_command("painel")

    @bot.tree.command(name="painel", description="Abre o seu painel de jogador.")
    async def painel(interaction: discord.Interaction):
        await interaction.response.send_message(view=PainelLayout(interaction.user), ephemeral=True)
