"""
ponte_descobertas.py — Catálogo de descobertas.

O porteiro da mochila (inventario_guarda.py) anota, em segundo plano:
  colecao_desc  {discord_id, nomes[], premios[], sujo}   o que cada jogador já teve nas mãos
  descobertas   {nome, por, em, publicado}               o primeiro jogador do servidor a obter cada item

Aqui, a cada 30 s:
  * publica no site (tabela `descobertas`) quem foi o primeiro descobridor de cada item;
  * paga o prêmio (Mønters) quando um jogador completa uma categoria inteira — e o prêmio final
    quando completa todas — e avisa no sino do site + DM.

Na primeira vez que roda, lê as mochilas atuais para que o que já existe conte como descoberto
("descoberto antes do registro").

Desligar:  DESCOBERTAS=0  no .env.
"""
import asyncio
import datetime
import os

from discord.ext import tasks

import ponte_economia as E
import ponte_site as _p
from database import bancodedados
import descobertas_catalogo as CAT


def _ligado():
    return os.getenv("DESCOBERTAS", "1").strip() not in ("0", "false", "nao", "não")


def semear():
    """Uma vez só: o que já está nas mochilas conta como descoberto."""
    meta = bancodedados["meta"]
    if meta.find_one({"_id": "seed_descobertas"}):
        return 0
    n = 0
    for doc in bancodedados["inventarios"].find({}, {"discord_id": 1, "itens": 1, "excedente": 1}):
        itens = doc.get("itens") or []
        if isinstance(itens, dict):
            itens = list(itens)
        achados = sorted({x for x in list(itens) + list(doc.get("excedente") or []) if x in CAT.TODOS})
        if not achados or not isinstance(doc.get("discord_id"), int):
            continue
        bancodedados["colecao_desc"].update_one({"discord_id": doc["discord_id"]}, {"$addToSet": {"nomes": {"$each": achados}}, "$set": {"sujo": False}}, upsert=True)
        for nome in achados:
            r = bancodedados["descobertas"].update_one({"nome": nome}, {"$setOnInsert": {"nome": nome, "por": None, "em": None, "antigo": True, "publicado": False}}, upsert=True)
            n += 1 if r.upserted_id else 0
    meta.update_one({"_id": "seed_descobertas"}, {"$set": {"em": datetime.datetime.now(datetime.timezone.utc)}}, upsert=True)
    print(f"[DESCOBERTAS] 📖 catálogo semeado com o que já existia ({n} descoberta(s) antigas).")
    return n


async def _publicar():
    docs = await asyncio.to_thread(lambda: list(bancodedados["descobertas"].find({"publicado": {"$ne": True}}).limit(100)))
    if not docs:
        return
    linhas, novos = [], []
    for d in docs:
        nome_por, user = None, None
        if d.get("por"):
            perfil = await E._um("profiles", f"discord_id=eq.{d['por']}", "id,nome")
            if perfil:
                nome_por, user = perfil.get("nome"), perfil.get("id")
        linhas.append({"nome": d["nome"], "por_nome": nome_por, "por_user": user,
                       "em": d["em"].isoformat() if d.get("em") else None, "antigo": bool(d.get("antigo"))})
        if user and not d.get("antigo"):
            novos.append((user, d["nome"]))
    for i in range(0, len(linhas), 100):
        await E._rest("POST", "descobertas?on_conflict=nome", linhas[i:i + 100], {"Prefer": "resolution=ignore-duplicates,return=minimal"})
    await asyncio.to_thread(bancodedados["descobertas"].update_many, {"_id": {"$in": [d["_id"] for d in docs]}}, {"$set": {"publicado": True}})
    for user, nome in novos:
        await E._avisar_sino([user], None, "descoberta", f"📖 Você foi o primeiro de Verden a descobrir {nome}! Seu nome está no Catálogo de descobertas.")


async def _premiar():
    col = bancodedados["colecao_desc"]
    docs = await asyncio.to_thread(lambda: list(col.find({"sujo": True}).limit(30)))
    for doc in docs:
        uid = doc["discord_id"]
        tem = set(doc.get("nomes") or [])
        ganhos = list(doc.get("premios") or [])
        novos, total = [], 0
        for cat, nomes in CAT.CATEGORIAS.items():
            if cat not in ganhos and all(n in tem for n in nomes):
                novos.append(cat)
                total += CAT.PREMIOS[cat]
        ganhos2 = ganhos + novos
        if "Grande Colecionador" not in ganhos2 and all(c in ganhos2 for c in CAT.CATEGORIAS):
            novos.append("Grande Colecionador")
            total += CAT.PREMIO_TOTAL
            ganhos2.append("Grande Colecionador")
        await asyncio.to_thread(col.update_one, {"discord_id": uid}, {"$set": {"sujo": False, "premios": ganhos2}})
        if not novos:
            continue
        await asyncio.to_thread(bancodedados["usuarios"].update_one, {"discord_id": uid}, {"$inc": {"monters": total}})
        perfil = await E._um("profiles", f"discord_id=eq.{uid}", "id")
        txt = ("📖 Coleção completa: " + ", ".join(novos) + f"! Você ganhou {total} Mønters.")
        if perfil:
            await E._avisar_sino([perfil["id"]], None, "descoberta", txt)
        else:
            bot = getattr(_p, "BOT", None)
            if bot is not None and os.getenv("AVISOS_DM", "1") != "0":
                try:
                    user = bot.get_user(int(uid)) or await bot.fetch_user(int(uid))
                    await user.send(f"📬 **Verden:** {txt}")
                except Exception:
                    pass


@tasks.loop(seconds=30)
async def _ciclo():
    try:
        await _publicar()
    except Exception as e:
        _p._avisar(f"descobertas: {e}. Rode o supabase-descobertas.sql no Supabase.")
    try:
        await _premiar()
    except Exception as e:
        print(f"[DESCOBERTAS] prêmios: {type(e).__name__}: {e}")


def iniciar():
    if not _ligado():
        return
    try:
        semear()
    except Exception as e:
        print(f"[DESCOBERTAS] não consegui semear: {type(e).__name__}: {e}")
    if not _ciclo.is_running():
        _ciclo.start()
    print("[DESCOBERTAS] 📖 catálogo de descobertas ativo.")
