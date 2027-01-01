"""
ponte_carrinho.py — Carrinho da loja e Lista de desejos.

Pedido do site (bot_pedidos):
  comprar_carrinho  (jogador)  dados {itens:[{item_id, qtd}]}  — compra TUDO de uma vez, ou nada.
    Confere: itens à venda, estoque, espaço na mochila (slots) e saldo. Cobra uma vez só.

Lista de desejos (tabela `desejos` do site): a cada 90 s o bot confere e avisa (sino + DM) quando
  * um item desejado chega à loja ou baixa de preço;
  * entra em leilão aberto;
  * é mencionado num classificado aberto.

Desligar os avisos da lista:  DESEJOS=0  no .env.
"""
import asyncio
import os
import unicodedata

from discord.ext import tasks

import ponte_economia as E
import ponte_site as _p
from database import bancodedados


def _norm(s):
    s = unicodedata.normalize("NFD", str(s or "").strip().lower())
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").split())


# ---------------------------------------------------------------- carrinho
async def comprar_carrinho(ped):
    sol = await E._perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise E._Recusa("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    if not await asyncio.to_thread(E._tem_conta, uid):
        raise E._Recusa("O bot ainda não tem uma conta sua. Use um comando no Discord (por exemplo /saldo) e tente de novo.")
    linhas = {}
    for x in (ped.get("dados") or {}).get("itens") or []:
        try:
            iid, q = str(x.get("item_id")), max(1, min(99, int(x.get("qtd") or 1)))
        except (TypeError, ValueError, AttributeError):
            continue
        linhas[iid] = min(99, linhas.get(iid, 0) + q)
    if not linhas:
        raise E._Recusa("O carrinho está vazio.")
    if len(linhas) > 20:
        raise E._Recusa("O carrinho aceita até 20 itens diferentes por compra.")
    ids = ",".join(E._q(i) for i in linhas)
    rows = await E._rest("GET", f"loja_itens?id=in.({ids})&select=*") or []
    por_id = {str(r["id"]): r for r in rows}
    total, nomes, falta = 0, [], []
    for iid, q in linhas.items():
        r = por_id.get(iid)
        if not r or not r.get("ativo"):
            raise E._Recusa("Um dos itens do carrinho não está mais à venda. Tire-o e tente de novo.")
        if r.get("estoque") is not None and int(r["estoque"]) < q:
            falta.append(f"{r['nome']} (restam {max(0, int(r['estoque']))})")
        total += int(r["preco"]) * q
        nomes.append(str(r["nome"]))
    if falta:
        raise E._Recusa("Sem estoque suficiente: " + ", ".join(falta) + ".")
    try:                                              # espaço na mochila para todos
        import inventario_guarda as G
        ok, m = await asyncio.to_thread(G.cabe, bancodedados, uid, nomes)
        if not ok:
            raise E._Recusa(m + " O carrinho inteiro precisa caber.")
    except E._Recusa:
        raise
    except Exception:
        pass
    saldo = int(((await asyncio.to_thread(E.usuarios.find_one, {"discord_id": uid})) or {}).get("monters", 0))
    if saldo < total:
        raise E._Recusa(f"Mønters insuficientes: você tem {saldo} e o carrinho custa {total}.")
    # estoque: reserva uma linha por vez, desfaz tudo se alguma falhar
    tomados = []
    try:
        for iid, q in linhas.items():
            r = por_id[iid]
            if r.get("estoque") is None:
                continue
            e0 = int(r["estoque"])
            ok = await E._rest("PATCH", f"loja_itens?id=eq.{E._q(iid)}&estoque=eq.{e0}", {"estoque": e0 - q}, {"Prefer": "return=representation"})
            if not ok:
                raise E._Recusa(f"O estoque de {r['nome']} mudou agora há pouco. Tente de novo.")
            tomados.append((iid, e0, q))
        chave = f"carrinho:{ped['id']}"
        if not await E._reservar(chave, uid, "compra", -total, 0, f"Loja: carrinho ({len(linhas)} itens)"):
            raise E._Recusa("Este pedido já tinha sido processado.")
        entregues, debitado = [], False
        try:
            if not await asyncio.to_thread(E._debitar, uid, total):
                raise E._Recusa(f"Mønters insuficientes: o carrinho custa {total}.")
            debitado = True
            for iid, q in linhas.items():
                nome = str(por_id[iid]["nome"])
                await asyncio.to_thread(E._dar_item, uid, nome, q * E.PACOTES.get(nome, 1))
                entregues.append((nome, q * E.PACOTES.get(nome, 1)))
        except BaseException:
            for nome, n in entregues:
                try:
                    await asyncio.to_thread(E._tirar_item, uid, nome, n)
                except Exception:
                    pass
            if debitado:                                 # devolve o dinheiro se algo deu errado depois da cobrança
                await asyncio.to_thread(E.usuarios.update_one, {"discord_id": uid}, {"$inc": {"monters": total}})
            await E._desfazer_reserva(chave)
            raise
    except BaseException:
        for iid, e0, q in tomados:
            try:
                await E._rest("PATCH", f"loja_itens?id=eq.{E._q(iid)}&estoque=eq.{e0 - q}", {"estoque": e0})
            except Exception:
                pass
        raise
    try:
        import ponte_mercado
        for iid, q in linhas.items():
            await ponte_mercado.registrar(por_id[iid], q)
    except Exception:
        pass
    return f"Carrinho comprado: {len(linhas)} item(ns) por {total} Mønters."


# ---------------------------------------------------------------- lista de desejos
_ENVIADOS = [0]


async def _avisar(user, ref, texto):
    r = await E._rest("POST", "desejo_avisos?on_conflict=user_id,ref", {"user_id": user, "ref": ref},
                      {"Prefer": "resolution=ignore-duplicates,return=representation"})
    if r:                                             # inserido agora: nunca avisou antes
        _ENVIADOS[0] += 1
        await E._avisar_sino([user], None, "desejo", texto)
    return bool(r)


async def conferir():
    desejos = await E._todos("desejos", "user_id,item,preco_visto")
    if not desejos:
        return 0
    loja = await E._rest("GET", "loja_itens?select=id,nome,preco,ativo,estoque&ativo=eq.true&limit=2000") or []
    leil = await E._rest("GET", "leilao?select=id,item,qtd,preco_inicial,lance_atual,vendedor_id&estado=eq.aberto&limit=1000") or []
    clas = await E._rest("GET", "classificados?select=id,titulo,descricao,autor_id&status=eq.aberto&limit=500") or []
    loja_n = {}
    for l in loja:
        if l.get("estoque") is None or int(l["estoque"]) > 0:
            loja_n.setdefault(_norm(l["nome"]), l)
    antes = _ENVIADOS[0]
    for d in desejos:
        n, u, item = _norm(d["item"]), d["user_id"], d["item"]
        l = loja_n.get(n)
        if l:
            pv = d.get("preco_visto")
            if pv is None:
                await _avisar(u, f"loja:{l['id']}:novo", f"🛒 {item} chegou à loja por {int(l['preco'])} Mønters!")
                await E._rest("PATCH", f"desejos?user_id=eq.{E._q(u)}&item=eq.{E._q(item)}", {"preco_visto": int(l["preco"])})
            elif int(l["preco"]) < int(pv):
                await _avisar(u, f"loja:{l['id']}:{int(l['preco'])}", f"📉 {item} baixou de {int(pv)} para {int(l['preco'])} Mønters na loja!")
                await E._rest("PATCH", f"desejos?user_id=eq.{E._q(u)}&item=eq.{E._q(item)}", {"preco_visto": int(l["preco"])})
            elif int(l["preco"]) > int(pv):               # subiu: só atualiza para o próximo desconto contar
                await E._rest("PATCH", f"desejos?user_id=eq.{E._q(u)}&item=eq.{E._q(item)}", {"preco_visto": int(l["preco"])})
        for a in leil:
            if _norm(a["item"]) == n and a.get("vendedor_id") != u:
                lance = int(a.get("lance_atual") or 0) or int(a["preco_inicial"])
                await _avisar(u, f"leilao:{a['id']}", f"🔨 {item} está em leilão (×{a['qtd']}, a partir de {lance} Mønters)!")
        for c in clas:
            if c.get("autor_id") != u and n in _norm((c.get("titulo") or "") + " " + (c.get("descricao") or "")):
                await _avisar(u, f"class:{c['id']}", f"📜 Um classificado menciona {item}: “{(c.get('titulo') or '')[:60]}”.")
    return _ENVIADOS[0] - antes


@tasks.loop(seconds=90)
async def _ciclo():
    try:
        await conferir()
    except Exception as e:
        _p._avisar(f"lista de desejos: {e}. Rode o supabase-desejos.sql no Supabase.")


def iniciar():
    if os.getenv("DESEJOS", "1").strip() in ("0", "false", "nao", "não"):
        return
    if not _ciclo.is_running():
        _ciclo.start()
    print("[DESEJOS] ❤️ lista de desejos e carrinho ativos.")
