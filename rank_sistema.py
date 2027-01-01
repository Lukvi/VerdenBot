# rank_sistema.py
"""
Virtudes e Ranks (Livro do Jogador). As virtudes são POR PERSONAGEM; os pontos livres (nível/história) são do JOGADOR
e ele os gasta no personagem que quiser.

  /rank [jogador] [personagem]            -> mostra as 7 virtudes, o Rank e quanto falta para o próximo
  /aplicarrank atributo pontos [personagem] -> o jogador gasta pontos num dos seus personagens
  /pontosrank jogador quantidade          -> (Administrador) dá pontos de virtude ao jogador
  /editarrank jogador [personagem] [virtude] [valor] [livres] -> (Administrador) corrige (permite nível 10)
  /resetarrank jogador [personagem]       -> (Administrador) zera as virtudes do personagem

Onde fica cada coisa:
  - virtudes do personagem: tabela `personagem_virtudes` do Supabase (o site lê direto; só o bot escreve)
  - pontos livres do jogador: coleção `ranks` do Mongo (_id = id do Discord)
"""
import asyncio

import discord
from discord import app_commands

from database import bancodedados
ATRIBUTOS = [
    ("energia", "Controle Energético", "🌀"), ("forca", "Força Bruta", "💪"), ("tecnica", "Técnica de Combate", "⚔️"),
    ("estamina", "Estamina Física", "🫀"), ("destreza", "Destreza", "🏃"), ("elemento", "Manipulação de Elemento", "🔥"),
    ("mental", "Resistência Mental", "🧠"),
]
CHAVES = [a[0] for a in ATRIBUTOS]
NOME = {a[0]: a[1] for a in ATRIBUTOS}
EMOJI = {a[0]: a[2] for a in ATRIBUTOS}
PONTOS_INICIAIS = 7       # no início as 7 virtudes estão em 0 e o jogador distribui 7 pontos
MAX_INICIAL = 4           # sem passar de 4 em nenhuma na distribuição inicial
MAX_JOGADOR = 9
MAX_MESTRE = 10           # transcendência: só o narrador libera
SOMA_MAX = 70
LIVRES_MAX = 200

# (rank, soma mínima, mínimo em TODAS, mínimo "alto", quantas no mínimo alto), do mais alto ao mais baixo
RANKS = [
    ("SS", 64, 9, 9, 7), ("S", 56, 5, 8, 4), ("A", 46, 5, 7, 3), ("B", 35, 5, 0, 0),
    ("C", 23, 0, 0, 0), ("D", 17, 0, 0, 0), ("E", 12, 0, 0, 0), ("F", 0, 0, 0, 0),
]
ORDEM = ["F", "E", "D", "C", "B", "A", "S", "SS"]
REQ = {"B": "5 em todas", "A": "5 em todas e 7 em três", "S": "5 em todas e 8 em quatro", "SS": "9 em todas"}


def _col():
    return bancodedados["ranks"]


def _nivel_discord(uid):
    try:
        from database import usuarios
        u = usuarios.find_one({"discord_id": int(uid)}) or {}
        return max(1, int(u.get("nivel", u.get("level", 1)) or 1))
    except Exception:
        return 1


def calcular_rank(atributos):
    vals = [int(atributos.get(k, 0)) for k in CHAVES]
    total = sum(vals)
    for nome, soma, base, alto, qtd in RANKS:
        if total < soma:
            continue
        if base and min(vals) < base:
            continue
        if alto and sum(1 for v in vals if v >= alto) < qtd:
            continue
        return nome, total
    return "F", total


def proximo_rank(atributos):
    """O que falta para o próximo Rank (ou None se já está no topo)."""
    atual, total = calcular_rank(atributos)
    i = ORDEM.index(atual)
    if i == len(ORDEM) - 1:
        return None
    nome = ORDEM[i + 1]
    _, soma, base, alto, qtd = next(r for r in RANKS if r[0] == nome)
    vals = sorted((int(atributos.get(k, 0)) for k in CHAVES), reverse=True)
    alvo = [max(alto, base) if n < qtd else base for n in range(len(vals))]
    falta = max(max(0, soma - total), sum(max(0, t - v) for t, v in zip(alvo, vals)))
    req = f" (mínimos: {REQ[nome]})" if nome in REQ else ""
    return {"rank": nome, "texto": f"{falta} ponto(s){req}", "falta": falta}


# ------------------------------------------------------------ Pontos livres do JOGADOR (Mongo)
def _pool_normal(doc, uid):
    d = {"livres": 0, "niveis": max(0, _nivel_discord(uid) - 1), "v": 0, "feitos": []}
    if doc:
        for campo in ("livres", "niveis"):
            try:
                d[campo] = max(0, int(doc.get(campo, d[campo])))
            except (TypeError, ValueError):
                pass
        d["v"] = int(doc.get("v", 0) or 0)
        d["feitos"] = list(doc.get("feitos") or [])
    return d


def carregar_pool(uid):
    """Cada nível novo no Discord vira 1 ponto livre (só os níveis ganhos depois que a ficha de pontos foi criada)."""
    doc = _col().find_one({"_id": str(uid)})
    d = _pool_normal(doc, uid)
    if not doc:
        try:
            _col().insert_one({"_id": str(uid), **d})
        except Exception:
            pass
        return d
    ganho = (_nivel_discord(uid) - 1) - d["niveis"]
    if ganho > 0:
        d["livres"] = min(LIVRES_MAX, d["livres"] + ganho)
        d["niveis"] += ganho
    return d


def _salvar_pool(uid, antigo, livres, niveis, ref=None):
    """Grava só se ninguém mexeu no meio (controle otimista pela versão `v`)."""
    feitos = (antigo["feitos"] + ([ref] if ref else []))[-40:]
    campos = {"livres": livres, "niveis": niveis, "v": antigo["v"] + 1, "feitos": feitos}
    filtro = {"_id": str(uid), "v": antigo["v"]} if antigo["v"] else {"_id": str(uid), "v": {"$in": [0, None]}}
    if not _col().update_one(filtro, {"$set": campos}, upsert=False).matched_count:
        raise ValueError("Os pontos mudaram ao mesmo tempo. Tente de novo.")


def pool_ajustar(uid, delta, ref=None):
    """Soma (ou tira) pontos livres do jogador. Nunca fica negativo."""
    d = carregar_pool(uid)
    if ref and ref in d["feitos"]:
        raise ValueError("Este pedido já tinha sido processado.")
    novo = d["livres"] + int(delta)
    if novo < 0:
        raise ValueError("Pontos livres insuficientes.")
    _salvar_pool(uid, d, min(LIVRES_MAX, novo), d["niveis"], ref)
    return min(LIVRES_MAX, novo)


def pool_definir(uid, livres, ref=None):
    d = carregar_pool(uid)
    if ref and ref in d["feitos"]:
        raise ValueError("Este pedido já tinha sido processado.")
    livres = int(livres)
    if not 0 <= livres <= LIVRES_MAX:
        raise ValueError("Pontos livres inválidos.")
    _salvar_pool(uid, d, livres, d["niveis"], ref)
    return livres


def resumo_pool(uid):
    return {"livres": carregar_pool(uid)["livres"]}


# ------------------------------------------------------------ Virtudes do PERSONAGEM (Supabase)
def _norm_pers(row):
    d = {"atributos": {k: 0 for k in CHAVES}, "iniciais": PONTOS_INICIAIS, "gastos_livres": 0, "v": 0, "feitos": [], "existe": False}
    if row:
        d["existe"] = True
        for k in CHAVES:
            try:
                d["atributos"][k] = max(0, min(MAX_MESTRE, int((row.get("atributos") or {}).get(k, 0))))
            except (TypeError, ValueError):
                pass
        for campo in ("iniciais", "gastos_livres", "v"):
            try:
                d[campo] = max(0, int(row.get(campo, d[campo])))
            except (TypeError, ValueError):
                pass
        d["feitos"] = list(row.get("feitos") or [])
    return d


async def ler_pers(pid):
    from ponte_economia import _um, _q
    return _norm_pers(await _um("personagem_virtudes", f"personagem_id=eq.{_q(pid)}"))


async def _gravar_pers(pid, antigo, novo, ref=None):
    """Grava só se ninguém mexeu no meio (versão `v`). Cria a linha na primeira vez."""
    from ponte_economia import _rest, _q
    feitos = (antigo["feitos"] + ([ref] if ref else []))[-40:]
    campos = {"atributos": novo["atributos"], "iniciais": novo["iniciais"], "gastos_livres": novo["gastos_livres"],
              "v": antigo["v"] + 1, "feitos": feitos}
    if antigo["existe"]:
        r = await _rest("PATCH", f"personagem_virtudes?personagem_id=eq.{_q(pid)}&v=eq.{antigo['v']}", campos, {"Prefer": "return=representation"})
    else:
        r = await _rest("POST", "personagem_virtudes?on_conflict=personagem_id", dict(campos, personagem_id=pid),
                        {"Prefer": "resolution=ignore-duplicates,return=representation"})
    if not r:
        raise ValueError("A ficha mudou ao mesmo tempo. Tente de novo.")


def _ja_feito(d, ref):
    if ref and ref in d["feitos"]:
        raise ValueError("Este pedido já tinha sido processado.")


def _copia(d):
    return {"atributos": dict(d["atributos"]), "iniciais": d["iniciais"], "gastos_livres": d["gastos_livres"]}


async def resumo(pid, uid):
    c = await ler_pers(pid)
    rk, total = calcular_rank(c["atributos"])
    return {"atributos": c["atributos"], "iniciais": c["iniciais"], "livres": (await asyncio.to_thread(carregar_pool, uid))["livres"], "total": total, "rank": rk}


async def aplicar(pid, uid, lote, ref=None):
    """Jogador gasta pontos no personagem. Primeiro os 7 iniciais (máx. 4 por virtude); depois os livres do jogador (máx. 9). Tudo ou nada."""
    c = await ler_pers(pid)
    _ja_feito(c, ref)
    lote = {k: int(v) for k, v in (lote or {}).items() if int(v or 0) != 0}
    if not lote or any(k not in CHAVES for k in lote):
        raise ValueError("Escolha uma virtude e quantos pontos aplicar.")
    if any(v < 0 for v in lote.values()):
        raise ValueError("Depois do início, pontos não podem ser retirados. Só o narrador pode remover ou resetar.")
    gasto = sum(lote.values())
    novo = _copia(c)
    usa_pool = c["iniciais"] <= 0
    if not usa_pool:
        if gasto > c["iniciais"]:
            raise ValueError(f"Gaste primeiro os {c['iniciais']} ponto(s) iniciais deste personagem (você tentou aplicar {gasto}).")
        limite, novo["iniciais"] = MAX_INICIAL, c["iniciais"] - gasto
    else:
        livres = (await asyncio.to_thread(carregar_pool, uid))["livres"]
        if gasto > livres:
            raise ValueError(f"Você só tem {livres} ponto(s) livre(s).")
        limite, novo["gastos_livres"] = MAX_JOGADOR, c["gastos_livres"] + gasto
    for k, v in lote.items():
        novo["atributos"][k] += v
        if novo["atributos"][k] > limite:
            raise ValueError(f"{NOME[k]} passaria de {limite}." + (" Na distribuição inicial o limite é 4." if limite == MAX_INICIAL else " O nível 10 (transcendência) só o narrador libera."))
    if sum(novo["atributos"].values()) > SOMA_MAX:
        raise ValueError(f"A soma das virtudes não pode passar de {SOMA_MAX}.")
    antes = calcular_rank(c["atributos"])[0]
    if usa_pool:
        await asyncio.to_thread(pool_ajustar, uid, -gasto, ref)
    try:
        await _gravar_pers(pid, c, novo, ref)
    except Exception:
        if usa_pool:
            try:
                await asyncio.to_thread(pool_ajustar, uid, gasto, None)
            except Exception:
                pass
        raise
    depois, total = calcular_rank(novo["atributos"])
    sobra = (await asyncio.to_thread(carregar_pool, uid))["livres"]
    return (f"{gasto} ponto(s) aplicado(s). Soma {total}/{SOMA_MAX} · Rank {depois}" + (f" (era {antes}!)" if depois != antes else "")
            + f" · iniciais: {novo['iniciais']} · livres: {sobra}. Avise o narrador.")


async def dar_pontos(uid, qtd, ref=None):
    qtd = int(qtd)
    if qtd < 1 or qtd > LIVRES_MAX:
        raise ValueError("Quantidade inválida.")
    novo = await asyncio.to_thread(pool_ajustar, uid, qtd, ref)
    return f"+{qtd} ponto(s) de virtude (livres: {novo})."


async def editar(pid, uid, atributos=None, livres=None, ref=None):
    """Narrador corrige as virtudes do personagem (aceita nível 10) e/ou os pontos livres do jogador."""
    c = await ler_pers(pid)
    _ja_feito(c, ref)
    novo = _copia(c)
    for k, v in (atributos or {}).items():
        if k not in CHAVES:
            raise ValueError("Virtude desconhecida.")
        v = int(v)
        if not 0 <= v <= MAX_MESTRE:
            raise ValueError(f"{NOME[k]}: use um valor de 0 a {MAX_MESTRE}.")
        novo["atributos"][k] = v
    if livres is not None and not 0 <= int(livres) <= LIVRES_MAX:
        raise ValueError("Pontos livres inválidos.")
    if sum(novo["atributos"].values()) > SOMA_MAX:
        raise ValueError(f"A soma das virtudes não pode passar de {SOMA_MAX}.")
    if atributos:
        await _gravar_pers(pid, c, novo, ref)
    if livres is not None:
        await asyncio.to_thread(pool_definir, uid, livres, None if atributos else ref)
    rk, total = calcular_rank(novo["atributos"])
    return f"Virtudes atualizadas: soma {total}/{SOMA_MAX} · Rank {rk}" + (f" · livres do jogador: {int(livres)}." if livres is not None else ".")


async def resetar(pid, uid, ref=None):
    """Narrador zera as virtudes do personagem: voltam os 7 pontos iniciais e os pontos livres gastos nele."""
    c = await ler_pers(pid)
    _ja_feito(c, ref)
    devolver = c["gastos_livres"]
    if devolver:
        await asyncio.to_thread(pool_ajustar, uid, devolver, ref)
    novo = {"atributos": {k: 0 for k in CHAVES}, "iniciais": PONTOS_INICIAIS, "gastos_livres": 0}
    try:
        await _gravar_pers(pid, c, novo, None if devolver else ref)
    except Exception:
        if devolver:
            try:
                await asyncio.to_thread(pool_ajustar, uid, -devolver, None)
            except Exception:
                pass
        raise
    return f"Virtudes resetadas: {PONTOS_INICIAIS} pontos iniciais e {devolver} livre(s) devolvidos."


# ------------------------------------------------------------ Quem é o personagem (Discord)
async def achar_personagem(discord_id, nome=None):
    """Descobre o personagem do site de um jogador do Discord. Sem nome: só vale se ele tiver um único personagem."""
    from ponte_economia import _um, _rest, _q
    p = await _um("profiles", f"discord_id=eq.{_q(discord_id)}", "id,nome,aprovado")
    if not p or not p.get("aprovado"):
        raise ValueError("Esse jogador não tem perfil aprovado no site.")
    lista = await _rest("GET", f"personagens?select=id,nome&dono_id=eq.{_q(p['id'])}&order=criado.asc") or []
    if not lista:
        raise ValueError("Esse jogador ainda não tem personagem registrado no site.")
    if nome:
        n = nome.strip().lower()
        achados = [x for x in lista if x["nome"].lower() == n] or [x for x in lista if n in x["nome"].lower()]
        if not achados:
            raise ValueError("Não achei esse personagem. Os registrados são: " + ", ".join(x["nome"] for x in lista) + ".")
        if len(achados) > 1:
            raise ValueError("Mais de um personagem combina: " + ", ".join(x["nome"] for x in achados) + ". Escreva o nome completo.")
        return achados[0]
    if len(lista) > 1:
        raise ValueError("Você tem mais de um personagem. Informe qual: " + ", ".join(x["nome"] for x in lista) + ".")
    return lista[0]


# ------------------------------------------------------------ Discord
def _embed(pers_nome, r):
    barras = []
    for k in CHAVES:
        v = r["atributos"][k]
        barras.append(f"{EMOJI[k]} **{NOME[k]}** `{'▰' * v}{'▱' * (10 - v)}` {v}")
    e = discord.Embed(title=f"Rank {r['rank']} — {pers_nome}", description="\n".join(barras), color=0x8A2323)
    e.add_field(name="Soma", value=f"{r['total']}/{SOMA_MAX}")
    e.add_field(name="Pontos iniciais", value=str(r["iniciais"]))
    e.add_field(name="Pontos livres do jogador", value=str(r["livres"]))
    prox = proximo_rank(r["atributos"])
    e.add_field(name="Próximo Rank", value=(f"**{prox['rank']}**: faltam {prox['texto']}." if prox else "Está no topo."), inline=False)
    if r["livres"] or r["iniciais"]:
        e.set_footer(text="Use /aplicarrank para gastar pontos e avise o narrador.")
    return e


def _admin(interaction):
    p = getattr(interaction.user, "guild_permissions", None)
    return bool(p and p.administrator)


def instalar(bot):
    escolhas = [app_commands.Choice(name=n, value=k) for k, n, _ in ATRIBUTOS]

    async def _erro(interaction, e):
        msg = f"❌ {e}" if isinstance(e, ValueError) else "❌ Não consegui falar com o site agora. Tente de novo em instantes."
        if interaction.response.is_done():
            return await interaction.followup.send(msg, ephemeral=True)
        await interaction.response.send_message(msg, ephemeral=True)

    @bot.tree.command(name="rank", description="Mostra as 7 virtudes e o Rank de um personagem.")
    @app_commands.describe(jogador="De quem ver (padrão: você)", personagem="Nome do personagem (se tiver mais de um)")
    async def rank(interaction: discord.Interaction, jogador: discord.Member = None, personagem: str = None):
        await interaction.response.defer()
        alvo = jogador or interaction.user
        try:
            p = await achar_personagem(alvo.id, personagem)
            await interaction.followup.send(embed=_embed(p["nome"], await resumo(p["id"], alvo.id)))
        except Exception as e:
            await _erro(interaction, e)

    @bot.tree.command(name="aplicarrank", description="Gasta pontos de virtude num personagem seu (7 iniciais, máx. 4 por virtude).")
    @app_commands.describe(atributo="Qual virtude subir", pontos="Quantos pontos aplicar", personagem="Nome do personagem (se tiver mais de um)")
    @app_commands.choices(atributo=escolhas)
    async def aplicarrank(interaction: discord.Interaction, atributo: app_commands.Choice[str], pontos: app_commands.Range[int, 1, 9], personagem: str = None):
        await interaction.response.defer()
        try:
            p = await achar_personagem(interaction.user.id, personagem)
            msg = await aplicar(p["id"], interaction.user.id, {atributo.value: pontos})
            await interaction.followup.send(f"✅ {p['nome']} · {NOME[atributo.value]}: {msg}", embed=_embed(p["nome"], await resumo(p["id"], interaction.user.id)))
        except Exception as e:
            await _erro(interaction, e)

    @bot.tree.command(name="pontosrank", description="(Administrador) Dá pontos de virtude a um jogador.")
    @app_commands.default_permissions(administrator=True)
    async def pontosrank(interaction: discord.Interaction, jogador: discord.Member, quantidade: app_commands.Range[int, 1, 200]):
        if not _admin(interaction):
            return await interaction.response.send_message("❌ Só administradores.", ephemeral=True)
        await interaction.response.defer()
        try:
            msg = await dar_pontos(jogador.id, quantidade)
            await interaction.followup.send(f"✅ {jogador.mention}: {msg}")
        except Exception as e:
            await _erro(interaction, e)

    @bot.tree.command(name="editarrank", description="(Administrador) Corrige virtudes de um personagem ou pontos livres do jogador.")
    @app_commands.default_permissions(administrator=True)
    @app_commands.describe(personagem="Nome do personagem (se o jogador tiver mais de um)", atributo="Virtude a mudar (opcional)",
                           valor="Novo valor de 0 a 10", livres="Novo total de pontos livres do jogador (opcional)")
    @app_commands.choices(atributo=escolhas)
    async def editarrank(interaction: discord.Interaction, jogador: discord.Member, personagem: str = None, atributo: app_commands.Choice[str] = None,
                         valor: app_commands.Range[int, 0, 10] = None, livres: app_commands.Range[int, 0, 200] = None):
        if not _admin(interaction):
            return await interaction.response.send_message("❌ Só administradores.", ephemeral=True)
        if (atributo is None) != (valor is None) or (atributo is None and livres is None):
            return await interaction.response.send_message("❌ Informe virtude e valor juntos, e/ou os pontos livres.", ephemeral=True)
        await interaction.response.defer()
        try:
            p = await achar_personagem(jogador.id, personagem)
            msg = await editar(p["id"], jogador.id, {atributo.value: valor} if atributo else None, livres)
            await interaction.followup.send(f"✅ {jogador.mention} · {p['nome']}: {msg}")
        except Exception as e:
            await _erro(interaction, e)

    @bot.tree.command(name="resetarrank", description="(Administrador) Zera as virtudes de um personagem e devolve os pontos.")
    @app_commands.default_permissions(administrator=True)
    @app_commands.describe(personagem="Nome do personagem (se o jogador tiver mais de um)")
    async def resetarrank(interaction: discord.Interaction, jogador: discord.Member, personagem: str = None):
        if not _admin(interaction):
            return await interaction.response.send_message("❌ Só administradores.", ephemeral=True)
        await interaction.response.defer()
        try:
            p = await achar_personagem(jogador.id, personagem)
            msg = await resetar(p["id"], jogador.id)
            await interaction.followup.send(f"✅ {jogador.mention} · {p['nome']}: {msg}")
        except Exception as e:
            await _erro(interaction, e)
