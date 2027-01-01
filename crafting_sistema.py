# crafting_sistema.py  (versão nova — substitui o arquivo antigo; mesmas funções de antes continuam existindo)
"""
Sistema de criação (craft).

O que mudou em relação ao arquivo antigo
  * Os materiais são removidos pela QUANTIDADE da receita (antes o $pull apagava o estoque inteiro).
  * A chance de sucesso agora depende da receita e do nível (antes dava 95% em tudo).
  * Só Armas e Consumíveis ganham sufixo de qualidade ("Espada Longa (Boa)"). Materiais, componentes
    e ferramentas ficam com o nome limpo — assim podem ser usados em outras receitas e lidos pelo /minerar.
    Qualidade "Comum" nunca ganha sufixo.
  * As receitas de Alquimista, Lenhador e Caçador estavam em listas soltas (nunca valeram). Foram guardadas
    em RECEITAS_EM_BREVE e entram em RECEITAS quando cada profissão for liberada.
  * Dá para criar vários de uma vez (executar_craft_lote).
"""
import random
import re
from collections import Counter

from database import pegar_colecao_inventarios
from profissoes_sistema import (
    pegar_profissao_ativa,
    pegar_nivel,
    ganhar_xp_profissao,
    bonus_profissao,
)

# =========================
# AJUSTES
# =========================
MAX_LOTE = 20                 # máximo de itens por criação
CHANCE_MAX = 95               # nunca passa disso
CHANCE_MIN = 5
BONUS_CHANCE_POR_NIVEL = 2    # +2% por nível acima do mínimo da receita
CATEGORIAS_COM_QUALIDADE = {"Armas", "Consumíveis", "Joias"}

# =========================
# RECEITAS ATIVAS (Ferreiro)
# =========================

RECEITAS = [
    # =========================
    # PICARETAS
    # =========================
    {
        "nome": "Picareta de Cobre",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Cobre": 3,
            "Madeira": 2
        },
        "chance_base": 80
    },
    {
        "nome": "Picareta de Ferro",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Ferro": 3,
            "Madeira": 2,
            "Carvão": 1
        },
        "chance_base": 75
    },
    {
        "nome": "Picareta de Prata",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 2,
        "materiais": {
            "Prata": 3,
            "Madeira": 2,
            "Carvão": 1
        },
        "chance_base": 72
    },
    {
        "nome": "Picareta de Ouro",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 2,
        "materiais": {
            "Ouro": 3,
            "Madeira": 2,
            "Carvão": 2
        },
        "chance_base": 70
    },
    {
        "nome": "Picareta de Obsidiana",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 3,
        "materiais": {
            "Obsidiana": 4,
            "Madeira": 2
        },
        "chance_base": 65
    },
    {
        "nome": "Picareta de Topázio",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 4,
        "materiais": {
            "Topázio": 2,
            "Ferro": 2,
            "Carvão": 2
        },
        "chance_base": 62
    },
    {
        "nome": "Picareta de Safira",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 5,
        "materiais": {
            "Safira": 2,
            "Ferro": 3,
            "Carvão": 2
        },
        "chance_base": 60
    },
    {
        "nome": "Picareta de Ametista",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 6,
        "materiais": {
            "Ametista": 2,
            "Ferro": 3,
            "Carvão": 3
        },
        "chance_base": 58
    },
    {
        "nome": "Picareta de Esmeralda",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 7,
        "materiais": {
            "Esmeralda": 2,
            "Aço": 3,
            "Carvão": 3
        },
        "chance_base": 55
    },
    {
        "nome": "Picareta de Rubi",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 7,
        "materiais": {
            "Rubi": 2,
            "Aço": 4,
            "Carvão": 4
        },
        "chance_base": 52
    },
    {
        "nome": "Picareta de Diamante",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 10,
        "materiais": {
            "Diamante": 2,
            "Aço": 5,
            "Carvão": 5
        },
        "chance_base": 70
    },

    # =========================
    # ARMAS
    # =========================
    {
        "nome": "Espada Longa",
        "categoria": "Armas",
        "profissao": "ferreiro",
        "nivel_min": 5,
        "materiais": {
            "Ferro": 4,
            "Madeira": 1
        },
        "chance_base": 72
    },
    {
        "nome": "Machado (Uma Mão)",
        "categoria": "Armas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Ferro": 3,
            "Madeira": 2
        },
        "chance_base": 70
    },
    {
        "nome": "Escudo",
        "categoria": "Armas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Ferro": 3,
            "Madeira": 2
        },
        "chance_base": 73
    },
    {
        "nome": "Lança",
        "categoria": "Armas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Ferro": 2,
            "Madeira": 3
        },
        "chance_base": 71
    },
    {
        "nome": "Adaga",
        "categoria": "Armas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Ferro": 2
        },
        "chance_base": 78
    },
    {
        "nome": "Martelo de Guerra",
        "categoria": "Armas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Ferro": 5,
            "Madeira": 2
        },
        "chance_base": 85
    },
    {
        "nome": "Besta",
        "categoria": "Armas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Ferro": 3,
            "Madeira": 3,
            "Corda": 2
        },
        "chance_base": 83
    },
    {
        "nome": "Chave de Mecanismo",
        "categoria": "Ferramentas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Ferro": 2,
            "Cobre": 1
        },
        "chance_base": 85
    },
    {
        "nome": "Pistola",
        "categoria": "Armas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Aço": 4,
            "Pólvora": 2
        },
        "chance_base": 85
    },
    {
        "nome": "Rifle",
        "categoria": "Armas",
        "profissao": "ferreiro",
        "nivel_min": 1,
        "materiais": {
            "Aço": 6,
            "Pólvora": 4
        },
        "chance_base": 80
    },
    {
        "nome": "Aço",
        "categoria": "Materiais",
        "profissao": "ferreiro",
        "nivel_min": 3,
        "materiais": {
            "Ferro": 2,
            "Carvão": 1
        },
        "chance_base": 80
        },
    {
        "nome": "Frasco de Vidro",
        "categoria": "Componentes",
        "profissao": "ferreiro",
        "nivel_min": 2,
        "materiais": {
            "Areia": 2
        },
        "chance_base": 80
    },
    # ---- LENHADOR ----
    {"nome": "Corda", "categoria": "Ferramentas", "profissao": "lenhador", "nivel_min": 2,
     "materiais": {"Fibra Vegetal": 3}, "chance_base": 85},
    {"nome": "Tocha", "categoria": "Componentes", "profissao": "lenhador", "nivel_min": 1,
     "materiais": {"Madeira": 1, "Resina": 1}, "chance_base": 85},
    {"nome": "Tinta Natural", "categoria": "Componentes", "profissao": "lenhador", "nivel_min": 4,
     "materiais": {"Casca de Árvore": 2, "Resina": 1}, "chance_base": 75},
    {"nome": "Cabo Reforçado", "categoria": "Componentes", "profissao": "lenhador", "nivel_min": 7,
     "materiais": {"Madeira Nobre": 2, "Corda": 1}, "chance_base": 65},
    # ---- CAÇADOR ----
    {"nome": "Tecido Limpo", "categoria": "Componentes", "profissao": "cacador", "nivel_min": 2,
     "materiais": {"Couro": 1}, "chance_base": 85},
    {"nome": "Bolsa de Couro", "categoria": "Componentes", "profissao": "cacador", "nivel_min": 4,
     "materiais": {"Couro": 3, "Corda": 1}, "chance_base": 75},
    {"nome": "Amuleto de Presa", "categoria": "Componentes", "profissao": "cacador", "nivel_min": 8,
     "materiais": {"Presa Afiada": 2, "Corda": 1, "Osso": 1}, "chance_base": 60},
]

# =========================
# RECEITAS GUARDADAS (ainda não liberadas — faltam os itens/fontes no banco)
# Serão movidas para RECEITAS quando cada profissão ganhar suas atividades.
# =========================
RECEITAS_EM_BREVE = [
    # ---- ALQUIMISTA ----
    {"nome": "Erva Medicinal", "categoria": "Consumíveis", "profissao": "alquimista", "nivel_min": 1,
     "materiais": {"Erva Comum": 2}, "chance_base": 85},
    {"nome": "Poção de Cura Pequena", "categoria": "Consumíveis", "profissao": "alquimista", "nivel_min": 3,
     "materiais": {"Erva Medicinal": 1, "Água Pura": 1}, "chance_base": 75},
    {"nome": "Álcool Destilado", "categoria": "Componentes", "profissao": "alquimista", "nivel_min": 4,
     "materiais": {"Água Pura": 1, "Planta Fermentável": 2}, "chance_base": 70},
    {"nome": "Poção de Cura Média", "categoria": "Consumíveis", "profissao": "alquimista", "nivel_min": 6,
     "materiais": {"Erva Medicinal": 2, "Frasco de Vidro": 1}, "chance_base": 65},
    {"nome": "Kit de Primeiros Socorros", "categoria": "Consumíveis", "profissao": "alquimista", "nivel_min": 8,
     "materiais": {"Erva Medicinal": 1, "Tecido Limpo": 1, "Álcool Destilado": 1}, "chance_base": 60},
    {"nome": "Cristal Energético", "categoria": "Componentes", "profissao": "alquimista", "nivel_min": 10,
     "materiais": {"Esmeralda": 1, "Essência Mágica": 1}, "chance_base": 55},
    {"nome": "Poção de Cura Grande", "categoria": "Consumíveis", "profissao": "alquimista", "nivel_min": 11,
     "materiais": {"Poção de Cura Média": 2, "Essência Vital": 1}, "chance_base": 50},
    {"nome": "Elixir Revigorante", "categoria": "Consumíveis", "profissao": "alquimista", "nivel_min": 14,
     "materiais": {"Poção de Cura Média": 1, "Essência Vital": 1, "Cristal Energético": 1}, "chance_base": 75},
    {"nome": "Pólvora", "categoria": "Componentes", "profissao": "alquimista", "nivel_min": 1,
     "materiais": {"Enxofre": 1, "Carvão": 1}, "chance_base": 75},
]

# Etapa 4: o Alquimista foi liberado -> as receitas guardadas passam a valer.
RECEITAS.extend(RECEITAS_EM_BREVE)
RECEITAS_EM_BREVE = []


def _r(nome, cat, prof, nivel, mats, chance):
    return {"nome": nome, "categoria": cat, "profissao": prof, "nivel_min": nivel,
            "materiais": mats, "chance_base": chance}


# Etapa 6: Cozinheiro (pratos curam HP) e Joalheiro (joias valiosas, qualidade conta no preço)
RECEITAS.extend([
    _r("Carne Assada", "Consumíveis", "cozinheiro", 1, {"Carne Fresca": 1, "Sal Grosso": 1}, 88),
    _r("Peixe Grelhado", "Consumíveis", "cozinheiro", 1, {"Peixe Jhœt": 1, "Sal Grosso": 1}, 88),
    _r("Sopa de Ervas", "Consumíveis", "cozinheiro", 2, {"Erva Comum": 2, "Água Pura": 1}, 85),
    _r("Pão Rústico", "Consumíveis", "cozinheiro", 2, {"Farinha": 2, "Água Pura": 1}, 85),
    _r("Caldo de Raiz Doce", "Consumíveis", "cozinheiro", 3, {"Planta Fermentável": 2, "Água Pura": 1, "Sal Grosso": 1}, 80),
    _r("Ensopado de Caça", "Consumíveis", "cozinheiro", 4, {"Carne Fresca": 2, "Erva Comum": 1, "Água Pura": 1}, 75),
    _r("Torta de Peixe", "Consumíveis", "cozinheiro", 5, {"Peixe Dėll Ænder": 1, "Farinha": 2, "Sal Grosso": 1}, 70),
    _r("Banquete do Caçador", "Consumíveis", "cozinheiro", 7, {"Carne Fresca": 3, "Pão Rústico": 1, "Erva Comum": 2}, 65),
    _r("Festim Real", "Consumíveis", "cozinheiro", 10, {"Ensopado de Caça": 1, "Torta de Peixe": 1, "Pão Rústico": 1}, 55),
    _r("Banquete dos Deuses", "Consumíveis", "cozinheiro", 13, {"Festim Real": 1, "Essência Vital": 1, "Carne Fresca": 2}, 50),

    # Herborista (/misturar) — chás, unguentos e tinturas
    _r("Chá de Ervas", "Consumíveis", "herborista", 1, {"Erva Comum": 2, "Água Pura": 1}, 88),
    _r("Infusão de Cogumelo", "Consumíveis", "herborista", 2, {"Cogumelo Comum": 2, "Água Pura": 1}, 85),
    _r("Unguento Curativo", "Consumíveis", "herborista", 3, {"Erva Comum": 2, "Resina": 1}, 80),
    _r("Tintura Verde", "Componentes", "herborista", 4, {"Erva Comum": 3, "Casca de Árvore": 1}, 78),
    _r("Bálsamo de Flores", "Consumíveis", "herborista", 6, {"Flor Selvagem": 2, "Resina": 1}, 70),
    _r("Essência Herbal", "Componentes", "herborista", 7, {"Erva Comum": 4, "Planta Fermentável": 2}, 65),
    _r("Elixir do Bosque", "Consumíveis", "herborista", 9, {"Fruto da Lua": 1, "Erva Medicinal": 1, "Água Pura": 1}, 60),
    _r("Panaceia Verde", "Consumíveis", "herborista", 13, {"Elixir do Bosque": 1, "Essência Herbal": 1, "Essência Vital": 1}, 50),

    # Escriba (/escrever) — papel, tintas e pergaminhos
    _r("Papel Rústico", "Componentes", "escriba", 1, {"Fibra Vegetal": 2, "Casca de Árvore": 1}, 88),
    _r("Tinta Escura", "Componentes", "escriba", 1, {"Casca de Árvore": 2, "Água Pura": 1}, 88),
    _r("Pergaminho em Branco", "Componentes", "escriba", 2, {"Papel Rústico": 2, "Resina": 1}, 82),
    _r("Pergaminho de Cura Menor", "Consumíveis", "escriba", 3, {"Pergaminho em Branco": 1, "Tinta Escura": 1, "Erva Comum": 1}, 78),
    _r("Mapa Ilustrado", "Componentes", "escriba", 4, {"Pergaminho em Branco": 1, "Tinta Escura": 1, "Pena de Ave": 1}, 75),
    _r("Tinta Arcana", "Componentes", "escriba", 6, {"Tinta Escura": 1, "Essência Mágica": 1}, 65),
    _r("Pergaminho de Cura Maior", "Consumíveis", "escriba", 8, {"Pergaminho em Branco": 1, "Tinta Arcana": 1, "Erva Medicinal": 2}, 60),
    _r("Pergaminho Arcano", "Componentes", "escriba", 11, {"Pergaminho em Branco": 2, "Tinta Arcana": 1, "Cristal Energético": 1}, 52),

    _r("Anel de Cobre", "Joias", "joalheiro", 1, {"Cobre": 2}, 88),
    _r("Anel de Prata", "Joias", "joalheiro", 3, {"Prata": 2}, 82),
    _r("Anel de Ouro", "Joias", "joalheiro", 5, {"Ouro": 2}, 75),
    _r("Colar de Ametista", "Joias", "joalheiro", 6, {"Prata": 2, "Ametista": 1}, 70),
    _r("Brinco de Esmeralda", "Joias", "joalheiro", 8, {"Ouro": 1, "Esmeralda": 1}, 65),
    _r("Pingente de Safira", "Joias", "joalheiro", 9, {"Prata": 2, "Safira": 1}, 62),
    _r("Diadema de Rubi", "Joias", "joalheiro", 11, {"Ouro": 2, "Rubi": 1}, 58),
    _r("Coroa de Diamante", "Joias", "joalheiro", 13, {"Ouro": 3, "Diamante": 1, "Rubi": 1}, 50),
])


# Alquimista: receitas novas (dados em alquimia_dados.py)
try:
    from alquimia_dados import NOVAS_RECEITAS as _ALQ_NOVAS
    _ja = {r["nome"] for r in RECEITAS}
    RECEITAS.extend(r for r in _ALQ_NOVAS if r["nome"] not in _ja)
except Exception as _e:
    print(f"[ALQUIMIA] receitas novas não carregaram: {_e}")


# =========================
# RECEITAS SECRETAS (descobertas com a mestria ou concedidas pelo Mestre)
# O site mostra a dica enquanto estão trancadas e a receita completa depois de descobertas.
# =========================
RECEITAS_SECRETAS = [
    {"nome": "Tocha Eterna", "categoria": "Componentes", "profissao": "lenhador", "nivel_min": 6, "materiais": {"Tocha": 2, "Seiva Dourada": 1}, "chance_base": 55,
     "descricao": "🔥 Uma tocha que queima por dias sem se consumir.", "preco": 45,
     "dica": "Quem acende muitas tochas começa a notar como o fogo se alimenta da seiva das árvores antigas.", "desbloqueio": {"receita": "Tocha", "mestria": 10}},
    {"nome": "Liga Enegrecida", "categoria": "Componentes", "profissao": "ferreiro", "nivel_min": 6, "materiais": {"Aço": 2, "Obsidiana": 1, "Carvão": 2}, "chance_base": 55,
     "descricao": "⚫ Aço temperado com pedra vulcânica. Escuro, duro e quase sem brilho.", "preco": 90,
     "dica": "Depois de forjar muito aço, um ferreiro percebe que a pedra negra das minas muda a têmpera.", "desbloqueio": {"receita": "Aço", "mestria": 10}},
    {"nome": "Pó de Estrela", "categoria": "Componentes", "profissao": "alquimista", "nivel_min": 9, "materiais": {"Cristal Energético": 1, "Água Pura": 1, "Essência Mágica": 1}, "chance_base": 50,
     "descricao": "✨ Pó que brilha fraco no escuro. Usado em tintas e rituais.", "preco": 120,
     "dica": "Um cristal energético dissolvido do jeito certo deixa um pó que brilha sozinho.", "desbloqueio": {"receita": "Cristal Energético", "mestria": 5}},
    {"nome": "Essência Selvagem", "categoria": "Componentes", "profissao": "herborista", "nivel_min": 8, "materiais": {"Essência Herbal": 2, "Fruto da Lua": 1, "Flor Selvagem": 2}, "chance_base": 55,
     "descricao": "🌸 Extrato concentrado das plantas mais raras do bosque.", "preco": 80,
     "dica": "Quem destila essências herbais por tempo suficiente acaba descobrindo o que a flor selvagem esconde.", "desbloqueio": {"receita": "Essência Herbal", "mestria": 10}},
    {"nome": "Tinta Estelar", "categoria": "Componentes", "profissao": "escriba", "nivel_min": 9, "materiais": {"Tinta Arcana": 2, "Pó de Estrela": 1}, "chance_base": 50,
     "descricao": "🌌 Tinta que parece guardar um pedaço do céu noturno.", "preco": 150,
     "dica": "Um escriba que domina a tinta arcana pode misturá-la com algo que brilha por conta própria.", "desbloqueio": {"receita": "Tinta Arcana", "mestria": 8}},
    {"nome": "Talismã de Lobo", "categoria": "Componentes", "profissao": "cacador", "nivel_min": 9, "materiais": {"Pele de Lobo": 2, "Presa Afiada": 2, "Corda": 1}, "chance_base": 50,
     "descricao": "🐺 Amuleto que os caçadores veteranos dizem afastar maus presságios.", "preco": 110,
     "dica": "Quem trabalha muito o couro aprende a dar outro uso ao que sobra dos lobos.", "desbloqueio": {"receita": "Bolsa de Couro", "mestria": 10}},
    {"nome": "Anel do Cervo Prateado", "categoria": "Joias", "profissao": "joalheiro", "nivel_min": 7, "materiais": {"Anel de Prata": 1, "Chifre de Cervo": 1, "Ametista": 1}, "chance_base": 55,
     "descricao": "💍 Anel de prata com um fragmento de chifre e uma ametista. Pesado de simbolismo.", "preco": 160,
     "dica": "Depois de muitos anéis de prata, um joalheiro vê como misturar osso de caça e pedra roxa.", "desbloqueio": {"receita": "Anel de Prata", "mestria": 10}},
    {"nome": "Tempero Selvagem", "categoria": "Componentes", "profissao": "cozinheiro", "nivel_min": 6, "materiais": {"Sal Grosso": 2, "Erva Comum": 2, "Baga Roxa": 1}, "chance_base": 60,
     "descricao": "🧂 Mistura de sal, ervas e baga que deixa qualquer caça mais saborosa.", "preco": 40,
     "dica": "Quem prepara muito ensopado de caça acaba criando o seu próprio tempero.", "desbloqueio": {"receita": "Ensopado de Caça", "mestria": 8}},
]
_SECRETAS_POR_NOME = {r["nome"]: r for r in RECEITAS_SECRETAS}

# =========================
# MESTRIA POR RECEITA
# Cada unidade criada com sucesso conta. +1% de chance a cada 5 e +1 de qualidade a cada 10 (máx. +10 cada).
# =========================
MESTRIA_TITULOS = [(10, "Praticante"), (25, "Hábil"), (50, "Mestre"), (100, "Grão-Mestre")]


def _col_prof():
    from profissoes_sistema import colecao_profissoes
    return colecao_profissoes


def _chave_mestria(nome: str) -> str:
    return nome.replace(".", "").replace("$", "")


def mestria_contagem(user_id: int, nome: str) -> int:
    try:
        doc = _col_prof().find_one({"discord_id": user_id}, {"mestria": 1}) or {}
        return int((doc.get("mestria") or {}).get(_chave_mestria(nome), 0))
    except Exception:
        return 0


def mestria_bonus(n: int):
    """(bônus de chance em %, bônus de qualidade)."""
    return min(10, n // 5), min(10, n // 10)


def mestria_titulo(n: int):
    t = None
    for lim, nome in MESTRIA_TITULOS:
        if n >= lim:
            t = nome
    return t


def receitas_descobertas(user_id: int) -> list:
    try:
        doc = _col_prof().find_one({"discord_id": user_id}, {"receitas_secretas": 1}) or {}
        return [n for n in (doc.get("receitas_secretas") or []) if n in _SECRETAS_POR_NOME]
    except Exception:
        return []


def conceder_receita(user_id: int, nome: str) -> bool:
    """Marca a receita secreta como descoberta. Devolve True se era nova."""
    if nome not in _SECRETAS_POR_NOME:
        return False
    r = _col_prof().update_one({"discord_id": user_id, "receitas_secretas": {"$ne": nome}},
                               {"$addToSet": {"receitas_secretas": nome, "descobertas_novas": nome}})
    if r.modified_count == 1:
        return True
    if _col_prof().count_documents({"discord_id": user_id}) == 0:
        _col_prof().insert_one({"discord_id": user_id, "ativa": None, "niveis": {}, "xp": {}, "receitas_secretas": [nome], "descobertas_novas": [nome]})
        return True
    return False


def registrar_mestria(user_id: int, nome: str, n: int) -> list:
    """Soma `n` à mestria da receita e descobre as receitas secretas que dependem dela. Devolve os nomes novos."""
    if n <= 0:
        return []
    try:
        _col_prof().update_one({"discord_id": user_id}, {"$inc": {f"mestria.{_chave_mestria(nome)}": n}}, upsert=True)
        total = mestria_contagem(user_id, nome)
        novas = []
        for s in RECEITAS_SECRETAS:
            d = s["desbloqueio"]
            if d["receita"] == nome and total >= d["mestria"] and conceder_receita(user_id, s["nome"]):
                novas.append(s["nome"])
        return novas
    except Exception as e:
        print(f"[MESTRIA] Erro: {e}")
        return []


def receitas_do_jogador(user_id: int) -> list:
    """Receitas normais + secretas já descobertas."""
    return RECEITAS + [_SECRETAS_POR_NOME[n] for n in receitas_descobertas(user_id)]

# =========================
# QUALIDADES
# =========================
QUALIDADES = [
    ("Comum", 0),
    ("Boa", 10),
    ("Superior", 20),
    ("Perfeita", 35),
]
# multiplicador de valor de venda por qualidade (usado pela loja)
VALOR_QUALIDADE = {"Comum": 1.0, "Boa": 1.2, "Superior": 1.5, "Perfeita": 2.0}

_SUFIXO = re.compile(r"\s\((Boa|Superior|Perfeita)\)$")


def nome_base(nome: str) -> str:
    """'Espada Longa (Boa)' -> 'Espada Longa'."""
    return _SUFIXO.sub("", str(nome))


def qualidade_do_nome(nome: str) -> str:
    m = _SUFIXO.search(str(nome))
    return m.group(1) if m else "Comum"


# =========================
# LISTAGENS
# =========================
def receitas_da_profissao(profissao, user_id=None):
    base = receitas_do_jogador(user_id) if user_id else RECEITAS
    return [r for r in base if r["profissao"] == profissao]


def listar_categorias(profissao=None):
    base = receitas_da_profissao(profissao) if profissao else RECEITAS
    return sorted({r["categoria"] for r in base})


def listar_receitas_categoria(categoria, profissao, nivel, user_id=None):
    base = receitas_do_jogador(user_id) if user_id else RECEITAS
    return [
        r for r in base
        if r["categoria"] == categoria and r["profissao"] == profissao and nivel >= r["nivel_min"]
    ]


# =========================
# INVENTÁRIO (acesso direto, com remoção exata)
# =========================
def _ler_inventario(user_id: int) -> list:
    doc = pegar_colecao_inventarios().find_one({"discord_id": user_id})
    return list(doc.get("itens", [])) if doc else []


def contagem_inventario(user) -> Counter:
    return Counter(_ler_inventario(user.id))


def _consumir_exato(user_id: int, materiais: dict) -> bool:
    """Remove exatamente as quantidades pedidas. Só grava se o inventário não mudou no meio do caminho."""
    col = pegar_colecao_inventarios()
    for _ in range(3):
        itens = _ler_inventario(user_id)
        cont = Counter(itens)
        if any(cont[m] < q for m, q in materiais.items()):
            return False
        resta = dict(materiais)
        novo = []
        for x in itens:
            if resta.get(x, 0) > 0:
                resta[x] -= 1
                continue
            novo.append(x)
        res = col.update_one({"discord_id": user_id, "itens": itens}, {"$set": {"itens": novo}})
        if res.modified_count == 1:
            return True
    return False


# =========================
# REGRAS
# =========================
def calcular_chance(user, receita) -> int:
    nivel = pegar_nivel(user, receita["profissao"])
    bonus = max(0, nivel - receita["nivel_min"]) * BONUS_CHANCE_POR_NIVEL
    bonus += mestria_bonus(mestria_contagem(user.id, receita["nome"]))[0]
    try:                                            # poções ativas (Maestria / Artífice)
        import pocoes as _pc
        bonus += _pc.valor(user.id, "craft")
    except Exception:
        pass
    try:                                            # Bancada da Oficina própria: +2% por nível
        from database import bancodedados as _bd
        bonus += 2 * int((_bd["oficinas"].find_one({"discord_id": user.id}) or {}).get("bancada") or 0)
    except Exception:
        pass
    return max(CHANCE_MIN, min(receita["chance_base"] + bonus, CHANCE_MAX))


def rolar_qualidade(user, receita=None, bonus_extra: int = 0) -> str:
    prof = receita["profissao"] if receita else pegar_profissao_ativa(user)
    bonus = bonus_profissao(user, prof)["qualidade"] + bonus_extra
    if receita:
        bonus += mestria_bonus(mestria_contagem(user.id, receita["nome"]))[1]
    roll = random.randint(1, 100) + bonus
    for nome, limite in reversed(QUALIDADES):
        if roll >= 60 + limite:
            return nome
    return "Comum"


def nome_final(receita, qualidade: str) -> str:
    if receita["categoria"] in CATEGORIAS_COM_QUALIDADE and qualidade != "Comum":
        return f"{receita['nome']} ({qualidade})"
    return receita["nome"]


def maximo_craftavel(user, receita) -> int:
    """Quantas unidades dá para criar com os materiais que o jogador tem (limitado a MAX_LOTE)."""
    cont = contagem_inventario(user)
    n = min(cont[m] // q for m, q in receita["materiais"].items())
    return max(0, min(MAX_LOTE, n))


def pode_craftar(user, receita, qtd: int = 1):
    if pegar_profissao_ativa(user) != receita["profissao"]:
        return False, "Profissão incorreta"
    if pegar_nivel(user, receita["profissao"]) < receita["nivel_min"]:
        return False, "Nível insuficiente"
    cont = contagem_inventario(user)
    for mat, q in receita["materiais"].items():
        if cont[mat] < q * qtd:
            return False, "Materiais insuficientes"
    return True, None


# =========================
# AÇÕES
# =========================
def executar_craft_lote(user, receita, qtd: int = 1) -> dict:
    """Cria `qtd` unidades (cada uma com sua própria rolagem).
    Devolve {"erro": motivo} ou {"feitos": {nome_final: n}, "falhas": n, "xp": int, "nivel": int, "upou": bool}."""
    qtd = max(1, min(int(qtd), MAX_LOTE))
    pode, motivo = pode_craftar(user, receita, qtd)
    if not pode:
        return {"erro": motivo}

    total = {m: q * qtd for m, q in receita["materiais"].items()}
    if not _consumir_exato(user.id, total):
        return {"erro": "Materiais insuficientes (o inventário mudou)"}

    chance = calcular_chance(user, receita)
    feitos, falhas, novos = Counter(), 0, []
    xp = 0
    for _ in range(qtd):
        if random.randint(1, 100) <= chance:
            nome = nome_final(receita, rolar_qualidade(user, receita))
            feitos[nome] += 1
            novos.append(nome)
            xp += 6 + 3 * receita["nivel_min"]
        else:
            falhas += 1
            xp += 3

    if novos:
        pegar_colecao_inventarios().update_one(
            {"discord_id": user.id}, {"$push": {"itens": {"$each": novos}}}, upsert=True)

    try:
        import pocoes as _pc
        xp = max(1, int(xp * (1 + _pc.valor(user.id, "xp") / 100))) if xp else xp
    except Exception:
        pass
    nivel, upou = ganhar_xp_profissao(user, receita["profissao"], xp)
    descobertas = registrar_mestria(user.id, receita["nome"], sum(feitos.values()))
    return {"feitos": dict(feitos), "falhas": falhas, "xp": xp, "nivel": nivel, "upou": upou, "descobertas": descobertas}


# desempenho no minigame (0..1) -> (bônus na chance, bônus na qualidade, multiplicador de XP)
def _mods_minigame(perf: float):
    if perf >= 1.0:
        return 15, 15, 1.5
    if perf >= 0.5:
        return 5, 5, 1.25
    if perf > 0:
        return -5, 0, 1.0
    return -15, 0, 0.5


def executar_craft_jogo(user, receita, qtd: int, perf: float) -> dict:
    """Criação com minigame: `perf` (0 a 1) mexe na chance, na qualidade e no XP. Perfeito (1.0) pode dar
    uma unidade grátis. Os materiais são consumidos AQUI (chame só depois do minigame ou no início, como
    a oficina faz). Devolve o mesmo formato de executar_craft_lote (+ "gratis")."""
    qtd = max(1, min(int(qtd), MAX_LOTE))
    pode, motivo = pode_craftar(user, receita, qtd)
    if not pode:
        return {"erro": motivo}
    total = {m: q * qtd for m, q in receita["materiais"].items()}
    if not _consumir_exato(user.id, total):
        return {"erro": "Materiais insuficientes (o inventário mudou)"}
    return finalizar_craft_jogo(user, receita, qtd, perf)


def finalizar_craft_jogo(user, receita, qtd: int, perf: float) -> dict:
    """Parte final (rolagens, entrega e XP), para quando os materiais já foram consumidos antes do jogo."""
    b_chance, b_qual, m_xp = _mods_minigame(perf)
    chance = max(CHANCE_MIN, min(calcular_chance(user, receita) + b_chance, CHANCE_MAX))
    extra = bonus_profissao(user, receita["profissao"])["extra"]
    feitos, falhas, novos, xp, gratis = Counter(), 0, [], 0, 0
    for _ in range(qtd):
        if random.randint(1, 100) <= chance:
            nome = nome_final(receita, rolar_qualidade(user, receita, b_qual))
            feitos[nome] += 1
            novos.append(nome)
            xp += 6 + 3 * receita["nivel_min"]
        else:
            falhas += 1
            xp += 3
    if perf >= 1.0 and novos and random.random() < 0.15 + 0.05 * extra:
        gratis = 1
        nome = nome_final(receita, rolar_qualidade(user, receita, b_qual))
        feitos[nome] += 1
        novos.append(nome)
    if novos:
        pegar_colecao_inventarios().update_one(
            {"discord_id": user.id}, {"$push": {"itens": {"$each": novos}}}, upsert=True)
    xp = max(1, int(xp * m_xp))
    try:
        import pocoes as _pc
        xp = max(1, int(xp * (1 + _pc.valor(user.id, "xp") / 100)))
    except Exception:
        pass
    nivel, upou = ganhar_xp_profissao(user, receita["profissao"], xp)
    descobertas = registrar_mestria(user.id, receita["nome"], sum(feitos.values()))
    return {"feitos": dict(feitos), "falhas": falhas, "xp": xp, "nivel": nivel, "upou": upou,
            "gratis": gratis, "chance": chance, "descobertas": descobertas}


def consumir_materiais(user, receita, qtd: int) -> bool:
    qtd = max(1, min(int(qtd), MAX_LOTE))
    return _consumir_exato(user.id, {m: q * qtd for m, q in receita["materiais"].items()})


def executar_craft(user, receita):
    """Compatível com o código antigo: ('sucesso', qualidade) / ('falha', None) / ('erro', motivo)."""
    r = executar_craft_lote(user, receita, 1)
    if "erro" in r:
        return "erro", r["erro"]
    if r["feitos"]:
        return "sucesso", qualidade_do_nome(next(iter(r["feitos"])))
    return "falha", None
