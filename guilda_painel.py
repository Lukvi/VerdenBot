# guilda_painel.py
"""
Sistema de GUILDAS.

Comandos:
  /guilda                     -> painel privado: sem guilda mostra "Criar guilda" e seus convites; com guilda
                                 abre início, membros, cofre e gerenciar. Administradores podem passar o campo
                                 `nome` para abrir QUALQUER guilda (modo staff).
  /guilda_criar               -> cria a guilda já com ícone e banner por ANEXO (o botão do painel cria sem imagens).
  /guilda_imagem              -> troca ícone/banner por anexo (líder; staff com o campo `guilda`).
  /guilda_ver [nome]          -> cartão público da guilda no canal.
  /guilda_ranking             -> top 10 guildas (nível e XP).
  /guilda_personagem          -> adiciona um personagem seu à sua guilda (nome + imagem opcional).
  /guilda_personagem_remover  -> remove um personagem seu.

Nível, missões e ranking
  * A guilda ganha XP com missões semanais, depósitos no cofre e encomendas entregues pelos membros.
  * Cada nível: +5 vagas e +2% de Mønters nas encomendas dos membros (máx. nível 10).
  * 3 missões por semana (renovam na segunda): entregar encomendas, depositar Mønters, encomendas grandes.
    Concluir uma missão dá XP e Mønters para o cofre automaticamente.

Regras
  * Uma guilda por pessoa. Personagens podem estar em outra guilda que a do dono (cada personagem pertence
    a UMA guilda). Entrada só por CONVITE (24h): a pessoa recebe na DM e também vê no /guilda.
  * Cargos: 👑 Líder (tudo) · 🛡️ Oficial (convida, expulsa membros/personagens, saca até um limite) ·
    🔹 Membro (deposita e vê tudo). O líder não pode sair: transfere a liderança ou dissolve.
  * Cofre: depósito e saque em Mønters, com histórico.
  * Administradores do servidor editam, expulsam e dissolvem qualquer guilda (modo staff).
  * As imagens são guardadas no próprio Mongo (reduzidas), então NÃO expiram como os links do Discord.

Onde ajustar valores: bloco "AJUSTES" logo abaixo (custo de criação, limite de membros...).

Como usar (no FINAL do main.py, antes do `if __name__ == "__main__":`, painel_jogador por último):

    import guilda_painel
    guilda_painel.instalar(bot)

Coleções novas no Mongo (criadas sozinhas): guildas, guilda_imagens, guilda_convites.
"""
import asyncio
import io
import re
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import discord
from discord import app_commands

from database import bancodedados, checar_saldo, alterar_saldo

try:
    from bson import ObjectId
    from bson.binary import Binary
except Exception:  # pragma: no cover
    ObjectId = None
    Binary = bytes

# ============================================================
# AJUSTES
# ============================================================
CUSTO_CRIACAO = 0               # <<< COLOQUE AQUI o valor em Mønters quando quiser cobrar pela criação
DESTINO_CUSTO = 1388935031942287380   # quem recebe o custo (dono da loja). None = o valor some do jogo
MAX_MEMBROS = 25                # jogadores + personagens por guilda (nível 1)
BONUS_MEMBROS_POR_NIVEL = 5     # +5 vagas a cada nível da guilda
NIVEL_MAX_GUILDA = 10
BONUS_ENCOMENDA_POR_NIVEL = 0.02   # +2% de Mønters nas encomendas por nível acima do 1 (máx. +18%)
XP_POR_ENCOMENDA = 2            # XP de guilda por encomenda entregue por um membro
DEPOSITO_POR_XP = 20            # a cada 20 Mønters depositados = 1 XP de guilda (máx. 50 por depósito)
MAX_PERSONAGENS_POR_JOGADOR = 3
LIMITE_SAQUE_OFICIAL = 500      # máximo por saque de um Oficial (líder e staff não têm limite)
CONVITE_HORAS = 24
IMG_MAX_BYTES = 6_000_000       # tamanho máximo do anexo enviado
COR_PADRAO = 0x8E44AD

LIDER, OFICIAL, MEMBRO = "Líder", "Oficial", "Membro"
EMOJI_CARGO = {LIDER: "👑", OFICIAL: "🛡️", MEMBRO: "🔹"}

col_guildas = bancodedados["guildas"]
col_imagens = bancodedados["guilda_imagens"]
col_convites = bancodedados["guilda_convites"]

_RE_NOME = re.compile(r"[\w][\w \-'’.!]{2,29}")
_RE_TAG = re.compile(r"[A-Za-z0-9]{2,5}")
_RE_PERS = re.compile(r"[\w][\w \-'’.!]{1,29}")


def _agora():
    return datetime.now(timezone.utc)


def _oid(gid):
    return ObjectId(gid) if ObjectId and not isinstance(gid, ObjectId) else gid


# ============================================================
# DADOS
# ============================================================
def guilda_de(uid: int):
    return col_guildas.find_one({"membros": {"$elemMatch": {"tipo": "jogador", "id": uid}}})


def guilda_por_id(gid):
    try:
        return col_guildas.find_one({"_id": _oid(gid)})
    except Exception:
        return None


def guilda_por_nome(nome: str):
    return col_guildas.find_one({"nome_lower": (nome or "").strip().lower()})


def cargo_de(g, uid: int):
    for m in g["membros"]:
        if m["tipo"] == "jogador" and m["id"] == uid:
            return m["cargo"]
    return None


def _jogadores(g):
    return [m for m in g["membros"] if m["tipo"] == "jogador"]


def _personagens(g):
    return [m for m in g["membros"] if m["tipo"] == "personagem"]


def _nome_txt(client, uid: int) -> str:
    u = client.get_user(uid)
    return (u.display_name if u else f"Jogador {str(uid)[-4:]}")[:80]


def _limpa(txt: str, limite: int) -> str:
    txt = (txt or "").strip()
    txt = txt.replace("@everyone", "everyone").replace("@here", "here")
    return txt[:limite]


def _cor(txt):
    try:
        t = (txt or "").strip().lstrip("#")
        v = int(t, 16)
        return v if 0 <= v <= 0xFFFFFF and len(t) in (3, 6) else None
    except Exception:
        return None


def _validar_nome(nome: str):
    nome = (nome or "").strip()
    if not _RE_NOME.fullmatch(nome) or "@" in nome:
        return "O nome deve ter de 3 a 30 caracteres (letras, números, espaço e - ' . !)."
    return None


def _validar_tag(tag: str):
    if not _RE_TAG.fullmatch((tag or "").strip()):
        return "A tag deve ter de 2 a 5 letras ou números."
    return None


# ---------------- imagens ----------------
def _processar(raw: bytes, tipo: str):
    """Reduz a imagem (ícone 256x256, banner 960x320) e devolve (bytes, ext)."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        if len(raw) > 1_500_000:
            raise ValueError("Imagem grande demais (sem o Pillow instalado o limite é 1,5 MB).")
        return raw, "png"
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception:
        raise ValueError("Não consegui ler essa imagem. Use PNG, JPG ou WEBP.")
    buf = io.BytesIO()
    if tipo == "icone":
        im = ImageOps.fit(im.convert("RGBA"), (256, 256), Image.LANCZOS)
        im.save(buf, "PNG", optimize=True)
        return buf.getvalue(), "png"
    im = ImageOps.fit(im.convert("RGB"), (960, 320), Image.LANCZOS)
    im.save(buf, "JPEG", quality=85)
    return buf.getvalue(), "jpg"


async def _ler_anexo(att: discord.Attachment, tipo: str):
    if not (att.content_type or "").startswith("image/"):
        raise ValueError("O anexo precisa ser uma imagem (PNG, JPG ou WEBP).")
    if att.size > IMG_MAX_BYTES:
        raise ValueError("Imagem grande demais (máx. 6 MB).")
    raw = await att.read()
    return await asyncio.to_thread(_processar, raw, tipo)


def salvar_imagem(gid, tipo: str, dados: bytes, ext: str):
    col_imagens.replace_one(
        {"gid": str(gid), "tipo": tipo},
        {"gid": str(gid), "tipo": tipo, "ext": ext, "dados": Binary(dados)}, upsert=True)


def arquivo_imagem(gid, tipo: str):
    """-> (discord.File, 'attachment://nome') ou (None, None)."""
    d = col_imagens.find_one({"gid": str(gid), "tipo": tipo})
    if not d:
        return None, None
    nome = f"{tipo.replace(':', '_')}.{d.get('ext', 'png')}"
    return discord.File(io.BytesIO(bytes(d["dados"])), filename=nome), f"attachment://{nome}"


# ---------------- operações ----------------
def criar_guilda(user, nome, tag, descricao, lema):
    if guilda_de(user.id):
        return None, "Você já está em uma guilda."
    erro = _validar_nome(nome) or _validar_tag(tag)
    if erro:
        return None, erro
    if CUSTO_CRIACAO > 0 and checar_saldo(user) < CUSTO_CRIACAO:
        return None, f"Criar uma guilda custa **{CUSTO_CRIACAO} Mønters**."
    doc = {
        "nome": nome.strip(), "nome_lower": nome.strip().lower(),
        "tag": tag.strip().upper(), "tag_lower": tag.strip().lower(),
        "descricao": _limpa(descricao, 300) or "Sem descrição ainda.",
        "lema": _limpa(lema, 80), "cor": COR_PADRAO, "lider": user.id,
        "criada": _agora(), "cofre": 0, "historico": [],
        "membros": [{"tipo": "jogador", "id": user.id, "cargo": LIDER, "desde": _agora()}],
    }
    try:
        res = col_guildas.insert_one(doc)
    except Exception as e:
        if "duplicate" in str(e).lower() or "E11000" in str(e):
            return None, "Já existe uma guilda com esse nome ou essa tag."
        raise
    if CUSTO_CRIACAO > 0:
        alterar_saldo(user, -CUSTO_CRIACAO)
        if DESTINO_CUSTO:
            alterar_saldo(SimpleNamespace(id=DESTINO_CUSTO), CUSTO_CRIACAO)
    doc["_id"] = res.inserted_id
    return doc, None


def dissolver(g):
    col_guildas.delete_one({"_id": g["_id"]})
    col_imagens.delete_many({"gid": str(g["_id"])})
    col_convites.delete_many({"gid": str(g["_id"])})


def remover_jogador(gid, uid: int):
    """Tira o jogador E os personagens dele da guilda."""
    col_guildas.update_one({"_id": _oid(gid)}, {"$pull": {"membros": {"$or": [
        {"tipo": "jogador", "id": uid}, {"tipo": "personagem", "dono": uid}]}}})
    _limpar_orfas(gid)   # apaga as imagens dos personagens que saíram junto


def _limpar_orfas(gid):
    g = guilda_por_id(gid)
    if not g:
        return
    vivos = {f"p:{p['pid']}" for p in _personagens(g)}
    for d in col_imagens.find({"gid": str(gid), "tipo": {"$regex": "^p:"}}, {"tipo": 1}):
        if d["tipo"] not in vivos:
            col_imagens.delete_one({"_id": d["_id"]})


def remover_personagem(gid, pid: str):
    col_guildas.update_one({"_id": _oid(gid)}, {"$pull": {"membros": {"tipo": "personagem", "pid": pid}}})
    col_imagens.delete_one({"gid": str(gid), "tipo": f"p:{pid}"})


def mudar_cargo(gid, uid: int, cargo: str):
    col_guildas.update_one({"_id": _oid(gid)}, {"$set": {"membros.$[a].cargo": cargo}},
                           array_filters=[{"a.tipo": "jogador", "a.id": uid}])


def passar_lideranca(g, novo: int):
    antigo = g["lider"]
    col_guildas.update_one(
        {"_id": g["_id"]},
        {"$set": {"membros.$[a].cargo": OFICIAL, "membros.$[b].cargo": LIDER, "lider": novo}},
        array_filters=[{"a.tipo": "jogador", "a.id": antigo}, {"b.tipo": "jogador", "b.id": novo}])


def xp_para_subir(nivel: int) -> int:
    """XP de guilda para sair do nível `nivel` (nível 1 -> 300, nível 5 -> 1500...)."""
    return 300 * max(1, nivel)


def nivel_info(g):
    """(nível, xp no nível atual, xp necessário). No nível máximo devolve (NIVEL_MAX_GUILDA, 0, 0)."""
    xp = int(g.get("xp", 0))
    nivel = 1
    while nivel < NIVEL_MAX_GUILDA and xp >= xp_para_subir(nivel):
        xp -= xp_para_subir(nivel)
        nivel += 1
    if nivel >= NIVEL_MAX_GUILDA:
        return NIVEL_MAX_GUILDA, 0, 0
    return nivel, xp, xp_para_subir(nivel)


def limite_membros(g) -> int:
    return MAX_MEMBROS + BONUS_MEMBROS_POR_NIVEL * (nivel_info(g)[0] - 1)


def dar_xp_guilda(gid, xp: int):
    if xp > 0:
        col_guildas.update_one({"_id": _oid(gid)}, {"$inc": {"xp": int(xp)}})


def _barra(atual, total, t=14):
    cheio = int(max(0, min(1, atual / total if total else 1)) * t)
    return "▰" * cheio + "▱" * (t - cheio)


# ---------------- missões semanais ----------------
def _chave_semana() -> str:
    ano, sem, _ = (_agora() - timedelta(hours=3)).isocalendar()
    return f"s:{ano}-W{sem:02d}"


def _gerar_missoes(g) -> list:
    n = max(1, len(_jogadores(g)))
    return [
        {"id": "enc", "tipo": "encomenda", "texto": "Entregar encomendas de profissão",
         "meta": min(60, 3 + 2 * n), "atual": 0, "xp": 60, "cofre": 50 + 10 * n, "concluida": False},
        {"id": "dep", "tipo": "deposito", "texto": "Depositar Mønters no cofre",
         "meta": min(5000, 100 * n), "atual": 0, "xp": 50, "cofre": 0, "concluida": False},
        {"id": "sem", "tipo": "semanal", "texto": "Entregar encomendas grandes da semana",
         "meta": max(1, (n + 1) // 2), "atual": 0, "xp": 80, "cofre": 100 + 20 * n, "concluida": False},
    ]


def garantir_missoes(g):
    """Garante as missões da semana atual (renovam toda segunda). Devolve a guilda atualizada."""
    chave = _chave_semana()
    if (g.get("missoes") or {}).get("chave") == chave:
        return g
    col_guildas.update_one({"_id": g["_id"], "missoes.chave": {"$ne": chave}},
                           {"$set": {"missoes": {"chave": chave, "itens": _gerar_missoes(g)}}})
    return guilda_por_id(g["_id"]) or g


def progresso(uid: int, tipo: str, qtd: int = 1):
    """Chamado pelos outros módulos (encomendas, cofre). Nunca levanta erro."""
    try:
        g = guilda_de(uid)
        if not g or qtd <= 0:
            return
        g = garantir_missoes(g)
        col_guildas.update_one({"_id": g["_id"]}, {"$inc": {"missoes.itens.$[m].atual": int(qtd)}},
                               array_filters=[{"m.tipo": tipo, "m.concluida": False}])
        if tipo == "encomenda":
            dar_xp_guilda(g["_id"], XP_POR_ENCOMENDA * qtd)
        g = guilda_por_id(g["_id"])
        for it in (g.get("missoes") or {}).get("itens", []):
            if it["concluida"] or it["atual"] < it["meta"]:
                continue
            res = col_guildas.update_one(
                {"_id": g["_id"]},
                {"$set": {"missoes.itens.$[m].concluida": True}, "$inc": {"cofre": it["cofre"], "xp": it["xp"]}},
                array_filters=[{"m.id": it["id"], "m.concluida": False}])
            if res.modified_count == 1 and it["cofre"]:
                _historico(g["_id"], uid, "missao", it["cofre"])
    except Exception as e:
        print(f"[GUILDA] Erro ao registrar progresso: {e}")


def bonus_encomenda(uid: int) -> float:
    """Multiplicador das recompensas de encomenda para membros de guilda (1.0 = sem bônus)."""
    try:
        g = guilda_de(uid)
        if not g:
            return 1.0
        return 1.0 + BONUS_ENCOMENDA_POR_NIVEL * (nivel_info(g)[0] - 1)
    except Exception:
        return 1.0


def entrar(gid, uid: int):
    """Adiciona como Membro respeitando o limite. True se entrou."""
    g = guilda_por_id(gid)
    if not g:
        return False
    res = col_guildas.update_one(
        {"_id": _oid(gid), f"membros.{limite_membros(g) - 1}": {"$exists": False}},
        {"$push": {"membros": {"tipo": "jogador", "id": uid, "cargo": MEMBRO, "desde": _agora()}}})
    return res.modified_count == 1


def _historico(gid, quem: int, tipo: str, valor: int):
    col_guildas.update_one({"_id": _oid(gid)}, {"$push": {"historico": {
        "$each": [{"ts": _agora(), "quem": quem, "tipo": tipo, "valor": valor}], "$slice": -20}}})


def depositar(user, g, valor: int):
    if valor <= 0:
        return "Valor inválido."
    if checar_saldo(user) < valor:
        return "Saldo insuficiente."
    alterar_saldo(user, -valor)
    col_guildas.update_one({"_id": g["_id"]}, {"$inc": {"cofre": valor}})
    _historico(g["_id"], user.id, "deposito", valor)
    dar_xp_guilda(g["_id"], min(50, valor // DEPOSITO_POR_XP))
    progresso(user.id, "deposito", valor)
    return None


def sacar(user, g, valor: int, limite):
    if valor <= 0:
        return "Valor inválido."
    if limite is not None and valor > limite:
        return f"Oficiais podem sacar no máximo **{limite} Mønters** por vez."
    res = col_guildas.update_one({"_id": g["_id"], "cofre": {"$gte": valor}}, {"$inc": {"cofre": -valor}})
    if res.modified_count != 1:
        return "O cofre não tem esse valor."
    alterar_saldo(user, valor)
    _historico(g["_id"], user.id, "saque", valor)
    return None


def convidar(g, de: int, alvo: int):
    if alvo == de:
        return "Você não pode convidar a si mesmo."
    if guilda_de(alvo):
        return "Essa pessoa já está em uma guilda."
    if len(g["membros"]) >= limite_membros(g):
        return "A guilda está cheia."
    gid = str(g["_id"])
    if col_convites.find_one({"gid": gid, "alvo": alvo, "expira": {"$gt": _agora()}}):
        return "Essa pessoa já tem um convite pendente da sua guilda."
    col_convites.insert_one({"gid": gid, "guilda_nome": g["nome"], "alvo": alvo, "de": de,
                             "expira": _agora() + timedelta(hours=CONVITE_HORAS)})
    return None


def convites_de(uid: int) -> list:
    return list(col_convites.find({"alvo": uid, "expira": {"$gt": _agora()}}).limit(5))


def aceitar_convite(user, cid):
    conv = col_convites.find_one({"_id": _oid(cid)})
    if not conv or conv["alvo"] != user.id:
        return None, "Esse convite não existe mais."
    exp = conv["expira"] if conv["expira"].tzinfo else conv["expira"].replace(tzinfo=timezone.utc)
    if exp <= _agora():
        col_convites.delete_one({"_id": conv["_id"]})
        return None, "Esse convite expirou."
    if guilda_de(user.id):
        return None, "Você já está em uma guilda."
    g = guilda_por_id(conv["gid"])
    if not g:
        col_convites.delete_one({"_id": conv["_id"]})
        return None, "Essa guilda não existe mais."
    if not entrar(g["_id"], user.id):
        return None, "A guilda está cheia."
    col_convites.delete_many({"alvo": user.id})
    return g, None


def recusar_convite(user, cid):
    col_convites.delete_one({"_id": _oid(cid), "alvo": user.id})


# ============================================================
# COMPONENTES
# ============================================================
def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


class _Btn(discord.ui.Button):
    def __init__(self, label, emoji, estilo, fn, desligado=False):
        super().__init__(label=label, emoji=emoji, style=estilo, disabled=desligado)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction)
        except Exception as e:
            print(f"[GUILDA] Erro no botão: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Algo deu errado.", ephemeral=True)


class _Sel(discord.ui.Select):
    def __init__(self, placeholder, opcoes, fn):
        super().__init__(placeholder=placeholder, options=opcoes)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction, self.values[0])
        except Exception as e:
            print(f"[GUILDA] Erro no menu: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Algo deu errado.", ephemeral=True)


class _UserSel(discord.ui.UserSelect):
    def __init__(self, placeholder, fn):
        super().__init__(placeholder=placeholder, min_values=1, max_values=1)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction, self.values[0])
        except Exception as e:
            print(f"[GUILDA] Erro no seletor: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Algo deu errado.", ephemeral=True)


def _galeria(url):
    try:
        return discord.ui.MediaGallery(discord.MediaGalleryItem(media=url))
    except Exception:
        return None


def cartao_guilda(g, com_id=True):
    """Container com banner, ícone e dados. Devolve (container, [arquivos])."""
    arquivos = []
    c = discord.ui.Container(accent_colour=discord.Colour(g.get("cor", COR_PADRAO)))
    fb, ub = arquivo_imagem(g["_id"], "banner")
    if fb:
        gal = _galeria(ub)
        if gal:
            c.add_item(gal)
            arquivos.append(fb)
    fi, ui_ = arquivo_imagem(g["_id"], "icone")
    jog, pers = len(_jogadores(g)), len(_personagens(g))
    desde = g["criada"].strftime("%d/%m/%Y") if isinstance(g.get("criada"), datetime) else "?"
    texto = (f"# {g['nome']} `[{g['tag']}]`\n"
             + (f"*{g['lema']}*\n" if g.get("lema") else "")
             + f"\n{g['descricao']}\n\n"
             f"👑 **Líder:** <@{g['lider']}>\n"
             f"⭐ **Nível {nivel_info(g)[0]}**" + (f" · `{_barra(nivel_info(g)[1], nivel_info(g)[2])}` {nivel_info(g)[1]}/{nivel_info(g)[2]} XP" if nivel_info(g)[2] else " · nível máximo") + "\n"
             f"👥 **Membros:** {jog + pers}/{limite_membros(g)}" + (f" (🎭 {pers} personagem(ns))" if pers else "") + "\n"
             f"💰 **Cofre:** {g.get('cofre', 0)} Mønters\n"
             f"📅 **Fundada em:** {desde}")
    if fi:
        c.add_item(discord.ui.Section(discord.ui.TextDisplay(texto), accessory=discord.ui.Thumbnail(ui_)))
        arquivos.append(fi)
    else:
        c.add_item(discord.ui.TextDisplay(texto))
    return c, arquivos


# ============================================================
# MODAIS
# ============================================================
class EditarModal(discord.ui.Modal, title="Editar guilda"):
    def __init__(self, painel, g):
        super().__init__()
        self.painel = painel
        self.nome = discord.ui.TextInput(label="Nome", default=g["nome"], min_length=3, max_length=30)
        self.tag = discord.ui.TextInput(label="Tag (2 a 5 letras/números)", default=g["tag"], min_length=2, max_length=5)
        self.lema = discord.ui.TextInput(label="Lema", default=g.get("lema", ""), required=False, max_length=80)
        self.desc = discord.ui.TextInput(label="Descrição", default=g["descricao"], style=discord.TextStyle.paragraph,
                                         max_length=300)
        self.cor = discord.ui.TextInput(label="Cor (hex, ex.: #8E44AD)", default=f"#{g.get('cor', COR_PADRAO):06X}",
                                        required=False, max_length=7)
        for x in (self.nome, self.tag, self.lema, self.desc, self.cor):
            self.add_item(x)

    async def on_submit(self, interaction: discord.Interaction):
        g = guilda_por_id(self.painel.gid)
        if not g:
            return await interaction.response.send_message("Guilda não encontrada.", ephemeral=True)
        nome, tag = self.nome.value.strip(), self.tag.value.strip().upper()
        erro = _validar_nome(nome) or _validar_tag(tag)
        cor = _cor(self.cor.value) if self.cor.value.strip() else g.get("cor", COR_PADRAO)
        if not erro and cor is None:
            erro = "Cor inválida. Use algo como #8E44AD."
        if not erro:
            outro = col_guildas.find_one({"$or": [{"nome_lower": nome.lower()}, {"tag_lower": tag.lower()}],
                                          "_id": {"$ne": g["_id"]}})
            if outro:
                erro = "Já existe outra guilda com esse nome ou tag."
        if erro:
            return await self.painel._ir(interaction, aviso=f"❌ {erro}")
        col_guildas.update_one({"_id": g["_id"]}, {"$set": {
            "nome": nome, "nome_lower": nome.lower(), "tag": tag, "tag_lower": tag.lower(),
            "lema": _limpa(self.lema.value, 80), "descricao": _limpa(self.desc.value, 300) or "Sem descrição ainda.",
            "cor": cor}})
        await self.painel._ir(interaction, aviso="✅ Guilda atualizada.")


class CriarModal(discord.ui.Modal, title="Criar guilda"):
    def __init__(self):
        super().__init__()
        self.nome = discord.ui.TextInput(label="Nome da guilda", min_length=3, max_length=30)
        self.tag = discord.ui.TextInput(label="Tag (2 a 5 letras/números)", min_length=2, max_length=5, placeholder="VRD")
        self.lema = discord.ui.TextInput(label="Lema", required=False, max_length=80)
        self.desc = discord.ui.TextInput(label="Descrição", required=False, style=discord.TextStyle.paragraph, max_length=300)
        for x in (self.nome, self.tag, self.lema, self.desc):
            self.add_item(x)

    async def on_submit(self, interaction: discord.Interaction):
        g, erro = criar_guilda(interaction.user, self.nome.value, self.tag.value, self.desc.value, self.lema.value)
        if erro:
            v = SemGuildaLayout(interaction.client, interaction.user, aviso=f"❌ {erro}")
            return await interaction.response.edit_message(view=v, attachments=[])
        v = GuildaLayout(interaction.client, interaction.user, g["_id"],
                         aviso=f"🎉 Guilda **{g['nome']}** criada! Para colocar ícone e banner, use `/guilda_imagem` "
                               f"(anexo) · para convidar gente, abra a aba **Gerenciar**.")
        await interaction.response.edit_message(view=v, attachments=[])


class ValorModal(discord.ui.Modal):
    def __init__(self, painel, modo: str):
        super().__init__(title="Depositar no cofre" if modo == "dep" else "Sacar do cofre")
        self.painel, self.modo = painel, modo
        self.valor = discord.ui.TextInput(label="Valor em Mønters", placeholder="Ex.: 100", max_length=9)
        self.add_item(self.valor)

    async def on_submit(self, interaction: discord.Interaction):
        txt = re.sub(r"[.,\s]", "", self.valor.value)
        if not txt.isdigit() or int(txt) <= 0:
            return await self.painel._ir(interaction, aviso="❌ Digite um número maior que zero.")
        v = int(txt)
        g = guilda_por_id(self.painel.gid)
        if not g:
            return await interaction.response.send_message("Guilda não encontrada.", ephemeral=True)
        if self.modo == "dep":
            erro = depositar(interaction.user, g, v)
            ok = f"✅ Você depositou **{v} Mønters** no cofre."
        else:
            if not self.painel.pode_sacar:
                erro = "Você não tem permissão para sacar."
            else:
                erro = sacar(interaction.user, g, v, self.painel.limite_saque)
            ok = f"✅ Você sacou **{v} Mønters** do cofre."
        await self.painel._ir(interaction, aviso=f"❌ {erro}" if erro else ok)


# ============================================================
# PAINEL
# ============================================================
ABAS = [("inicio", "Início", "🏰"), ("membros", "Membros", "👥"), ("missoes", "Missões", "📋"),
        ("cofre", "Cofre", "💰"), ("gerir", "Gerenciar", "⚙️")]


class GuildaLayout(discord.ui.LayoutView):
    def __init__(self, client, user, gid, aba="inicio", staff=False, aviso="", sel=None, conf=None):
        super().__init__(timeout=900)
        self.client, self.user, self.gid, self.staff = client, user, gid, staff
        self.aba, self.sel, self.conf = aba, sel, conf
        self.files = []
        g = guilda_por_id(gid)
        B = discord.ButtonStyle

        if not g:
            c = discord.ui.Container(accent_colour=discord.Colour(COR_PADRAO))
            c.add_item(discord.ui.TextDisplay("# 🏰 Guilda\nEssa guilda não existe mais."))
            self.add_item(c)
            return

        self.cargo = LIDER if staff else cargo_de(g, user.id)
        if self.cargo is None:                      # foi expulso enquanto o painel estava aberto
            c = discord.ui.Container(accent_colour=discord.Colour(COR_PADRAO))
            c.add_item(discord.ui.TextDisplay("# 🏰 Guilda\nVocê não faz mais parte dessa guilda."))
            self.add_item(c)
            return
        self.pode_gerir = self.cargo in (LIDER, OFICIAL)
        self.eh_lider = self.cargo == LIDER
        self.pode_sacar = self.pode_gerir
        self.limite_saque = None if (self.eh_lider or staff) else LIMITE_SAQUE_OFICIAL
        if aba == "gerir" and not self.pode_gerir:
            self.aba = aba = "inicio"
        if sel and not self._alvo(g, sel):
            self.sel = sel = None

        if aba == "inicio":
            c, self.files = cartao_guilda(g)
        else:
            c = discord.ui.Container(accent_colour=discord.Colour(g.get("cor", COR_PADRAO)))
            c.add_item(discord.ui.TextDisplay(f"# 🏰 {g['nome']} `[{g['tag']}]`"))
        c.add_item(_sep())
        if staff:
            c.add_item(discord.ui.TextDisplay("🛡️ **Modo staff** — você age como líder desta guilda."))
        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))
            c.add_item(_sep())

        if aba == "inicio":
            self._inicio(c, g, B)
        elif aba == "membros":
            self._membros(c, g)
        elif aba == "missoes":
            self._missoes(c, garantir_missoes(g))
        elif aba == "cofre":
            self._cofre(c, g, B)
        else:
            self._gerir(c, g, B)

        # navegação
        nav = discord.ui.ActionRow()
        for chave, nome, em in ABAS:
            if chave == "gerir" and not self.pode_gerir:
                continue
            nav.add_item(_Btn(nome, em, B.primary if chave == aba else B.secondary,
                              lambda i, k=chave: self._ir(i, aba=k, sel=None, conf=None, aviso=""),
                              desligado=(chave == aba)))
        c.add_item(nav)
        c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
        self.add_item(c)

    # ---------- utilidades ----------
    def _alvo(self, g, sel: str):
        """Procura o membro 'j:<id>' ou 'p:<pid>' dentro da guilda."""
        try:
            tipo, ident = sel.split(":", 1)
        except ValueError:
            return None
        for m in g["membros"]:
            if tipo == "j" and m["tipo"] == "jogador" and str(m["id"]) == ident:
                return m
            if tipo == "p" and m["tipo"] == "personagem" and m["pid"] == ident:
                return m
        return None

    def _opcoes_membros(self, g):
        ordem = {LIDER: 0, OFICIAL: 1, MEMBRO: 2}
        jog = sorted(_jogadores(g), key=lambda m: ordem.get(m["cargo"], 3))
        ops = []
        for m in jog:
            ops.append(discord.SelectOption(
                label=_nome_txt(self.client, m["id"]), value=f"j:{m['id']}", emoji=EMOJI_CARGO[m["cargo"]],
                description=m["cargo"], default=(self.sel == f"j:{m['id']}")))
        for p in _personagens(g):
            ops.append(discord.SelectOption(
                label=p["nome"][:100], value=f"p:{p['pid']}", emoji="🎭",
                description=f"Personagem de {_nome_txt(self.client, p['dono'])}"[:100],
                default=(self.sel == f"p:{p['pid']}")))
        return ops[:25]

    async def _ir(self, i: discord.Interaction, **mud):
        est = dict(aba=self.aba, sel=self.sel, conf=None, aviso="")
        est.update(mud)
        v = GuildaLayout(i.client, self.user, self.gid, staff=self.staff, **est)
        if i.response.is_done():
            await i.edit_original_response(view=v, attachments=v.files)
        else:
            await i.response.edit_message(view=v, attachments=v.files)

    # ---------- abas ----------
    def _inicio(self, c, g, B):
        r = discord.ui.ActionRow()
        if self.conf in ("sair", "dissolver"):
            txt = ("⚠️ **Dissolver a guilda?** Todos serão removidos, o cofre e as imagens são perdidos."
                   if self.conf == "dissolver" else "⚠️ **Sair da guilda?** Seus personagens saem junto.")
            c.add_item(discord.ui.TextDisplay(txt))
            r.add_item(_Btn("Confirmar", "✅", B.danger, lambda i: self._exec(i, self.conf)))
            r.add_item(_Btn("Cancelar", "✖️", B.secondary, lambda i: self._ir(i, conf=None)))
        elif self.eh_lider:
            r.add_item(_Btn("Dissolver guilda", "💥", B.danger, lambda i: self._ir(i, conf="dissolver")))
        else:
            r.add_item(_Btn("Sair da guilda", "🚪", B.danger, lambda i: self._ir(i, conf="sair")))
        c.add_item(r)

    def _membros(self, c, g):
        ordem = {LIDER: 0, OFICIAL: 1, MEMBRO: 2}
        linhas = []
        for m in sorted(_jogadores(g), key=lambda m: ordem.get(m["cargo"], 3)):
            linhas.append(f"{EMOJI_CARGO[m['cargo']]} <@{m['id']}> — {m['cargo']}")
        for p in _personagens(g):
            linhas.append(f"🎭 **{p['nome']}** — personagem de <@{p['dono']}>")
        c.add_item(discord.ui.TextDisplay(
            f"### 👥 Membros ({len(g['membros'])}/{limite_membros(g)})\n" + "\n".join(linhas)))
        c.add_item(discord.ui.TextDisplay(
            "-# Para adicionar um personagem seu: `/guilda_personagem`. Para remover: `/guilda_personagem_remover`."))
        c.add_item(_sep())
        r = discord.ui.ActionRow()
        r.add_item(_Sel("Ver detalhes de um membro...", self._opcoes_membros(g), lambda i, v: self._ir(i, sel=v)))
        c.add_item(r)
        alvo = self._alvo(g, self.sel) if self.sel else None
        if alvo:
            if alvo["tipo"] == "personagem":
                f, url = arquivo_imagem(g["_id"], f"p:{alvo['pid']}")
                txt = (f"## 🎭 {alvo['nome']}\nPersonagem de <@{alvo['dono']}>\n"
                       f"Na guilda desde {alvo['desde'].strftime('%d/%m/%Y') if isinstance(alvo.get('desde'), datetime) else '?'}")
                if f:
                    c.add_item(discord.ui.Section(discord.ui.TextDisplay(txt), accessory=discord.ui.Thumbnail(url)))
                    self.files.append(f)
                else:
                    c.add_item(discord.ui.TextDisplay(txt))
            else:
                c.add_item(discord.ui.Section(
                    discord.ui.TextDisplay(
                        f"## {EMOJI_CARGO[alvo['cargo']]} <@{alvo['id']}>\n**{alvo['cargo']}** · na guilda desde "
                        f"{alvo['desde'].strftime('%d/%m/%Y') if isinstance(alvo.get('desde'), datetime) else '?'}"),
                    accessory=discord.ui.Thumbnail(
                        (self.client.get_user(alvo["id"]).display_avatar.url if self.client.get_user(alvo["id"])
                         else "https://cdn.discordapp.com/embed/avatars/0.png"))))

    def _missoes(self, c, g):
        nivel, xp, precisa = nivel_info(g)
        barra = (f"`{_barra(xp, precisa)}` {xp}/{precisa} XP" if precisa else "**nível máximo!**")
        c.add_item(discord.ui.TextDisplay(
            f"### ⭐ Nível {nivel} da guilda\n{barra}\n"
            f"👥 Limite de membros: **{limite_membros(g)}** · 📦 Bônus nas encomendas: "
            f"**+{int(round(BONUS_ENCOMENDA_POR_NIVEL * (nivel - 1) * 100))}%**\n"
            f"-# A guilda ganha XP com missões, depósitos no cofre e encomendas entregues pelos membros."))
        c.add_item(_sep())
        linhas = []
        for it in g["missoes"]["itens"]:
            marca = "✅" if it["concluida"] else "🎯"
            atual = min(it["atual"], it["meta"])
            premio = f"✨ {it['xp']} XP" + (f" · 💰 {it['cofre']} no cofre" if it["cofre"] else "")
            linhas.append(f"{marca} **{it['texto']}**\n　`{_barra(atual, it['meta'], 10)}` {atual}/{it['meta']} · {premio}")
        c.add_item(discord.ui.TextDisplay("### 📋 Missões da semana\n" + "\n".join(linhas)
                                          + "\n-# Renovam toda segunda-feira (horário de Brasília)."))

    def _cofre(self, c, g, B):
        linhas = []
        for h in reversed(g.get("historico", [])[-8:]):
            sinal, em = {"deposito": ("+", "📥"), "missao": ("+", "🎯")}.get(h["tipo"], ("-", "📤"))
            quando = h["ts"].strftime("%d/%m %H:%M") if isinstance(h.get("ts"), datetime) else ""
            linhas.append(f"{em} <@{h['quem']}> {sinal}{h['valor']} · {quando}")
        c.add_item(discord.ui.TextDisplay(
            f"### 💰 Cofre da guilda\n## {g.get('cofre', 0)} Mønters\n"
            f"Seu saldo: **{checar_saldo(self.user)}** Mønters\n\n"
            + ("**Últimos movimentos**\n" + "\n".join(linhas) if linhas else "_Nenhum movimento ainda._")
            + (f"\n\n-# Oficiais podem sacar até {LIMITE_SAQUE_OFICIAL} por vez." if self.cargo == OFICIAL else "")))
        r = discord.ui.ActionRow()
        r.add_item(_Btn("Depositar", "📥", B.success, lambda i: i.response.send_modal(ValorModal(self, "dep"))))
        r.add_item(_Btn("Sacar", "📤", B.primary, lambda i: i.response.send_modal(ValorModal(self, "saq")),
                        desligado=not self.pode_sacar))
        c.add_item(r)

    def _gerir(self, c, g, B):
        c.add_item(discord.ui.TextDisplay(
            "### ⚙️ Gerenciar\nConvide pessoas, edite a guilda e cuide dos membros.\n"
            "-# Troque o ícone e o banner com `/guilda_imagem` (por anexo)."))
        r = discord.ui.ActionRow()
        r.add_item(_Btn("Editar informações", "✏️", B.primary, lambda i: i.response.send_modal(EditarModal(self, g)),
                        desligado=not self.eh_lider))
        c.add_item(r)
        r = discord.ui.ActionRow()
        r.add_item(_UserSel("Convidar alguém para a guilda...", self._convidar))
        c.add_item(r)
        c.add_item(_sep())
        r = discord.ui.ActionRow()
        r.add_item(_Sel("Escolha um membro para gerenciar...", self._opcoes_membros(g), lambda i, v: self._ir(i, sel=v)))
        c.add_item(r)

        alvo = self._alvo(g, self.sel) if self.sel else None
        if not alvo:
            return
        eh_pers = alvo["tipo"] == "personagem"
        nome = alvo["nome"] if eh_pers else f"<@{alvo['id']}>"
        if not eh_pers and alvo["cargo"] == LIDER:
            c.add_item(discord.ui.TextDisplay(f"{EMOJI_CARGO[LIDER]} {nome} é o líder. Transfira a liderança para outra pessoa antes de mudar isso."))
            return
        c.add_item(discord.ui.TextDisplay(f"**Selecionado:** {'🎭' if eh_pers else EMOJI_CARGO[alvo['cargo']]} {nome}"))

        if self.conf and self.conf.startswith(("expulsar", "lider")):
            c.add_item(discord.ui.TextDisplay(
                "⚠️ **Expulsar " + nome + "?**" if self.conf.startswith("expulsar")
                else f"⚠️ **Passar a liderança para {nome}?** Você vira Oficial."))
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Confirmar", "✅", B.danger, lambda i: self._exec(i, self.conf)))
            r.add_item(_Btn("Cancelar", "✖️", B.secondary, lambda i: self._ir(i, conf=None)))
            c.add_item(r)
            return

        r = discord.ui.ActionRow()
        if not eh_pers:
            if alvo["cargo"] == MEMBRO:
                r.add_item(_Btn("Promover a Oficial", "⬆️", B.success, lambda i: self._exec(i, "promover"),
                                desligado=not self.eh_lider))
            else:
                r.add_item(_Btn("Rebaixar a Membro", "⬇️", B.secondary, lambda i: self._exec(i, "rebaixar"),
                                desligado=not self.eh_lider))
            r.add_item(_Btn("Tornar líder", "👑", B.primary, lambda i: self._ir(i, conf="lider"),
                            desligado=not self.eh_lider))
        pode_expulsar = self.eh_lider or (self.cargo == OFICIAL and (eh_pers or alvo["cargo"] == MEMBRO))
        r.add_item(_Btn("Expulsar", "🚫", B.danger, lambda i: self._ir(i, conf="expulsar"),
                        desligado=not pode_expulsar))
        c.add_item(r)

    # ---------- ações ----------
    async def _convidar(self, i: discord.Interaction, alvo):
        g = guilda_por_id(self.gid)
        if not g or not self.pode_gerir:
            return await self._ir(i, aviso="❌ Você não pode convidar.")
        if alvo.bot:
            return await self._ir(i, aviso="❌ Bots não entram em guildas.")
        erro = convidar(g, self.user.id, alvo.id)
        if erro:
            return await self._ir(i, aviso=f"❌ {erro}")
        # tenta avisar por DM; se não der, a pessoa ainda vê o convite no /guilda
        dm_ok = True
        try:
            conv = col_convites.find_one({"gid": str(g["_id"]), "alvo": alvo.id})
            await alvo.send(view=ConviteDM(alvo, conv, g, self.user))
        except Exception:
            dm_ok = False
        await self._ir(i, aviso=f"✅ Convite enviado para <@{alvo.id}>."
                       + ("" if dm_ok else " (DM fechada: peça para ele usar `/guilda`.)"))

    async def _exec(self, i: discord.Interaction, acao: str):
        g = guilda_por_id(self.gid)
        if not g:
            return await self._ir(i, aviso="❌ Guilda não encontrada.")

        if acao == "sair":
            if self.cargo == LIDER and not self.staff:
                return await self._ir(i, aviso="❌ O líder não pode sair. Passe a liderança ou dissolva.")
            remover_jogador(g["_id"], self.user.id)
            return await i.response.edit_message(view=_msg_layout("🚪 Você saiu da guilda."), attachments=[])
        if acao == "dissolver":
            if not self.eh_lider:
                return await self._ir(i, aviso="❌ Só o líder pode dissolver.")
            dissolver(g)
            return await i.response.edit_message(view=_msg_layout("💥 A guilda foi dissolvida."), attachments=[])

        alvo = self._alvo(g, self.sel) if self.sel else None
        if not alvo:
            return await self._ir(i, aviso="❌ Escolha um membro primeiro.", sel=None)
        eh_pers = alvo["tipo"] == "personagem"
        nome = alvo["nome"] if eh_pers else f"<@{alvo['id']}>"

        if acao == "promover" and self.eh_lider and not eh_pers and alvo["cargo"] == MEMBRO:
            mudar_cargo(g["_id"], alvo["id"], OFICIAL)
            return await self._ir(i, aviso=f"⬆️ {nome} agora é **Oficial**.")
        if acao == "rebaixar" and self.eh_lider and not eh_pers and alvo["cargo"] == OFICIAL:
            mudar_cargo(g["_id"], alvo["id"], MEMBRO)
            return await self._ir(i, aviso=f"⬇️ {nome} agora é **Membro**.")
        if acao == "lider" and self.eh_lider and not eh_pers:
            passar_lideranca(g, alvo["id"])
            return await self._ir(i, aviso=f"👑 {nome} é o novo líder da guilda.", sel=None)
        if acao == "expulsar":
            if not (self.eh_lider or (self.cargo == OFICIAL and (eh_pers or alvo["cargo"] == MEMBRO))):
                return await self._ir(i, aviso="❌ Você não tem permissão para expulsar essa pessoa.")
            if eh_pers:
                remover_personagem(g["_id"], alvo["pid"])
            else:
                remover_jogador(g["_id"], alvo["id"])
            return await self._ir(i, aviso=f"🚫 {nome} foi removido(a) da guilda.", sel=None)
        await self._ir(i, aviso="❌ Ação não permitida.")

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("Esse painel não é seu. Use `/guilda`.", ephemeral=True)
            return False
        return True


def _msg_layout(texto: str):
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container(accent_colour=discord.Colour(COR_PADRAO))
    c.add_item(discord.ui.TextDisplay(texto))
    v.add_item(c)
    return v


def _ranking_layout():
    docs = list(col_guildas.find({}).sort("xp", -1).limit(10))
    linhas = []
    medalhas = ["🥇", "🥈", "🥉"]
    for n, g in enumerate(docs):
        nivel = nivel_info(g)[0]
        linhas.append(f"{medalhas[n] if n < 3 else f'**{n + 1}.**'} **{g['nome']}** `[{g['tag']}]` — "
                      f"nível {nivel} · {g.get('xp', 0)} XP · 👥 {len(g['membros'])}")
    v = discord.ui.LayoutView(timeout=None)
    c = discord.ui.Container(accent_colour=discord.Colour(COR_PADRAO))
    c.add_item(discord.ui.TextDisplay("# 🏆 Top Guildas\n" + ("\n".join(linhas) if linhas else "_Nenhuma guilda criada ainda._")))
    v.add_item(c)
    return v


class SemGuildaLayout(discord.ui.LayoutView):
    """Para quem ainda não tem guilda: mostra os convites pendentes."""
    def __init__(self, client, user, aviso=""):
        super().__init__(timeout=600)
        self.client, self.user = client, user
        self.files = []
        B = discord.ButtonStyle
        c = discord.ui.Container(accent_colour=discord.Colour(COR_PADRAO))
        c.add_item(discord.ui.TextDisplay(
            "# 🏰 Guilda\nVocê ainda não está em uma guilda.\n"
            "• Crie a sua pelo botão abaixo (ou com `/guilda_criar`, que já aceita ícone e banner por anexo).\n"
            "• Ou peça um convite a algum líder ou oficial."))
        c.add_item(_sep())
        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))
            c.add_item(_sep())
        r = discord.ui.ActionRow()
        r.add_item(_Btn("Criar guilda", "🏰", B.success, lambda i: i.response.send_modal(CriarModal())))
        r.add_item(_Btn("Atualizar", "🔄", B.secondary, self._atualizar))
        c.add_item(r)
        convs = convites_de(user.id)
        if not convs:
            c.add_item(discord.ui.TextDisplay("_Você não tem convites pendentes._"))
        for conv in convs:
            c.add_item(discord.ui.TextDisplay(
                f"📨 **{conv['guilda_nome']}** te convidou (de <@{conv['de']}>). Vale até "
                f"{(conv['expira'] - timedelta(hours=3)).strftime('%d/%m %H:%M')}."))
            r = discord.ui.ActionRow()
            cid = str(conv["_id"])
            r.add_item(_Btn("Aceitar", "✅", B.success, lambda i, cid=cid: self._aceitar(i, cid)))
            r.add_item(_Btn("Recusar", "✖️", B.secondary, lambda i, cid=cid: self._recusar(i, cid)))
            c.add_item(r)
        self.add_item(c)

    async def _atualizar(self, i):
        await i.response.edit_message(view=SemGuildaLayout(i.client, self.user), attachments=[])

    async def _aceitar(self, i, cid):
        g, erro = aceitar_convite(self.user, cid)
        if erro:
            v = SemGuildaLayout(i.client, self.user, aviso=f"❌ {erro}")
            return await i.response.edit_message(view=v, attachments=[])
        v = GuildaLayout(i.client, self.user, g["_id"], aviso=f"🎉 Você entrou em **{g['nome']}**!")
        await i.response.edit_message(view=v, attachments=v.files)

    async def _recusar(self, i, cid):
        recusar_convite(self.user, cid)
        await i.response.edit_message(view=SemGuildaLayout(i.client, self.user, aviso="Convite recusado."), attachments=[])

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("Esse painel não é seu.", ephemeral=True)
            return False
        return True


class ConviteDM(discord.ui.LayoutView):
    def __init__(self, alvo, conv, g, quem):
        super().__init__(timeout=CONVITE_HORAS * 3600)
        self.alvo, self.cid = alvo, str(conv["_id"])
        B = discord.ButtonStyle
        c = discord.ui.Container(accent_colour=discord.Colour(g.get("cor", COR_PADRAO)))
        c.add_item(discord.ui.TextDisplay(
            f"# 📨 Convite de guilda\n**{quem.display_name}** convidou você para **{g['nome']}** `[{g['tag']}]`.\n"
            f"{g['descricao']}\n-# O convite vale por {CONVITE_HORAS}h."))
        r = discord.ui.ActionRow()
        r.add_item(_Btn("Aceitar", "✅", B.success, self._aceitar))
        r.add_item(_Btn("Recusar", "✖️", B.secondary, self._recusar))
        c.add_item(r)
        self.add_item(c)

    async def _fim(self, i, texto):
        self.stop()
        await i.response.edit_message(view=_msg_layout(texto))

    async def _aceitar(self, i):
        g, erro = aceitar_convite(self.alvo, self.cid)
        await self._fim(i, f"❌ {erro}" if erro else f"🎉 Você entrou em **{g['nome']}**! Use `/guilda`.")

    async def _recusar(self, i):
        recusar_convite(self.alvo, self.cid)
        await self._fim(i, "Convite recusado.")


# ============================================================
# INSTALAÇÃO
# ============================================================
def _admin(interaction) -> bool:
    p = getattr(interaction.user, "guild_permissions", None)
    return bool(p and p.administrator)


def instalar(bot):
    try:
        col_guildas.create_index("nome_lower", unique=True)
        col_guildas.create_index("tag_lower", unique=True)
        col_guildas.create_index("membros.id")
        col_imagens.create_index([("gid", 1), ("tipo", 1)])
        col_convites.create_index([("alvo", 1), ("expira", 1)])
    except Exception as e:
        print(f"[GUILDA] Não consegui criar os índices: {e}")

    for nome_antigo in ("guilda", "guilda_ranking", "guilda_criar", "guilda_imagem", "guilda_ver",
                        "guilda_personagem", "guilda_personagem_remover"):
        bot.tree.remove_command(nome_antigo)

    async def _nomes(interaction: discord.Interaction, atual: str):
        docs = col_guildas.find({"nome_lower": {"$regex": re.escape(atual.lower())}}, {"nome": 1}).limit(25)
        return [app_commands.Choice(name=d["nome"], value=d["nome"]) for d in docs]

    async def _meus_pers(interaction: discord.Interaction, atual: str):
        g = guilda_de(interaction.user.id)
        if not g:
            return []
        return [app_commands.Choice(name=p["nome"], value=p["nome"]) for p in _personagens(g)
                if p["dono"] == interaction.user.id and atual.lower() in p["nome"].lower()][:25]

    async def _abrir(interaction: discord.Interaction, g=None, staff=False):
        user = interaction.user
        g = g or guilda_de(user.id)
        v = GuildaLayout(interaction.client, user, g["_id"], staff=staff) if g else SemGuildaLayout(interaction.client, user)
        await interaction.response.send_message(view=v, files=v.files, ephemeral=True)

    # ---------- painel ----------
    @bot.tree.command(name="guilda", description="Abra o painel da sua guilda (criar, convidar, cofre, membros).")
    @app_commands.describe(nome="(Administradores) abra o painel de qualquer guilda")
    @app_commands.autocomplete(nome=_nomes)
    async def guilda(interaction: discord.Interaction, nome: str = None):
        if nome:
            if not _admin(interaction):
                return await interaction.response.send_message(
                    "Só administradores podem abrir o painel de outra guilda.", ephemeral=True)
            g = guilda_por_nome(nome)
            if not g:
                return await interaction.response.send_message("Guilda não encontrada.", ephemeral=True)
            return await _abrir(interaction, g, staff=True)
        await _abrir(interaction)

    # ---------- criar ----------
    @bot.tree.command(name="guilda_criar", description="Crie uma guilda já com ícone e banner (anexos).")
    @app_commands.describe(nome="Nome da guilda (3 a 30 caracteres)", tag="Tag curta, ex.: VRD",
                           descricao="Sobre a guilda", lema="Frase de efeito",
                           icone="Imagem do ícone (anexo)", banner="Imagem do banner (anexo, formato largo)")
    async def criar(interaction: discord.Interaction, nome: str, tag: str, descricao: str = None,
                    lema: str = None, icone: discord.Attachment = None, banner: discord.Attachment = None):
        await interaction.response.defer(ephemeral=True)
        try:
            img_i = await _ler_anexo(icone, "icone") if icone else None
            img_b = await _ler_anexo(banner, "banner") if banner else None
        except ValueError as e:
            return await interaction.followup.send(f"❌ {e}", ephemeral=True)
        g, erro = criar_guilda(interaction.user, nome, tag, descricao, lema)
        if erro:
            return await interaction.followup.send(f"❌ {erro}", ephemeral=True)
        if img_i:
            salvar_imagem(g["_id"], "icone", *img_i)
        if img_b:
            salvar_imagem(g["_id"], "banner", *img_b)
        v = GuildaLayout(interaction.client, interaction.user, g["_id"], aviso=f"🎉 Guilda **{g['nome']}** criada!")
        await interaction.followup.send(view=v, files=v.files, ephemeral=True)

    # ---------- imagem ----------
    @bot.tree.command(name="guilda_imagem", description="Troque o ícone e/ou o banner da guilda (líder).")
    @app_commands.describe(icone="Novo ícone (anexo)", banner="Novo banner (anexo, formato largo)",
                           guilda="(Administradores) guilda a editar")
    @app_commands.autocomplete(guilda=_nomes)
    async def imagem(interaction: discord.Interaction, icone: discord.Attachment = None,
                     banner: discord.Attachment = None, guilda: str = None):
        if not icone and not banner:
            return await interaction.response.send_message("Anexe pelo menos uma imagem (ícone ou banner).", ephemeral=True)
        if guilda:
            if not _admin(interaction):
                return await interaction.response.send_message("Só administradores podem editar outra guilda.", ephemeral=True)
            g = guilda_por_nome(guilda)
        else:
            g = guilda_de(interaction.user.id)
            if g and g["lider"] != interaction.user.id:
                return await interaction.response.send_message("Só o líder pode trocar as imagens.", ephemeral=True)
        if not g:
            return await interaction.response.send_message("Guilda não encontrada.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        try:
            if icone:
                salvar_imagem(g["_id"], "icone", *(await _ler_anexo(icone, "icone")))
            if banner:
                salvar_imagem(g["_id"], "banner", *(await _ler_anexo(banner, "banner")))
        except ValueError as e:
            return await interaction.followup.send(f"❌ {e}", ephemeral=True)
        v = GuildaLayout(interaction.client, interaction.user, g["_id"], staff=bool(guilda),
                         aviso="🖼️ Imagens atualizadas.")
        await interaction.followup.send(view=v, files=v.files, ephemeral=True)

    # ---------- ver (público) ----------
    @bot.tree.command(name="guilda_ver", description="Mostre o cartão de uma guilda no canal.")
    @app_commands.describe(nome="Nome da guilda (vazio = a sua)")
    @app_commands.autocomplete(nome=_nomes)
    async def ver(interaction: discord.Interaction, nome: str = None):
        g = guilda_por_nome(nome) if nome else guilda_de(interaction.user.id)
        if not g:
            return await interaction.response.send_message(
                "Guilda não encontrada." if nome else "Você não está em uma guilda.", ephemeral=True)
        c, arquivos = cartao_guilda(g)
        v = discord.ui.LayoutView(timeout=None)
        v.add_item(c)
        await interaction.response.send_message(view=v, files=arquivos,
                                                allowed_mentions=discord.AllowedMentions.none())

    # ---------- personagens ----------
    @bot.tree.command(name="guilda_ranking", description="Veja as guildas mais fortes do servidor.")
    async def guilda_ranking(interaction: discord.Interaction):
        await interaction.response.send_message(view=_ranking_layout(), allowed_mentions=discord.AllowedMentions.none())

    @bot.tree.command(name="guilda_personagem", description="Adicione um personagem seu à sua guilda.")
    @app_commands.describe(nome="Nome do personagem", imagem="Imagem do personagem (anexo, opcional)")
    async def personagem(interaction: discord.Interaction, nome: str, imagem: discord.Attachment = None):
        g = guilda_de(interaction.user.id)
        if not g:
            return await interaction.response.send_message("Você precisa estar em uma guilda.", ephemeral=True)
        nome = nome.strip()
        if not _RE_PERS.fullmatch(nome) or "@" in nome:
            return await interaction.response.send_message(
                "O nome do personagem deve ter de 2 a 30 caracteres (letras, números, espaço e - ' . !).", ephemeral=True)
        if len(g["membros"]) >= limite_membros(g):
            return await interaction.response.send_message("A guilda está cheia.", ephemeral=True)
        meus = [p for p in _personagens(g) if p["dono"] == interaction.user.id]
        if len(meus) >= MAX_PERSONAGENS_POR_JOGADOR:
            return await interaction.response.send_message(
                f"Você já tem {MAX_PERSONAGENS_POR_JOGADOR} personagens nessa guilda.", ephemeral=True)
        if any(p["nome"].lower() == nome.lower() for p in _personagens(g)):
            return await interaction.response.send_message("Já existe um personagem com esse nome na guilda.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        img = None
        if imagem:
            try:
                img = await _ler_anexo(imagem, "icone")
            except ValueError as e:
                return await interaction.followup.send(f"❌ {e}", ephemeral=True)
        pid = uuid.uuid4().hex[:10]
        res = col_guildas.update_one(
            {"_id": g["_id"], f"membros.{limite_membros(g) - 1}": {"$exists": False}},
            {"$push": {"membros": {"tipo": "personagem", "pid": pid, "nome": nome,
                                   "dono": interaction.user.id, "desde": _agora()}}})
        if res.modified_count != 1:
            return await interaction.followup.send("❌ A guilda está cheia.", ephemeral=True)
        if img:
            salvar_imagem(g["_id"], f"p:{pid}", *img)
        await interaction.followup.send(f"🎭 **{nome}** entrou na guilda **{g['nome']}**!", ephemeral=True)

    @bot.tree.command(name="guilda_personagem_remover", description="Remova um personagem seu da guilda.")
    @app_commands.describe(nome="Nome do personagem")
    @app_commands.autocomplete(nome=_meus_pers)
    async def personagem_remover(interaction: discord.Interaction, nome: str):
        g = guilda_de(interaction.user.id)
        if not g:
            return await interaction.response.send_message("Você não está em uma guilda.", ephemeral=True)
        p = next((p for p in _personagens(g) if p["dono"] == interaction.user.id
                  and p["nome"].lower() == nome.strip().lower()), None)
        if not p:
            return await interaction.response.send_message("Você não tem um personagem com esse nome na guilda.", ephemeral=True)
        remover_personagem(g["_id"], p["pid"])
        await interaction.response.send_message(f"🎭 **{p['nome']}** saiu da guilda.", ephemeral=True)


    # indexa no /painel
    try:
        import painel_jogador

        async def _h_painel(interaction: discord.Interaction):
            await _abrir(interaction)
        painel_jogador.registrar("social", "Guilda", "🏰", handler=_h_painel, linha=1)

        async def _h_rank(interaction: discord.Interaction):
            await interaction.response.send_message(view=_ranking_layout(), ephemeral=True)
        painel_jogador.registrar("economia", "Top Guildas", "🏰", handler=_h_rank, linha=1)
    except Exception as e:
        print(f"[GUILDA] Não indexei no /painel: {e}")
