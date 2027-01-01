"""
inventario_guarda.py — o "porteiro" da mochila.

É ligado no database.py e vigia a coleção `inventarios` (economia). Sem mexer nos outros arquivos do bot:
  * LIMITE DE SLOTS: cada tipo de item diferente ocupa 1 slot (itens iguais empilham).
      Mochila base = 15 slots, +5 por nível do Depósito da Oficina (máx. nível 5 = 40).
      O que não cabe vai para a "sacola de excedentes" e entra sozinho quando abrir espaço.
  * CATÁLOGO DE DESCOBERTAS: toda vez que um item do catálogo (peixes, minérios, plantas, caça, madeira)
      chega ao jogador pela primeira vez, isso é registrado (e o primeiro descobridor do servidor também).

Desligar o limite:  MOCHILA_LIMITE=0  no .env   (as descobertas continuam).
"""
import os
import datetime

LIMITE_BASE = 15
POR_NIVEL_DEPOSITO = 5
NIVEL_MAX = 5


def _ligado():
    return os.getenv("MOCHILA_LIMITE", "1").strip() not in ("0", "false", "nao", "não")


def limite_de(banco, uid):
    try:
        d = banco["oficinas"].find_one({"discord_id": int(uid)}) or {}
        n = max(0, min(NIVEL_MAX, int(d.get("deposito") or 0)))
    except Exception:
        n = 0
    return LIMITE_BASE + POR_NIVEL_DEPOSITO * n


def resumo(banco, uid):
    """{usados, max, excedente:[...]} para mostrar no Discord e no site."""
    doc = banco["inventarios"].find_one({"discord_id": int(uid)}) or {}
    return {"usados": len(set(doc.get("itens") or [])), "max": limite_de(banco, uid), "excedente": list(doc.get("excedente") or [])}


def cabe(banco, uid, nomes):
    """Os `nomes` (lista, com repetição) cabem na mochila? -> (ok, mensagem). Use ANTES de cobrar uma compra."""
    if not _ligado():
        return True, ""
    r = resumo(banco, uid)
    doc = banco["inventarios"].find_one({"discord_id": int(uid)}) or {}
    tem = set(doc.get("itens") or [])
    novos = {n for n in nomes if n not in tem}
    if len(tem) + len(novos) <= r["max"]:
        return True, ""
    return False, (f"Sua mochila está cheia ({len(tem)}/{r['max']} slots). Venda ou descarte algo, "
                   "ou melhore o Depósito da sua Oficina para ganhar mais espaço.")


def _agora():
    return datetime.datetime.now(datetime.timezone.utc)


class _ColInv:
    def __init__(self, col, banco):
        self._c = col
        self._b = banco

    def __getattr__(self, nome):
        return getattr(self._c, nome)

    # ---- escrita ----------------------------------------------------------
    def update_one(self, filtro, upd, *a, **k):
        uid, nomes, upd2 = None, [], upd
        try:
            if isinstance(filtro, dict) and isinstance(filtro.get("discord_id"), int):
                uid = filtro["discord_id"]
                push = upd.get("$push") if isinstance(upd, dict) else None
                if push and "itens" in push:
                    v = push["itens"]
                    nomes = [str(x) for x in (v.get("$each", []) if isinstance(v, dict) else [v])]
                    if nomes and _ligado():
                        upd2 = self._guardar(uid, upd, nomes)
        except Exception as e:
            print(f"[MOCHILA] guarda falhou, seguindo sem limite: {type(e).__name__}: {e}")
            upd2 = upd
        r = self._c.update_one(filtro, upd2, *a, **k)
        try:
            if uid is not None and nomes:
                self._registrar(uid, nomes)
            if uid is not None and _ligado() and isinstance(upd, dict) and (
                    "$pull" in upd or ("$set" in upd and "itens" in upd["$set"]) or ("$pop" in upd)):
                self._encaixar(uid)
        except Exception as e:
            print(f"[MOCHILA] pós-escrita: {type(e).__name__}: {e}")
        return r

    def _guardar(self, uid, upd, nomes):
        doc = self._c.find_one({"discord_id": uid}) or {}
        tem = set(doc.get("itens") or [])
        lim = limite_de(self._b, uid)
        aceitos, sobra = [], []
        for n in nomes:
            if n in tem or len(tem) < lim:
                aceitos.append(n)
                tem.add(n)
            else:
                sobra.append(n)
        if not sobra:
            return upd
        novo = dict(upd)
        push = dict(novo["$push"])
        push["itens"] = {"$each": aceitos}
        push["excedente"] = {"$each": sobra}
        novo["$push"] = push
        sets = dict(novo.get("$set") or {})
        sets["aviso_cheio"] = True
        novo["$set"] = sets
        print(f"[MOCHILA] {uid}: {len(sobra)} item(ns) foram para a sacola de excedentes (mochila cheia).")
        return novo

    def _encaixar(self, uid):
        doc = self._c.find_one({"discord_id": uid}) or {}
        ex = list(doc.get("excedente") or [])
        if not ex:
            return
        tem = set(doc.get("itens") or [])
        lim = limite_de(self._b, uid)
        mover, resto = [], []
        for n in ex:
            if n in tem or len(tem) < lim:
                mover.append(n)
                tem.add(n)
            else:
                resto.append(n)
        if mover:
            self._c.update_one({"discord_id": uid}, {"$push": {"itens": {"$each": mover}}, "$set": {"excedente": resto, "aviso_livre": True}})

    def _registrar(self, uid, nomes):
        try:
            from descobertas_catalogo import TODOS
        except Exception:
            return
        achados = sorted({n for n in nomes if n in TODOS})
        if not achados:
            return
        self._b["colecao_desc"].update_one({"discord_id": uid}, {"$addToSet": {"nomes": {"$each": achados}}, "$set": {"sujo": True}}, upsert=True)
        for n in achados:
            self._b["descobertas"].update_one({"nome": n}, {"$setOnInsert": {"nome": n, "por": uid, "em": _agora(), "publicado": False}}, upsert=True)


class _Banco:
    """Parece o banco do pymongo; só a coleção `inventarios` ganha o porteiro."""

    def __init__(self, banco):
        self._b = banco

    def __getitem__(self, nome):
        c = self._b[nome]
        return _ColInv(c, self._b) if nome == "inventarios" else c

    def __getattr__(self, nome):
        if nome == "inventarios":
            return _ColInv(getattr(self._b, nome), self._b)
        return getattr(self._b, nome)


def envolver(banco):
    return _Banco(banco)
