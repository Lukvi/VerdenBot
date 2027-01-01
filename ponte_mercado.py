"""Mercado vivo: os preços da Loja do site sobem com a procura e voltam ao normal com o tempo.
Não precisa de configuração. Opcional no .env:
  CANAL_MERCADO=<id do canal>   anuncia "em alta" / "em promoção" (se vazio, não anuncia)
  MERCADO_MIN=60                minutos entre atualizações (padrão 60)
  MERCADO=0                     desliga tudo
O Mestre pode fixar o preço de um item na Loja do site (botão "Fixar preço")."""
import os

from discord.ext import tasks

import ponte_economia as pe
import ponte_site as _p

ALTA, QUEDA = 1.25, 0.82


def _calc(item):
    """Devolve (novo_preco, base, nova_demanda, tendencia) para um item."""
    atual = int(item.get("preco") or 0)
    base = int(item.get("preco_base") or atual)
    if item.get("preco_dyn") is not None and atual != int(item["preco_dyn"]):
        base = atual                               # o Mestre mudou o preço: vira a nova base
    d = float(item.get("demanda") or 0)
    alvo = base * (max(0.75, min(1.5, 1 + 0.06 * d)) if d >= 0.3 else 0.92)
    novo = atual + (alvo - atual) * 0.5
    novo = int(round(novo))
    if novo == atual and abs(alvo - atual) >= 1:
        novo += 1 if alvo > atual else -1
    novo = max(1, novo)
    tend = (novo > atual) - (novo < atual)
    return novo, base, round(d * 0.85, 3), tend


async def registrar(item, qtd):
    """Chamado depois de cada compra no site: soma à demanda do item."""
    if os.getenv("MERCADO", "1").strip() in ("0", "false", "nao", "não"):
        return
    try:
        await pe._rest("PATCH", f"loja_itens?id=eq.{pe._q(item['id'])}", {"demanda": float(item.get("demanda") or 0) + int(qtd)}, {"Prefer": "return=minimal"})
    except Exception as e:
        print(f"[MERCADO] ⚠️ não registrei a compra: {e}")


async def _anunciar(texto):
    canal = (os.getenv("CANAL_MERCADO") or "").strip()
    bot = getattr(_p, "BOT", None)
    if not canal.isdigit() or not bot:
        return
    try:
        ch = bot.get_channel(int(canal)) or await bot.fetch_channel(int(canal))
        await ch.send(texto)
    except Exception as e:
        print(f"[MERCADO] ⚠️ não consegui anunciar: {e}")


async def atualizar():
    itens = await pe._todos("loja_itens", "id,nome,preco,ativo,preco_base,preco_dyn,demanda,preco_fixo,tendencia")
    mudou = 0
    for it in itens:
        if not it.get("ativo") or it.get("preco_fixo") or int(it.get("preco") or 0) <= 0:
            continue
        novo, base, dem, tend = _calc(it)
        antes = int(it["preco"])
        if novo == antes and dem == float(it.get("demanda") or 0) and base == int(it.get("preco_base") or 0):
            continue
        await pe._rest("PATCH", f"loja_itens?id=eq.{pe._q(it['id'])}",
                       {"preco": novo, "preco_base": base, "preco_dyn": novo, "demanda": dem, "tendencia": tend}, {"Prefer": "return=minimal"})
        mudou += 1
        if novo >= base * ALTA > antes:
            await _anunciar(f"📈 **{it['nome']}** está em alta na loja: {antes} → {novo} Mønters.")
        elif novo <= base * QUEDA < antes:
            await _anunciar(f"📉 **{it['nome']}** está em promoção na loja: {antes} → {novo} Mønters.")
    return mudou


@tasks.loop(minutes=60)
async def _ciclo():
    try:
        await atualizar()
    except Exception as e:
        _p._avisar(f"mercado: {e} (rode o supabase-mercado.sql no Supabase)")


def iniciar():
    if os.getenv("MERCADO", "1").strip() in ("0", "false", "nao", "não"):
        return
    try:
        minutos = max(5, int(os.getenv("MERCADO_MIN", "60")))
    except ValueError:
        minutos = 60
    _ciclo.change_interval(minutes=minutos)
    if not _ciclo.is_running():
        _ciclo.start()
        print(f"[MERCADO] 📈 preços dinâmicos ativos (a cada {minutos} min).")
