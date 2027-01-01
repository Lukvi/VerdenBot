# ponte_economia.py — o site pede, o bot confere e executa (Mønters, XP e itens).
#
# Este módulo é carregado sozinho pelo ponte_site.py. Ele faz três coisas:
#
#   1. COMPRAS na Loja do site: o jogador escolhe item e quantidade, o bot confere preço, estoque e
#      saldo, desconta os Mønters e põe os itens no inventário. O bot também envia ao site o catálogo
#      de itens dele, para o Mestre escolher o que vender sem digitar nada.
#   2. PAGAMENTO DE CONTRATOS e desafios: só quando o Mestre clica em "Pagar" no site, o bot
#      deposita Mønters e XP (uma única vez por pessoa e por contrato).
#   2b. GRIMÓRIO: o bot envia ao site as habilidades (categoria, preço, descrição) e executa a compra
#      de habilidade pedida pelo site (mesma regra do /lojagrimorio: debita, grava no grimório, paga o dono).
#   2c. FORJA DO MESTRE: criar armas, armaduras, curas, itens e magias pelo site (só Mestre), entregar itens
#      a jogadores, guildas para a página da guilda e avisos do Mestre publicados no Discord.
#   3. SELOS: cada selo que alguém recebe num post público rende Mønters ao autor
#      (padrão 5, no máximo 100 por dia). Selos que já existiam ao ligar o recurso não pagam.
#
# SEGURANÇA
#   * O bot nunca confia no preço ou na recompensa que vem no pedido: relê tudo no Supabase.
#   * Só paga contrato se o pedido veio de um perfil que é Mestre aprovado no site.
#   * Toda operação é "reservada" no livro-razão (tabela bot_livro, chave única) ANTES de mexer no
#     MongoDB. Se o bot reiniciar ou o pedido repetir, a chave já existe e nada é pago de novo.
#   * Cada Mønter/XP movido fica registrado e aparece no "Extrato" do jogador no site.
#
# Variáveis opcionais do .env:
#   ECONOMIA_SITE=0        desliga tudo isto (compras, pagamentos e selos)
#   SELO_MONTERS=5         Mønters por selo recebido
#   SELO_LIMITE_DIA=100    máximo de Mønters por autor por dia vindos de selos
#   PAGAMENTO_MAXIMO=100000  teto de segurança para um único pagamento
#   CANAL_AVISOS_SITE=ID     canal do Discord onde saem os avisos que o Mestre manda pelo site

import asyncio
import json
import os
import time
from datetime import datetime, timezone
from urllib.parse import quote

from discord.ext import tasks

import level_system
import ponte_site as _p
from database import bancodedados, usuarios, vida
from database import itens as itens_economia

SELO_MONTERS = int(os.getenv("SELO_MONTERS", "5") or 5)
SELO_LIMITE_DIA = int(os.getenv("SELO_LIMITE_DIA", "100") or 100)
PAGAMENTO_MAXIMO = int(os.getenv("PAGAMENTO_MAXIMO", "100000") or 100000)

_em_curso = set()       # pedidos que este bot está processando agora


def _ligado():
    return os.getenv("ECONOMIA_SITE", "1").strip() not in ("0", "false", "nao", "não")


class _Recusa(Exception):
    """Pedido recusado por um motivo que o jogador pode ler."""


async def _rest(metodo, caminho, corpo=None, extra=None):
    url, chave = _p._cfg()
    s = await _p._http()
    dados = None if corpo is None else json.dumps(corpo, default=str, ensure_ascii=False).encode("utf-8")
    async with s.request(metodo, f"{url}/rest/v1/{caminho}", data=dados, headers=_p._headers(chave, extra)) as r:
        texto = await r.text()
        if r.status >= 300:
            raise _p._Falha(_p._explicar(r.status, texto))
        return json.loads(texto) if texto else None


def _q(v):
    return quote(str(v), safe="")


async def _reservar(chave, discord_id, tipo, monters, xp, descricao):
    """Reserva a operação no livro-razão. Devolve False se ela já existia (então não se repete)."""
    r = await _rest("POST", "bot_livro?on_conflict=chave", {
        "chave": chave, "discord_id": str(discord_id), "tipo": tipo, "monters": int(monters), "xp": int(xp),
        "descricao": str(descricao)[:140]}, {"Prefer": "resolution=ignore-duplicates,return=representation"})
    return bool(r)


async def _desfazer_reserva(chave):
    try:
        await _rest("DELETE", f"bot_livro?chave=eq.{_q(chave)}")
    except Exception as e:
        _p._avisar(f"não consegui desfazer a reserva {chave}: {e}")


async def _um(tabela, filtro, campos="*"):
    r = await _rest("GET", f"{tabela}?select={campos}&{filtro}&limit=1")
    return r[0] if r else None


# ----------------------------------------------------------------------------
# Escritas no MongoDB (as únicas do site no banco do bot)
# ----------------------------------------------------------------------------
def _debitar(uid, valor):
    r = usuarios.update_one({"discord_id": uid, "monters": {"$gte": valor}}, {"$inc": {"monters": -valor}})
    return r.matched_count > 0


def _creditar(uid, valor):
    r = usuarios.update_one({"discord_id": uid}, {"$inc": {"monters": valor}})
    return r.matched_count > 0


def _tem_conta(uid):
    return usuarios.find_one({"discord_id": uid}, {"_id": 1}) is not None


def _dar_item(uid, nome, qtd=1):
    col = bancodedados["inventarios"]
    doc = col.find_one({"discord_id": uid})
    if doc and isinstance(doc.get("itens"), dict) and "." not in nome and not nome.startswith("$"):
        col.update_one({"discord_id": uid}, {"$inc": {f"itens.{nome}": qtd}})
    else:
        col.update_one({"discord_id": uid}, {"$push": {"itens": {"$each": [nome] * qtd}}}, upsert=True)


PACOTES = {"Flechas": 20, "Virotes": 20, "Balas": 20}   # 1 compra = 20 unidades; sem revenda


def _corrigir_catalogo():
    """Alinha itens já gravados no banco com o Livro do Jogador (só mexe no que ainda tem o texto antigo)."""
    col = bancodedados["itens"]
    n = 0
    novos = {"Espada Longa": "💥 Dano: 1d14", "Adaga": "💥 Dano: 1d8", "Escudo": "🛡️ Se o bloqueio falhar, reduz 1d10 do dano"}
    for nome, desc in novos.items():
        r = col.update_many({"nome": nome, "editado": {"$ne": True}, "forja": {"$ne": True}, "descricao": {"$regex": "acertos"}}, {"$set": {"descricao": desc}})
        n += r.modified_count
    r = col.update_many({"editado": {"$ne": True}, "forja": {"$ne": True}, "descricao": "💥 Dano: 2 acertos certeiros"},
                        {"$set": {"descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador."}})
    n += r.modified_count
    r = col.update_many({"nome": "Poção de Cura Média", "editado": {"$ne": True}, "forja": {"$ne": True}}, {"$set": {"preco": 15, "descricao": "❤️ Recupera 20 de HP imediatamente"}})
    n += r.modified_count
    for nome, v in (("Armadura Pesada", 30), ("Túnica", 10), ("Traje de Sereia", 10), ("Vestido", 10)):
        r = col.update_many({"nome": nome, "editado": {"$ne": True}, "forja": {"$ne": True}, "descricao": {"$regex": "Vida extra"}},
                            {"$set": {"descricao": f"❤️ Vida extra: +{v} pontos (parte de conjunto)"}})
        n += r.modified_count
    for nome, emoji in (("Flechas", "🏹"), ("Virotes", "🏹"), ("Balas", "🔫")):
        if not col.find_one({"nome": nome}):
            col.insert_one({"nome": nome, "descricao": f"{emoji} Munição: 1 compra = 20 unidades (5 Mønters). Gasta 1 por disparo.", "preco": 5})
            n += 1
    return n


def _preco_item(nome):
    """Preço do item no banco do bot (o mesmo que o /vender usa)."""
    if nome in PACOTES:
        return None
    for col in (bancodedados["itens"], itens_economia):
        d = col.find_one({"nome": nome})
        if d and d.get("preco"):
            return int(d["preco"])
    return None


def _tirar_item(uid, nome, qtd):
    """Tira exatamente `qtd` cópias. False se a pessoa não tem (ou se o inventário mudou no meio)."""
    col = bancodedados["inventarios"]
    doc = col.find_one({"discord_id": uid}) or {}
    inv = doc.get("itens", [])
    if isinstance(inv, dict):
        if "." in nome or nome.startswith("$"):
            return False
        return col.update_one({"discord_id": uid, f"itens.{nome}": {"$gte": qtd}}, {"$inc": {f"itens.{nome}": -qtd}}).matched_count > 0
    if list(inv).count(nome) < qtd:
        return False
    novo, resta = [], qtd
    for x in inv:
        if x == nome and resta > 0:
            resta -= 1
            continue
        novo.append(x)
    return col.update_one({"discord_id": uid, "itens": inv}, {"$set": {"itens": novo}}).matched_count > 0


def _tem_magia(uid, nome):
    import database
    return nome.strip().lower() in {str(d.get("habilidade", "")).strip().lower() for d in database.inventarios_magia.find({"discord_id": uid})}


def _dar_magia(uid, nome):
    """Grava a habilidade no grimório. False se a pessoa já tinha (não duplica)."""
    import database
    r = database.inventarios_magia.update_one({"discord_id": uid, "habilidade": nome},
                                              {"$setOnInsert": {"discord_id": uid, "habilidade": nome}}, upsert=True)
    return r.upserted_id is not None


# ----------------------------------------------------------------------------
# Pedidos do site
# ----------------------------------------------------------------------------
async def _perfil_ok(pid, exigir_mestre=False):
    p = await _um("profiles", f"id=eq.{_q(pid)}", "id,discord_id,aprovado,papel,nome")
    if not p or not p.get("aprovado"):
        raise _Recusa("Perfil não aprovado no site.")
    if exigir_mestre and p.get("papel") != "mestre":
        raise _Recusa("Só o Mestre pode fazer isso.")
    return p


async def _comprar(ped):
    sol = await _perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise _Recusa("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    it = await _um("loja_itens", f"id=eq.{_q((ped.get('dados') or {}).get('item_id', ''))}")
    if not it or not it.get("ativo"):
        raise _Recusa("Este item não está mais à venda.")
    preco, nome = int(it["preco"]), str(it["nome"])
    try:
        qtd = max(1, min(99, int((ped.get("dados") or {}).get("qtd") or 1)))
    except (TypeError, ValueError):
        qtd = 1
    total = preco * qtd
    if not await asyncio.to_thread(_tem_conta, uid):
        raise _Recusa("O bot ainda não tem uma conta sua. Use um comando no Discord (por exemplo /saldo) e tente de novo.")
    try:                                            # mochila com espaço? (antes de cobrar)
        import inventario_guarda as _G
        _ok, _m = await asyncio.to_thread(_G.cabe, bancodedados, uid, [nome])
        if not _ok:
            raise _Recusa(_m)
    except _Recusa:
        raise
    except Exception:
        pass
    # estoque (trava otimista: só desconta se ninguém comprou nesse meio tempo)
    estoque = it.get("estoque")
    if estoque is not None:
        if int(estoque) <= 0:
            raise _Recusa("Item esgotado.")
        if int(estoque) < qtd:
            raise _Recusa(f"Só restam {int(estoque)} em estoque.")
        r = await _rest("PATCH", f"loja_itens?id=eq.{_q(it['id'])}&estoque=eq.{int(estoque)}", {"estoque": int(estoque) - qtd},
                        {"Prefer": "return=representation"})
        if not r:
            raise _Recusa("O estoque mudou agora há pouco. Tente de novo.")
    chave = f"compra:{ped['id']}"
    try:
        if not await _reservar(chave, uid, "compra", -total, 0, f"Loja: {qtd}× {nome}"):
            raise _Recusa("Este pedido já tinha sido processado.")
        try:
            if not await asyncio.to_thread(_debitar, uid, total):
                saldo = (await asyncio.to_thread(usuarios.find_one, {"discord_id": uid}) or {}).get("monters", 0)
                raise _Recusa(f"Mønters insuficientes: você tem {int(saldo)} e a compra custa {total}.")
            await asyncio.to_thread(_dar_item, uid, nome, qtd * PACOTES.get(nome, 1))
        except BaseException:
            await _desfazer_reserva(chave)
            raise
    except BaseException:
        if estoque is not None:      # devolve a unidade reservada
            try:
                await _rest("PATCH", f"loja_itens?id=eq.{_q(it['id'])}&estoque=eq.{int(estoque) - qtd}", {"estoque": int(estoque)})
            except Exception:
                pass
        raise
    try:
        import ponte_mercado
        await ponte_mercado.registrar(it, qtd)
    except Exception:
        pass
    return f"Comprou {qtd}× {nome} por {total} Mønters."


async def _vender(ped):
    sol = await _perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise _Recusa("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    d = ped.get("dados") or {}
    nome = str(d.get("nome", ""))
    try:
        qtd = max(1, min(99, int(d.get("qtd") or 1)))
    except (TypeError, ValueError):
        qtd = 1
    if not await asyncio.to_thread(_tem_conta, uid):
        raise _Recusa("O bot ainda não tem uma conta sua. Use um comando no Discord e tente de novo.")
    preco = await asyncio.to_thread(_preco_item, nome)
    if not preco:
        raise _Recusa("Esse item não existe no banco de itens do bot, então não dá para vender.")
    total = preco * qtd
    chave = f"venda:{ped['id']}"
    if not await _reservar(chave, uid, "venda", total, 0, f"Venda: {qtd}× {nome}"):
        raise _Recusa("Este pedido já tinha sido processado.")
    tirou = False
    try:
        if not await asyncio.to_thread(_tirar_item, uid, nome, qtd):
            raise _Recusa(f"Você não tem {qtd}× {nome} no inventário.")
        tirou = True
        if not await asyncio.to_thread(_creditar, uid, total):
            raise _Recusa("Não consegui creditar os Mønters.")
    except BaseException:
        if tirou:
            await asyncio.to_thread(_dar_item, uid, nome, qtd)
        await _desfazer_reserva(chave)
        raise
    return f"Vendeu {qtd}× {nome} por {total} Mønters."


async def _pagar_jogador(ped):
    sol = await _perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise _Recusa("O Discord deste pedido não bate com o seu perfil.")
    d = ped.get("dados") or {}
    dest = await _perfil_ok(d.get("user_id", ""))
    de, para = int(ped["discord_id"]), str(dest.get("discord_id") or "")
    if not para.isdigit():
        raise _Recusa("Essa pessoa não tem Discord ligado ao perfil.")
    para = int(para)
    if para == de:
        raise _Recusa("Você não pode pagar a si mesmo.")
    try:
        valor = int(d.get("valor"))
    except (TypeError, ValueError):
        raise _Recusa("Valor inválido.")
    if valor <= 0 or valor > PAGAMENTO_MAXIMO:
        raise _Recusa(f"O valor precisa estar entre 1 e {PAGAMENTO_MAXIMO}.")
    if not await asyncio.to_thread(_tem_conta, de) or not await asyncio.to_thread(_tem_conta, para):
        raise _Recusa("As duas pessoas precisam ter conta no bot.")
    k1, k2 = f"pagto:{ped['id']}:de", f"pagto:{ped['id']}:para"
    if not await _reservar(k1, de, "pagamento", -valor, 0, f"Pagamento para {dest.get('nome', '')}"):
        raise _Recusa("Este pedido já tinha sido processado.")
    await _reservar(k2, para, "pagamento", valor, 0, f"Pagamento de {sol.get('nome', '')}")
    debitou = False
    try:
        if not await asyncio.to_thread(_debitar, de, valor):
            saldo = (await asyncio.to_thread(usuarios.find_one, {"discord_id": de}) or {}).get("monters", 0)
            raise _Recusa(f"Saldo insuficiente: você tem {int(saldo)}.")
        debitou = True
        if not await asyncio.to_thread(_creditar, para, valor):
            raise _Recusa("Não consegui creditar o destinatário.")
    except BaseException:
        if debitou:
            await asyncio.to_thread(_creditar, de, valor)
        await _desfazer_reserva(k1)
        await _desfazer_reserva(k2)
        raise
    return f"Pagou {valor} Mønters para {dest.get('nome', 'o jogador')}."


async def _usar(ped):
    """Usar um item de cura pelo site: mesma regra do /usar (cura o HP e gasta 1 item)."""
    import __main__ as m
    sol = await _perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise _Recusa("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    norm, curas = m.normalize_name, m.curas_normalizadas
    nome_in = norm(str((ped.get("dados") or {}).get("nome", "")))

    def _achar():
        inv = (bancodedados["inventarios"].find_one({"discord_id": uid}) or {}).get("itens", [])
        for it in (inv.keys() if isinstance(inv, dict) else inv):
            if norm(it) == nome_in:
                return it
    real = await asyncio.to_thread(_achar)
    if not real:
        raise _Recusa("Você não possui esse item no inventário.")
    ef = (getattr(m, "USO_FORJA", None) or {}).get(nome_in)
    if ef:
        return await _usar_efeito_site(ped, uid, real, ef)
    try:
        import pocoes
        pocao = pocoes.eh_buff(real) and nome_in not in curas
    except Exception:
        pocao = False
    if pocao:                                        # poção do Alquimista com efeito próprio
        chave = f"uso:{ped['id']}"
        if not await _reservar(chave, uid, "uso", 0, 0, f"Usou {real}"):
            raise _Recusa("Este pedido já tinha sido processado.")
        if not await asyncio.to_thread(_tirar_item, uid, real, 1):
            await _desfazer_reserva(chave)
            raise _Recusa("Você não possui esse item no inventário.")
        try:
            msg = await asyncio.to_thread(pocoes.aplicar, uid, real)
        except BaseException:
            await asyncio.to_thread(_dar_item, uid, real, 1)
            await _desfazer_reserva(chave)
            raise
        return "Você usou " + msg.replace("**", "")
    if nome_in not in curas:
        raise _Recusa(f"{real} não pode ser usado para curar.")
    v = await asyncio.to_thread(vida.find_one, {"_id": str(uid)})
    if not v:
        raise _Recusa("Você ainda não tem HP registrado. Use /hp no Discord primeiro.")
    atual, total = int(v.get("hp_atual", 0)), int(v.get("hp_total", 0))
    if atual >= total:
        raise _Recusa("Seu HP já está cheio.")
    novo = min(atual + int(curas[nome_in]), total)
    chave = f"uso:{ped['id']}"
    if not await _reservar(chave, uid, "uso", 0, 0, f"Usou {real}: +{novo - atual} HP"):
        raise _Recusa("Este pedido já tinha sido processado.")
    try:
        gasta = not await asyncio.to_thread(_ilimitado, real)
        if gasta and not await asyncio.to_thread(_tirar_item, uid, real, 1):
            raise _Recusa("Você não possui esse item no inventário.")
        r = await asyncio.to_thread(vida.update_one, {"_id": str(uid), "hp_atual": atual}, {"$set": {"hp_atual": novo}})
        if r.matched_count == 0:
            if gasta:
                await asyncio.to_thread(_dar_item, uid, real, 1)
            raise _Recusa("Seu HP mudou agora há pouco. Tente de novo.")
    except BaseException:
        await _desfazer_reserva(chave)
        raise
    return f"Você usou {real} e recuperou {novo - atual} de HP ({novo}/{total})."


async def _presenca(ped):
    """Ficar OFF (protegido) ou voltar ONLINE pelo site, igual ao /off do Discord."""
    import __main__ as m
    sol = await _perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise _Recusa("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    estado = str((ped.get("dados") or {}).get("estado", ""))
    col = bancodedados["presenca"]
    doc = await asyncio.to_thread(col.find_one, {"user_id": uid})
    if not doc:
        raise _Recusa("Registre um ID de jogador no Discord primeiro (use /id).")
    agora = m._agora()
    if estado == "off":
        if doc.get("status") == "OFFLINE":
            raise _Recusa("Você já está OFFLINE e protegido.")
        await asyncio.to_thread(col.update_one, {"user_id": uid}, {"$set": {"status": "OFFLINE", "offline_since": agora}})
        m.offline_ids.add(uid)
        return "Você está OFFLINE: seu personagem fica protegido."
    if estado == "on":
        if doc.get("status") != "OFFLINE":
            raise _Recusa("Você já está ONLINE.")
        await asyncio.to_thread(col.update_one, {"user_id": uid}, {"$set": {"status": "ONLINE", "offline_since": None, "last_activity": agora}})
        m.offline_ids.discard(uid)
        return "Você voltou ao RPG: proteção encerrada."
    raise _Recusa("Pedido de presença inválido.")


DONO_GRIMORIO = int(os.getenv("DONO_GRIMORIO", "1388935031942287380") or 1388935031942287380)


async def _comprar_magia(ped):
    import database
    sol = await _perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise _Recusa("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    hab = database.buscar_habilidade_por_nome(str((ped.get("dados") or {}).get("nome", "")))
    if not hab:
        raise _Recusa("Habilidade não encontrada no grimório.")
    nome, preco = hab["nome"], int(hab["preco"])        # preço sempre do bot, nunca do pedido
    if preco <= 0:
        raise _Recusa("Essa habilidade não pode ser comprada. Consulte um Mestre.")
    if not await asyncio.to_thread(_tem_conta, uid):
        raise _Recusa("O bot ainda não tem uma conta sua. Use um comando no Discord (por exemplo /saldo) e tente de novo.")
    if await asyncio.to_thread(_tem_magia, uid, nome):
        raise _Recusa("Você já possui essa habilidade!")
    chave = f"magia:{ped['id']}"
    if not await _reservar(chave, uid, "compra", -preco, 0, f"Grimório: {nome}"):
        raise _Recusa("Este pedido já tinha sido processado.")
    debitou = False
    try:
        if not await asyncio.to_thread(_debitar, uid, preco):
            saldo = (await asyncio.to_thread(usuarios.find_one, {"discord_id": uid}) or {}).get("monters", 0)
            raise _Recusa(f"Mønters insuficientes: você tem {int(saldo)} e a habilidade custa {preco}.")
        debitou = True
        if not await asyncio.to_thread(_dar_magia, uid, nome):
            raise _Recusa("Você já possui essa habilidade!")
    except BaseException:
        if debitou:
            await asyncio.to_thread(_creditar, uid, preco)
        await _desfazer_reserva(chave)
        raise
    if DONO_GRIMORIO != uid:
        await asyncio.to_thread(_creditar, DONO_GRIMORIO, preco)   # igual ao /lojagrimorio
    return f"Você aprendeu {nome} por {preco} Mønters."


async def _pagar_contrato(ped):
    await _perfil_ok(ped["solicitante"], exigir_mestre=True)
    d = ped.get("dados") or {}
    post = await _um("posts", f"id=eq.{_q(d.get('post_id', ''))}", "id,titulo,tipo,meta")
    ct = ((post or {}).get("meta") or {}).get("contrato") or {}
    if not post or post.get("tipo") != "missao" or not ct.get("ativo"):
        raise _Recusa("Este post não é um contrato ativo.")
    alvo = await _perfil_ok(d.get("user_id", ""))
    if str(alvo.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise _Recusa("O Discord do pedido não bate com o do jogador.")
    uid = int(ped["discord_id"])
    ace = await _um("contrato_aceites", f"post_id=eq.{_q(post['id'])}&user_id=eq.{_q(alvo['id'])}")
    if not ace:
        raise _Recusa("Este jogador não aceitou o contrato.")
    if ace.get("estado") == "recusado":
        raise _Recusa("A entrega deste jogador foi recusada.")
    if ct.get("entrega") and ace.get("estado") != "entregue" and ace.get("estado") != "pago":
        raise _Recusa("Este contrato exige entrega e o jogador ainda não entregou.")
    mon = max(0, min(PAGAMENTO_MAXIMO, int(ct.get("monters") or 0)))
    xp = max(0, min(PAGAMENTO_MAXIMO, int(ct.get("xp") or 0)))
    if not await asyncio.to_thread(_tem_conta, uid):
        raise _Recusa("O jogador ainda não usou o bot (não tem conta de Mønters).")
    # itens do contrato: recompensa (o jogador recebe) e exigência (o jogador entrega)
    rec, exi = ct.get("item_recompensa") or {}, ct.get("item_exigido") or {}
    rec_nome, rec_qtd = _txt(rec.get("nome"), 80), _num(rec.get("qtd"), 1, 99, 1)
    exi_nome, exi_qtd = _txt(exi.get("nome"), 80), _num(exi.get("qtd"), 1, 99, 1)
    if rec_nome:
        ri = await asyncio.to_thread(bancodedados["itens"].find_one, {"nome": rec_nome})
        if (ri and ri.get("forja_tipo") == "magia") or (not ri and not await asyncio.to_thread(_item_existe, rec_nome)):
            raise _Recusa(f"O item de recompensa “{rec_nome}” não existe no jogo. Corrija o contrato.")
    chave = f"contrato:{post['id']}:{alvo['id']}"
    if not await _reservar(chave, uid, "contrato", mon, xp, f"Contrato: {post.get('titulo', '')}"):
        await _rest("PATCH", f"contrato_aceites?post_id=eq.{_q(post['id'])}&user_id=eq.{_q(alvo['id'])}", {"estado": "pago"})
        raise _Recusa("Este contrato já foi pago a este jogador.")
    tirou = deu = pagou = False
    try:
        if exi_nome:
            if not await asyncio.to_thread(_tirar_item, uid, exi_nome, exi_qtd):
                raise _Recusa(f"O jogador não tem {exi_qtd}× {exi_nome} para entregar.")
            tirou = True
        if rec_nome:
            await asyncio.to_thread(_dar_item, uid, rec_nome, rec_qtd)
            deu = True
        if mon:
            await asyncio.to_thread(_creditar, uid, mon)
            pagou = True
        if xp:
            await asyncio.to_thread(level_system.add_xp, uid, xp, "contrato do site")
    except BaseException:
        if pagou:
            await asyncio.to_thread(_creditar, uid, -mon)
        if deu:
            await asyncio.to_thread(_tirar_item, uid, rec_nome, rec_qtd)
        if tirou:
            await asyncio.to_thread(_dar_item, uid, exi_nome, exi_qtd)
        await _desfazer_reserva(chave)
        raise
    await _rest("PATCH", f"contrato_aceites?post_id=eq.{_q(post['id'])}&user_id=eq.{_q(alvo['id'])}", {"estado": "pago"})
    try:
        await asyncio.to_thread(_sync_bonus_forja, uid)
    except Exception:
        pass
    extra = (f" + {rec_qtd}× {rec_nome}" if rec_nome else "") + (f" (entregou {exi_qtd}× {exi_nome})" if exi_nome else "")
    return f"Pago: {mon} Mønters e {xp} XP{extra}."



async def _conceder(ped):
    """Mestre dá (ou tira) Mønters e XP pelo site. Idempotente por pedido."""
    await _perfil_ok(ped["solicitante"], exigir_mestre=True)
    d = ped.get("dados") or {}
    try:
        valor = int(float(d.get("valor")))
    except (TypeError, ValueError):
        raise _Recusa("Valor inválido.")
    tipo = ped["tipo"]
    if valor == 0 or abs(valor) > PAGAMENTO_MAXIMO or (tipo == "dar_xp" and valor < 0):
        raise _Recusa("Valor inválido.")
    alvo = await _um("profiles", f"id=eq.{_q(d.get('user_id'))}", "id,discord_id,nome,aprovado")
    if not alvo or not alvo.get("aprovado") or not str(alvo.get("discord_id") or "").isdigit():
        raise _Recusa("Esse jogador não tem Discord ligado ao site.")
    uid = int(alvo["discord_id"])
    if not await asyncio.to_thread(_tem_conta, uid):
        raise _Recusa(f"{alvo['nome']} ainda não tem conta no bot. Peça para usar um comando no Discord.")
    chave = f"conc:{ped['id']}"
    mon, xp = (valor, 0) if tipo == "dar_moneters" else (0, valor)
    if not await _reservar(chave, uid, tipo, mon, xp, f"{'Mønters' if mon else 'XP'} {valor:+d} do Mestre"):
        raise _Recusa("Este pedido já tinha sido processado.")
    try:
        if tipo == "dar_moneters":
            if valor < 0:
                u = await asyncio.to_thread(usuarios.find_one, {"discord_id": uid})
                if int((u or {}).get("monters") or 0) < -valor:
                    raise _Recusa(f"{alvo['nome']} não tem Mønters suficientes.")
            await asyncio.to_thread(_creditar, uid, valor)
        else:
            await asyncio.to_thread(level_system.add_xp, uid, valor, "concessão do Mestre pelo site")
    except BaseException:
        await _desfazer_reserva(chave)
        raise
    return f"{alvo['nome']}: {valor:+d} {'Mønters' if mon else 'XP'}."


async def _conceder_rep(ped):
    """Mestre dá ou tira reputação (bônus) e honra pelo site, como /reputacao_ajustar e os botões de honra do bot."""
    sol = await _perfil_ok(ped["solicitante"], exigir_mestre=True)
    d = ped.get("dados") or {}
    try:
        valor = int(float(d.get("valor")))
    except (TypeError, ValueError):
        raise _Recusa("Valor inválido.")
    tipo = ped["tipo"]
    limite = 500 if tipo == "dar_honra" else 1000
    if valor == 0 or abs(valor) > limite:
        raise _Recusa(f"O valor precisa estar entre 1 e {limite} (positivo soma, negativo tira).")
    motivo = _txt(d.get("motivo"), 150)
    alvo = await _um("profiles", f"id=eq.{_q(d.get('user_id'))}", "id,discord_id,nome,aprovado")
    if not alvo or not alvo.get("aprovado") or not str(alvo.get("discord_id") or "").isdigit():
        raise _Recusa("Esse jogador não tem Discord ligado ao site.")
    uid = int(alvo["discord_id"])
    if not await asyncio.to_thread(_tem_conta, uid):
        raise _Recusa(f"{alvo['nome']} ainda não tem conta no bot. Peça para usar um comando no Discord.")
    chave = f"conc:{ped['id']}"
    if not await _reservar(chave, uid, tipo, 0, 0, f"{'Honra' if tipo == 'dar_honra' else 'Reputação'} {valor:+d} do Mestre"):
        raise _Recusa("Este pedido já tinha sido processado.")

    def _aplicar():
        if tipo == "dar_reputacao":
            usuarios.update_one({"discord_id": uid}, {"$inc": {"rep_bonus": valor}})
            return valor
        doc = usuarios.find_one({"discord_id": uid}) or {}
        antes = max(0, int(doc.get("honra", 0) or 0))
        novo = max(0, antes + valor)
        usuarios.update_one({"discord_id": uid}, {"$set": {"honra": novo}})
        try:
            bancodedados["honra_log"].insert_one({"ts": datetime.now(timezone.utc).replace(tzinfo=None), "alvo": uid,
                                                  "staff": int(sol.get("discord_id") or 0) if str(sol.get("discord_id") or "").isdigit() else 0,
                                                  "delta": novo - antes, "antes": antes, "depois": novo, "motivo": motivo})
        except Exception:
            pass
        return novo - antes
    try:
        real = await asyncio.to_thread(_aplicar)
    except BaseException:
        await _desfazer_reserva(chave)
        raise
    nome = "honra" if tipo == "dar_honra" else "reputação"
    aviso = f"O Mestre {'concedeu' if real > 0 else 'removeu'} {abs(real)} de {nome} {'ao' if real > 0 else 'do'} seu personagem." + (f" Motivo: {motivo}" if motivo else "")
    await _avisar_sino([alvo["id"]], sol["id"], "honra" if tipo == "dar_honra" else "reputacao", aviso)
    return f"{alvo['nome']}: {real:+d} de {nome}."


async def _descartar(ped):
    """Jogador joga fora itens do próprio inventário (pelo site). O item some; não rende Mønters."""
    sol = await _perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise _Recusa("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    d = ped.get("dados") or {}
    nome, qtd = _txt(d.get("nome"), 80), _num(d.get("qtd"), 1, 999, 1)
    if not nome:
        raise _Recusa("Diga qual item descartar.")
    chave = f"descarte:{ped['id']}"
    if not await _reservar(chave, uid, "descarte", 0, 0, f"Descartou {qtd}× {nome}"):
        raise _Recusa("Este pedido já tinha sido processado.")
    try:
        if not await asyncio.to_thread(_tirar_item, uid, nome, qtd):
            raise _Recusa("Você não tem essa quantidade desse item (ou o inventário mudou). Tente de novo.")
    except BaseException:
        await _desfazer_reserva(chave)
        raise
    return f"Você descartou {qtd}× {nome}."


async def _avisar_sino(destinos, de_id, tipo, texto):
    """Põe um aviso no sino do site (tabela notificacoes). Nunca derruba o pedido se falhar."""
    try:
        linhas = [{"user_id": u, "de_id": de_id, "tipo": tipo, "texto": str(texto)[:300]} for u in destinos if u]
        if linhas:
            await _rest("POST", "notificacoes", linhas, {"Prefer": "return=minimal"})
    except Exception as e:
        _p._avisar(f"não consegui avisar no sino do site: {e}")
    await _avisar_dm(destinos, texto)


async def _avisar_dm(destinos, texto):
    """Também manda o aviso por mensagem privada no Discord (desligue com AVISOS_DM=0 no .env)."""
    if os.getenv("AVISOS_DM", "1") == "0":
        return
    bot = getattr(_p, "BOT", None)
    if bot is None:
        return
    try:
        ids = [u for u in destinos if u]
        if not ids:
            return
        perfis = await _rest("GET", "profiles?select=id,discord_id&id=in.(" + ",".join(_q(i) for i in ids) + ")")
        for p in perfis or []:
            did = str(p.get("discord_id") or "")
            if not did.isdigit():
                continue
            try:
                user = bot.get_user(int(did)) or await bot.fetch_user(int(did))
                await user.send(f"📬 **Verden:** {str(texto)[:1500]}")
            except Exception:
                pass          # DM fechada ou usuário fora do servidor: sem problema
    except Exception as e:
        _p._avisar(f"não consegui mandar DM: {e}")


async def _mestres_ids():
    r = await _rest("GET", "profiles?select=id&papel=eq.mestre&aprovado=eq.true")
    return [x["id"] for x in (r or [])]


async def _rank(ped):
    """Virtudes pelo site (por personagem): aplicar_rank (dono), dar_pontos_rank, editar_rank e resetar_rank (Mestre)."""
    import rank_sistema as rk
    tipo, d = ped["tipo"], ped.get("dados") or {}
    ref = f"ped:{ped['id']}"
    try:
        if tipo == "dar_pontos_rank":
            await _perfil_ok(ped["solicitante"], exigir_mestre=True)
            alvo = await _um("profiles", f"id=eq.{_q(d.get('user_id'))}", "id,discord_id,nome,aprovado")
            if not alvo or not alvo.get("aprovado") or not str(alvo.get("discord_id") or "").isdigit():
                raise _Recusa("Esse jogador não tem Discord ligado ao site.")
            msg = f"{alvo['nome']}: " + await rk.dar_pontos(int(alvo["discord_id"]), d.get("qtd"), ref)
            await _avisar_sino([alvo["id"]], ped["solicitante"], "virtudes", f"deu pontos de virtude a você. {msg.split(': ', 1)[-1]}")
            return msg
        pid = str(d.get("personagem_id") or "")
        pers = await _um("personagens", f"id=eq.{_q(pid)}", "id,dono_id,nome") if pid else None
        if not pers:
            raise _Recusa("Personagem não encontrado.")
        sol = await _perfil_ok(ped["solicitante"], exigir_mestre=(tipo != "aplicar_rank"))
        if tipo == "aplicar_rank":
            if pers["dono_id"] != sol["id"]:
                raise _Recusa("Você só pode distribuir pontos nos seus personagens.")
            if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
                raise _Recusa("O Discord deste pedido não bate com o seu perfil.")
            lote = d.get("lote") if isinstance(d.get("lote"), dict) else {}
            msg = f"{pers['nome']}: " + await rk.aplicar(pid, int(sol["discord_id"]), lote, ref)
            await _avisar_sino([m for m in await _mestres_ids() if m != sol["id"]], sol["id"], f"virtudes:{pid}", f"distribuiu virtudes. {msg}")
            return msg
        dono = await _um("profiles", f"id=eq.{_q(pers['dono_id'])}", "id,discord_id,nome")
        if not dono or not str(dono.get("discord_id") or "").isdigit():
            raise _Recusa("O dono deste personagem não tem Discord ligado ao site.")
        uid = int(dono["discord_id"])
        if tipo == "resetar_rank":
            msg = f"{pers['nome']}: " + await rk.resetar(pid, uid, ref)
            await _avisar_sino([dono["id"]], ped["solicitante"], f"virtudes:{pid}", f"zerou as virtudes de {pers['nome']}. Os pontos voltaram para você.")
            return msg
        at = d.get("atributos") if isinstance(d.get("atributos"), dict) else None
        lv = d.get("livres")
        msg = f"{pers['nome']}: " + await rk.editar(pid, uid, at, None if lv in (None, "") else lv, ref)
        await _avisar_sino([dono["id"]], ped["solicitante"], f"virtudes:{pid}", f"ajustou as virtudes de {pers['nome']}. {msg.split(': ', 1)[-1]}")
        return msg
    except (ValueError, TypeError) as e:
        raise _Recusa(str(e) if isinstance(e, ValueError) else "Dados inválidos.")


async def _pers_editar(ped):
    """Ficha e diário de um personagem do Discord, pelo site. Dono ou Mestre."""
    d = ped.get("dados") or {}
    pid = str(d.get("personagem_id") or "")
    if ":" not in pid or not pid.split(":", 1)[0].isdigit():
        raise _Recusa("Personagem inválido.")
    dono_did = pid.split(":", 1)[0]
    sol = await _perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]):
        raise _Recusa("O Discord deste pedido não bate com o seu perfil.")
    if str(ped["discord_id"]) != dono_did and sol.get("papel") != "mestre":
        raise _Recusa("Só o dono do personagem (ou o Mestre) edita a ficha.")
    limites = {"aparencia": 500, "personalidade": 400, "historia": 1000, "objetivo": 300}
    ficha = {k: str(d.get(k) or "").strip()[:n] for k, n in limites.items()}

    def _gravar():
        doc = bancodedados["rp_chars"].find_one({"_id": pid})
        if not doc:
            return False
        bancodedados["rp_chars"].update_one({"_id": pid}, {"$set": {"ficha": ficha}})
        if "diario" in d:
            txt = str(d.get("diario") or "").strip()[:3000]
            if txt:
                bancodedados["rp_diarios"].update_one({"_id": pid}, {"$set": {"texto": txt, "ts": datetime.now(timezone.utc)}}, upsert=True)
            else:
                bancodedados["rp_diarios"].delete_one({"_id": pid})
        return True
    if not await asyncio.to_thread(_gravar):
        raise _Recusa("Esse personagem não existe mais no bot.")
    return "Ficha atualizada. Ela aparece no Discord e aqui."


async def _processar(ped):
    try:
        if ped["tipo"] == "comprar":
            msg = await _comprar(ped)
        elif ped["tipo"] == "comprar_carrinho":
            import ponte_carrinho
            msg = await ponte_carrinho.comprar_carrinho(ped)
        elif ped["tipo"] == "comprar_magia":
            msg = await _comprar_magia(ped)
        elif ped["tipo"] == "usar":
            msg = await _usar(ped)
        elif ped["tipo"] == "presenca":
            msg = await _presenca(ped)
        elif ped["tipo"] == "descartar":
            msg = await _descartar(ped)
        elif ped["tipo"] == "vender":
            msg = await _vender(ped)
        elif ped["tipo"] == "pagar_jogador":
            msg = await _pagar_jogador(ped)
        elif ped["tipo"] == "pagar_contrato":
            msg = await _pagar_contrato(ped)
        elif ped["tipo"] == "forjar":
            msg = await _forjar(ped)
        elif ped["tipo"] == "forjar_apagar":
            msg = await _forjar_apagar(ped)
        elif ped["tipo"] == "dar_item":
            msg = await _dar_item_mestre(ped)
        elif ped["tipo"] == "editar_item":
            msg = await _editar_item(ped)
        elif ped["tipo"] == "ajustar_hp":
            msg = await _ajustar_hp(ped)
        elif ped["tipo"] in ("dar_moneters", "dar_xp"):
            msg = await _conceder(ped)
        elif ped["tipo"] in ("dar_reputacao", "dar_honra"):
            msg = await _conceder_rep(ped)
        elif ped["tipo"] in ("aplicar_rank", "dar_pontos_rank", "editar_rank", "resetar_rank"):
            msg = await _rank(ped)
        elif ped["tipo"].startswith("leilao_"):
            import ponte_leilao
            msg = await ponte_leilao.tratar(ped)
        elif ped["tipo"].startswith("oficina_"):
            import ponte_oficina
            msg = await ponte_oficina.tratar(ped)
        elif ped["tipo"].startswith("cena_"):
            import ponte_cenas
            msg = await ponte_cenas.tratar(ped)
        elif ped["tipo"].startswith("prof_"):
            import ponte_profissoes
            msg = await ponte_profissoes.tratar(ped)
        elif ped["tipo"].startswith("ia_"):
            import ponte_cronista
            msg = await ponte_cronista.tratar(ped)
        elif ped["tipo"] == "personagem_editar":
            msg = await _pers_editar(ped)
        elif ped["tipo"].startswith(("guilda_", "profissao_")):
            import ponte_guilda
            msg = await ponte_guilda.tratar(ped)
        else:
            raise _Recusa("Tipo de pedido desconhecido.")
        status = "ok"
    except _Recusa as e:
        status, msg = "erro", str(e)
    except Exception as e:                       # falha técnica: deixa o jogador saber sem expor detalhes
        status, msg = "erro", "O bot não conseguiu concluir. Tente de novo em instantes."
        _p._avisar(f"pedido {ped.get('id')} falhou: {type(e).__name__}: {e}")
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    await _rest("PATCH", f"bot_pedidos?id=eq.{_q(ped['id'])}&status=eq.pendente", {"status": status, "resultado": msg, "processado": agora})
    print(f"[ECONOMIA] pedido {ped['tipo']} {'✅' if status == 'ok' else '❌'} {msg}")


@tasks.loop(seconds=4)
async def _ciclo_pedidos():
    if not _ligado():
        return
    try:
        url, chave = _p._cfg()
        if not url or not chave:
            return
        fila = await _rest("GET", "bot_pedidos?select=*&status=eq.pendente&order=criado.asc&limit=20")
        for ped in fila or []:
            if ped["id"] in _em_curso:
                continue
            _em_curso.add(ped["id"])
            try:
                await _processar(ped)
            finally:
                _em_curso.discard(ped["id"])
    except Exception as e:
        _p._avisar(f"pedidos do site: {e}")


# ----------------------------------------------------------------------------
# Selos que viram Mønters
# ----------------------------------------------------------------------------
async def _todos(tabela, campos, filtro="", ordem=""):
    """Lê a tabela inteira, 1000 linhas por vez."""
    saida, ini = [], 0
    extra = "".join("&" + x for x in (filtro, ordem) if x)
    while True:
        r = await _rest("GET", f"{tabela}?select={campos}{extra}&limit=1000&offset={ini}")
        saida += r or []
        if not r or len(r) < 1000:
            return saida
        ini += 1000


@tasks.loop(seconds=60)
async def _ciclo_selos():
    if not _ligado():
        return
    try:
        url, chave = _p._cfg()
        if not url or not chave:
            return
        reac = await _todos("reacoes", "post_id,user_id,selo")
        livro = await _todos("bot_livro", "chave,discord_id,monters,criado", "tipo=eq.selo", "order=criado.asc")
        ja = {x["chave"] for x in livro}
        if "selo:inicio" not in ja:
            # primeira vez: o que já existe é "linha de base" e não paga retroativamente
            base = [{"chave": f"selo:{r['post_id']}:{r['user_id']}:{r['selo']}", "discord_id": "0", "tipo": "selo", "monters": 0, "xp": 0,
                     "descricao": "linha de base"} for r in reac]
            base.append({"chave": "selo:inicio", "discord_id": "0", "tipo": "selo", "monters": 0, "xp": 0, "descricao": "início do pagamento por selos"})
            for i in range(0, len(base), 200):
                await _rest("POST", "bot_livro?on_conflict=chave", base[i:i + 200], {"Prefer": "resolution=ignore-duplicates,return=minimal"})
            print(f"[ECONOMIA] ✅ Selos: linha de base gravada ({len(reac)} selos antigos não pagam). Daqui em diante cada selo novo rende {SELO_MONTERS} Mønters.")
            return
        novas = [r for r in reac if f"selo:{r['post_id']}:{r['user_id']}:{r['selo']}" not in ja]
        if not novas:
            return
        posts = {p["id"]: p for p in await _todos("posts", "id,autor_id,titulo,visibilidade,rascunho")}
        perfis = {p["id"]: p for p in await _todos("profiles", "id,discord_id,aprovado")}
        hoje = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        gasto = {}
        for x in livro:
            if str(x.get("criado", ""))[:10] == hoje:
                gasto[x["discord_id"]] = gasto.get(x["discord_id"], 0) + int(x.get("monters") or 0)
        pagar = {}
        for r in novas:
            p = posts.get(r["post_id"])
            if not p or p["visibilidade"] != "todos" or p["rascunho"] or p["autor_id"] == r["user_id"]:
                continue
            autor = perfis.get(p["autor_id"])
            if not autor or not autor.get("aprovado") or not str(autor.get("discord_id") or "").isdigit():
                continue
            did = autor["discord_id"]
            if gasto.get(did, 0) + SELO_MONTERS > SELO_LIMITE_DIA:
                continue                                       # fica para outro dia
            if not await asyncio.to_thread(_tem_conta, int(did)):
                continue
            gasto[did] = gasto.get(did, 0) + SELO_MONTERS
            pagar.setdefault(did, []).append((f"selo:{r['post_id']}:{r['user_id']}:{r['selo']}", p))
        for did, itens in pagar.items():
            feitos = 0
            for chave_op, p in itens:
                if await _reservar(chave_op, did, "selo", SELO_MONTERS, 0, f"Selo em “{p['titulo'][:60]}”"):
                    feitos += 1
            if feitos:
                try:
                    await asyncio.to_thread(_creditar, int(did), feitos * SELO_MONTERS)
                    print(f"[ECONOMIA] ⚜ {feitos} selo(s) → {feitos * SELO_MONTERS} Mønters para {did}.")
                except Exception:
                    for chave_op, _ in itens:
                        await _desfazer_reserva(chave_op)
                    raise
    except Exception as e:
        _p._avisar(f"selos do site: {e}")


# ----------------------------------------------------------------------------
# Catálogo de itens do bot -> site (o Mestre escolhe o que vai à venda)
# ----------------------------------------------------------------------------
_hash_catalogo = {"h": None}


def _itens_da_loja_do_bot():
    """Itens de prateleira (comprados, não precisam ser achados): armas, vestes, ferramentas, cura, bebidas,
    ingredientes básicos, picaretas... com a categoria certa e o preço do banco quando existe.
    Fica de fora: minérios, drops de exploração, peixes, itens secretos e únicos."""
    import loja_categorias as LC
    try:
        import loja_painel
        base = loja_painel.prateleira()
    except Exception:
        import __main__ as m
        base = []
        for var in ("itens_comuns", "vestes_comuns", "itens_cura", "bebidas_alcoólicas", "PICARETAS"):
            base += [x for x in (getattr(m, var, None) or []) if isinstance(x, dict)]
    saida = {}
    for it in base:
        if not isinstance(it, dict) or not it.get("nome"):
            continue
        nome = str(it["nome"])
        preco = _preco_item(nome) or it.get("preco") or 0
        if int(preco) > 0 and nome not in saida:
            cat = LC.categoria(nome, it.get("descricao")) or "Utilitários"
            saida[nome] = {"nome": nome[:80], "categoria": cat, "descricao": str(it.get("descricao") or "")[:300], "preco": int(preco)}
    return list(saida.values())


async def _publicar_loja():
    """Põe na Loja do site tudo o que é de prateleira (ver _itens_da_loja_do_bot).
    Só INSERE o que falta e só corrige a categoria de linhas que ainda estão numa categoria genérica
    (Itens, Cura, Outros...). Nome, preço, descrição e categorias escolhidas à mão pelo Mestre nunca são mexidos."""
    if os.getenv("LOJA_AUTO", "1").strip() in ("0", "false", "nao", "não"):
        return
    import loja_categorias as LC
    itens = await asyncio.to_thread(_itens_da_loja_do_bot)
    if not itens:
        print("[ECONOMIA] ⚠️ Não achei itens da loja do bot para publicar no site.")
        return
    atuais = await _todos("loja_itens", "id,nome,categoria,descricao")
    ja = {str(x["nome"]).strip().lower() for x in atuais}
    novos = [dict(i, ativo=True) for i in itens if i["nome"].strip().lower() not in ja]
    for i in range(0, len(novos), 100):
        await _rest("POST", "loja_itens", novos[i:i + 100], {"Prefer": "return=minimal"})
    corrigidos = 0
    for x in atuais:                                   # arruma as categorias genéricas que já estavam lá
        if not LC.eh_generica(x.get("categoria")):
            continue
        nova = LC.categoria(x["nome"], x.get("descricao"))
        if nova and nova != x.get("categoria"):
            try:
                await _rest("PATCH", f"loja_itens?id=eq.{_q(x['id'])}", {"categoria": nova}, {"Prefer": "return=minimal"})
                corrigidos += 1
            except Exception as e:
                print(f"[ECONOMIA] ⚠️ não consegui recategorizar {x['nome']}: {e}")
    print(f"[ECONOMIA] ✅ Loja do site: {len(novos)} novo(s), {len(itens) - len(novos)} já estavam lá, {corrigidos} recategorizado(s).")


def _montar_catalogo():
    itens = {}

    def _por(nome, cat, desc, preco):
        if nome and nome not in itens:
            itens[nome] = {"nome": str(nome)[:80], "categoria": str(cat)[:40], "descricao": str(desc or "")[:300], "preco": max(0, int(preco or 0))}
    try:                                           # a loja do próprio bot, já com preços e categorias
        import loja_painel
        for cat, lista in loja_painel._catalogo().items():
            for it in lista:
                _por(it.get("nome"), __import__("loja_categorias").NOME_POR_CHAVE.get(cat, str(cat).capitalize()), it.get("descricao"), it.get("preco"))
    except Exception as e:
        print(f"[ECONOMIA] ⚠️ catálogo: não li a loja do bot (loja_painel): {type(e).__name__}: {e}")
    try:                                           # as listas que o /loja do Discord mostra
        for it in _itens_da_loja_do_bot():
            _por(it["nome"], it["categoria"], it["descricao"], it["preco"])
    except Exception as e:
        print(f"[ECONOMIA] ⚠️ catálogo: listas do /loja: {type(e).__name__}: {e}")
    try:
        for d in bancodedados["itens"].find({}):
            _por(d.get("nome"), "Outros", d.get("descricao"), d.get("preco"))
    except Exception:
        pass
    try:
        for d in itens_economia.find({}):
            _por(d.get("nome"), "Outros", d.get("descricao"), d.get("preco") or d.get("preco_medio_monter"))
    except Exception:
        pass
    import loja_categorias as LC
    for it in itens.values():                      # categoria certa para tudo o que o bot conhece
        if LC.eh_generica(it["categoria"]):
            it["categoria"] = LC.categoria(it["nome"], it["descricao"]) or ("Outros" if LC.eh_generica(it["categoria"]) else it["categoria"])
    return sorted(itens.values(), key=lambda x: (x["categoria"], x["nome"].lower()))


@tasks.loop(seconds=600)
async def _ciclo_catalogo():
    if not _ligado():
        return
    try:
        url, chave = _p._cfg()
        if not url or not chave:
            return
        lista = await asyncio.to_thread(_montar_catalogo)
        h = _p._hash(lista)
        if not lista:
            print("[ECONOMIA] ⚠️ O catálogo de itens do bot está vazio: nada para mandar ao site.")
            return
        if h == _hash_catalogo["h"]:
            return
        for i in range(0, len(lista), 200):
            await _rest("POST", "bot_catalogo?on_conflict=nome", lista[i:i + 200], {"Prefer": "resolution=merge-duplicates,return=minimal"})
        print(f"[ECONOMIA] ✅ Catálogo enviado ao site: {len(lista)} itens.")
        await _publicar_loja()
        _hash_catalogo["h"] = h
    except Exception as e:
        _p._avisar(f"catálogo de itens: {e}")


def _montar_grimorio():
    """Habilidades do /grimorio com tudo o que o bot sabe: categoria, emoji, descrição, preço e observação."""
    import re
    import database
    info, notas, cats = {}, {}, {}
    try:                                    # fonte principal: o painel do grimório do bot
        import grimorio_painel as gp
        for chave, nomes in gp.CATEGORIAS.items():
            rot = {"iniciais": "Iniciais", "medios": "Médios", "avancados": "Avançados"}.get(chave, chave.capitalize())
            for n in nomes:
                cats[n.lower()] = rot
        for n, (em, ds) in gp.INFO.items():
            info[n.lower()] = (em, ds)
        notas = {k.lower(): v for k, v in gp.NOTAS.items() if v}
    except Exception:
        pass
    if not info:                            # reserva: os textos do /grimorio no main.py
        try:
            import __main__ as m
            for pag, rot in (("iniciais", "Iniciais"), ("medios", "Médios"), ("avancados", "Avançados")):
                for f in m.get_grimorio_embed(pag).fields:
                    for bloco in str(f.value).split("\n\n"):
                        ls = [x.strip() for x in bloco.strip().split("\n") if x.strip()]
                        mt = re.search(r"\*\*(.+?)\*\*\s*[—-]\s*(.+)", ls[0]) if ls else None
                        if mt:
                            nome = mt.group(1).strip().lower()
                            cats.setdefault(nome, rot)
                            info[nome] = (ls[0].split("**")[0].strip(), mt.group(2).strip())
        except Exception:
            pass
    try:                                    # magias criadas pelo Mestre no site
        for d in bancodedados["grimorio_forja"].find({}):
            k = d["nome"].lower()
            info[k] = (d.get("emoji") or "", d.get("descricao") or "")
            cats[k] = d.get("categoria") or "Outras"
            if d.get("nota"):
                notas[k] = d["nota"]
    except Exception:
        pass
    saida = []
    for h in database.habilidades_disponiveis:
        k = h["nome"].lower()
        em, ds = info.get(k, ("", ""))
        saida.append({"nome": h["nome"], "categoria": cats.get(k, "Outras"), "preco": int(h["preco"]),
                      "emoji": em, "descricao": ds, "nota": notas.get(k, "")})
    return saida


_hash_grimorio = {"h": None}


@tasks.loop(seconds=600)
async def _ciclo_grimorio():
    if not _ligado():
        return
    try:
        lista = await asyncio.to_thread(_montar_grimorio)
        h = _p._hash(lista)
        if h == _hash_grimorio["h"] or not lista:
            return
        await _rest("POST", "bot_grimorio?on_conflict=nome", lista, {"Prefer": "resolution=merge-duplicates,return=minimal"})
        _hash_grimorio["h"] = h
        print(f"[ECONOMIA] ✅ Grimório enviado ao site: {len(lista)} habilidades.")
    except Exception as e:
        _p._avisar(f"grimório: {e} (rode o supabase-grimorio.sql no Supabase)")


# ----------------------------------------------------------------------------
# FORJA DO MESTRE: armas, armaduras, curas, itens e magias criados pelo site
# ----------------------------------------------------------------------------
import re as _re

_RE_NOME_FORJA = _re.compile(r"^\w[\w \-'’!()]{1,79}$")
_TIPOS_FORJA = {"arma": "Itens", "escudo": "Itens", "armadura": "Vestes", "cura": "Cura", "item": "Itens", "magia": None}
_CATS_MAGIA = ("Iniciais", "Médios", "Avançados", "Outras")


def _num(v, mn, mx, padrao=0):
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        n = padrao
    return max(mn, min(mx, n))


def _txt(v, n):
    return " ".join(str(v or "").split())[:n]


def _dano_txt(d):
    faces = _num(d.get("dado_faces"), 2, 100, 6)
    if faces not in (2, 4, 6, 8, 10, 12, 14, 16, 20, 100):
        faces = 6
    b = _num(d.get("dado_bonus"), -20, 99, 0)
    return f"{_num(d.get('dado_qtd'), 1, 20, 1)}d{faces}" + (f"{b:+d}" if b else "")


def _limpar_forja(d):
    """Valida e limpa o que veio do site. O bot nunca grava o texto pronto do site: recompõe tudo daqui."""
    tipo = str(d.get("tipo") or "")
    if tipo not in _TIPOS_FORJA:
        raise _Recusa("Tipo de criação desconhecido.")
    nome = _txt(d.get("nome"), 80)
    if not _RE_NOME_FORJA.match(nome):
        raise _Recusa("Nome inválido: use de 2 a 80 letras, números, espaços ou - ' ! ( ).")
    img = str(d.get("imagem") or "").strip()
    if img and not (img.startswith("https://") and len(img) <= 600):
        img = ""
    f = {
        "tipo": tipo, "nome": nome, "emoji": _txt(d.get("emoji"), 4), "preco": _num(d.get("preco"), 0, 1_000_000),
        "descricao": _txt(d.get("descricao"), 300), "imagem": img or None,
        "dano_modo": "dado",
        "dado_qtd": _num(d.get("dado_qtd"), 1, 20, 1), "dado_faces": _num(d.get("dado_faces"), 2, 100, 6),
        "dado_bonus": _num(d.get("dado_bonus"), -20, 99, 0), "dano_acertos": _num(d.get("dano_acertos"), 1, 20, 2),
        "dano_ativo": bool(d.get("dano_ativo")), "defesa": _num(d.get("defesa"), 0, 99), "valor": _num(d.get("valor"), 0, 999),
        "raridade": (d.get("raridade") if d.get("raridade") in ("comum", "raro", "epico", "lendario") else None),
        "nota": _txt(d.get("nota"), 140), "publicar": bool(d.get("publicar")), "loja_discord": bool(d.get("loja_discord")),
        "estoque": None if d.get("estoque") in (None, "") else _num(d.get("estoque"), 0, 100000),
    }
    if tipo == "magia":
        cat = str(d.get("categoria") or "Iniciais")
        f["categoria"] = cat if cat in _CATS_MAGIA else "Outras"
    else:
        f["categoria"] = _TIPOS_FORJA[tipo]
    f.update({
        "uso_ativo": bool(d.get("uso_ativo")) and tipo not in ("cura", "magia"),
        "uso_titulo": _txt(d.get("uso_titulo"), 100),
        "uso_texto": str(d.get("uso_texto") or "").replace("\r", "").strip()[:1500],
        "uso_imagem": None, "uso_consome": bool(d.get("uso_consome")), "uso_publico": d.get("uso_publico") is not False,
        "uso_modo": d.get("uso_modo") if d.get("uso_modo") in ("mensagem", "cura", "dano") else "mensagem",
        "uso_dado_qtd": _num(d.get("uso_dado_qtd"), 1, 20, 1), "uso_dado_faces": _num(d.get("uso_dado_faces"), 2, 100, 6),
        "uso_dado_bonus": _num(d.get("uso_dado_bonus"), -20, 99, 0),
    })
    uimg = str(d.get("uso_imagem") or "").strip()
    if uimg.startswith("https://") and len(uimg) <= 600:
        f["uso_imagem"] = uimg
    if f["uso_ativo"] and f["uso_modo"] == "mensagem" and not f["uso_texto"] and not f["uso_imagem"]:
        raise _Recusa("Para habilitar o /usar, escreva o que aparece no chat ou ponha uma imagem.")
    if tipo == "cura" and f["valor"] < 1:
        raise _Recusa("Diga quantos HP a cura recupera.")
    if tipo == "escudo" and f["defesa"] < 1:
        f["defesa"] = 1
    return f


def _descricao_forja(f):
    t, extra = f["tipo"], f["descricao"]
    if t == "magia":
        p = [extra]
        if f["dano_ativo"]:
            p.append(f"Dano: {_dano_txt(f)}.")
        if f["defesa"] > 0:
            p.append(f"Resiste a {f['defesa']} golpes.")
        return " ".join(x for x in p if x)[:400]
    cab = {"arma": f"💥 Dano: {_dano_txt(f)}", "escudo": f"🛡️ Se o bloqueio falhar, reduz {_dano_txt(f)} do dano",
           "armadura": f"❤️ Vida extra: +{f['valor']} pontos (parte de conjunto)",
           "cura": f"❤️ Recupera {f['valor']} de HP imediatamente"}.get(t, "")
    return (cab + (". " if cab and extra else "") + extra)[:400]


BONUS_FORJA = {}          # nome da armadura da Forja -> HP extra (o hp_painel lê daqui)
_hp_avisou = [False]


def _hp_novo():
    """True se o hp_painel.py instalado já conhece as armaduras da Forja (versão nova)."""
    try:
        import inspect
        import hp_painel
        return "forja_bonus" in inspect.getsource(hp_painel._sincronizar)
    except Exception:
        return False


def _injetar_no_hp_painel():
    """Se o hp_painel.py for o ANTIGO, ensina a ele as armaduras da Forja pela tabela dele."""
    try:
        import hp_painel
        for k in [k for k, v in hp_painel.BONUS_ROUPA.items() if getattr(hp_painel, "_forja_nomes", set()) and k in hp_painel._forja_nomes]:
            hp_painel.BONUS_ROUPA.pop(k, None)
        hp_painel._forja_nomes = set(BONUS_FORJA)
        for k, v in BONUS_FORJA.items():
            hp_painel.BONUS_ROUPA.setdefault(k, v)
    except Exception as e:
        print(f"[ECONOMIA] ⚠️ não consegui ligar as armaduras ao /hp: {e}")


def _aplicar_forja():
    """Põe as criações do Mestre para valer no jogo: bônus de vida das vestes, curas e preço das magias."""
    import __main__ as m
    import database
    BONUS_FORJA.clear()
    m.BONUS_ROUPA_FORJA = BONUS_FORJA
    n = 0
    if not hasattr(m, "USO_FORJA"):
        m.USO_FORJA = {}
    m.USO_FORJA.clear()
    for d in bancodedados["itens"].find({"forja": True}):
        t, nome = d.get("forja_tipo"), d.get("nome")
        if d.get("uso_ativo") and t not in ("cura", "magia"):
            m.USO_FORJA[m.normalize_name(nome)] = {"nome": nome, "titulo": d.get("uso_titulo") or "", "texto": d.get("uso_texto") or "",
                                                   "imagem": d.get("uso_imagem"), "consome": bool(d.get("uso_consome")), "publico": d.get("uso_publico") is not False,
                                                   "modo": d.get("uso_modo") or "mensagem", "dado": _dado_txt(d)}
        if t == "armadura":
            m.BONUS_ROUPA_FORJA[nome] = int(d.get("valor") or 0)
        elif t == "cura":
            v = int(d.get("valor") or 0)
            try:
                m.curas[nome] = v
                m.curas_normalizadas[m.normalize_name(nome)] = v
            except Exception:
                pass
        n += 1
    if not _hp_novo():
        _injetar_no_hp_painel()
        if not _hp_avisou[0]:
            _hp_avisou[0] = True
            print("[ECONOMIA] ⚠️ O hp_painel.py instalado é o ANTIGO: a vida das armaduras só atualiza quando alguém usa /hp. Substitua pelo hp_painel.py novo.")
    if BONUS_FORJA:
        print(f"[ECONOMIA] 🥋 Armaduras da Forja ({'hp_painel novo' if _hp_novo() else 'hp_painel ANTIGO'}): " + ", ".join(f"{k} +{v}" for k, v in BONUS_FORJA.items()))
    _loja_discord()
    for d in bancodedados["grimorio_forja"].find({}):
        h = database.buscar_habilidade_por_nome(d["nome"])
        if h:
            h["preco"] = int(d.get("preco") or 0)
        else:
            database.habilidades_disponiveis.append({"nome": d["nome"], "preco": int(d.get("preco") or 0)})
        n += 1
    return n


def _loja_discord(tirar=None):
    """Põe (ou tira) as criações do Mestre na /loja do Discord, conforme a escolha dele. Nada muda no que o jogo já vendia."""
    try:
        import loja_painel as lp
    except Exception:
        return
    # a /loja foi reorganizada em categorias novas (armas, escudos, vestes, cura...): nada de chave "itens"
    padrao = {"arma": "armas", "escudo": "escudos", "item": "utilitarios", "armadura": "vestes", "cura": "cura"}
    forja = list(bancodedados["itens"].find({"forja": True}))
    nomes = {d["nome"] for d in forja} | ({tirar} if tirar else set())
    for lista in lp._LISTAS.values():
        lista[:] = [it for it in lista if it["nome"] not in nomes]
    for d in forja:
        if not d.get("loja_discord"):
            continue
        k = padrao.get(d.get("forja_tipo"))
        if not k:
            continue
        if k == "utilitarios":      # item genérico: deixa o classificador da loja decidir (comida, ferramenta...)
            k = lp._LC.chave(d["nome"], d.get("descricao", "")) or k
        lp._LISTAS.setdefault(k, []).append({"nome": d["nome"], "descricao": d.get("descricao", ""), "preco": int(d.get("preco") or 0)})
    for k in [k for k, v in lp._LISTAS.items() if not v]:
        del lp._LISTAS[k]
    lp.CATS[:] = [(k, n, e) for k, n, e in lp._LC.CATEGORIAS if k in lp._LISTAS]


def _gravar_forja(f):
    """Grava no MongoDB. Devolve a descrição final."""
    import database
    desc = _descricao_forja(f)
    nome, k = f["nome"], f["nome"].strip().lower()
    if f["tipo"] == "magia":
        ja = database.buscar_habilidade_por_nome(nome)
        if ja and not bancodedados["grimorio_forja"].find_one({"nome": ja["nome"]}):
            raise _Recusa("Já existe uma habilidade do jogo com esse nome. Escolha outro.")
        nome = ja["nome"] if ja else nome
        bancodedados["grimorio_forja"].update_one({"nome": nome}, {"$set": {
            "nome": nome, "preco": f["preco"], "categoria": f["categoria"], "emoji": f["emoji"], "descricao": desc, "nota": f["nota"]}}, upsert=True)
    else:
        ja = bancodedados["itens"].find_one({"nome": {"$regex": "^" + _re.escape(nome) + "$", "$options": "i"}})
        if ja and not ja.get("forja"):
            raise _Recusa("Já existe um item do jogo com esse nome. Escolha outro.")
        nome = ja["nome"] if ja else nome
        bancodedados["itens"].update_one({"nome": nome}, {"$set": {
            "nome": nome, "descricao": desc, "preco": f["preco"], "categoria": f["categoria"], "forja": True, "forja_tipo": f["tipo"],
            "valor": f["valor"] if f["tipo"] in ("armadura", "cura") else 0, "imagem": f["imagem"],
            "loja_discord": f["loja_discord"], "uso_ativo": f["uso_ativo"], "uso_titulo": f["uso_titulo"], "uso_texto": f["uso_texto"],
            "uso_imagem": f["uso_imagem"], "uso_consome": f["uso_consome"], "uso_publico": f["uso_publico"],
            "uso_modo": f["uso_modo"], "uso_dado_qtd": f["uso_dado_qtd"], "uso_dado_faces": f["uso_dado_faces"], "uso_dado_bonus": f["uso_dado_bonus"]}}, upsert=True)
    f["nome"] = nome
    _aplicar_forja()
    return desc


def _desfazer_forja(nome):
    import __main__ as m
    import database
    achou = False
    if bancodedados["itens"].delete_one({"nome": nome, "forja": True}).deleted_count:
        getattr(m, "BONUS_ROUPA_FORJA", {}).pop(nome, None)
        try:
            getattr(m, "USO_FORJA", {}).pop(m.normalize_name(nome), None)
        except Exception:
            pass
        try:
            m.curas.pop(nome, None)
            m.curas_normalizadas.pop(m.normalize_name(nome), None)
        except Exception:
            pass
        achou = True
        _loja_discord(tirar=nome)
    if bancodedados["grimorio_forja"].delete_one({"nome": nome}).deleted_count:
        database.habilidades_disponiveis[:] = [h for h in database.habilidades_disponiveis if h["nome"] != nome]
        achou = True
    return achou


def _dado_txt(d):
    b = int(d.get("uso_dado_bonus") or 0)
    return f"{int(d.get('uso_dado_qtd') or 1)}d{int(d.get('uso_dado_faces') or 6)}" + (f"{b:+d}" if b else "")


def _embed_uso(item_real, ef, user, alvo_txt=""):
    import discord
    nome = user.display_name if hasattr(user, "display_name") else str(user)
    ment = user.mention if hasattr(user, "mention") else nome
    txt = (ef.get("texto") or "").replace("{jogador}", ment).replace("{item}", item_real).replace("{alvo}", alvo_txt or "ninguém")
    modo = ef.get("modo") or "mensagem"
    padrao = {"cura": f"🧪 {item_real} — cura", "dano": f"⚔️ {item_real} — ataque"}.get(modo)
    e = discord.Embed(title=(ef.get("titulo") or padrao or item_real)[:250], description=txt[:4000] or None,
                      color={"cura": 0x2ecc71, "dano": 0xe74c3c}.get(modo, 0x8a2323))
    if modo in ("cura", "dano"):
        alvo = alvo_txt or (ment if modo == 'cura' else 'o alvo')
        quem = "recupera" if modo == "cura" else "causa"
        e.add_field(name="🎲 Role os dados", value=f"**{ef.get('dado') or '1d6'}** de {'cura' if modo == 'cura' else 'dano'}.\n"
                    f"Depois, o Mestre {'adiciona a vida a' if modo == 'cura' else 'tira a vida de'} {alvo}.", inline=False)
    if ef.get("imagem"):
        e.set_image(url=ef["imagem"])
    e.set_footer(text=f"{nome} usou {item_real}" + (" · o item foi consumido" if ef.get("consome") else ""))
    return e


async def usar_efeito_forja(interaction, item_real, ef, alvo=None):
    """O /usar do Discord chama isto quando o item tem uma mensagem criada pelo Mestre na Forja."""
    import discord
    uid = interaction.user.id
    if ef.get("consome") and not await asyncio.to_thread(_tirar_item, uid, item_real, 1):
        await interaction.response.send_message(f"❌ Você não possui o item **{item_real}** no seu inventário.", ephemeral=True)
        return
    try:
        await interaction.response.send_message(embed=_embed_uso(item_real, ef, interaction.user, alvo.mention if alvo else ""),
                                                ephemeral=not ef.get("publico", True), allowed_mentions=discord.AllowedMentions.none())
    except BaseException:
        if ef.get("consome"):
            await asyncio.to_thread(_dar_item, uid, item_real, 1)
        raise


async def _usar_efeito_site(ped, uid, real, ef):
    """Mesmo efeito, pedido pelo site: a mensagem sai no canal do Discord (CANAL_USO_ITENS, ou o de avisos)."""
    import discord
    canal_id = (os.getenv("CANAL_USO_ITENS") or os.getenv("CANAL_AVISOS_SITE") or "").strip()
    cli = _p._g.get("bot")
    canal = cli.get_channel(int(canal_id)) if cli and canal_id.isdigit() else None
    if canal is None:
        raise _Recusa("Este item tem uma mensagem para o chat. Use o /usar no Discord (o bot não tem canal configurado para o site).")
    chave = f"uso:{ped['id']}"
    if not await _reservar(chave, uid, "uso", 0, 0, f"Usou {real}"):
        raise _Recusa("Este pedido já tinha sido processado.")
    tirou = False
    try:
        if ef.get("consome"):
            if not await asyncio.to_thread(_tirar_item, uid, real, 1):
                raise _Recusa("Você não possui esse item no inventário.")
            tirou = True
        user = cli.get_user(uid) or await cli.fetch_user(uid)
        await canal.send(embed=_embed_uso(real, ef, user), allowed_mentions=discord.AllowedMentions.none())
    except BaseException:
        if tirou:
            await asyncio.to_thread(_dar_item, uid, real, 1)
        await _desfazer_reserva(chave)
        raise
    return f"Você usou {real}. A mensagem apareceu no chat do Discord."


async def _forjar(ped):
    await _perfil_ok(ped["solicitante"], exigir_mestre=True)
    f = _limpar_forja(ped.get("dados") or {})
    desc = await asyncio.to_thread(_gravar_forja, f)
    nome = f["nome"]
    registro = {k: v for k, v in f.items()}
    registro["descricaoFinal"] = desc
    agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    await _rest("POST", "bot_forja?on_conflict=nome", {"nome": nome, "tipo": f["tipo"], "dados": registro, "atualizado": agora},
                {"Prefer": "resolution=merge-duplicates,return=minimal"})
    if f["tipo"] == "magia":
        await _rest("POST", "bot_grimorio?on_conflict=nome", {"nome": nome, "categoria": f["categoria"], "preco": f["preco"],
                    "emoji": f["emoji"], "descricao": desc, "nota": f["nota"]}, {"Prefer": "resolution=merge-duplicates,return=minimal"})
        return f"Magia {nome} forjada no grimório ({f['preco']} Mønters)."
    await _rest("POST", "bot_catalogo?on_conflict=nome", {"nome": nome, "categoria": f["categoria"], "descricao": desc, "preco": f["preco"]},
                {"Prefer": "resolution=merge-duplicates,return=minimal"})
    if f["publicar"]:
        linha = {"nome": nome, "categoria": f["categoria"], "descricao": desc, "preco": f["preco"], "imagem": f["imagem"],
                 "estoque": f["estoque"], "ativo": True, "raridade": f.get("raridade")}
        ex = await _um("loja_itens", f"nome=ilike.{_q(nome)}", "id")
        if ex:
            await _rest("PATCH", f"loja_itens?id=eq.{_q(ex['id'])}", linha, {"Prefer": "return=minimal"})
        else:
            await _rest("POST", "loja_itens", linha, {"Prefer": "return=minimal"})
    else:                                   # o Mestre desmarcou "vender na loja do site": tira da prateleira (não apaga)
        ex = await _um("loja_itens", f"nome=ilike.{_q(nome)}", "id")
        if ex:
            await _rest("PATCH", f"loja_itens?id=eq.{_q(ex['id'])}", {"ativo": False}, {"Prefer": "return=minimal"})
    onde = [x for x, on in (("loja do site", f["publicar"]), ("/loja do Discord", f["loja_discord"])) if on]
    return f"{nome} forjado no jogo{' e posto na ' + ' e na '.join(onde) if onde else ' (fora das lojas: só o Mestre entrega)'}."


async def _forjar_apagar(ped):
    await _perfil_ok(ped["solicitante"], exigir_mestre=True)
    nome = _txt((ped.get("dados") or {}).get("nome"), 80)
    if not await asyncio.to_thread(_desfazer_forja, nome):
        raise _Recusa("Só dá para apagar o que foi criado pela Forja. Itens e magias originais do jogo ficam intactos.")
    for tab in ("bot_forja", "bot_grimorio", "bot_catalogo", "loja_itens"):
        try:
            await _rest("DELETE", f"{tab}?nome=eq.{_q(nome)}")
        except Exception:
            pass
    return f"{nome} foi apagado da Forja."


async def _dar_item_mestre(ped):
    sol = await _perfil_ok(ped["solicitante"], exigir_mestre=True)
    d = ped.get("dados") or {}
    nome, qtd = _txt(d.get("nome"), 80), _num(d.get("qtd"), 1, 99, 1)
    alvo = await _um("profiles", f"id=eq.{_q(d.get('user_id'))}", "id,discord_id,nome,aprovado")
    if not alvo or not alvo.get("aprovado") or not str(alvo.get("discord_id") or "").isdigit():
        raise _Recusa("Esse jogador não tem Discord ligado ao site.")
    uid = int(alvo["discord_id"])
    if not await asyncio.to_thread(_tem_conta, uid):
        raise _Recusa(f"{alvo['nome']} ainda não tem conta no bot. Peça para usar um comando no Discord.")
    item = await asyncio.to_thread(bancodedados["itens"].find_one, {"nome": nome})
    if not item and not await asyncio.to_thread(_item_existe, nome):
        raise _Recusa("Não encontrei esse item no jogo.")
    if item and item.get("forja_tipo") == "magia":
        raise _Recusa("Magias são aprendidas no grimório.")
    chave = f"dar:{ped['id']}"
    if not await _reservar(chave, uid, "dar_item", 0, 0, f"Recebeu {qtd}× {nome} do Mestre"):
        raise _Recusa("Este pedido já tinha sido processado.")
    try:
        await asyncio.to_thread(_dar_item, uid, nome, qtd)
    except BaseException:
        await _desfazer_reserva(chave)
        raise
    try:
        await asyncio.to_thread(_sync_bonus_forja, uid)
    except Exception as e:
        print(f"[ECONOMIA] ⚠️ bônus da armadura: {e}")
    return f"Entregue {qtd}× {nome} para {alvo['nome']}."



# ----------------------------------------------------------------------------
# Editar itens ORIGINAIS do jogo (preço e descrição) e mexer no HP pelo site
# ----------------------------------------------------------------------------
_LISTAS_ITENS = ("itens_comuns", "vestes_comuns", "itens_cura", "bebidas_alcoólicas", "PICARETAS")


def _aplicar_edicoes():
    """Reaplica nas listas do /loja as edições do Mestre guardadas no banco (as listas voltam ao original a cada reinício)."""
    import __main__ as m
    edit = {d["nome"]: d for d in bancodedados["itens"].find({"editado": True}) if d.get("nome")}
    if not edit:
        return 0
    n = 0
    for var in _LISTAS_ITENS:
        for it in getattr(m, var, None) or []:
            d = isinstance(it, dict) and edit.get(it.get("nome"))
            if d:
                if d.get("descricao") is not None:
                    it["descricao"] = d["descricao"]
                if d.get("preco") is not None:
                    it["preco"] = int(d["preco"])
                n += 1
    return n


def _item_existe(nome):
    import __main__ as m
    for var in _LISTAS_ITENS:
        for it in getattr(m, var, None) or []:
            if isinstance(it, dict) and it.get("nome") == nome:
                return True
    return bool(bancodedados["itens"].find_one({"nome": nome}) or itens_economia.find_one({"nome": nome}))


def _ilimitado(nome):
    """True se o Mestre marcou o item como de uso ilimitado (o /usar não gasta)."""
    try:
        d = bancodedados["itens"].find_one({"nome": nome}) or {}
        return bool(d.get("uso_ilimitado"))
    except Exception:
        return False


def _gravar_edicao(nome, desc, preco, ilimitado=None, imagem=None):
    campos = {"nome": nome, "descricao": desc, "preco": preco, "editado": True}
    if ilimitado is not None:
        campos["uso_ilimitado"] = bool(ilimitado)
    if imagem is not None:
        campos["imagem"] = imagem or None
    bancodedados["itens"].update_one({"nome": nome}, {"$set": campos}, upsert=True)
    try:
        if itens_economia.find_one({"nome": nome}):
            itens_economia.update_one({"nome": nome}, {"$set": {"descricao": desc, "preco": preco}})
    except Exception:
        pass
    _aplicar_edicoes()


async def _editar_item(ped):
    await _perfil_ok(ped["solicitante"], exigir_mestre=True)
    d = ped.get("dados") or {}
    nome = _txt(d.get("nome"), 80)
    desc = _txt(d.get("descricao"), 300)
    try:
        preco = int(float(d.get("preco")))
    except (TypeError, ValueError):
        raise _Recusa("Preço inválido.")
    if not 0 <= preco <= 1000000:
        raise _Recusa("Preço inválido.")
    ja = await asyncio.to_thread(bancodedados["itens"].find_one, {"nome": nome})
    if ja and ja.get("forja"):
        raise _Recusa("Este item foi criado na Forja. Edite-o por lá.")
    if not await asyncio.to_thread(_item_existe, nome):
        raise _Recusa("Não encontrei esse item no jogo.")
    ilim = d.get("uso_ilimitado")
    img = d.get("imagem")
    if img is not None:
        img = str(img).strip()
        if img and not (img.startswith("https://") and len(img) <= 600):
            raise _Recusa("A imagem precisa ser um link https.")
    await asyncio.to_thread(_gravar_edicao, nome, desc, preco, None if ilim is None else bool(ilim), img)
    await _rest("POST", "bot_catalogo?on_conflict=nome", {"nome": nome, "categoria": _txt(d.get("categoria"), 40) or "Outros", "descricao": desc, "preco": preco},
                {"Prefer": "resolution=merge-duplicates,return=minimal"})
    ex = await _um("loja_itens", f"nome=ilike.{_q(nome)}", "id")
    if ex:
        await _rest("PATCH", f"loja_itens?id=eq.{_q(ex['id'])}", {"descricao": desc, "preco": preco}, {"Prefer": "return=minimal"})
    _hash_catalogo["h"] = None
    return f"{nome} atualizado: {preco} Mønters." + (" Uso ilimitado." if ilim else "")


def _mexer_hp(uid, delta):
    import database
    doc = database.vida.find_one({"_id": str(uid)})
    if not doc:
        return None
    total = int(doc.get("hp_total") or 0)
    atual = int(doc.get("hp_atual") or 0)
    novo = max(0, min(total, atual + delta)) if total > 0 else max(0, atual + delta)
    database.vida.update_one({"_id": str(uid)}, {"$set": {"hp_atual": novo}})
    return atual, novo, total


async def _ajustar_hp(ped):
    await _perfil_ok(ped["solicitante"], exigir_mestre=True)
    d = ped.get("dados") or {}
    delta = _num(d.get("delta"), -999, 999, 0)
    if not delta:
        raise _Recusa("Informe quantos pontos de HP somar ou tirar.")
    alvo = await _um("profiles", f"id=eq.{_q(d.get('user_id'))}", "id,discord_id,nome,aprovado")
    if not alvo or not alvo.get("aprovado") or not str(alvo.get("discord_id") or "").isdigit():
        raise _Recusa("Esse jogador não tem Discord ligado ao site.")
    uid = int(alvo["discord_id"])
    chave = f"hp:{ped['id']}"
    if not await _reservar(chave, uid, "hp", 0, 0, f"HP {'+' if delta > 0 else ''}{delta} pelo Mestre"):
        raise _Recusa("Este pedido já tinha sido processado.")
    try:
        r = await asyncio.to_thread(_mexer_hp, uid, delta)
    except BaseException:
        await _desfazer_reserva(chave)
        raise
    if r is None:
        await _desfazer_reserva(chave)
        raise _Recusa(f"{alvo['nome']} ainda não tem HP registrado no bot (use /hp no Discord).")
    antes, novo, total = r
    return f"{alvo['nome']}: HP {antes} → {novo}/{total}"



# ----------------------------------------------------------------------------
# Armaduras da Forja: a vida máxima sobe (ou desce) sozinha quando a veste entra (ou sai) do inventário
# ----------------------------------------------------------------------------
def _nomes_inv(doc):
    inv = (doc or {}).get("itens", [])
    if isinstance(inv, dict):
        return {k for k, v in inv.items() if (v or 0) > 0}
    return set(inv)


def _sync_bonus_forja(uid=None):
    """Aplica o bônus de HP das vestes da Forja. Uma peça de cada nome conta (igual ao /hp). Devolve quantos jogadores mudaram."""
    import __main__ as m
    import database
    if not _hp_novo():
        return 0          # hp_painel antigo recalcula sozinho no /hp; mexer aqui contaria em dobro
    bonus = dict(BONUS_FORJA)
    inv, vida = bancodedados["inventarios"], database.vida
    donos = {}
    if uid is not None:
        donos[str(uid)] = None
    else:
        if bonus:
            for d in inv.find({"itens": {"$in": list(bonus)}}):
                donos[str(d["discord_id"])] = _nomes_inv(d)
        for v in vida.find({"forja_bonus": {"$gt": 0}}):
            donos.setdefault(str(v["_id"]), None)
    mudou = 0
    for u, itens in donos.items():
        v = vida.find_one({"_id": u})
        if not v:
            continue
        if itens is None:
            itens = _nomes_inv(inv.find_one({"discord_id": int(u)}))
        novo = sum(int(bonus[n]) for n in itens if n in bonus)
        velho = int(v.get("forja_bonus") or 0)
        if novo == velho:
            continue
        dif = novo - velho
        total = max(1, int(v.get("hp_total") or 0) + dif)
        atual = int(v.get("hp_atual", total))
        atual = min(total, atual + dif) if dif > 0 else min(total, atual)
        vida.update_one({"_id": u}, {"$set": {"hp_total": total, "hp_atual": max(0, atual), "hp_base": int(v.get("hp_base") or 0) + dif, "forja_bonus": novo}})
        mudou += 1
    return mudou


@tasks.loop(seconds=30)
async def _ciclo_bonus():
    if not _ligado():
        return
    try:
        n = await asyncio.to_thread(_sync_bonus_forja)
        if n:
            print(f"[ECONOMIA] 🥋 Vida máxima ajustada por armaduras da Forja em {n} jogador(es).")
    except Exception as e:
        print(f"[ECONOMIA] ⚠️ bônus de armaduras: {type(e).__name__}: {e}")


# ----------------------------------------------------------------------------
# Guildas (para a página da guilda no site)
# ----------------------------------------------------------------------------
_hash_guildas = {"h": None}


def _montar_guildas():
    import guilda_painel as gp
    cli = _p._g.get("bot")

    def nome_de(uid):
        try:
            return gp._nome_txt(cli, int(uid))
        except Exception:
            return f"Jogador {str(uid)[-4:]}"
    saida = []
    for g in gp.col_guildas.find({}):
        try:
            gp.garantir_missoes(g)
            g = gp.col_guildas.find_one({"_id": g["_id"]}) or g
            nivel, xp, xp_prox = gp.nivel_info(g)
        except Exception:
            nivel, xp, xp_prox = 1, int(g.get("xp", 0) or 0), 0
        membros = []
        for m in g.get("membros", []):
            if m.get("tipo") == "jogador":
                membros.append({"tipo": "jogador", "id": str(m.get("id")), "nome": nome_de(m.get("id")), "cargo": m.get("cargo", "Membro")})
            else:
                membros.append({"tipo": "personagem", "id": str(m.get("id") or ""), "nome": _txt(m.get("nome") or m.get("personagem") or "Personagem", 40), "cargo": m.get("cargo", "Membro")})
        hist = []
        for h in (g.get("historico") or [])[-10:]:
            ts = h.get("ts")
            hist.append({"ts": ts.strftime("%Y-%m-%dT%H:%M:%SZ") if hasattr(ts, "strftime") else str(ts or ""),
                         "quem_nome": nome_de(h.get("quem")) if h.get("quem") else "Alguém", "tipo": h.get("tipo", ""), "valor": int(h.get("valor") or 0)})
        try:
            limite = gp.limite_membros(g)
        except Exception:
            limite = 25
        priv_m, dids = [], []
        for m in g.get("membros", []):
            if m.get("tipo") != "jogador":
                continue
            dids.append(str(m.get("id")))
            try:
                r = _p._coletar(int(m["id"]))
                if r:
                    pu, pr = r
                    priv_m.append({"id": str(m["id"]), "hp": pu.get("hp_atual"), "hp_max": pu.get("hp_total"), "monters": pr.get("monters"),
                                   "nivel": pu.get("nivel"), "rank": (pu.get("rank") or {}).get("rank"), "profissao": pu.get("profissao"),
                                   "status": pu.get("status"), "reputacao": (pu.get("reputacao") or {}).get("titulo"), "honra": (pu.get("honra") or {}).get("titulo")})
            except Exception:
                pass
        saida.append({"nome": g.get("nome", ""), "priv": {"membros": priv_m}, "dids": dids, "dados": {
            "cor": "#%06X" % int(g.get("cor", 0x8E44AD) or 0), "lider": str(g.get("lider") or ""),
            "icone_url": str(g.get("icone_url") or ""), "banner_url": str(g.get("banner_url") or ""),
            "nome": g.get("nome", ""), "tag": g.get("tag", ""), "descricao": g.get("descricao", ""), "lema": g.get("lema", ""),
            "nivel": nivel, "xp": xp, "xp_prox": xp_prox, "cofre": int(g.get("cofre", 0) or 0), "limite": limite,
            "membros": membros, "missoes": {"itens": [{k: it.get(k) for k in ("id", "tipo", "texto", "meta", "atual", "xp", "cofre", "concluida")}
                                                      for it in (g.get("missoes") or {}).get("itens", [])]}, "historico": hist}})
    return saida


@tasks.loop(seconds=60)
async def _ciclo_guildas():
    if not _ligado():
        return
    try:
        lista = await asyncio.to_thread(_montar_guildas)
        h = _p._hash(lista)
        if h == _hash_guildas["h"]:
            return
        agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if lista:
            await _rest("POST", "bot_guildas?on_conflict=nome", [{"nome": x["nome"], "dados": x["dados"], "atualizado": agora} for x in lista],
                        {"Prefer": "resolution=merge-duplicates,return=minimal"})
            try:
                await _rest("POST", "bot_guildas_priv?on_conflict=nome", [{"nome": x["nome"], "dados": x["priv"], "membros": x["dids"], "atualizado": agora} for x in lista],
                            {"Prefer": "resolution=merge-duplicates,return=minimal"})
            except Exception as e:
                _p._avisar(f"detalhes das guildas: {e} (rode o supabase-guildas.sql)")
        existentes = {x["nome"] for x in (await _todos("bot_guildas", "nome"))}
        for sobra in existentes - {x["nome"] for x in lista}:
            await _rest("DELETE", f"bot_guildas?nome=eq.{_q(sobra)}")
            try:
                await _rest("DELETE", f"bot_guildas_priv?nome=eq.{_q(sobra)}")
            except Exception:
                pass
        _hash_guildas["h"] = h
        print(f"[ECONOMIA] ✅ Guildas enviadas ao site: {len(lista)}.")
    except Exception as e:
        _p._avisar(f"guildas: {e} (rode o supabase-jogatina.sql no Supabase)")


# ----------------------------------------------------------------------------
# Avisos do Mestre para o Discord
# ----------------------------------------------------------------------------
@tasks.loop(seconds=20)
async def _ciclo_avisos():
    if not _ligado():
        return
    try:
        fila = await _rest("GET", "site_avisos?select=*&enviado=eq.false&order=criado.asc&limit=5")
        if not fila:
            return
        canal_id = os.getenv("CANAL_AVISOS_SITE", "").strip()
        if not canal_id.isdigit():
            _p._avisar("há avisos do site esperando, mas falta CANAL_AVISOS_SITE (ID do canal do Discord) no .env do bot.")
            return
        import discord
        cli = _p._g.get("bot")
        canal = cli.get_channel(int(canal_id)) if cli else None
        if canal is None:
            _p._avisar("CANAL_AVISOS_SITE não aponta para um canal que o bot enxerga.")
            return
        for av in fila:
            e = discord.Embed(title=_txt(av.get("titulo"), 250), description=str(av.get("texto") or "")[:1800], color=0x8a2323)
            if av.get("link"):
                e.url = str(av["link"])[:300]
                e.set_footer(text="Toque no título para abrir no site")
            await canal.send(embed=e, allowed_mentions=discord.AllowedMentions.none())
            agora = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            await _rest("PATCH", f"site_avisos?id=eq.{_q(av['id'])}&enviado=eq.false", {"enviado": True, "enviado_em": agora}, {"Prefer": "return=minimal"})
            print(f"[ECONOMIA] 📣 Aviso publicado no Discord: {av.get('titulo')}")
    except Exception as e:
        _p._avisar(f"avisos do site: {e} (rode o supabase-jogatina.sql no Supabase)")



async def autoteste():
    if not _ligado():
        print("[ECONOMIA] ⏸️ Desligado (ECONOMIA_SITE=0): sem compras, pagamentos nem selos.")
        return
    url, chave = _p._cfg()
    if not url or not chave:
        return
    try:
        for tab in ("bot_pedidos", "bot_livro", "loja_itens", "contrato_aceites", "bot_catalogo"):
            await _rest("GET", f"{tab}?select=*&limit=1")
        print(f"[ECONOMIA] ✅ Pronto: compras da loja, pagamento de contratos e selos ({SELO_MONTERS} Mønters, máx. {SELO_LIMITE_DIA}/dia).")
    except Exception as e:
        print(f"[ECONOMIA] ❌ {e} (rode o supabase-social.sql no Supabase). Compras e pagamentos pelo site ficam desligados.")
        return
    if not _ciclo_pedidos.is_running():
        _ciclo_pedidos.start()
    if not _ciclo_selos.is_running():
        _ciclo_selos.start()
    if not _ciclo_catalogo.is_running():
        _ciclo_catalogo.start()
    if not _ciclo_grimorio.is_running():
        _ciclo_grimorio.start()
    try:
        import ponte_leilao
        ponte_leilao.iniciar()
    except Exception as e:
        print(f"[ECONOMIA] ⚠️ leilão não iniciou: {e}")
    try:
        import ponte_push
        ponte_push.iniciar()
    except Exception as e:
        print(f"[ECONOMIA] ⚠️ push não iniciou: {e}")
    for _mod in ("ponte_mercado", "ponte_reacoes", "ponte_profissoes", "ponte_oficina", "ponte_descobertas", "clima_profissoes", "pocoes", "ponte_carrinho", "ponte_cenas", "ponte_mapa"):
        try:
            __import__(_mod).iniciar()
        except Exception as e:
            print(f"[ECONOMIA] ⚠️ {_mod} não iniciou: {e}")
    try:
        n = await asyncio.to_thread(_aplicar_forja)
        if n:
            print(f"[ECONOMIA] ⚒️ Forja: {n} criação(ões) do Mestre aplicada(s) ao jogo.")
    except Exception as e:
        print(f"[ECONOMIA] ⚠️ Forja: não consegui aplicar as criações salvas: {type(e).__name__}: {e}")
    try:
        nc = await asyncio.to_thread(_corrigir_catalogo)
        if nc:
            print(f"[ECONOMIA] 📖 Catálogo alinhado ao Livro do Jogador: {nc} ajuste(s).")
    except Exception as e:
        print(f"[ECONOMIA] ⚠️ catálogo: {type(e).__name__}: {e}")
    try:
        ne = await asyncio.to_thread(_aplicar_edicoes)
        if ne:
            print(f"[ECONOMIA] ✏️ {ne} edição(ões) de itens do Mestre reaplicada(s).")
    except Exception as e:
        print(f"[ECONOMIA] ⚠️ edições de itens: {type(e).__name__}: {e}")
    for ciclo in (_ciclo_guildas, _ciclo_avisos, _ciclo_bonus):
        if not ciclo.is_running():
            ciclo.start()
