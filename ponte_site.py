# ponte_site.py — liga o VerdenBot ao site Verden.
#
# O que faz:
#   * A cada 5 segundos confere e copia (só o que mudou) para o site os dados de cada jogador do site:
#     nível, XP, HP, reputação, honra, guilda, magias, Mønters, inventário e profissões.
#   * Também copia os PERSONAGENS do painel (os do Tulbot): nome, retrato, ficha e diário.
#   * /sincronizar  -> atualiza só os seus dados agora (a cada 20 s).
#   * /site         -> mostra o link do site.
#
# A sincronização acima só LÊ o MongoDB. Jogadores que nunca usaram o bot são ignorados
# (assim ninguém ganha Mønters ou documento novo por entrar no site).
# As ÚNICAS escritas no MongoDB estão no ponte_economia.py (compras da loja, pagamento de
# contratos e Mønters por selos), todas conferidas pelo bot e registradas num livro-razão.
#
# Variáveis do .env (além das que o bot já usa):
#   SUPABASE_URL         = https://kwyejeaxhwjdqqxobjjp.supabase.co
#   SUPABASE_SERVICE_KEY = a chave "secret" do Supabase (nunca vai para o site)
#   SITE_URL             = (opcional) endereço do site, usado no /site

import asyncio
import hashlib
import json
import os
import time
from urllib.parse import quote
from collections import Counter
from types import SimpleNamespace

import aiohttp
import discord
from discord import app_commands
from discord.ext import tasks

# Atenção: cada coleção vem do mesmo lugar que o bot usa (o database.py mistura bancos diferentes).
from database import bancodedados, vida, usuarios, inventarios_magia
from database import itens as itens_economia
import level_system

INTERVALO_SEG = 5          # de quanto em quanto tempo o bot confere se algo mudou
REENVIO_SEG = 600          # a cada 10 min reenvia tudo, mesmo sem mudança (garantia)
CACHE_MEMBROS_SEG = 60     # de quanto em quanto tempo relê a lista de membros do site
SITE_URL_PADRAO = "https://elegant-sfogliatella-5f36e4.netlify.app/"

_cargos_cache = {}     # discord_id -> (hora, {nomes de cargos em minúsculas}); o cache do discord.py fica vazio sem a intent de membros
_g = {}                 # globais do main.py (para reaproveitar as contas de reputação e honra)
_ultimo_manual = {}     # user_id -> momento do último /sincronizar
_hashes = {}            # (tabela, id) -> (hash, momento do último envio)
_membros = {"t": 0, "ids": []}
_ultimo_erro = {}       # texto do erro -> momento em que foi impresso (evita spam no console)
_sessao_http = None


_PASTA = os.path.dirname(os.path.abspath(__file__))


def _lido_do_env():
    """Lê o arquivo .env que está ao lado deste arquivo (plano B se o bot não carregou as variáveis)."""
    try:
        from dotenv import dotenv_values
        return {k.lstrip("\ufeff").strip(): (v or "") for k, v in dotenv_values(os.path.join(_PASTA, ".env")).items()}
    except Exception:
        return {}


def _limpa(v):
    return (v or "").strip().strip('"').strip("'").strip()


def _cfg():
    arq = None
    url = _limpa(os.getenv("SUPABASE_URL"))
    chave = _limpa(os.getenv("SUPABASE_SERVICE_KEY"))
    if not url or not chave:
        arq = _lido_do_env()
        url = url or _limpa(arq.get("SUPABASE_URL"))
        chave = chave or _limpa(arq.get("SUPABASE_SERVICE_KEY"))
    return url.rstrip("/"), chave


def _situacao_env():
    """Texto que explica POR QUE as variáveis não aparecem (sem mostrar nenhum valor)."""
    caminho = os.path.join(_PASTA, ".env")
    if not os.path.exists(caminho):
        return (f"Não existe arquivo .env na pasta do bot ({_PASTA}). O .env não foi enviado junto: "
                "envie a pasta inteira de novo, incluindo o arquivo .env (ele começa com ponto e costuma ficar escondido).")
    chaves = _lido_do_env()
    faltam = [k for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY") if not _limpa(chaves.get(k))]
    if faltam:
        return (f"O .env que o bot está lendo ({caminho}) NÃO tem {' nem '.join(faltam)}. "
                f"Ele tem só: {', '.join(sorted(chaves)) or 'nada'}. É uma versão antiga: suba o .env novo para o lugar onde o bot roda e reinicie.")
    return "O .env tem as duas linhas, mas o bot não as carregou; reinicie o bot."


def _headers(chave, extra=None):
    h = {"apikey": chave, "Content-Type": "application/json"}
    if chave.startswith("eyJ"):                # chave antiga (JWT) também vai em Authorization
        h["Authorization"] = f"Bearer {chave}"
    if extra:
        h.update(extra)
    return h


# ----------------------------------------------------------------------------
# Leitura dos dados do bot (só leitura)
# ----------------------------------------------------------------------------
def _coletar(uid: int):
    """Devolve (publico, privado) do jogador, ou None se ele nunca usou o bot."""
    doc = usuarios.find_one({"discord_id": uid})
    if not doc:
        return None

    nivel = int(doc.get("nivel", doc.get("level", 1)) or 1)
    xp = int(doc.get("xp", 0) or 0)
    xp_prox = level_system.xp_for_next(nivel)
    pub = {
        "nivel": nivel, "xp": xp, "xp_prox": xp_prox,
        "pct": round(min(100, xp / xp_prox * 100), 1) if xp_prox else 0,
    }

    # Atributos de rank (as 7 Virtudes)
    try:
        import rank_sistema
        pub["rank"] = rank_sistema.resumo_pool(uid)
    except Exception:
        pass

    # Presença / ID de jogador
    try:
        p = bancodedados["presenca"].find_one({"user_id": uid})
        if p:
            pub["id_jogador"] = f"#{int(p['player_id']):04d}"
            pub["status"] = "OFFLINE" if p.get("status") == "OFFLINE" else "ONLINE"
    except Exception:
        pass

    # HP
    try:
        v = vida.find_one({"_id": str(uid)})
        if v and "hp_total" in v:
            pub["hp_atual"] = int(v.get("hp_atual", 0))
            pub["hp_total"] = int(v["hp_total"])
    except Exception:
        pass

    # Reputação e honra (usa as mesmas contas do bot)
    try:
        rep_total = _g["_rep_total"](doc)
        idx = _g["_titulo_rep"](rep_total)
        _, titulo, emoji = _g["TITULOS_REP"][idx]
        pub["reputacao"] = {"total": rep_total, "titulo": titulo, "emoji": emoji, "min": _g["TITULOS_REP"][idx][0]}
        if idx + 1 < len(_g["TITULOS_REP"]):
            pm, pt, pe = _g["TITULOS_REP"][idx + 1]
            pub["reputacao"]["prox"] = {"min": pm, "titulo": pt, "emoji": pe}
    except Exception:
        pass
    try:
        honra = _g["_honra_valor"](doc)
        _, h_nome, h_emoji = _g["_honra_nivel"](honra)
        pub["honra"] = {"total": honra, "titulo": h_nome, "emoji": h_emoji}
        niv = _g["HONRA_NIVEIS"]
        pub["honra"]["min"] = _g["_honra_nivel"](honra)[0]
        prox = [n for n in niv if n[0] > honra]
        if prox:
            pub["honra"]["prox"] = {"min": prox[0][0], "titulo": prox[0][1], "emoji": prox[0][2]}
    except Exception:
        pass

    # Guilda
    try:
        g = bancodedados["guildas"].find_one({"membros": {"$elemMatch": {"tipo": "jogador", "id": uid}}})
        if g:
            meu = next((m for m in g.get("membros", []) if m.get("tipo") == "jogador" and m.get("id") == uid), {})
            pub["guilda"] = {"nome": g.get("nome", ""), "tag": g.get("tag", ""), "cargo": meu.get("cargo", ""), "membros": len(g.get("membros", []))}
    except Exception:
        pass

    # Convites de guilda pendentes (o jogador responde pelo site)
    try:
        from datetime import datetime as _dt, timezone as _tz
        cv = list(bancodedados["guilda_convites"].find({"alvo": uid, "expira": {"$gt": _dt.now(_tz.utc)}}).limit(5))
        if cv:
            pub["convites"] = [{"id": str(c["_id"]), "guilda": c.get("guilda_nome", ""), "expira": c["expira"].strftime("%Y-%m-%dT%H:%M:%SZ") if hasattr(c["expira"], "strftime") else ""} for c in cv]
    except Exception:
        pass

    # Magias
    try:
        pub["magias"] = sorted({d["habilidade"] for d in inventarios_magia.find({"discord_id": uid}) if d.get("habilidade")})
    except Exception:
        pub["magias"] = []

    # Perícias (vêm dos cargos do Discord, como no /pericia)
    try:
        bot = _g.get("bot")
        mapa = _g.get("pericias_para_habilidades") or {}
        cargos = set()
        for gd in getattr(bot, "guilds", []):
            m = gd.get_member(uid)
            if m:
                cargos |= {r.name.strip().lower() for r in m.roles}
        if not cargos and uid in _cargos_cache:
            cargos = set(_cargos_cache[uid][1])
        pers = [p for p in mapa if p.lower() in cargos]
        if pers:
            cont = Counter(mapa[p] for p in pers)
            pub["pericias"] = {"lista": pers, "chaves": {p: mapa[p] for p in pers}, "vantagem": [h for h, q in cont.items() if q >= 2]}
    except Exception:
        pass

    # Profissões
    priv = {"monters": int(doc.get("monters", 0) or 0), "itens": [], "profissoes": []}
    try:
        import profissoes_sistema as ps
        pd = bancodedados["profissoes"].find_one({"discord_id": uid}) or {}
        ativa = pd.get("ativa")
        niveis, xps = pd.get("niveis") or {}, pd.get("xp") or {}
        for chave, nome in ps.PROFISSOES.items():
            if chave in niveis or chave == ativa:
                n = int(niveis.get(chave, 1))
                priv["profissoes"].append({
                    "chave": chave, "nome": nome, "nivel": n, "xp": int(xps.get(chave, 0)),
                    "xp_prox": 0 if n >= ps.NIVEL_MAX else ps.xp_para_proximo(n), "max": ps.NIVEL_MAX, "ativa": chave == ativa,
                    "mestria": {k: int(v) for k, v in (pd.get("mestria") or {}).items()}})
        if ativa:
            pub["profissao"] = {"nome": ps.PROFISSOES.get(ativa, ativa), "nivel": int(niveis.get(ativa, 1))}
        # Receitas secretas já descobertas (a receita completa só vai para quem a descobriu)
        try:
            import crafting_sistema as _cs
            priv["receitas_secretas"] = [{k: v for k, v in _cs._SECRETAS_POR_NOME[n].items() if k not in ("desbloqueio",)}
                                         for n in (pd.get("receitas_secretas") or []) if n in _cs._SECRETAS_POR_NOME]
        except Exception:
            pass
        # Encomendas de hoje e da semana (da profissão ativa)
        try:
            if ativa:
                import encomendas_painel as _en
                from types import SimpleNamespace as _SN
                _u = _SN(id=uid)
                _d = _en._carregar(_u, ativa, _en._chave_dia())
                _s = _en._carregar(_u, ativa, _en._chave_semana(), True)
                _lim = lambda ps_: [{"npc": p["npc"], "item": p["item"], "qtd": p["qtd"], "recompensa": p["recompensa"], "xp": p["xp"], "entregue": bool(p["entregue"])} for p in ps_]
                priv["encomendas"] = {"prof": ativa, "dia": {"pedidos": _lim(_d["pedidos"]), "bonus": bool(_d.get("bonus")), "renova": _en._renova_em()},
                                      "semana": {"pedidos": _lim(_s["pedidos"]), "renova": _en._renova_semana()}}
        except Exception:
            pass
    except Exception:
        pass

    # Inventário
    try:
        inv = (bancodedados["inventarios"].find_one({"discord_id": uid}) or {}).get("itens", [])
        contagem = dict(inv) if isinstance(inv, dict) else dict(Counter(inv))
        nomes = list(contagem)
        info = {}
        if nomes:
            for colecao in (bancodedados["itens"], itens_economia, bancodedados["peixes"]):
                for d in colecao.find({"nome": {"$in": nomes}}):
                    img = str(d.get("imagem") or d.get("uso_imagem") or "")
                    info.setdefault(d["nome"], {"descricao": d.get("descricao", ""), "preco": d.get("preco"),
                                                **({"imagem": img} if img.startswith("https://") and len(img) <= 600 else {}),
                                                **({"ilimitado": True} if d.get("uso_ilimitado") else {})})
        try:
            _norm, _curas = _g["normalize_name"], dict(_g["curas_normalizadas"])
            _curas.update(_g.get("USO_FORJA") or {})          # itens da Forja com mensagem no /usar também são "usáveis"
        except Exception:
            _norm, _curas = None, {}
        priv["itens"] = sorted(
            [{"nome": n, "qtd": int(q), **(info.get(n) or {}), **({"usavel": True} if _norm and _norm(n) in _curas else {})}
             for n, q in contagem.items() if q],
            key=lambda x: x["nome"].lower())
    except Exception:
        pass
    # Oficina própria, mochila (slots) e catálogo de descobertas
    try:
        import ponte_oficina as _of
        est = _of.estado(uid)
        priv["oficina"] = {"partes": est["partes"], "estante_itens": est["estante_itens"], "estante_slots": est["estante_slots"]}
        priv["mochila"] = est["mochila"]
        if est["estante_itens"]:
            pub["estante"] = est["estante_itens"][:6]
    except Exception:
        pass
    try:
        import pocoes as _pc
        ef = _pc.ativos(uid)
        if ef:
            priv["efeitos"] = ef
    except Exception:
        pass
    try:
        cd = bancodedados["colecao_desc"].find_one({"discord_id": uid}) or {}
        priv["colecao"] = {"nomes": list(cd.get("nomes") or []), "premios": list(cd.get("premios") or [])}
    except Exception:
        pass
    return pub, priv


# ----------------------------------------------------------------------------
# Histórico do jogador (nível, títulos, habilidades, guilda): o bot compara com o que viu antes
# ----------------------------------------------------------------------------
_estado_ant = {}        # uid -> resumo da última vez que o bot olhou (a 1ª leitura só serve de base)


def _resumo(pub, priv):
    return {
        "nivel": int(pub.get("nivel") or 1),
        "rep": (pub.get("reputacao") or {}).get("titulo"), "rep_e": (pub.get("reputacao") or {}).get("emoji", ""),
        "honra": (pub.get("honra") or {}).get("titulo"), "honra_e": (pub.get("honra") or {}).get("emoji", ""),
        "magias": sorted(pub.get("magias") or []),
        "guilda": (pub.get("guilda") or {}).get("nome"),
        "prof": {p["nome"]: int(p["nivel"]) for p in (priv or {}).get("profissoes", []) if p.get("nome")},
    }


def _eventos(ant, atu):
    ev = []
    if atu["nivel"] > ant["nivel"]:
        ev.append(("nivel", f"Subiu para o nível {atu['nivel']}"))
    if atu["rep"] and atu["rep"] != ant["rep"]:
        ev.append(("reputacao", f"Nova reputação: {atu['rep_e']} {atu['rep']}".replace("  ", " ")))
    if atu["honra"] and atu["honra"] != ant["honra"]:
        ev.append(("honra", f"Nova honra: {atu['honra_e']} {atu['honra']}".replace("  ", " ")))
    for m in sorted(set(atu["magias"]) - set(ant["magias"])):
        ev.append(("magia", f"Aprendeu a habilidade {m}"))
    if atu["guilda"] != ant["guilda"]:
        if atu["guilda"]:
            ev.append(("guilda", f"Entrou na guilda {atu['guilda']}"))
        else:
            ev.append(("guilda", f"Saiu da guilda {ant['guilda']}"))
    for nome, n in atu["prof"].items():
        if n > ant["prof"].get(nome, n):
            ev.append(("profissao", f"{nome} subiu para o nível {n}"))
    return ev



def _iso(dt):
    try:
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return None


def _coletar_personagens(uid: int):
    """Personagens do painel (rp_chars) deste jogador: (lista_publica, lista_privada)."""
    pubs, privs = [], []
    for c in bancodedados["rp_chars"].find({"owner": uid}):
        pid = c.get("_id") or f"{uid}:{c.get('chave', '')}"
        pubs.append({"id": pid, "discord_id": str(uid), "nome": c.get("nome", "?"),
                     "avatar": c.get("retrato") or c.get("avatar"), "msgs": int(c.get("msgs", 0) or 0),
                     "ultimo": _iso(c.get("ultimo"))})
        d = bancodedados["rp_diarios"].find_one({"_id": pid}) or {}
        privs.append({"id": pid, "discord_id": str(uid), "ficha": c.get("ficha") or {},
                      "diario": d.get("texto"), "diario_em": _iso(d.get("ts"))})
    return pubs, privs


# ----------------------------------------------------------------------------
# Envio para o Supabase (só manda o que mudou)
# ----------------------------------------------------------------------------
class _Falha(Exception):
    pass


def _explicar(status, corpo):
    c = " ".join((corpo or "").split())[:300]
    cl = c.lower()
    if status in (401, 403) and "row-level" not in cl and "permission denied" not in cl:
        return (f"HTTP {status} — o Supabase disse: \"{c}\". "
                "Quase sempre é a chave: antiga/apagada, com letra faltando, ou de outro projeto.")
    if status in (401, 403):
        return (f"HTTP {status} — o Supabase disse: \"{c}\". "
                "A chave é aceita, mas falta permissão na tabela: rode o supabase-bot.sql de novo.")
    if status == 404 or "PGRST205" in c or "does not exist" in cl or "schema cache" in cl:
        return (f"falta uma tabela no Supabase (o Supabase disse: \"{c}\"). Rode o supabase-virtudes.sql (virtudes), "
                "o supabase-bot.sql e o supabase-social.sql no SQL Editor; se já rodou, espere 1 minuto ou rode: notify pgrst, 'reload schema';")
    return f"o Supabase respondeu {status}: {c}"


def _digital(chave):
    """Identifica a chave sem revelá-la: começo, fim e tamanho."""
    k = chave or ""
    if len(k) < 20:
        return f"curta demais ({len(k)} caracteres)"
    return f"{k[:11]}…{k[-4:]} ({len(k)} caracteres)"


def _hash(obj):
    return hashlib.md5(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def _mudou(tabela, chave_id, obj, forcar):
    h = _hash(obj)
    ant = _hashes.get((tabela, chave_id))
    agora = time.time()
    return forcar or not ant or ant[0] != h or agora - ant[1] > REENVIO_SEG, h


async def _http():
    global _sessao_http
    if _sessao_http is None or _sessao_http.closed:
        _sessao_http = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40))
    return _sessao_http


async def _post(url, chave, tabela, linhas, conflito):
    s = await _http()
    corpo = json.dumps(linhas, default=str, ensure_ascii=False).encode("utf-8")      # default=str: nada trava o envio
    async with s.post(f"{url}/rest/v1/{tabela}?on_conflict={conflito}", data=corpo,
                      headers=_headers(chave, {"Prefer": "resolution=merge-duplicates,return=minimal"})) as r:
        if r.status >= 300:
            raise _Falha(_explicar(r.status, await r.text()))


async def _ids_membros(url, chave, forcar):
    if not forcar and time.time() - _membros["t"] < CACHE_MEMBROS_SEG and _membros["ids"]:
        return _membros["ids"]
    s = await _http()
    async with s.get(f"{url}/rest/v1/profiles?select=discord_id&aprovado=eq.true", headers=_headers(chave)) as r:
        if r.status >= 300:
            raise _Falha(_explicar(r.status, await r.text()))
        ids = [int(p["discord_id"]) for p in await r.json() if str(p.get("discord_id") or "").isdigit()]
    _membros.update(t=time.time(), ids=ids)
    return ids


async def _atualizar_cargos(bot, uid, forcar=False):
    """Busca os cargos da pessoa direto no Discord (funciona sem a intent de membros) e guarda por 10 minutos."""
    ant = _cargos_cache.get(uid)
    if ant and not forcar and time.time() - ant[0] < 600:
        return
    achou = set()
    for gd in getattr(bot, "guilds", []):
        try:
            m = gd.get_member(uid) or await gd.fetch_member(uid)
        except Exception:
            continue
        if m:
            achou |= {r.name.strip().lower() for r in m.roles}
    if achou or not ant:
        _cargos_cache[uid] = (time.time(), achou)


async def _sincronizar(somente=None, forcar=False):
    """Manda para o site o que mudou. Devolve (linhas_enviadas, motivo_da_falha_ou_None)."""
    url, chave = _cfg()
    if not url or not chave:
        return 0, "faltam SUPABASE_URL e SUPABASE_SERVICE_KEY no .env do bot."
    try:
        ids = [somente] if somente is not None else await _ids_membros(url, chave, forcar)
        if not ids:
            return 0, "nenhum membro aprovado com Discord ID no site (entre no site com o Discord e peça ao Mestre para aprovar)."
        agora = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        fila = {"bot_publico": [], "bot_privado": [], "bot_personagens": [], "bot_personagens_priv": []}
        marcas, limpar = [], []
        novos_eventos, snaps = [], {}
        vazios = 0
        for uid in ids:
            try:
                await _atualizar_cargos(_g.get("bot"), uid, forcar=somente is not None)
            except Exception:
                pass
            res = await asyncio.to_thread(_coletar, uid)
            cp, cv = await asyncio.to_thread(_coletar_personagens, uid)
            if not res and not cp:
                vazios += 1
            if res:
                try:
                    atu = _resumo(res[0], res[1])
                    ant = _estado_ant.get(uid)
                    if ant is not None:
                        for tipo, texto in _eventos(ant, atu):
                            novos_eventos.append({"discord_id": str(uid), "tipo": tipo, "texto": texto[:200]})
                    snaps[uid] = atu
                except Exception:
                    pass
                for tab, dados in (("bot_publico", res[0]), ("bot_privado", res[1])):
                    ok, h = _mudou(tab, str(uid), dados, forcar)
                    if ok:
                        fila[tab].append({"discord_id": str(uid), "dados": dados, "atualizado": agora})
                        marcas.append(((tab, str(uid)), h))
            for x, v in zip(cp, cv):
                ok, h = _mudou("bot_personagens", x["id"], x, forcar)
                if ok:
                    fila["bot_personagens"].append({**x, "atualizado": agora})
                    marcas.append((("bot_personagens", x["id"]), h))
                ok, h = _mudou("bot_personagens_priv", v["id"], v, forcar)
                if ok:
                    fila["bot_personagens_priv"].append(v)
                    marcas.append((("bot_personagens_priv", v["id"]), h))
            okl, hl = _mudou("lista_pj", str(uid), sorted(x["id"] for x in cp), forcar)
            if okl:
                limpar.append((uid, cp))
                marcas.append((("lista_pj", str(uid)), hl))
        if somente is not None and vazios:
            return 0, "o bot ainda não tem nada seu. Use um comando (por exemplo `/saldo`), fale com seu personagem e tente de novo."
        # limpar personagens que sumiram do bot
        s = await _http()
        for uid, cp in limpar:
            ids_ok = ",".join('"' + x["id"].replace("\\", "\\\\").replace('"', '\\"') + '"' for x in cp)
            filtro = f"discord_id=eq.{uid}" + (f"&id=not.in.({quote(ids_ok, safe='')})" if cp else "")
            async with s.delete(f"{url}/rest/v1/bot_personagens?{filtro}", headers=_headers(chave)) as r:
                if r.status >= 300:
                    raise _Falha(_explicar(r.status, await r.text()))
        # ordem importa: a ficha privada depende do personagem
        for tab, conf in (("bot_publico", "discord_id"), ("bot_privado", "discord_id"),
                          ("bot_personagens", "id"), ("bot_personagens_priv", "id")):
            if fila[tab]:
                await _post(url, chave, tab, fila[tab], conf)
        if novos_eventos:
            try:
                s2 = await _http()
                async with s2.post(f"{url}/rest/v1/bot_historico", data=json.dumps(novos_eventos, ensure_ascii=False).encode("utf-8"),
                                   headers=_headers(chave, {"Prefer": "return=minimal"})) as r:
                    if r.status >= 300:
                        corpo = await r.text()
                        if "bot_historico" in corpo and ("does not exist" in corpo or "schema cache" in corpo or r.status == 404):
                            snaps = {}                    # tabela ainda não criada: tenta de novo depois do supabase-jogatina.sql
                            _avisar("histórico: falta rodar o supabase-jogatina.sql no Supabase.")
                        else:
                            raise _Falha(_explicar(r.status, corpo))
            except _Falha:
                raise
        _estado_ant.update(snaps)
        agora_t = time.time()
        for k, h in marcas:
            _hashes[k] = (h, agora_t)
        return sum(len(v) for v in fila.values()), None
    except _Falha as e:
        return 0, str(e)
    except Exception as e:
        return 0, f"erro inesperado: {type(e).__name__}: {e}"


def _avisar(msg):
    """Imprime no console no máximo uma vez a cada 5 minutos por mensagem."""
    if time.time() - _ultimo_erro.get(msg, 0) > 300:
        _ultimo_erro[msg] = time.time()
        print(f"[PONTE] ⚠️ {msg}")


@tasks.loop(seconds=INTERVALO_SEG)
async def _ciclo():
    try:
        n, motivo = await _sincronizar()
        if motivo:
            _avisar(motivo)
        elif n:
            print(f"[PONTE] {n} registro(s) atualizado(s) no site.")
    except Exception as e:
        _avisar(f"ciclo falhou: {e}")


async def _autoteste():
    """Roda uma vez ao ligar e escreve no console se está tudo certo."""
    url, chave = _cfg()
    if not url or not chave:
        print("[PONTE] ❌ Faltam SUPABASE_URL e SUPABASE_SERVICE_KEY no .env — a ponte com o site está desligada.")
        return
    try:
        ids = await _ids_membros(url, chave, True)
        print(f"[PONTE] ✅ Conectado ao Supabase. Membros do site com Discord ID: {len(ids)}.")
        s = await _http()
        for tab in ("bot_publico", "bot_privado", "bot_personagens", "bot_personagens_priv"):
            async with s.get(f"{url}/rest/v1/{tab}?select=*&limit=1", headers=_headers(chave)) as r:
                if r.status >= 300:
                    print(f"[PONTE] ❌ Tabela {tab}: {_explicar(r.status, await r.text())}")
                    return
        print("[PONTE] ✅ Tabelas encontradas. Sincronização ao vivo ligada (confere a cada "
              f"{INTERVALO_SEG}s e só envia o que mudou).")
    except _Falha as e:
        print(f"[PONTE] ❌ {e}")
    except Exception as e:
        print(f"[PONTE] ❌ Não consegui falar com o Supabase: {type(e).__name__}: {e}")


# ----------------------------------------------------------------------------
# Diagnóstico completo (comando /diagnostico_site)
# ----------------------------------------------------------------------------
def _tipo_chave(chave):
    if not chave:
        return False, "ausente"
    if chave.startswith("sb_secret_"):
        return True, "secret (correta)"
    if chave.startswith("sb_publishable_"):
        return False, "é a chave PUBLISHABLE; precisa ser a SECRET"
    if chave.startswith("eyJ"):
        try:
            import base64
            corpo = chave.split(".")[1]
            papel = json.loads(base64.urlsafe_b64decode(corpo + "=" * (-len(corpo) % 4))).get("role")
            return papel == "service_role", f"JWT antigo, papel '{papel}'" + ("" if papel == "service_role" else " (precisa ser service_role)")
        except Exception:
            return False, "JWT ilegível"
    return False, "formato desconhecido (deveria começar com sb_secret_)"


async def _diagnostico():
    """Devolve linhas (ok, texto) dizendo, passo a passo, o que funciona e o que não."""
    L = []
    add = lambda ok, t: L.append((ok, t))
    url, chave = _cfg()
    ok_url = url.startswith("https://") and ".supabase.co" in url
    add(ok_url, f"SUPABASE_URL: {url or 'ausente'}" + ("" if ok_url else "  ← deve ser https://SEU-PROJETO.supabase.co"))
    if not url or not chave:
        add(False, _situacao_env())
    ok_k, desc = _tipo_chave(chave)
    add(ok_k, f"SUPABASE_SERVICE_KEY: {desc}")
    if chave:
        add(None, f"Chave que o bot está usando: {_digital(chave)} — compare com a do Supabase (Settings → API Keys → Secret keys).")
    if not (ok_url and ok_k):
        add(False, "Corrija o .env, envie de novo para o bot (Discloud) e reinicie.")
        return L
    try:
        s = await _http()
        async with s.get(f"{url}/rest/v1/profiles?select=id,nome,aprovado,discord_id&order=criado", headers=_headers(chave)) as r:
            txt = await r.text()
            if r.status >= 300:
                add(False, "Ler perfis do site: " + _explicar(r.status, txt))
                if r.status in (401, 403):
                    try:
                        async with s.get(f"{url}/auth/v1/admin/users?per_page=1", headers=_headers(chave)) as r2:
                            t2 = " ".join((await r2.text()).split())[:160]
                            if r2.status < 300:
                                add(True, "Teste 2: a chave É válida (o painel de usuários aceitou) — o problema é permissão na tabela profiles.")
                            else:
                                add(False, f"Teste 2: a chave NÃO é aceita nem pelo painel de usuários (HTTP {r2.status}: {t2}). Troque pela secret atual.")
                    except Exception as e2:
                        add(False, f"Teste 2 falhou: {type(e2).__name__}: {e2}")
                return L
            perfis = json.loads(txt)
        add(True, f"Site acessível: {len(perfis)} perfil(is), {sum(1 for p in perfis if p.get('aprovado'))} aprovado(s).")
        for tab in ("bot_publico", "bot_privado", "bot_personagens", "bot_personagens_priv", "bot_pedidos", "bot_livro", "loja_itens", "contrato_aceites"):
            async with s.get(f"{url}/rest/v1/{tab}?select=*&limit=1", headers=_headers(chave)) as r:
                if r.status >= 300:
                    add(False, f"Tabela {tab}: " + _explicar(r.status, await r.text()))
        for tab, rotulo, dica in (("loja_itens", "Itens à venda na Loja do site", "o bot publica sozinho ao ligar; se for 0, veja o console por '[ECONOMIA]'"),
                                  ("bot_catalogo", "Catálogo de itens enviado pelo bot", "o bot envia ao ligar"),
                                  ("bot_grimorio", "Habilidades do Grimório no site", "rode o supabase-grimorio.sql e reinicie o bot")):
            async with s.get(f"{url}/rest/v1/{tab}?select=nome&limit=1000", headers=_headers(chave)) as r:
                if r.status >= 300:
                    add(False, f"{rotulo}: " + _explicar(r.status, await r.text()))
                else:
                    n = len(await r.json())
                    add(n > 0, f"{rotulo}: {n}" + ("" if n else f"  ← {dica}"))
        try:
            n_users = await asyncio.to_thread(usuarios.count_documents, {})
            add(n_users > 0, f"MongoDB do bot: {n_users} jogador(es) na coleção 'usuarios'.")
        except Exception as e:
            add(False, f"MongoDB: {type(e).__name__}: {e}")
        async with s.get(f"{url}/rest/v1/bot_publico?select=discord_id,atualizado", headers=_headers(chave)) as r:
            no_site = {x["discord_id"]: x.get("atualizado") for x in (await r.json())} if r.status < 300 else {}
        for p in perfis:
            if not p.get("aprovado"):
                add(None, f"{p['nome']}: aguardando aprovação do Mestre no site.")
                continue
            did = str(p.get("discord_id") or "")
            if not did.isdigit():
                add(False, f"{p['nome']}: perfil SEM ID do Discord (rode o supabase-bot.sql; depois a pessoa sai e entra no site).")
                continue
            tem = await asyncio.to_thread(lambda: usuarios.find_one({"discord_id": int(did)}, {"_id": 1}) is not None)
            if not tem:
                add(False, f"{p['nome']} (ID {did}): o bot ainda não tem conta dessa pessoa. Ela precisa usar um comando do bot.")
            elif did not in no_site:
                add(False, f"{p['nome']} (ID {did}): tem conta no bot, mas os dados ainda não chegaram ao site. Use /sincronizar.")
            else:
                add(True, f"{p['nome']} (ID {did}): sincronizado ({no_site[did]}).")
    except Exception as e:
        add(False, f"Falha ao falar com o Supabase: {type(e).__name__}: {e}")
    return L


# ----------------------------------------------------------------------------
# Instalação (um bloco no main.py)
# ----------------------------------------------------------------------------
BOT = None


def instalar(bot, globais=None):
    global BOT
    BOT = bot
    _g.update(globais or {})

    async def _pronto():
        if not _ciclo.is_running():
            await _autoteste()
            _ciclo.start()
            try:
                import ponte_economia
                await ponte_economia.autoteste()
            except Exception as e:
                print(f"[ECONOMIA] ⚠️ módulo de compras/contratos não carregou: {type(e).__name__}: {e}")
    bot.add_listener(_pronto, "on_ready")

    async def _guardar_cargos(interaction):
        try:
            u = interaction.user
            if getattr(u, "roles", None):
                _cargos_cache[u.id] = (time.time(), {r.name.strip().lower() for r in u.roles})
        except Exception:
            pass
    bot.add_listener(_guardar_cargos, "on_interaction")

    try:
        import rank_sistema
        rank_sistema.instalar(bot)
    except Exception as e:
        print(f"[RANK] ⚠️ comandos de rank não carregaram: {type(e).__name__}: {e}")

    @bot.tree.command(name="sincronizar", description="Atualiza agora os seus dados no site Verden.")
    async def sincronizar(interaction: discord.Interaction):
        agora = time.time()
        if agora - _ultimo_manual.get(interaction.user.id, 0) < 20:
            await interaction.response.send_message("⏳ Espere alguns segundos entre uma atualização e outra.", ephemeral=True)
            return
        _ultimo_manual[interaction.user.id] = agora
        await interaction.response.defer(ephemeral=True)
        n, motivo = await _sincronizar(interaction.user.id, forcar=True)
        if motivo:
            await interaction.followup.send(f"⚠️ Não consegui atualizar: {motivo}", ephemeral=True)
        else:
            await interaction.followup.send(
                "✅ Seus dados foram enviados ao site. Se a página estiver aberta, ela atualiza sozinha.", ephemeral=True)

    @bot.tree.command(name="diagnostico_site", description="(Administrador) Mostra passo a passo o que falta para o site e o bot conversarem.")
    @app_commands.default_permissions(administrator=True)
    async def diagnostico_site(interaction: discord.Interaction):
        perms = getattr(interaction.user, "guild_permissions", None)
        if not (perms and perms.administrator):
            await interaction.response.send_message("Só administradores podem usar este comando.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        linhas = await _diagnostico()
        icone = {True: "✅", False: "❌", None: "⏳"}
        texto = "**Diagnóstico da ponte com o site**\n" + "\n".join(f"{icone[ok]} {t}" for ok, t in linhas)
        if all(ok is not False for ok, _ in linhas):
            texto += "\n\nTudo certo do lado do bot. Se o site ainda não mostra seus dados, abra **Meu jogador** no site: ele tem um painel com o mesmo tipo de conferência."
        await interaction.followup.send(texto[:1950], ephemeral=True)

    @bot.tree.command(name="site", description="Mostra o link do site Verden.")
    async def site(interaction: discord.Interaction):
        link = os.getenv("SITE_URL") or SITE_URL_PADRAO
        await interaction.response.send_message(f"🌐 **Verden** — {link}", ephemeral=True)
