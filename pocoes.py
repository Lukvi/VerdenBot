"""
pocoes.py — as poções do Alquimista fazem efeito de verdade.

  * Efeitos temporários ficam na coleção `efeitos` (por jogador, com hora de término).
  * drop / craft / xp: o bot soma o bônus nas coletas e nas criações (ver `valor`).
  * regen: cura HP aos poucos (laço de 60 s).
  * narrativo / uso: viram "efeito ativo" no perfil do site e no Discord — o Mestre aplica na mesa.
  * cura: entra na tabela de curas do /usar e do site.
  * A qualidade da poção (Boa / Superior / Perfeita) aumenta o efeito e a duração.

Desligar o efeito das poções:  POCOES=0  no .env  (as receitas continuam).
"""
import datetime
import os
import re
import unicodedata

from database import bancodedados
import alquimia_dados as AD

QUALIDADE_MULT = {"Boa": 1.10, "Superior": 1.25, "Perfeita": 1.50}
_SUF_Q = re.compile(r"\s\((Boa|Superior|Perfeita)\)$")


def _norm(s):
    s = unicodedata.normalize("NFD", str(s or "").strip().lower())
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").split())


_POR_NORM = {_norm(k): k for k in AD.EFEITOS}


def _ligado():
    return os.getenv("POCOES", "1").strip() not in ("0", "false", "nao", "não")


def _agora():
    return datetime.datetime.now(datetime.timezone.utc)


def base_e_qualidade(nome):
    m = _SUF_Q.search(nome or "")
    return _SUF_Q.sub("", nome or ""), (m.group(1) if m else None)


def definicao(nome):
    """Definição do efeito (ou None) para o nome do item, com ou sem qualidade."""
    b, _ = base_e_qualidade(nome)
    k = _POR_NORM.get(_norm(b))
    return (k, AD.EFEITOS[k]) if k else (None, None)


def eh_buff(nome):
    """True para poções com efeito próprio (tudo menos as de cura simples, que ficam na tabela de curas)."""
    if not _ligado():
        return False
    k, d = definicao(nome)
    return bool(d) and d["tipo"] != "cura"


def rotulo(nome):
    k, d = definicao(nome)
    return ("🧪 " + d["texto"]) if d and d.get("texto") else "🧪 efeito especial"


def _fmt_dur(seg):
    seg = int(seg)
    if seg >= 3600:
        h = seg / 3600
        return f"{h:g} h"
    return f"{seg // 60} min"


def aplicar(uid, nome):
    """Usa a poção (o item já foi gasto por quem chamou). Devolve o texto que aparece no chat."""
    k, d = definicao(nome)
    _, q = base_e_qualidade(nome)
    mult = QUALIDADE_MULT.get(q, 1.0)
    txt = d.get("texto", "")
    if d["tipo"] == "uso":
        return f"{AD.ITENS[k]['emoji']} **{k}**" + (f" ({q})" if q else "") + f" — {txt}" + (f"\n🎲 Role **{d['dado']}**." if d.get("dado") else "")
    dur = int(d.get("dur", 0) * (mult if d.get("dur") else 1))
    valor = d.get("valor", 0)
    if d["tipo"] in ("drop", "craft", "xp", "regen"):
        valor = round(valor * mult, 1) if d["tipo"] != "regen" else max(1, round(valor * mult))
    if dur > 0:
        ate = _agora() + datetime.timedelta(seconds=dur)
        bancodedados["efeitos"].update_one(
            {"discord_id": int(uid), "nome": k},
            {"$set": {"discord_id": int(uid), "nome": k, "tipo": d["tipo"], "prof": d.get("prof"), "valor": valor, "passo": d.get("passo", 0),
                      "ate": ate, "texto": txt, "qualidade": q, "ultimo_tick": _agora()}}, upsert=True)
    extra = {"drop": f"+{valor:g}% de itens extras", "craft": f"+{valor:g}% de chance ao criar", "xp": f"+{valor:g}% de XP ao criar",
             "regen": f"{valor:g} HP a cada 5 min"}.get(d["tipo"], txt)
    return f"{AD.ITENS[k]['emoji']} **{k}**" + (f" ({q})" if q else "") + f" — {extra.rstrip('.')}" + (f" por {_fmt_dur(dur)}." if dur else ".")


def valor(uid, tipo, prof=None):
    """Soma dos efeitos ativos do tipo (drop em %, craft em pontos, xp em %). `prof` filtra os de coleta."""
    if uid is None or not _ligado():
        return 0
    try:
        total = 0.0
        for e in bancodedados["efeitos"].find({"discord_id": int(uid), "tipo": tipo}):
            ate = e.get("ate")
            if ate is None or (ate.tzinfo is None and ate > _agora().replace(tzinfo=None)) or (ate.tzinfo is not None and ate > _agora()):
                if tipo != "drop" or e.get("prof") in ("*", prof):
                    total += float(e.get("valor") or 0)
        return total
    except Exception:
        return 0


def ativos(uid):
    """Lista para o site: [{nome, texto, ate (ISO), tipo}]"""
    out = []
    try:
        agora = _agora()
        for e in bancodedados["efeitos"].find({"discord_id": int(uid)}):
            ate = e.get("ate")
            if ate is None:
                continue
            if ate.tzinfo is None:
                ate = ate.replace(tzinfo=datetime.timezone.utc)
            if ate > agora:
                out.append({"nome": e["nome"], "texto": e.get("texto", ""), "ate": ate.isoformat(), "tipo": e.get("tipo"), "qualidade": e.get("qualidade")})
    except Exception:
        pass
    return sorted(out, key=lambda x: x["ate"])


def garantir_itens():
    """Cria no banco (se faltar) cada item novo do alquimista, com descrição e preço de venda."""
    col = bancodedados["itens"]
    n = 0
    for nome, d in AD.ITENS.items():
        if not col.find_one({"nome": nome}):
            col.insert_one({"nome": nome, "descricao": f"{d['emoji']} {d['desc']}", "preco": d["preco"]})
            n += 1
    if n:
        print(f"[POCOES] {n} item(ns) novo(s) do alquimista criados no banco.")
    return n


def registrar_curas():
    """Poções de cura simples entram na tabela de curas (Discord e site)."""
    try:
        import itens_painel as IP
        import sys
        m = sys.modules.get("__main__")
        for nome, d in AD.EFEITOS.items():
            if d["tipo"] != "cura":
                continue
            IP.CURAS[nome] = d["valor"]
            IP.CURAS_NORM[IP._norm(nome)] = d["valor"]
            if m is not None and hasattr(m, "curas"):
                m.curas[nome] = d["valor"]
                if hasattr(m, "curas_normalizadas"):
                    m.curas_normalizadas[m.normalize_name(nome)] = d["valor"]
    except Exception as e:
        print(f"[POCOES] não consegui registrar as curas: {e}")


# ---- regeneração e limpeza (laço de 60 s) ----
try:
    from discord.ext import tasks

    @tasks.loop(seconds=60)
    async def _ciclo():
        import asyncio
        await asyncio.to_thread(_tique)
except Exception:  # testes sem discord
    tasks = None
    _ciclo = None


def _tique():
    try:
        import itens_painel as IP
        agora = _agora()
        col = bancodedados["efeitos"]
        for e in list(col.find({"tipo": "regen"})):
            ate = e.get("ate")
            if ate is None:
                continue
            if ate.tzinfo is None:
                ate = ate.replace(tzinfo=datetime.timezone.utc)
            ult = e.get("ultimo_tick") or agora
            if ult.tzinfo is None:
                ult = ult.replace(tzinfo=datetime.timezone.utc)
            passos = int((min(agora, ate) - ult).total_seconds() // max(60, int(e.get("passo") or 300)))
            if passos > 0:
                IP._curar(e["discord_id"], int(e["valor"]) * passos)
                col.update_one({"_id": e["_id"]}, {"$set": {"ultimo_tick": ult + datetime.timedelta(seconds=passos * int(e.get("passo") or 300))}})
        col.delete_many({"ate": {"$lt": agora - datetime.timedelta(days=1)}})
    except Exception as ex:
        print(f"[POCOES] tique: {type(ex).__name__}: {ex}")


def iniciar():
    try:
        garantir_itens()
    except Exception as e:
        print(f"[POCOES] não consegui criar os itens: {e}")
    registrar_curas()
    if _ligado() and _ciclo is not None and not _ciclo.is_running():
        _ciclo.start()
    print("[POCOES] ⚗️ poções do alquimista com efeito ativas.")
