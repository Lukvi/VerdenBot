"""Envia ao site os dados da presença de quem a ativou. Opcional no .env: PRESENCA_CARGO_PUBLICO=id"""
import asyncio, os, re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from discord.ext import tasks

import hp_painel
import ponte_site as _p
from database import bancodedados, vida, usuarios

SECRETO = re.compile(r"staff|mestre|admin|secret|privad|bastidor|log|mod-|moderac", re.I)
FORA = re.compile(r"\b(comandos?|bots?|off|ooc|geral|chat|avisos|regras)\b", re.I)
PAUSA = timedelta(minutes=30)   # silêncio maior que isso encerra o cronômetro


def _iso(d):
    return d.replace(tzinfo=timezone.utc).isoformat() if d else None


def _local(bot, canal_id):
    """Nome do canal, só se ele for público. Na dúvida, esconde."""
    ch = bot.get_channel(canal_id)
    if ch is None or (hasattr(ch, "is_private") and ch.is_private()):
        return None
    base = getattr(ch, "parent", None) or ch
    cargo = os.getenv("PRESENCA_CARGO_PUBLICO", "")
    papel = (cargo.isdigit() and ch.guild.get_role(int(cargo))) or ch.guild.default_role
    nomes = f"{ch.name} {base.name} {getattr(base.category, 'name', '')}"
    if SECRETO.search(nomes) or not base.permissions_for(papel).view_channel:
        return None
    return ch.name


def _coletar(bot, uid, membro):
    v = vida.find_one({"_id": str(uid)}) or {}
    calc = (hp_painel._calcular(membro) if membro else None) or {}
    nivel = (usuarios.find_one({"discord_id": uid}) or {}).get("nivel", 1)
    linhas = []
    for c in bancodedados["rp_chars"].find({"owner": uid}):
        msgs = list(bancodedados["rp_msgs"].find({"owner": uid, "char": c["chave"]}).sort("ts", -1).limit(200))
        extra = os.getenv("PRESENCA_IGNORAR", "").split(",")
        msgs = [m for m in msgs if not FORA.search(m.get("canal_nome", "")) and str(m["canal"]) not in extra]
        local = inicio = None
        if msgs:
            local = _local(bot, msgs[0]["canal"])
            if datetime.now(timezone.utc).replace(tzinfo=None) - msgs[0]["ts"] < PAUSA:
                inicio = msgs[0]["ts"]
                for m in msgs[1:]:
                    if m["canal"] != msgs[0]["canal"] or inicio - m["ts"] > PAUSA:
                        break
                    inicio = m["ts"]
        linhas.append({"id": c["_id"], "discord_id": str(uid), "nome": c.get("nome", "?"),
                       "avatar": c.get("retrato") or c.get("avatar"), "local": local,
                       "visto": _iso(c.get("ultimo")), "inicio": _iso(inicio),
                       "hp_atual": v.get("hp_atual"), "hp_total": v.get("hp_total"),
                       "raca": calc.get("raca"), "classe": calc.get("classe"), "nivel": int(nivel or 1)})
    return linhas


def instalar(bot):
    enviados = {}   # id -> última linha enviada

    @tasks.loop(seconds=5)
    async def enviar():
        try:
            url, chave = _p._cfg()
            if not url or not chave:
                return
            s = await _p._http()
            async with s.get(f"{url}/rest/v1/presenca_config?ativo=eq.true&select=discord_id",
                             headers=_p._headers(chave)) as r:
                if r.status >= 300:
                    return print(f"[RPC] {r.status}: rodou o supabase-presenca.sql?")
                ativos = await r.json()
            linhas = []
            for a in ativos:
                uid = int(a["discord_id"])
                membro = None
                for g in bot.guilds:
                    membro = membro or g.get_member(uid)
                    if not membro:
                        try:
                            membro = await g.fetch_member(uid)
                        except Exception:
                            pass
                linhas += await asyncio.to_thread(_coletar, bot, uid, membro)
            mudou = [x for x in linhas if enviados.get(x["id"]) != x]
            if mudou:
                await _p._post(url, chave, "bot_presenca", mudou, "id")
                enviados.update({x["id"]: x for x in mudou})
            # apaga personagens removidos e dados de quem desativou
            atuais = {x["id"] for x in linhas}
            async with s.get(f"{url}/rest/v1/bot_presenca?select=id", headers=_p._headers(chave)) as r:
                no_banco = {x["id"] for x in await r.json()} if r.status < 300 else set()
            for velho in no_banco - atuais:
                async with s.delete(f"{url}/rest/v1/bot_presenca?id=eq.{quote(velho, safe='')}",
                                    headers=_p._headers(chave)) as r:
                    if r.status >= 300:
                        print(f"[RPC] não consegui apagar: {r.status}")
            for k in list(enviados):
                if k not in atuais or (k not in no_banco and enviados[k] not in mudou):
                    del enviados[k]
        except Exception as e:
            print(f"[RPC] {type(e).__name__}: {e}")

    enviar.before_loop(bot.wait_until_ready)

    async def iniciar():
        if not enviar.is_running():
            enviar.start()

    bot.add_listener(iniciar, "on_ready")
