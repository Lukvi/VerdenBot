"""
ponte_profissoes.py — profissões pelo site.

Atende os pedidos que o site grava em bot_pedidos:
  prof_criar      (jogador)  cria itens de uma receita (criação rápida, sem minigame e sem bônus de minigame)
  prof_encomenda  (jogador)  entrega uma encomenda do dia ou da semana da profissão ativa
  prof_conceder   (Mestre)   concede uma receita secreta a um jogador

Também roda, em segundo plano:
  * garante no banco os itens das receitas secretas;
  * publica os preços dos materiais no site (tabela material_precos);
  * avisa o jogador (sino do site + DM) quando descobre uma receita secreta.

Variável opcional do .env:  PROFISSOES_SITE=0  desliga tudo isto.
"""
import asyncio
import os
import re
from types import SimpleNamespace

from discord.ext import tasks

import ponte_economia as E
import ponte_site as _p
from database import bancodedados


def _limpar(txt):
    return re.sub(r"\*\*|__", "", str(txt)).strip()


async def _jogador(ped):
    sol = await E._perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise E._Recusa("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    if not await asyncio.to_thread(E._tem_conta, uid):
        raise E._Recusa("Você ainda não tem conta no bot. Use um comando no Discord primeiro.")
    return uid


async def _criar(ped):
    import crafting_sistema as C
    import profissoes_sistema as PS
    uid = await _jogador(ped)
    d = ped.get("dados") or {}
    user = SimpleNamespace(id=uid)
    rec = next((r for r in C.receitas_do_jogador(uid) if r["nome"] == d.get("receita")), None)
    if not rec:
        raise E._Recusa("Receita não encontrada (ou ainda não descoberta).")
    qtd = E._num(d.get("qtd"), 1, C.MAX_LOTE, 1)
    r = await asyncio.to_thread(C.executar_craft_lote, user, rec, qtd)
    if "erro" in r:
        motivo = r["erro"]
        if motivo == "Profissão incorreta":
            motivo = f"Sua profissão ativa não é {PS.PROFISSOES.get(rec['profissao'], rec['profissao'])}. Troque na aba Profissões."
        raise E._Recusa(motivo + ".")
    partes = [f"{n}× {nome}" for nome, n in r["feitos"].items()]
    msg = ("Criado: " + ", ".join(partes) + ".") if partes else "A criação falhou desta vez."
    if r["falhas"] and partes:
        msg += f" {r['falhas']} falha(s)."
    msg += f" +{r['xp']} XP de profissão."
    if r.get("upou"):
        msg += f" Nível {r['nivel']}!"
    if r.get("descobertas"):
        msg += " ✨ Receita secreta descoberta: " + ", ".join(r["descobertas"]) + "!"
    return msg


async def _encomenda(ped):
    import encomendas_painel as ENC
    import profissoes_sistema as PS
    uid = await _jogador(ped)
    d = ped.get("dados") or {}
    user = SimpleNamespace(id=uid)
    prof = await asyncio.to_thread(PS.pegar_profissao_ativa, user)
    if not prof:
        raise E._Recusa("Você não tem profissão ativa.")
    semanal = bool(d.get("semanal"))
    chave = ENC._chave_semana() if semanal else ENC._chave_dia()
    ok, msg = await asyncio.to_thread(ENC._entregar, user, prof, chave, E._num(d.get("idx"), 0, 9, 0), semanal)
    if not ok:
        raise E._Recusa(_limpar(msg))
    return _limpar(msg)


async def _conceder(ped):
    import crafting_sistema as C
    await E._perfil_ok(ped["solicitante"], exigir_mestre=True)
    d = ped.get("dados") or {}
    nome = str(d.get("receita") or "")
    if nome not in C._SECRETAS_POR_NOME:
        raise E._Recusa("Receita secreta desconhecida.")
    alvo = await E._um("profiles", f"id=eq.{E._q(d.get('user_id'))}", "id,discord_id,nome,aprovado")
    if not alvo or not alvo.get("aprovado") or not str(alvo.get("discord_id") or "").isdigit():
        raise E._Recusa("Esse jogador não tem Discord ligado ao site.")
    nova = await asyncio.to_thread(C.conceder_receita, int(alvo["discord_id"]), nome)
    if not nova:
        raise E._Recusa(f"{alvo['nome']} já conhece {nome}.")
    return f"{alvo['nome']} descobriu a receita {nome}."


async def tratar(ped):
    t = ped["tipo"]
    if t == "prof_criar":
        return await _criar(ped)
    if t == "prof_encomenda":
        return await _encomenda(ped)
    if t == "prof_conceder":
        return await _conceder(ped)
    raise E._Recusa("Pedido desconhecido.")


# ----------------------------------------------------------------------------
# Segundo plano
# ----------------------------------------------------------------------------
def garantir_itens_secretos():
    import crafting_sistema as C
    col = bancodedados["itens"]
    n = 0
    for r in C.RECEITAS_SECRETAS:
        if not col.find_one({"nome": r["nome"]}):
            col.insert_one({"nome": r["nome"], "descricao": r["descricao"], "preco": r["preco"]})
            n += 1
            print(f"[PROFISSOES] Item secreto inserido: {r['nome']}")
    return n


def _preco_mongo(nome):
    for col in ("itens", "peixes"):
        try:
            d = bancodedados[col].find_one({"nome": nome}, {"preco": 1})
            if d and d.get("preco"):
                return int(d["preco"])
        except Exception:
            pass
    return None


async def publicar_precos():
    import crafting_sistema as C
    nomes = set()
    for r in C.RECEITAS + C.RECEITAS_SECRETAS:
        nomes.add(r["nome"])
        nomes.update(r["materiais"])
    # extras: tudo o que as profissões de coleta rendem
    try:
        import ast
        aqui = os.path.dirname(os.path.abspath(__file__))

        def _nomes(obj):
            if isinstance(obj, str):
                return {obj}
            if isinstance(obj, dict):
                return set().union(*[_nomes(v) for v in obj.values()]) if obj else set()
            if isinstance(obj, (list, tuple)):
                return set().union(*[_nomes(v) for v in obj]) if obj else set()
            return set()
        for arq, var in (("floresta_painel.py", "ARVORES"), ("floresta_painel.py", "CACAS"), ("floresta_painel.py", "COLHEITA_DROPS"),
                         ("atividades_painel.py", "MINERIOS_PESOS"), ("atividades_painel.py", "PEIXES_COM_PESO")):
            for no in ast.parse(open(os.path.join(aqui, arq), encoding="utf-8").read()).body:
                if isinstance(no, ast.Assign) and getattr(no.targets[0], "id", "") == var:
                    nomes |= {n for n in _nomes(ast.literal_eval(no.value)) if len(n) < 40 and not n.startswith("🌲") and n[:1].isupper()}
    except Exception:
        pass
    loja = {}
    try:
        for it in await E._rest("GET", "loja_itens?select=nome,preco,preco_base&ativo=eq.true&limit=1000") or []:
            loja[it["nome"]] = it
    except Exception:
        pass
    linhas = []
    for n in sorted(nomes):
        base = await asyncio.to_thread(_preco_mongo, n)
        it = loja.get(n)
        preco = int(it["preco"]) if it and it.get("preco") else base
        if preco:
            linhas.append({"nome": n, "preco": int(preco), "base": int(base or (it or {}).get("preco_base") or preco)})
    for i in range(0, len(linhas), 100):
        await E._rest("POST", "material_precos?on_conflict=nome", linhas[i:i + 100], {"Prefer": "resolution=merge-duplicates,return=minimal"})
    return len(linhas)


@tasks.loop(minutes=30)
async def _ciclo_precos():
    try:
        await publicar_precos()
    except Exception as e:
        _p._avisar(f"profissões: preços dos materiais ({e}). Rode o supabase-profissoes.sql no Supabase.")


@tasks.loop(seconds=30)
async def _ciclo_descobertas():
    try:
        col = bancodedados["profissoes"]
        docs = await asyncio.to_thread(lambda: list(col.find({"descobertas_novas.0": {"$exists": True}}).limit(20)))
        for doc in docs:
            nomes = list(doc.get("descobertas_novas") or [])
            await asyncio.to_thread(col.update_one, {"_id": doc["_id"]}, {"$pull": {"descobertas_novas": {"$in": nomes}}})
            perfil = await E._um("profiles", f"discord_id=eq.{doc['discord_id']}", "id")
            if perfil and nomes:
                await E._avisar_sino([perfil["id"]], None, "receita",
                                     "Você descobriu " + ("a receita secreta " if len(nomes) == 1 else "as receitas secretas ") + ", ".join(nomes) + "! Veja na aba Profissões.")
    except Exception as e:
        print(f"[PROFISSOES] ciclo de descobertas: {type(e).__name__}: {e}")


def iniciar():
    if os.getenv("PROFISSOES_SITE", "1").strip() in ("0", "false", "nao", "não"):
        return
    try:
        garantir_itens_secretos()
    except Exception as e:
        print(f"[PROFISSOES] não consegui criar os itens secretos: {e}")
    for t in (_ciclo_precos, _ciclo_descobertas):
        if not t.is_running():
            t.start()
    print("[PROFISSOES] ⚒️ ponte das profissões ativa (criar, encomendas, receitas secretas, preços).")
