"""Reação vira ação: quando uma mensagem recebe 👏 de pessoas diferentes, quem escreveu ganha honra.
Regras (anti-abuso): ignora bots, autorreação e quem não tem conta; só conta quando chegam REACAO_MIN
pessoas diferentes; paga uma vez por mensagem; cada autor ganha no máximo REACAO_MAX_DIA vezes por dia.
.env opcional:
  REACAO_EMOJI=👏       emoji que vale (padrão 👏)
  REACAO_MIN=3          pessoas diferentes necessárias
  REACAO_HONRA=2        honra por mensagem premiada
  REACAO_MAX_DIA=3      mensagens premiadas por dia, por autor
  REACAO_CANAIS=1,2     só estes canais (vazio = todos)
  REACAO=0              desliga"""
import asyncio
import os
from datetime import datetime, timedelta, timezone

import ponte_economia as pe
import ponte_site as _p

_instalado = False


def _cfg():
    def i(nome, pad):
        try:
            return int(os.getenv(nome, str(pad)))
        except ValueError:
            return pad
    canais = {int(x) for x in (os.getenv("REACAO_CANAIS") or "").replace(" ", "").split(",") if x.isdigit()}
    return (os.getenv("REACAO_EMOJI") or "👏").strip(), max(1, i("REACAO_MIN", 3)), max(1, i("REACAO_HONRA", 2)), max(1, i("REACAO_MAX_DIA", 3)), canais


def _premiar(autor, msg_id, honra, max_dia):
    """Bloco síncrono (Mongo). Devolve a honra ganha, ou 0."""
    col = pe.bancodedados["reacao_honra"]
    if col.find_one({"msg": msg_id}):
        return 0
    agora = datetime.now(timezone.utc).replace(tzinfo=None)
    if col.count_documents({"autor": autor, "ts": {"$gte": agora - timedelta(hours=24)}}) >= max_dia:
        return 0
    if not pe._tem_conta(autor):
        return 0
    col.insert_one({"msg": msg_id, "autor": autor, "ts": agora})
    doc = pe.usuarios.find_one({"discord_id": autor}) or {}
    antes = max(0, int(doc.get("honra", 0) or 0))
    pe.usuarios.update_one({"discord_id": autor}, {"$set": {"honra": antes + honra}})
    try:
        pe.bancodedados["honra_log"].insert_one({"ts": agora, "alvo": autor, "staff": 0, "delta": honra, "antes": antes, "depois": antes + honra, "motivo": "Reconhecimento do grupo (reações)"})
    except Exception:
        pass
    return honra


async def _on_reaction(payload):
    if os.getenv("REACAO", "1").strip() in ("0", "false", "nao", "não"):
        return
    emoji, minimo, honra, max_dia, canais = _cfg()
    if str(payload.emoji) != emoji or not payload.guild_id or (canais and payload.channel_id not in canais):
        return
    bot = getattr(_p, "BOT", None)
    if not bot or getattr(payload, "member", None) and payload.member.bot:
        return
    try:
        canal = bot.get_channel(payload.channel_id) or await bot.fetch_channel(payload.channel_id)
        msg = await canal.fetch_message(payload.message_id)
        if msg.author.bot:
            return
        quem = set()
        for r in msg.reactions:
            if str(r.emoji) == emoji:
                async for u in r.users():
                    if not u.bot and u.id != msg.author.id:
                        quem.add(u.id)
        if len(quem) < minimo:
            return
        ganho = await asyncio.to_thread(_premiar, msg.author.id, msg.id, honra, max_dia)
        if ganho:
            try:
                await msg.add_reaction("🏅")
            except Exception:
                pass
            perfil = await pe._um("profiles", f"discord_id=eq.{pe._q(msg.author.id)}", "id,nome")
            if perfil:
                await pe._avisar_sino([perfil["id"]], perfil["id"], "honra", f"O grupo reconheceu uma mensagem sua: +{ganho} de honra.")
    except Exception as e:
        print(f"[REACAO] ⚠️ {e}")


def iniciar():
    global _instalado
    bot = getattr(_p, "BOT", None)
    if _instalado or not bot or os.getenv("REACAO", "1").strip() in ("0", "false", "nao", "não"):
        return
    bot.add_listener(_on_reaction, "on_raw_reaction_add")
    _instalado = True
    print("[REACAO] 👏 reações viram honra (3 pessoas diferentes, com limite diário).")
