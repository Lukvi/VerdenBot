# procurar_painel.py
"""
Novo /procurar: cartão de resultado com raridade, descrição, XP e hora da próxima busca.

Substitui o /procurar antigo (mesmo nome).

Como usar (no FINAL do main.py, junto com os outros painéis,
antes do `if __name__ == "__main__":`):

    import procurar_painel
    procurar_painel.instalar(bot, cooldowns, CANAL_POR_AMBIENTE, COOLDOWN_SEGUNDOS)

`cooldowns`, `CANAL_POR_AMBIENTE` e `COOLDOWN_SEGUNDOS` são as variáveis que já existem
no seu main.py. Usamos o MESMO dicionário de cooldown, então o aviso
"o cooldown do /procurar acabou" continua funcionando.

Ajustes rápidos de balanceamento estão logo abaixo (PESOS e CHANCE_NADA).
"""
import random
import re
import time

import discord

import setup_itens as SI
from database import alterar_saldo, pegar_colecao_inventarios

try:
    from level_system import add_xp
except Exception:  # sem XP se o módulo não existir
    add_xp = None

# ------------------------------------------------------------
# AJUSTES DE BALANCEAMENTO
# ------------------------------------------------------------
PESOS = {"comum": 10, "raro": 4, "valioso": 1}   # quanto maior, mais fácil de achar
CHANCE_NADA = 0.30                               # 30% de não achar nada
XP_MIN, XP_MAX = 3, 10                           # XP ganho (mesmo quando não acha nada)

RARIDADES = {
    "comum": ("⚪", "Comum", 0x95A5A6),
    "raro": ("🔵", "Raro", 0x3498DB),
    "valioso": ("🟡", "Valioso", 0xF1C40F),
}

# ambiente -> (nome bonito, emoji, prefixo das listas em setup_itens, prefixo das mensagens de "nada")
AMBIENTES = {
    "cidade": ("Cidade", "🏙️", "cidade"),
    "floresta": ("Floresta", "🌲", "floresta"),
    "natureza_fria": ("Terras Congelantes", "❄️", "congelante"),
    "deserto": ("Deserto", "🏜️", "deserto"),
    "templo": ("Templo", "🛕", "templo"),
    "inferno": ("Inferno", "🔥", "inferno"),
    "rio_mar_lagos": ("Águas", "🌊", "agua"),
    "pantano": ("Pântano", "🐊", "pantano"),
    "campos": ("Campos", "🌾", "campos"),
    "arena": ("Arena", "⚔️", "arena"),
    "escola_magia": ("Escola de Magia", "🔮", "escola_magia"),
}

NADA_PADRAO = [
    "Você procurou ao redor, mas não encontrou absolutamente nada.",
    "Nada de valor apareceu em sua busca.",
    "O ambiente está vazio neste momento.",
    "Você sentiu uma brisa, mas nada de interessante para pegar.",
    "As sombras esconderam qualquer coisa que pudesse estar aqui.",
    "Seu olhar varreu o local, mas a sorte não sorriu para você.",
    "O silêncio prevalece, e nada foi encontrado.",
    "Nem mesmo um vestígio foi encontrado.",
    "Talvez da próxima vez a sorte esteja ao seu lado.",
]


# ------------------------------------------------------------
# DADOS
# ------------------------------------------------------------
def _listas(prefixo: str):
    """[(raridade, [itens])] lido de setup_itens (itens_<prefixo>_comuns/raros/valiosos)."""
    return [(r, list(getattr(SI, f"itens_{prefixo}_{sufixo}", []))) for r, sufixo in
            (("comum", "comuns"), ("raro", "raros"), ("valioso", "valiosos"))]


def _mensagens_nada(prefixo: str):
    if prefixo == "cidade":
        return getattr(SI, "nada_encontrado_mensagens_cidade", None) or NADA_PADRAO
    return getattr(SI, f"mensagens_nada_{prefixo}", None) or NADA_PADRAO


def _eh_moeda(item: dict) -> bool:
    """Itens como "Dez Mønters" / "100 Mønters" pagam direto no saldo."""
    nome = str(item.get("nome", "")).strip().lower()
    return nome.endswith("mønters") or nome.endswith("monters")


def _sortear(prefixo: str):
    """Devolve (item_dict, raridade) ou (None, None) para 'nada encontrado'."""
    if random.random() < CHANCE_NADA:
        return None, None
    candidatos, pesos = [], []
    for raridade, itens in _listas(prefixo):
        for it in itens:
            candidatos.append((it, raridade))
            pesos.append(it.get("peso", PESOS[raridade]))
    if not candidatos:
        return None, None
    return random.choices(candidatos, weights=pesos, k=1)[0]


def _ambiente_do_canal(canais_por_ambiente: dict, canal_id: int):
    for amb, canais in canais_por_ambiente.items():
        if canal_id in canais:
            return amb
    return None


def _fmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _cartao(texto: str, cor: int) -> discord.ui.LayoutView:
    c = discord.ui.Container(accent_colour=discord.Colour(cor))
    c.add_item(discord.ui.TextDisplay(texto))
    v = discord.ui.LayoutView(timeout=None)
    v.add_item(c)
    return v


# ------------------------------------------------------------
# INSTALAÇÃO
# ------------------------------------------------------------
def instalar(bot, cooldowns: dict, canais_por_ambiente: dict, cooldown_segundos: int = 900):
    bot.tree.remove_command("procurar")

    @bot.tree.command(name="procurar", description="Procure por itens em seu ambiente atual.")
    async def procurar(interaction: discord.Interaction):
        user = interaction.user
        agora = time.time()

        # ---- cooldown ----
        ultimo = cooldowns.get(user.id)
        if ultimo is not None and agora - ultimo < cooldown_segundos:
            libera = int(ultimo + cooldown_segundos)
            return await interaction.response.send_message(
                f"⏳ Você já procurou há pouco. Poderá procurar de novo <t:{libera}:R> (às <t:{libera}:t>).",
                ephemeral=True)

        # ---- ambiente ----
        amb = _ambiente_do_canal(canais_por_ambiente, interaction.channel_id)
        if not amb or amb not in AMBIENTES:
            return await interaction.response.send_message(
                "⚠️ Ambiente não identificado para este canal. Não é possível procurar aqui.", ephemeral=True)
        nome_amb, emoji_amb, prefixo = AMBIENTES[amb]

        cooldowns[user.id] = agora
        proxima = int(agora + cooldown_segundos)
        item, raridade = _sortear(prefixo)

        # ---- XP (sempre) ----
        xp = random.randint(XP_MIN, XP_MAX)
        if add_xp:
            try:
                add_xp(user, xp, reason="Procurando loot")
            except Exception as e:
                print(f"[PROCURAR] Erro ao dar XP: {e}")
                xp = 0
        rodape = f"✨ **+{xp} XP** · ⏳ Próxima busca <t:{proxima}:R>"
        topo = f"# 🔍 {emoji_amb} {nome_amb}\n-# {user.display_name} procurou por aqui"

        # ---- nada ----
        if item is None:
            texto = f"{topo}\n\n## Nada encontrado...\n{random.choice(_mensagens_nada(prefixo))}\n\n{rodape}"
            return await interaction.response.send_message(
                view=_cartao(texto, 0x808080), allowed_mentions=discord.AllowedMentions.none())

        emoji_r, nome_r, cor = RARIDADES[raridade]
        nome = item.get("nome", "Item desconhecido")
        valor = int(item.get("preco", 0) or 0)

        # ---- moeda: cai direto no saldo ----
        if _eh_moeda(item) and valor > 0:
            alterar_saldo(user, valor)
            texto = (f"{topo}\n\n## {emoji_r} {_fmt(valor)} Mønters\n"
                     f"Você achou **{_fmt(valor)} Mønters** no chão e guardou na carteira.\n"
                     f"-# Raridade: {nome_r}\n\n{rodape}")
            return await interaction.response.send_message(
                view=_cartao(texto, cor), allowed_mentions=discord.AllowedMentions.none())

        # ---- item ----
        pegar_colecao_inventarios().update_one(
            {"discord_id": user.id}, {"$push": {"itens": nome}}, upsert=True)
        desc = str(item.get("descricao", "")).strip()
        texto = (f"{topo}\n\n## {emoji_r} {nome}\n{desc}\n"
                 f"-# Raridade: {nome_r}" + (f" · Vale {_fmt(valor)} Mønters" if valor else "") +
                 f"\n\n{rodape}")
        await interaction.response.send_message(
            view=_cartao(texto, cor), allowed_mentions=discord.AllowedMentions.none())

    # indexa no /painel (se o painel novo estiver instalado)
    try:
        import painel_jogador
        painel_jogador.registrar("atividades", "Procurar", "🔍", comando="procurar", linha=0)
    except Exception as e:
        print(f"[PROCURAR] Não indexei no /painel: {e}")
