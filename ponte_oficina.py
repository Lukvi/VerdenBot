"""
ponte_oficina.py — Oficina própria e Mochila.

Cada jogador tem uma oficina com 3 partes que sobem de nível (Mønters + materiais):
  🔨 Bancada   +2% de chance de sucesso ao criar, por nível (máx. nível 5 = +10%)
  📦 Depósito  +5 slots de mochila por nível (base 15; máx. nível 5 = 40 slots)
  🕯️ Estante   mostra itens do jogador no perfil do site (nível 1 = 2 itens, 2 = 4, 3 = 6)

Pedidos do site (bot_pedidos):
  oficina_melhorar  (jogador)  dados {parte}
  oficina_estante   (jogador)  dados {itens:[nomes]}

Discord: /mochila (ver slots, excedentes e oficina) e /oficina_melhorar.
Também avisa (sino + DM) quando a mochila enche e quando a sacola de excedentes esvazia.

Desligar tudo:  OFICINA_SITE=0 no .env.
"""
import asyncio
import os
from collections import Counter
from types import SimpleNamespace

import discord
from discord import app_commands
from discord.ext import tasks

import ponte_economia as E
import ponte_site as _p
from database import bancodedados, remover_item_inventario
import inventario_guarda as G

PARTES = {
    "bancada": {"nome": "Bancada", "emoji": "🔨", "efeito": "+2% de chance de sucesso ao criar, por nível",
                "niveis": [(300, {"Madeira": 10, "Ferro": 5}), (700, {"Madeira Nobre": 3, "Aço": 5}), (1500, {"Aço": 10, "Cobre": 8}),
                           (3000, {"Prata": 6, "Madeira Nobre": 6}), (6000, {"Ouro": 5, "Diamante": 1})]},
    "deposito": {"nome": "Depósito", "emoji": "📦", "efeito": "+5 slots de mochila por nível",
                 "niveis": [(200, {"Madeira": 8, "Corda": 4}), (500, {"Madeira": 15, "Corda": 8, "Couro": 4}), (1100, {"Madeira Nobre": 4, "Corda": 10, "Couro": 8}),
                            (2200, {"Aço": 8, "Madeira Nobre": 6, "Couro": 10}), (4500, {"Aço": 15, "Madeira Nobre": 10, "Ouro": 3})]},
    "estante": {"nome": "Estante", "emoji": "🕯️", "efeito": "mostra 2 itens por nível no seu perfil do site",
                "niveis": [(250, {"Madeira": 8, "Frasco de Vidro": 3}), (800, {"Madeira Nobre": 3, "Frasco de Vidro": 6}),
                           (2000, {"Madeira Nobre": 6, "Prata": 4, "Frasco de Vidro": 10})]},
}
ALIAS = {"bancada": "bancada", "deposito": "deposito", "depósito": "deposito", "estante": "estante"}


def _ligado():
    return os.getenv("OFICINA_SITE", "1").strip() not in ("0", "false", "nao", "não")


def oficina(uid):
    d = bancodedados["oficinas"].find_one({"discord_id": int(uid)}) or {}
    return {k: int(d.get(k) or 0) for k in PARTES} | {"estante_itens": list(d.get("estante_itens") or [])}


def proximo(parte, nivel):
    """(custo, materiais) do próximo nível ou None se já está no máximo."""
    n = PARTES[parte]["niveis"]
    return n[nivel] if nivel < len(n) else None


def estado(uid):
    """Tudo o que o site e o Discord mostram."""
    o = oficina(uid)
    doc = bancodedados["inventarios"].find_one({"discord_id": int(uid)}) or {}
    tem = Counter(doc.get("itens") or [])
    partes = {}
    for k, p in PARTES.items():
        nx = proximo(k, o[k])
        partes[k] = {"nome": p["nome"], "emoji": p["emoji"], "efeito": p["efeito"], "nivel": o[k], "max": len(p["niveis"]),
                     "proximo": ({"custo": nx[0], "materiais": [{"nome": n, "qtd": q, "tem": int(tem.get(n, 0))} for n, q in nx[1].items()]} if nx else None)}
    return {"partes": partes, "estante_itens": o["estante_itens"], "estante_slots": 2 * o["estante"],
            "mochila": {"usados": len(set(doc.get("itens") or [])), "max": G.limite_de(bancodedados, uid), "excedente": dict(Counter(doc.get("excedente") or []))}}


def melhorar(uid, parte):
    """Sobe um nível. Levanta ValueError(mensagem) se não der. Devolve a mensagem de sucesso."""
    parte = ALIAS.get(str(parte).strip().lower())
    if not parte:
        raise ValueError("Parte da oficina desconhecida.")
    o = oficina(uid)
    nx = proximo(parte, o[parte])
    P = PARTES[parte]
    if not nx:
        raise ValueError(f"{P['nome']} já está no nível máximo.")
    custo, mats = nx
    doc = bancodedados["inventarios"].find_one({"discord_id": int(uid)}) or {}
    tem = Counter(doc.get("itens") or [])
    falta = [f"{q - tem.get(n, 0)}× {n}" for n, q in mats.items() if tem.get(n, 0) < q]
    if falta:
        raise ValueError("Faltam materiais: " + ", ".join(falta) + ".")
    u = bancodedados["usuarios"]
    if u.update_one({"discord_id": int(uid), "monters": {"$gte": custo}}, {"$inc": {"monters": -custo}}).matched_count == 0:
        raise ValueError(f"Mønters insuficientes: a melhoria custa {custo}.")
    user = SimpleNamespace(id=int(uid))
    tirados = []
    for n, q in mats.items():
        if remover_item_inventario(user, n, q):
            tirados.append((n, q))
        else:                                                    # desfaz tudo
            for nn, qq in tirados:
                bancodedados["inventarios"].update_one({"discord_id": int(uid)}, {"$push": {"itens": {"$each": [nn] * qq}}})
            u.update_one({"discord_id": int(uid)}, {"$inc": {"monters": custo}})
            raise ValueError("Não consegui retirar os materiais. Nada foi cobrado.")
    bancodedados["oficinas"].update_one({"discord_id": int(uid)}, {"$set": {parte: o[parte] + 1}}, upsert=True)
    extra = ""
    if parte == "deposito":
        extra = f" Sua mochila agora tem {G.limite_de(bancodedados, uid)} slots."
    return f"{P['emoji']} {P['nome']} subiu para o nível {o[parte] + 1}!{extra}"


def definir_estante(uid, itens):
    o = oficina(uid)
    slots = 2 * o["estante"]
    if slots <= 0:
        raise ValueError("Você ainda não construiu a Estante.")
    itens = [str(x) for x in itens][:slots]
    doc = bancodedados["inventarios"].find_one({"discord_id": int(uid)}) or {}
    tem = set(doc.get("itens") or [])
    fora = [n for n in itens if n not in tem]
    if fora:
        raise ValueError("Você não tem: " + ", ".join(fora) + ".")
    bancodedados["oficinas"].update_one({"discord_id": int(uid)}, {"$set": {"estante_itens": list(dict.fromkeys(itens))}}, upsert=True)
    return "Estante atualizada." if itens else "Estante esvaziada."


# ---------------------------------------------------------------- site
async def _dono(ped):
    sol = await E._perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise E._Recusa("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    if not await asyncio.to_thread(E._tem_conta, uid):
        raise E._Recusa("Você ainda não tem conta no bot. Use um comando no Discord primeiro.")
    return uid


async def tratar(ped):
    uid = await _dono(ped)
    d = ped.get("dados") or {}
    try:
        if ped["tipo"] == "oficina_melhorar":
            return await asyncio.to_thread(melhorar, uid, d.get("parte"))
        if ped["tipo"] == "oficina_estante":
            return await asyncio.to_thread(definir_estante, uid, d.get("itens") or [])
    except ValueError as e:
        raise E._Recusa(str(e))
    raise E._Recusa("Pedido desconhecido.")


# ---------------------------------------------------------------- avisos
@tasks.loop(seconds=45)
async def _ciclo_avisos():
    try:
        col = bancodedados["inventarios"]
        docs = await asyncio.to_thread(lambda: list(col.find({"$or": [{"aviso_cheio": True}, {"aviso_livre": True}]}).limit(20)))
        for doc in docs:
            uid = doc["discord_id"]
            cheio, livre = bool(doc.get("aviso_cheio")), bool(doc.get("aviso_livre"))
            ex = list(doc.get("excedente") or [])
            await asyncio.to_thread(col.update_one, {"discord_id": uid}, {"$unset": {"aviso_cheio": "", "aviso_livre": ""}})
            perfil = await E._um("profiles", f"discord_id=eq.{uid}", "id")
            destinos = [perfil["id"]] if perfil else []
            if cheio and ex:
                txt = (f"🎒 Mochila cheia! {len(ex)} item(ns) ficaram na sacola de excedentes. "
                       "Venda ou descarte algo (ou melhore o Depósito da Oficina) e eles entram sozinhos.")
            elif livre and not ex:
                txt = "🎒 Abriu espaço: tudo da sacola de excedentes entrou na sua mochila."
            else:
                continue
            if destinos:
                await E._avisar_sino(destinos, None, "mochila", txt)
            else:                                        # sem perfil no site: só DM no Discord
                bot = getattr(_p, "BOT", None)
                if bot is not None and os.getenv("AVISOS_DM", "1") != "0":
                    try:
                        user = bot.get_user(int(uid)) or await bot.fetch_user(int(uid))
                        await user.send(f"📬 **Verden:** {txt}")
                    except Exception:
                        pass
    except Exception as e:
        print(f"[OFICINA] avisos: {type(e).__name__}: {e}")


# ---------------------------------------------------------------- Discord
def _texto(uid):
    s = estado(uid)
    m = s["mochila"]
    linhas = [f"🎒 **Mochila:** {m['usados']}/{m['max']} slots (itens iguais empilham)"]
    if m["excedente"]:
        linhas.append("⚠️ **Sacola de excedentes:** " + ", ".join(f"{q}× {n}" for n, q in m["excedente"].items()))
    linhas.append("")
    for k, p in s["partes"].items():
        nx = p["proximo"]
        prox = (f" → próximo: **{nx['custo']} Mønters** + " + ", ".join(f"{x['qtd']}× {x['nome']}" for x in nx["materiais"])) if nx else " (máximo)"
        linhas.append(f"{p['emoji']} **{p['nome']}** nível {p['nivel']}/{p['max']} — {p['efeito']}{prox}")
    if s["estante_itens"]:
        linhas.append("\n🕯️ **Na estante:** " + ", ".join(s["estante_itens"]))
    return "\n".join(linhas)


def instalar(bot):
    if not _ligado():
        return

    @bot.tree.command(name="mochila", description="Veja seus slots de mochila e sua oficina")
    async def mochila(interaction: discord.Interaction):
        await interaction.response.send_message(await asyncio.to_thread(_texto, interaction.user.id), ephemeral=True)

    @bot.tree.command(name="oficina_melhorar", description="Melhore a Bancada, o Depósito ou a Estante da sua oficina")
    @app_commands.describe(parte="O que melhorar")
    @app_commands.choices(parte=[app_commands.Choice(name="Bancada (mais chance ao criar)", value="bancada"),
                                 app_commands.Choice(name="Depósito (mais slots)", value="deposito"),
                                 app_commands.Choice(name="Estante (mostra itens no perfil)", value="estante")])
    async def oficina_melhorar(interaction: discord.Interaction, parte: app_commands.Choice[str]):
        try:
            msg = "✅ " + await asyncio.to_thread(melhorar, interaction.user.id, parte.value)
        except ValueError as e:
            msg = "❌ " + str(e)
        await interaction.response.send_message(msg, ephemeral=True)


def iniciar():
    if not _ligado():
        return
    if not _ciclo_avisos.is_running():
        _ciclo_avisos.start()
    print("[OFICINA] 🛠️ oficina própria e mochila ativas.")
