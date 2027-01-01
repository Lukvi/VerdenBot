# ponte_leilao.py — Leilão pelo site. Jogadores colocam itens à venda com lance e prazo.
#
# Pedidos (tabela bot_pedidos): leilao_criar, leilao_lance, leilao_cancelar.
# O item sai do inventário ao criar (fica "em custódia"); o lance sai do saldo de quem deu e volta
# quando alguém cobre. Ao acabar o prazo o bot paga o vendedor (menos TAXA_PCT%) e entrega o item.
import asyncio
import os
from datetime import datetime, timedelta, timezone

from discord.ext import tasks

import ponte_economia as pe
import ponte_site as _p

TIPOS = ("leilao_criar", "leilao_lance", "leilao_cancelar")
TAXA_PCT = int(os.getenv("LEILAO_TAXA", "5") or 5)
HORAS_OK = (1, 6, 12, 24, 48)
MAX_ABERTOS = 5
PRECO_MAX = 1_000_000
R = pe._Recusa


def _agora():
    return datetime.now(timezone.utc)


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _minimo(a):
    if int(a.get("lance_atual") or 0) <= 0:
        return int(a["preco_inicial"])
    return int(a["lance_atual"]) + max(1, int(a["lance_atual"]) // 20)


async def _sol(ped):
    sol = await pe._perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise R("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    if not await asyncio.to_thread(pe._tem_conta, uid):
        raise R("O bot ainda não tem uma conta sua. Use um comando no Discord e tente de novo.")
    return sol, uid


async def _criar(ped):
    sol, uid = await _sol(ped)
    d = ped.get("dados") or {}
    nome = str(d.get("item") or "").strip()
    try:
        qtd, preco, horas = int(d.get("qtd") or 1), int(d.get("preco")), int(d.get("horas") or 24)
    except (TypeError, ValueError):
        raise R("Quantidade, preço ou prazo inválido.")
    if not nome or not (1 <= qtd <= 99) or not (1 <= preco <= PRECO_MAX) or horas not in HORAS_OK:
        raise R(f"Confira os dados: quantidade de 1 a 99, preço de 1 a {PRECO_MAX} e prazo de {', '.join(map(str, HORAS_OK))} horas.")
    abertos = await pe._rest("GET", f"leilao?select=id&estado=eq.aberto&vendedor_did=eq.{uid}")
    if len(abertos or []) >= MAX_ABERTOS:
        raise R(f"Você já tem {MAX_ABERTOS} leilões abertos.")
    if not await asyncio.to_thread(pe._tirar_item, uid, nome, qtd):
        raise R(f"Você não tem {qtd}× {nome} no inventário.")
    try:
        await pe._rest("POST", "leilao", {"vendedor_id": sol["id"], "vendedor_did": str(uid), "vendedor_nome": sol.get("nome") or "", "item": nome,
                                          "qtd": qtd, "preco_inicial": preco, "lance_atual": 0, "termina": _iso(_agora() + timedelta(hours=horas)),
                                          "estado": "aberto"}, {"Prefer": "return=minimal"})
    except BaseException:
        await asyncio.to_thread(pe._dar_item, uid, nome, qtd)
        raise
    return f"Leilão aberto: {qtd}× {nome}, lance inicial {preco} Mønters, por {horas}h."


async def _lance(ped):
    sol, uid = await _sol(ped)
    d = ped.get("dados") or {}
    a = await pe._um("leilao", f"id=eq.{pe._q(d.get('id', ''))}")
    if not a or a["estado"] != "aberto" or datetime.fromisoformat(a["termina"].replace("Z", "+00:00")) <= _agora():
        raise R("Esse leilão já acabou.")
    if str(a["vendedor_did"]) == str(uid):
        raise R("Você não pode dar lance no seu próprio leilão.")
    if str(a.get("lance_did") or "") == str(uid):
        raise R("O maior lance já é seu.")
    try:
        valor = int(d.get("valor"))
    except (TypeError, ValueError):
        raise R("Valor inválido.")
    if valor < _minimo(a):
        raise R(f"O lance mínimo agora é {_minimo(a)} Mønters.")
    if valor > PRECO_MAX * 10:
        raise R("Valor alto demais.")
    if not await asyncio.to_thread(pe._debitar, uid, valor):
        raise R("Saldo insuficiente.")
    termina = datetime.fromisoformat(a["termina"].replace("Z", "+00:00"))
    if termina - _agora() < timedelta(minutes=5):      # lance de última hora estica o prazo
        termina = _agora() + timedelta(minutes=5)
    try:
        # só grava se ninguém cobriu no meio do caminho
        r = await pe._rest("PATCH", f"leilao?id=eq.{pe._q(a['id'])}&estado=eq.aberto&lance_atual=eq.{int(a.get('lance_atual') or 0)}",
                           {"lance_atual": valor, "lance_id": sol["id"], "lance_did": str(uid), "lance_nome": sol.get("nome") or "", "termina": _iso(termina)},
                           {"Prefer": "return=representation"})
    except BaseException:
        await asyncio.to_thread(pe._creditar, uid, valor)
        raise
    if not r:
        await asyncio.to_thread(pe._creditar, uid, valor)
        raise R("Alguém deu um lance antes de você. Veja o valor novo e tente de novo.")
    if a.get("lance_did") and int(a.get("lance_atual") or 0) > 0:
        await asyncio.to_thread(pe._creditar, int(a["lance_did"]), int(a["lance_atual"]))
        await pe._avisar_sino([a.get("lance_id")], sol["id"], "leilao", f"Seu lance de {a['lance_atual']} em {a['qtd']}× {a['item']} foi coberto. Os Mønters voltaram para você.")
    await pe._avisar_sino([a["vendedor_id"]], sol["id"], "leilao", f"{sol.get('nome', 'Alguém')} deu lance de {valor} Mønters em {a['qtd']}× {a['item']}.")
    return f"Lance de {valor} Mønters aceito em {a['qtd']}× {a['item']}."


async def _cancelar(ped):
    sol = await pe._perfil_ok(ped["solicitante"])
    d = ped.get("dados") or {}
    a = await pe._um("leilao", f"id=eq.{pe._q(d.get('id', ''))}")
    if not a or a["estado"] != "aberto":
        raise R("Esse leilão já acabou.")
    if a["vendedor_id"] != sol["id"] and sol.get("papel") != "mestre":
        raise R("Só quem criou (ou o Mestre) cancela o leilão.")
    if int(a.get("lance_atual") or 0) > 0 and sol.get("papel") != "mestre":
        raise R("Já existe lance: não dá mais para cancelar.")
    r = await pe._rest("PATCH", f"leilao?id=eq.{pe._q(a['id'])}&estado=eq.aberto", {"estado": "cancelado"}, {"Prefer": "return=representation"})
    if not r:
        raise R("Esse leilão já acabou.")
    await asyncio.to_thread(pe._dar_item, int(a["vendedor_did"]), a["item"], int(a["qtd"]))
    if a.get("lance_did") and int(a.get("lance_atual") or 0) > 0:
        await asyncio.to_thread(pe._creditar, int(a["lance_did"]), int(a["lance_atual"]))
        await pe._avisar_sino([a.get("lance_id")], sol["id"], "leilao", f"O leilão de {a['qtd']}× {a['item']} foi cancelado. Seu lance voltou.")
    return "Leilão cancelado. O item voltou para o inventário."


async def tratar(ped):
    t = ped["tipo"]
    if t == "leilao_criar":
        return await _criar(ped)
    if t == "leilao_lance":
        return await _lance(ped)
    if t == "leilao_cancelar":
        return await _cancelar(ped)
    raise R("Tipo de pedido desconhecido.")


async def encerrar_vencidos():
    agora = _iso(_agora())
    lista = await pe._rest("GET", f"leilao?select=*&estado=eq.aberto&termina=lte.{pe._q(agora)}&limit=20")
    for a in lista or []:
        # "reivindica" o leilão: só um ciclo consegue mudar de aberto para encerrado
        r = await pe._rest("PATCH", f"leilao?id=eq.{pe._q(a['id'])}&estado=eq.aberto", {"estado": "encerrado"}, {"Prefer": "return=representation"})
        if not r:
            continue
        valor = int(a.get("lance_atual") or 0)
        try:
            if a.get("lance_did") and valor > 0:
                taxa = valor * TAXA_PCT // 100
                await asyncio.to_thread(pe._creditar, int(a["vendedor_did"]), valor - taxa)
                await asyncio.to_thread(pe._dar_item, int(a["lance_did"]), a["item"], int(a["qtd"]))
                await pe._rest("PATCH", f"leilao?id=eq.{pe._q(a['id'])}", {"estado": "vendido"}, {"Prefer": "return=minimal"})
                await pe._avisar_sino([a["vendedor_id"]], a.get("lance_id"), "leilao", f"Vendido! {a['qtd']}× {a['item']} por {valor} Mønters (você recebeu {valor - taxa}, taxa de {TAXA_PCT}%).")
                await pe._avisar_sino([a["lance_id"]], a["vendedor_id"], "leilao", f"Você ganhou {a['qtd']}× {a['item']} por {valor} Mønters. O item já está no seu inventário.")
            else:
                await asyncio.to_thread(pe._dar_item, int(a["vendedor_did"]), a["item"], int(a["qtd"]))
                await pe._rest("PATCH", f"leilao?id=eq.{pe._q(a['id'])}", {"estado": "sem_lance"}, {"Prefer": "return=minimal"})
                await pe._avisar_sino([a["vendedor_id"]], a["vendedor_id"], "leilao", f"Ninguém deu lance em {a['qtd']}× {a['item']}. O item voltou para o seu inventário.")
        except Exception as e:
            _p._avisar(f"leilão {a['id']}: {type(e).__name__}: {e}")


@tasks.loop(seconds=30)
async def _ciclo_leilao():
    if not pe._ligado():
        return
    try:
        await encerrar_vencidos()
    except Exception as e:
        _p._avisar(f"leilão: {e} (rode o supabase-leilao.sql no Supabase)")


def iniciar():
    if not _ciclo_leilao.is_running():
        _ciclo_leilao.start()
