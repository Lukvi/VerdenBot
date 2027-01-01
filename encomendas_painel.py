# encomendas_painel.py
"""
/encomendas — pedidos diários e semanal da sua profissão.

  * 3 encomendas por dia (renovam à meia-noite, horário de Brasília) + 1 encomenda grande por semana (segunda).
  * Clientes NPC pedem itens que a sua profissão colhe ou cria. Entregue e receba Mønters + XP de profissão.
  * Itens de qualidade melhor pagam mais (Boa +10%, Superior +25%, Perfeita +50%). Membros de guilda
    ganham bônus pelo nível da guilda e fazem a guilda progredir (missões e XP).
  * Fez as 3 do dia? Ganha um bônus extra.
  * O painel mostra o que você já tem de cada pedido e só libera "Entregar" quando dá.
  * Aparece também no /profissao (resumo + botão) e no /painel (aba Atividades).

Como usar (no FINAL do main.py, depois do oficina_painel, antes do `if __name__ == "__main__":`):

    import encomendas_painel
    encomendas_painel.instalar(bot)

Para o /profissao mostrar o resumo, basta o profissao_painel.py novo (ele detecta este módulo).
Coleção nova no Mongo: "encomendas" (criada sozinha).
"""
import random
from collections import Counter
from datetime import datetime, timedelta, timezone

import discord

from database import bancodedados, pegar_colecao_inventarios, alterar_saldo
from profissoes_sistema import (
    PROFISSOES, pegar_profissao_ativa, pegar_nivel, ganhar_xp_profissao,
)
from crafting_sistema import RECEITAS, nome_base, qualidade_do_nome, _consumir_exato

BRT = timezone(timedelta(hours=-3))
COR = discord.Colour(0x2980B9)
POR_DIA = 3
BONUS_DIA_MONTERS = 40
BONUS_DIA_XP = 25
MULT_QUALIDADE = {"Comum": 1.0, "Boa": 1.10, "Superior": 1.25, "Perfeita": 1.50}
ORDEM_QUALIDADE = {"Comum": 0, "Boa": 1, "Superior": 2, "Perfeita": 3}

colecao = bancodedados["encomendas"]

NPCS = [
    "Mestra Orla, a estalajadeira", "Capitão Brenn, da guarda", "Dona Veliah, a mercadora",
    "Tobias, o aprendiz de mago", "Irmã Calla, do templo", "Garrick, o ferrador",
    "Nara, a cozinheira da vila", "Velho Osric, o cartógrafo", "Lysa, a bardo viajante",
    "Barão Teodor, nobre local", "Mira, a curandeira", "Dren, o mercador de estrada",
]

# profissão -> [(item, valor unitário estimado, nível mínimo)]
POOLS = {
    "minerador": [("Carvão", 6, 1), ("Ferro", 8, 1), ("Cobre", 8, 1), ("Prata", 14, 3), ("Ouro", 22, 5),
                  ("Obsidiana", 38, 6), ("Ametista", 40, 7), ("Topázio", 45, 8), ("Esmeralda", 55, 9),
                  ("Rubi", 70, 11), ("Safira", 75, 11), ("Diamante", 120, 13)],
    "pescador": [("Peixe Jhœt", 6, 1), ("Peixe Dėll Ænder", 7, 1), ("Peixe Oroke", 9, 2), ("Peixe Leverkle", 10, 2),
                 ("Okdre Pixinil", 14, 4), ("Okdre Turingui", 16, 5), ("Okdre Quinronem", 20, 6),
                 ("Peixe Wæralhiquintus", 45, 9)],
    "lenhador": [("Madeira", 3, 1), ("Fibra Vegetal", 3, 1), ("Resina", 6, 1), ("Casca de Árvore", 4, 1),
                 ("Corda", 8, 2), ("Tocha", 12, 2), ("Tinta Natural", 18, 4), ("Seiva Dourada", 35, 6),
                 ("Madeira Nobre", 10, 6), ("Cabo Reforçado", 40, 7)],
    "cacador": [("Pena de Ave", 2, 1), ("Osso", 3, 1), ("Carne Fresca", 4, 1), ("Couro", 5, 1), ("Tecido Limpo", 8, 2),
                ("Presa Afiada", 12, 3), ("Chifre de Cervo", 15, 4), ("Bolsa de Couro", 25, 4),
                ("Pele de Lobo", 30, 6), ("Garra de Urso", 45, 8), ("Amuleto de Presa", 60, 8)],
}


# ------------------------------------------------------------
# UTILIDADES
# ------------------------------------------------------------
def _agora():
    return datetime.now(BRT)


def _chave_dia(dt=None) -> str:
    return "d:" + (dt or _agora()).strftime("%Y-%m-%d")


def _chave_semana(dt=None) -> str:
    ano, sem, _ = (dt or _agora()).isocalendar()
    return f"s:{ano}-W{sem:02d}"


def _renova_em() -> str:
    agora = _agora()
    prox = (agora + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    seg = int((prox - agora).total_seconds())
    return f"{seg // 3600}h{(seg % 3600) // 60:02d}"


def _renova_semana() -> str:
    agora = _agora()
    dias = 7 - agora.weekday()
    prox = (agora + timedelta(days=dias)).replace(hour=0, minute=0, second=0, microsecond=0)
    seg = int((prox - agora).total_seconds())
    d = seg // 86400
    return f"{d}d {(seg % 86400) // 3600}h" if d else f"{seg // 3600}h"


def _preco_db(nome: str):
    try:
        d = bancodedados["itens"].find_one({"nome": nome}, {"preco": 1})
        if d and d.get("preco"):
            return int(d["preco"])
        d = bancodedados["peixes"].find_one({"nome": nome}, {"preco": 1})
        if d and d.get("preco"):
            return int(d["preco"])
    except Exception:
        pass
    return None


def _pool(prof: str, nivel: int) -> list:
    """[(item, valor, nivel_min)] que o jogador pode receber."""
    if prof in POOLS:
        base = POOLS[prof]
    else:  # ferreiro / alquimista: pedidos vêm das próprias receitas
        base = []
        for r in RECEITAS:
            if r["profissao"] != prof:
                continue
            est = sum(r["materiais"].values()) * 5 + r["nivel_min"] * 8
            base.append((r["nome"], est, r["nivel_min"]))
    return [(n, v, m) for n, v, m in base if m <= nivel + 1]


def _gerar(prof: str, nivel: int, rng: random.Random, n: int, semanal=False) -> list:
    pool = _pool(prof, nivel) or [("Madeira", 3, 1)]
    pedidos, usados = [], set()
    for idx in range(n):
        livres = [p for p in pool if p[0] not in usados] or pool
        # itens mais caros/difíceis pesam menos, mas os do nível atual aparecem
        pesos = [1.0 / (1 + max(0, p[2] - 1) * 0.1) for p in livres]
        if semanal:
            livres = sorted(livres, key=lambda p: p[1])[len(livres) // 2:] or livres
            pesos = [1.0] * len(livres)
        nome, valor, nmin = rng.choices(livres, weights=pesos, k=1)[0]
        usados.add(nome)
        db = _preco_db(nome)
        unit = db if db else valor
        if unit >= 40:
            qtd = rng.randint(1, 2)
        elif unit >= 15:
            qtd = rng.randint(1, 3) + nivel // 6
        else:
            qtd = rng.randint(3, 6) + nivel // 3
        if semanal:
            qtd = max(3, qtd * 2)
        mult = 2.2 if semanal else 1.4
        recompensa = int(round(qtd * unit * mult))
        xp = 8 + qtd * 3 + nmin * 2
        if semanal:
            xp = int(xp * 2.5)
        pedidos.append({
            "npc": rng.choice(NPCS), "item": nome, "qtd": qtd,
            "recompensa": recompensa, "xp": xp, "entregue": False,
        })
    return pedidos


def _carregar(user, prof: str, chave: str, semanal=False) -> dict:
    """Devolve o documento (cria na primeira vez; as encomendas ficam fixas até renovar)."""
    filtro = {"discord_id": user.id, "prof": prof, "chave": chave}
    doc = colecao.find_one(filtro)
    if doc:
        return doc
    nivel = pegar_nivel(user, prof)
    rng = random.Random(f"{user.id}-{prof}-{chave}")
    novo = {"pedidos": _gerar(prof, nivel, rng, 1 if semanal else POR_DIA, semanal), "bonus": False}
    colecao.update_one(filtro, {"$setOnInsert": novo}, upsert=True)
    return colecao.find_one(filtro)


def _inv(user_id: int) -> list:
    doc = pegar_colecao_inventarios().find_one({"discord_id": user_id})
    return list(doc.get("itens", [])) if doc else []


def _disponiveis(inv: list, item: str) -> list:
    """Nomes exatos do inventário que servem para o pedido, da pior qualidade para a melhor."""
    achados = [i for i in inv if nome_base(i) == item]
    return sorted(achados, key=lambda n: ORDEM_QUALIDADE.get(qualidade_do_nome(n), 0))


def resumo(user, prof: str) -> str:
    """Texto curto para o /profissao."""
    try:
        if prof not in PROFISSOES:
            return ""
        d = _carregar(user, prof, _chave_dia())
        feitas = sum(1 for p in d["pedidos"] if p["entregue"])
        s = _carregar(user, prof, _chave_semana(), True)
        sem = "✅" if s["pedidos"][0]["entregue"] else "⏳"
        return f"📦 **Encomendas:** {feitas}/{len(d['pedidos'])} hoje · semanal {sem}"
    except Exception as e:
        print(f"[ENCOMENDAS] Erro no resumo: {e}")
        return ""


# ------------------------------------------------------------
# ENTREGA
# ------------------------------------------------------------
def _entregar(user, prof: str, chave: str, idx: int, semanal: bool):
    """Devolve (ok, mensagem)."""
    doc = _carregar(user, prof, chave, semanal)
    if idx >= len(doc["pedidos"]):
        return False, "Pedido não encontrado."
    p = doc["pedidos"][idx]
    if p["entregue"]:
        return False, "Você já entregou esse pedido."

    inv = _inv(user.id)
    achados = _disponiveis(inv, p["item"])
    if len(achados) < p["qtd"]:
        return False, f"Faltam itens: você tem {len(achados)}/{p['qtd']} de **{p['item']}**."
    escolhidos = achados[:p["qtd"]]

    # reserva o pedido (evita entregar duas vezes com cliques rápidos)
    filtro = {"discord_id": user.id, "prof": prof, "chave": chave, f"pedidos.{idx}.entregue": False}
    if colecao.update_one(filtro, {"$set": {f"pedidos.{idx}.entregue": True}}).modified_count != 1:
        return False, "Você já entregou esse pedido."
    if not _consumir_exato(user.id, dict(Counter(escolhidos))):
        colecao.update_one({"discord_id": user.id, "prof": prof, "chave": chave},
                           {"$set": {f"pedidos.{idx}.entregue": False}})
        return False, "Seu inventário mudou. Tente de novo."

    mult = sum(MULT_QUALIDADE.get(qualidade_do_nome(n), 1.0) for n in escolhidos) / len(escolhidos)
    try:
        import guilda_painel
        mult_guilda = guilda_painel.bonus_encomenda(user.id)
    except Exception:
        mult_guilda = 1.0
    dinheiro = int(round(p["recompensa"] * mult * mult_guilda))
    alterar_saldo(user, dinheiro)
    nivel, upou = ganhar_xp_profissao(user, prof, p["xp"])

    msg = f"✅ Entregue **{p['qtd']}x {p['item']}**! 💰 +{dinheiro} Mønters · ✨ +{p['xp']} XP de profissão"
    if mult > 1.0:
        msg += f" (qualidade +{int(round((mult - 1) * 100))}%)"
    if mult_guilda > 1.0:
        msg += f" (guilda +{int(round((mult_guilda - 1) * 100))}%)"
    try:
        import guilda_painel
        guilda_painel.progresso(user.id, "encomenda", 1)
        if semanal:
            guilda_painel.progresso(user.id, "semanal", 1)
    except Exception:
        pass
    if upou:
        msg += f"\n📈 Nível **{nivel}** na profissão!"

    if not semanal:
        doc = colecao.find_one({"discord_id": user.id, "prof": prof, "chave": chave})
        if all(x["entregue"] for x in doc["pedidos"]):
            r = colecao.update_one({"discord_id": user.id, "prof": prof, "chave": chave, "bonus": False},
                                   {"$set": {"bonus": True}})
            if r.modified_count == 1:
                alterar_saldo(user, BONUS_DIA_MONTERS)
                nivel, upou2 = ganhar_xp_profissao(user, prof, BONUS_DIA_XP)
                msg += (f"\n🎉 **Dia completo!** Bônus: 💰 +{BONUS_DIA_MONTERS} Mønters · ✨ +{BONUS_DIA_XP} XP"
                        + (f"\n📈 Nível **{nivel}** na profissão!" if upou2 else ""))
    return True, msg


# ------------------------------------------------------------
# PAINEL
# ------------------------------------------------------------
def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


class _Btn(discord.ui.Button):
    def __init__(self, label, emoji, estilo, fn, desligado=False):
        super().__init__(label=label, emoji=emoji, style=estilo, disabled=desligado)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction)
        except Exception as e:
            print(f"[ENCOMENDAS] Erro no botão: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Algo deu errado.", ephemeral=True)


def _linha(p: dict, inv: list, num) -> tuple:
    """(texto, pode_entregar)"""
    tem = len(_disponiveis(inv, p["item"]))
    if p["entregue"]:
        return f"**{num}.** ~~{p['qtd']}x {p['item']}~~ ✅ entregue", False
    ok = tem >= p["qtd"]
    marca = "🟢" if ok else "🔴"
    return (f"**{num}.** {marca} **{p['qtd']}x {p['item']}** — _{p['npc']}_\n"
            f"　Você tem {min(tem, 999)}/{p['qtd']} · 💰 {p['recompensa']} · ✨ {p['xp']} XP", ok)


class EncomendasLayout(discord.ui.LayoutView):
    def __init__(self, user, aviso=""):
        super().__init__(timeout=600)
        self.user = user
        prof = pegar_profissao_ativa(user)
        c = discord.ui.Container(accent_colour=COR)
        c.add_item(discord.ui.TextDisplay("# 📦 Encomendas"))
        c.add_item(_sep())
        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))
            c.add_item(_sep())

        if prof not in PROFISSOES:
            c.add_item(discord.ui.TextDisplay("Escolha uma profissão em `/profissao` para receber encomendas."))
            self.add_item(c)
            return
        self.prof = prof
        inv = _inv(user.id)
        dia = _carregar(user, prof, _chave_dia())
        sem = _carregar(user, prof, _chave_semana(), True)
        self.dia, self.sem = dia, sem

        feitas = sum(1 for p in dia["pedidos"] if p["entregue"])
        c.add_item(discord.ui.TextDisplay(
            f"## {PROFISSOES[prof]} · nível {pegar_nivel(user, prof)}\n"
            f"### 📅 Do dia ({feitas}/{len(dia['pedidos'])}) · renova em {_renova_em()}"))

        botoes = []
        linhas = []
        for n, p in enumerate(dia["pedidos"], 1):
            txt, ok = _linha(p, inv, n)
            linhas.append(txt)
            botoes.append((f"Entregar {n}", ok and not p["entregue"], dia["chave"], n - 1, False))
        c.add_item(discord.ui.TextDisplay("\n".join(linhas)))
        if dia.get("bonus"):
            c.add_item(discord.ui.TextDisplay("🎉 Bônus de dia completo recebido."))
        else:
            c.add_item(discord.ui.TextDisplay(f"-# Complete as {POR_DIA} para ganhar +{BONUS_DIA_MONTERS} Mønters e +{BONUS_DIA_XP} XP."))

        c.add_item(_sep())
        sp = sem["pedidos"][0]
        txt, ok = _linha(sp, inv, "★")
        c.add_item(discord.ui.TextDisplay(f"### 🏆 Encomenda grande da semana · renova em {_renova_semana()}\n{txt}"))
        botoes.append(("Entregar ★", ok and not sp["entregue"], sem["chave"], 0, True))

        row = discord.ui.ActionRow()
        for rot, ativo, chave, idx, semanal in botoes:
            row.add_item(_Btn(rot, "📦" if not semanal else "🏆",
                              discord.ButtonStyle.success if ativo else discord.ButtonStyle.secondary,
                              lambda i, ch=chave, ix=idx, sm=semanal: self._entregar(i, ch, ix, sm),
                              desligado=not ativo))
        c.add_item(row)
        r2 = discord.ui.ActionRow()
        r2.add_item(_Btn("Atualizar", "🔄", discord.ButtonStyle.secondary, self._atualizar))
        c.add_item(r2)
        c.add_item(discord.ui.TextDisplay("-# Painel privado · itens de melhor qualidade pagam mais."))
        self.add_item(c)

    async def _atualizar(self, i: discord.Interaction):
        await i.response.edit_message(view=EncomendasLayout(self.user))

    async def _entregar(self, i: discord.Interaction, chave: str, idx: int, semanal: bool):
        await i.response.defer()
        ok, msg = _entregar(self.user, self.prof, chave, idx, semanal)
        await i.edit_original_response(view=EncomendasLayout(self.user, aviso=msg if ok else f"❌ {msg}"))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("Esse painel não é seu. Use `/encomendas`.", ephemeral=True)
            return False
        return True


# ------------------------------------------------------------
# INSTALAÇÃO
# ------------------------------------------------------------
def instalar(bot):
    bot.tree.remove_command("encomendas")

    @bot.tree.command(name="encomendas", description="Veja e entregue as encomendas da sua profissão.")
    async def encomendas(interaction: discord.Interaction):
        await interaction.response.send_message(view=EncomendasLayout(interaction.user), ephemeral=True)

    try:
        import painel_jogador
        painel_jogador.registrar("atividades", "Encomendas", "📦", comando="encomendas", linha=1)
    except Exception as e:
        print(f"[ENCOMENDAS] Não indexei no /painel: {e}")
