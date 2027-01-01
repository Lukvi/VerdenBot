"""Avisos no celular (Web Push): repassa novas linhas de `notificacoes` para os aparelhos inscritos em `push_subs`.
Precisa de: pip install pywebpush  e  VAPID_PRIVADA no .env. Sem isso, apenas não inicia."""
import asyncio
import json
import os
from datetime import datetime, timedelta, timezone

from discord.ext import tasks

import ponte_economia as pe

_ultimo = None


def _enviar(sub, carga):
    from pywebpush import webpush, WebPushException
    try:
        webpush(subscription_info=sub, data=json.dumps(carga, ensure_ascii=False),
                vapid_private_key=os.getenv("VAPID_PRIVADA"),
                vapid_claims={"sub": os.getenv("VAPID_CONTATO", "mailto:admin@verden.local")}, ttl=86400)
        return 200
    except WebPushException as e:
        return getattr(getattr(e, "response", None), "status_code", 0) or 0


async def _silenciado(n):
    """Respeita as preferências do jogador (tipos desligados e horário de silêncio)."""
    try:
        pr = await pe._um("notif_prefs", f"user_id=eq.{pe._q(n['user_id'])}")
    except Exception:
        return False
    if not pr:
        return False
    if n.get("tipo") in (pr.get("tipos_off") or []):
        return True
    ini, fim = pr.get("sil_ini"), pr.get("sil_fim")
    if ini is None or fim is None or ini == fim:
        return False
    h = (datetime.now(timezone.utc) + timedelta(minutes=int(pr.get("tz_min") or 0))).hour
    return (ini <= h < fim) if ini < fim else (h >= ini or h < fim)


@tasks.loop(seconds=15)
async def _ciclo():
    global _ultimo
    try:
        marca = _ultimo
        agora = datetime.now(timezone.utc).isoformat()
        novas = await pe._rest("GET", f"notificacoes?select=id,user_id,texto,tipo,criado&criado=gt.{pe._q(marca)}&order=criado.asc&limit=50")
        _ultimo = (novas[-1]["criado"] if novas else marca)
        for n in novas or []:
            if await _silenciado(n):
                continue
            subs = await pe._rest("GET", f"push_subs?select=endpoint,dados&user_id=eq.{pe._q(n['user_id'])}")
            for s in subs or []:
                cod = await asyncio.to_thread(_enviar, s["dados"], {"title": "Verden", "body": (n.get("texto") or "Novo aviso")[:180], "url": "./index.html#/avisos"})
                if cod in (404, 410):
                    await pe._rest("DELETE", f"push_subs?endpoint=eq.{pe._q(s['endpoint'])}", None, {"Prefer": "return=minimal"})
    except Exception as e:
        print(f"[PUSH] ⚠️ {e}")


def iniciar():
    global _ultimo
    if not os.getenv("VAPID_PRIVADA"):
        print("[PUSH] VAPID_PRIVADA ausente no .env — avisos no celular desligados.")
        return
    try:
        import pywebpush  # noqa
    except ImportError:
        print("[PUSH] pywebpush não instalado (pip install pywebpush) — avisos no celular desligados.")
        return
    _ultimo = datetime.now(timezone.utc).isoformat()
    if not _ciclo.is_running():
        _ciclo.start()
        print("[PUSH] 📲 avisos no celular ativos.")
