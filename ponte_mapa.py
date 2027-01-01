# -*- coding: utf-8 -*-
"""
ponte_mapa.py — o mapa (Atlas 3D do site) fala com o Discord.

Quando o Mestre envia um grupo ou caravana por uma rota no mapa, este módulo:
  • avisa no Discord quando ele PARTE (com a previsão de chegada) e quando CHEGA ao destino;
  • inclui um link que abre o mapa já no lugar de destino.

Lê a linha 'mestre' da tabela mapa_dados (supabase-mapa.sql) com a chave de serviço do bot.
Viajantes marcados como "secretos" no mapa nunca são anunciados.

Também anuncia os EVENTOS DO MUNDO que o Mestre cria no Atlas (festival, colheita, praga, guerra, tempestade):
  • avisa quando o evento COMEÇA e quando TERMINA, com o lugar e um link para o mapa;
  • comando /eventos mostra os eventos ativos agora.

Variáveis opcionais no .env:
  MAPA_AVISOS=0        desliga este módulo
  MAPA_CANAL_ID=123    canal dos avisos (padrão: canal de sistema ou o primeiro em que o bot pode falar)
"""
import asyncio
import os
import re
import time
import unicodedata

import discord
from discord import app_commands
from discord.ext import tasks

import ponte_economia as E
import ponte_site as _p
from database import bancodedados

_BOT = None
_PRIMEIRA = True


def _ligado():
    return os.getenv("MAPA_AVISOS", "1").strip() not in ("0", "false", "nao", "não")


def _col():
    return bancodedados["mapa_avisos"]


def _slug(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"^-|-$", "", re.sub(r"[^a-z0-9]+", "-", s))


def _horas_txt(h):
    h = max(0.0, float(h))
    if h < 1:
        return f"{round(h * 60)} min"
    d = int(h // 24)
    resto = h - d * 24
    partes = []
    if d:
        partes.append(f"{d} d")
    if resto >= 1:
        partes.append(f"{int(resto)} h")
    return " ".join(partes) or "poucas horas"


_EV = {
    "festival": ("🎉", "Festival", 0xFFC857),
    "colheita": ("🌾", "Colheita farta", 0xE3C35A),
    "praga": ("☠️", "Praga", 0x7BC043),
    "guerra": ("⚔️", "Guerra", 0xD9534F),
    "tempestade": ("⛈️", "Tempestade", 0x7F93BD),
    "incendio": ("🔥", "Incêndio florestal", 0xFF7A1A),
    "terremoto": ("🌋", "Terremoto", 0x9C7A52),
    "areia": ("🏜️", "Tempestade de areia", 0xD9A85C),
    "eclipse": ("🌑", "Eclipse solar", 0x222233),
    "luasangue": ("🩸", "Lua de sangue", 0xAA1111),
    "cometa": ("☄️", "Cometa", 0x9FD8FF),
}


def _embed_evento(ev, site, fim=False):
    emo, nome_t, cor = _EV.get(ev.get("tipo"), _EV["festival"])
    titulo = str(ev.get("titulo") or nome_t)[:200]
    e = discord.Embed(
        title=f"{emo} {titulo}" + (" — terminou" if fim else ""),
        description=(None if fim else (str(ev.get("texto") or "")[:1500] or None)),
        color=0x777777 if fim else cor,
    )
    e.add_field(name="Onde", value=f"**{ev.get('nome') or ev.get('local')}**", inline=True)
    if not fim and ev.get("fim"):
        e.add_field(name="Até", value=f"<t:{int(float(ev['fim']) / 1000)}:R>", inline=True)
    e.add_field(name="No mapa", value=f"[Abrir no Atlas]({site}/#/atlas/{ev.get('local')})", inline=False)
    return e


def _ev_ativos(dados):
    agora = time.time() * 1000
    out = []
    for ev in (dados or {}).get("eventos") or []:
        if ev.get("encerrado"):
            continue
        if ev.get("fim") and float(ev["fim"]) <= agora:
            continue
        out.append(ev)
    return out


def _min_txt(m):
    m = max(0.0, float(m))
    if m < 90:
        return f"{round(m)} min"
    return f"{m / 60:.1f} h".replace(".", ",")


async def _canal():
    if _BOT is None:
        return None
    try:
        cid = os.getenv("MAPA_CANAL_ID")
        if cid:
            c = _BOT.get_channel(int(cid))
            if c:
                return c
        gid = os.getenv("GUILD_ID")
        g = _BOT.get_guild(int(gid)) if gid else (_BOT.guilds[0] if _BOT.guilds else None)
        if g:
            return g.system_channel or next((c for c in g.text_channels if c.permissions_for(g.me).send_messages), None)
    except Exception as e:
        _p._avisar(f"mapa: canal de avisos indisponível: {e}")
    return None


def _ja(chave):
    return _col().find_one({"_id": chave}) is not None


def _marcar(chave):
    _col().update_one({"_id": chave}, {"$set": {"ts": time.time()}}, upsert=True)


@tasks.loop(seconds=60)
async def _ciclo():
    global _PRIMEIRA
    if not _ligado() or _BOT is None:
        return
    try:
        url, chave = _p._cfg()
        if not url or not chave:
            return
        linhas = await E._rest("GET", "mapa_dados?select=dados&id=eq.mestre&limit=1")
        if not linhas:
            return
        dados_mestre = linhas[0].get("dados") or {}
        marcadores = dados_mestre.get("markers") or []
        agora = time.time() * 1000
        site = (os.getenv("SITE_URL") or _p.SITE_URL_PADRAO).rstrip("/")
        # ---- eventos do mundo ----
        for ev in dados_mestre.get("eventos") or []:
            try:
                eid = str(ev.get("id") or "")
                if not eid:
                    continue
                ini = float(ev.get("inicio") or 0)
                fim_real = float(ev.get("encerrado") or 0) or (float(ev.get("fim") or 0) or 0)
                terminou = bool(ev.get("encerrado")) or (fim_real and agora >= fim_real)
                if not await asyncio.to_thread(_ja, f"ev:{eid}:i"):
                    if not _PRIMEIRA and not terminou and agora - ini < 6 * 3600000:
                        c = await _canal()
                        if c:
                            await c.send(embed=_embed_evento(ev, site))
                    await asyncio.to_thread(_marcar, f"ev:{eid}:i")
                if terminou and not await asyncio.to_thread(_ja, f"ev:{eid}:f"):
                    if not _PRIMEIRA and agora - fim_real < 6 * 3600000:
                        c = await _canal()
                        if c:
                            await c.send(embed=_embed_evento(ev, site, fim=True))
                    await asyncio.to_thread(_marcar, f"ev:{eid}:f")
            except Exception as e:
                _p._avisar(f"mapa: evento falhou: {type(e).__name__}: {e}")
        for m in marcadores:
            v = m.get("viaj")
            if not v or m.get("segredo"):
                continue
            ini = float(v.get("inicio") or 0)
            dur_ms = float(v.get("horas") or 0) * float(v.get("ratio") or 5) * 60000
            fim = ini + dur_ms
            nome = m.get("nome") or "Grupo"
            base = f"{m.get('id')}:{int(ini)}"
            canal = None
            # Partida (só se começou há pouco; viagens antigas entram em silêncio na primeira leitura)
            if not await asyncio.to_thread(_ja, base + ":p"):
                if not _PRIMEIRA and agora - ini < 15 * 60000:
                    canal = canal or await _canal()
                    if canal:
                        await canal.send(
                            f"🧭 **{nome}** partiu de **{v.get('a')}** rumo a **{v.get('b')}**. "
                            f"Chegada em cerca de {_horas_txt(v.get('horas'))} de tempo de jogo "
                            f"({_min_txt((fim - ini) / 60000)} reais).\n{site}/#/atlas/{_slug(v.get('b'))}")
                await asyncio.to_thread(_marcar, base + ":p")
            # Chegada
            if agora >= fim and not await asyncio.to_thread(_ja, base + ":c"):
                if not _PRIMEIRA and agora - fim < 6 * 3600000:
                    canal = canal or await _canal()
                    if canal:
                        await canal.send(f"🏁 **{nome}** chegou a **{v.get('b')}**!\n{site}/#/atlas/{_slug(v.get('b'))}")
                await asyncio.to_thread(_marcar, base + ":c")
        _PRIMEIRA = False
    except Exception as e:
        _p._avisar(f"mapa: ciclo falhou: {type(e).__name__}: {e}")


def instalar(bot):
    global _BOT
    if not _ligado():
        return
    _BOT = bot

    @bot.tree.command(name="eventos", description="Mostra os eventos acontecendo agora no mundo de Verden.")
    async def eventos(interaction: discord.Interaction):
        try:
            linhas = await E._rest("GET", "mapa_dados?select=dados&id=eq.mestre&limit=1")
        except Exception:
            return await interaction.response.send_message("❌ Não consegui consultar o mapa agora.", ephemeral=True)
        ativos = _ev_ativos((linhas[0].get("dados") if linhas else None) or {})
        if not ativos:
            return await interaction.response.send_message("🌍 Nenhum evento especial acontecendo agora.", ephemeral=True)
        site = (os.getenv("SITE_URL") or _p.SITE_URL_PADRAO).rstrip("/")
        await interaction.response.send_message(embeds=[_embed_evento(e, site) for e in ativos[:5]], ephemeral=True)


def iniciar():
    if not _ligado():
        return
    try:
        if not _ciclo.is_running():
            _ciclo.start()
    except Exception as e:
        print(f"[MAPA] ⚠️ não iniciou: {e}")
