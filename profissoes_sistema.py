# profissoes_sistema.py  (versão nova — substitui o arquivo antigo; todas as funções de antes continuam existindo)
"""
Núcleo das profissões.

O que mudou
  * XP de profissão de verdade: `ganhar_xp_profissao(user, profissao, quantidade)` agora SOMA `quantidade`
    de XP e sobe de nível quando a barra enche (antes ignorava a quantidade e sorteava a subida de nível).
    Quem já tem nível continua com ele; a barra do nível atual começa vazia.
  * Cada ação grava só o campo da própria profissão (antes reescrevia o dicionário inteiro).
  * A chave do Caçador é "cacador" (sem cedilha), igual nas receitas.
  * Novas funções: xp_para_proximo, pegar_progresso, niveis_do_usuario, tem_ferramenta.

Ajustes de balanceamento: XP_BASE e XP_POR_NIVEL.
"""
import random  # noqa: F401  (mantido por compatibilidade com imports antigos)

from database import bancodedados

colecao_profissoes = bancodedados["profissoes"]

PROFISSOES = {
    "ferreiro": "⚒️ Ferreiro",
    "minerador": "⛏️ Minerador",
    "lenhador": "🪓 Lenhador",
    "alquimista": "⚗️ Alquimista",
    "cacador": "🏹 Caçador",
    "pescador": "🎣 Pescador",
    "cozinheiro": "🍲 Cozinheiro",
    "joalheiro": "💍 Joalheiro",
    "herborista": "🌿 Herborista",
    "escriba": "✒️ Escriba",
}

NIVEL_MAX = 15

# XP necessário para sair do nível n: XP_BASE + XP_POR_NIVEL * n
# (nível 1 -> 52 XP, nível 7 -> 124 XP, nível 14 -> 208 XP)
XP_BASE = 40
XP_POR_NIVEL = 12


# -------------------------------
# UTILIDADES
# -------------------------------

def _garantir_usuario(user_id: int):
    doc = colecao_profissoes.find_one({"discord_id": user_id})
    if not doc:
        doc = {"discord_id": user_id, "ativa": None, "niveis": {}, "xp": {}}
        colecao_profissoes.insert_one(doc)
    return doc


def xp_para_proximo(nivel: int) -> int:
    return XP_BASE + XP_POR_NIVEL * max(1, int(nivel))


def pegar_profissao_ativa(user):
    doc = _garantir_usuario(user.id)
    return doc.get("ativa")


def pegar_nivel(user, profissao: str):
    doc = _garantir_usuario(user.id)
    return (doc.get("niveis") or {}).get(profissao, 1)


def pegar_progresso(user, profissao: str):
    """(nível, xp_atual, xp_necessário). No nível máximo devolve (NIVEL_MAX, 0, 0)."""
    doc = _garantir_usuario(user.id)
    nivel = (doc.get("niveis") or {}).get(profissao, 1)
    if nivel >= NIVEL_MAX:
        return NIVEL_MAX, 0, 0
    xp = (doc.get("xp") or {}).get(profissao, 0)
    return nivel, xp, xp_para_proximo(nivel)


def niveis_do_usuario(user) -> dict:
    """{profissao: nivel} de todas as profissões que o jogador já exerceu."""
    doc = _garantir_usuario(user.id)
    return dict(doc.get("niveis") or {})


def trocar_profissao(user, nova: str):
    if nova not in PROFISSOES:
        return False

    doc = _garantir_usuario(user.id)
    atualizar = {"ativa": nova}
    # se nunca teve essa profissão, começa no nível 1
    if nova not in (doc.get("niveis") or {}):
        atualizar[f"niveis.{nova}"] = 1

    colecao_profissoes.update_one({"discord_id": user.id}, {"$set": atualizar})
    return True


def ganhar_xp_profissao(user, profissao: str, quantidade: int):
    """Soma XP à profissão. Devolve (nível_atual, subiu_de_nível)."""
    doc = _garantir_usuario(user.id)

    nivel = (doc.get("niveis") or {}).get(profissao, 1)
    if nivel >= NIVEL_MAX:
        return nivel, False

    xp = (doc.get("xp") or {}).get(profissao, 0) + max(0, int(quantidade or 0))
    upou = False
    while nivel < NIVEL_MAX and xp >= xp_para_proximo(nivel):
        xp -= xp_para_proximo(nivel)
        nivel += 1
        upou = True
    if nivel >= NIVEL_MAX:
        xp = 0

    colecao_profissoes.update_one(
        {"discord_id": user.id},
        {"$set": {f"niveis.{profissao}": nivel, f"xp.{profissao}": xp}},
    )
    return nivel, upou


# -------------------------------
# MODIFICADORES POR PROFISSÃO
# -------------------------------

def bonus_profissao(user, profissao: str):
    nivel = pegar_nivel(user, profissao)

    return {
        "sucesso": min(50 + nivel * 2, 80),
        "qualidade": nivel * 2,
        "extra": nivel // 5,
    }


# -------------------------------
# FERRAMENTAS
# -------------------------------

def tem_ferramenta(inventario, profissao: str):
    """Devolve o nome da ferramenta da profissão que o jogador possui (ou None).
    `inventario` é a lista de itens."""
    if profissao == "pescador":
        return "Vara de Pescar" if "Vara de Pescar" in inventario else None
    if profissao == "minerador":
        return next((i for i in inventario if "Picareta" in i), None)
    if profissao == "lenhador":
        return next((i for i in inventario if i.startswith("Machado de Lenhador")), None)
    if profissao == "cacador":
        return next((i for i in inventario if i.startswith("Arco de Caça") or i.startswith("Besta")), None)
    if profissao == "herborista":
        return next((i for i in inventario if i.startswith("Cesto de Colheita")), None)
    return None
