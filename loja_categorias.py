"""
loja_categorias.py — decide a categoria de cada item da loja (Discord e site) e quais itens são
"de prateleira" (comprados, não precisam ser achados).

Sem dependências. Uso:
    categoria("Espada Longa")        -> "Armas"
    categoria("Peixe Jhœt")          -> None   (desconhecido: quem chamou decide)
"""
import re
import unicodedata

# (chave usada no Discord, nome mostrado, emoji) — na ordem em que aparecem
CATEGORIAS = [
    ("armas", "Armas", "⚔️"),
    ("municao", "Munição", "🏹"),
    ("focos", "Focos Mágicos", "🔮"),
    ("escudos", "Escudos", "🛡️"),
    ("vestes", "Vestes", "👘"),
    ("instrumentos", "Instrumentos", "🪕"),
    ("ferramentas", "Ferramentas", "🧰"),
    ("picaretas", "Picaretas", "⛏️"),
    ("cura", "Cura", "❤️"),
    ("comida", "Comida", "🍖"),
    ("bebidas", "Bebidas", "🍺"),
    ("ingredientes", "Ingredientes", "🧂"),
    ("utilitarios", "Utilitários", "🧭"),
]
NOME_POR_CHAVE = {k: n for k, n, _ in CATEGORIAS}
CHAVE_POR_NOME = {n: k for k, n, _ in CATEGORIAS}
NOMES = [n for _, n, _ in CATEGORIAS]

# categorias antigas/automáticas: só estas são corrigidas sozinhas (o que o Mestre escolheu à mão fica)
GENERICAS = {"", "itens", "item", "vestes", "cura", "bebidas", "picaretas", "outros", "outras"}


def _n(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn").strip()


_EXATOS = {
    # focos mágicos
    "cajado": "focos", "varinha": "focos", "livro de feitico": "focos", "papiro de feitico": "focos", "baralho": "focos",
    # armas
    "chave de mecanismo": "armas", "pistola / rifle": "armas", "machado (uma mao)": "armas",
    # ferramentas de profissão
    "vara de pescar": "ferramentas", "machado de lenhador": "ferramentas", "cesto de colheita": "ferramentas", "arco de caca": "ferramentas",
    # cura
    "alcool destilado": "ingredientes", "cristal energetico": "ingredientes", "erva medicinal": "cura",
    "kit de primeiros socorros": "cura", "elixir revigorante": "cura", "espeto de peixe": "comida",
    # ingredientes básicos
    "agua pura": "ingredientes", "aco": "ingredientes", "polvora": "ingredientes", "corda": "ingredientes",
    "frasco de vidro": "ingredientes", "tecido limpo": "ingredientes", "essencia magica": "ingredientes",
    "fibra vegetal": "ingredientes", "areia": "ingredientes", "sal grosso": "ingredientes", "farinha": "ingredientes",
    # utilitários
    "sinalizador eter": "utilitarios", "visao dos cacados": "utilitarios", "fumigeno de fuga": "utilitarios",
    "relogio comunicador": "utilitarios", "decreto supremo": "utilitarios",
    "seringa de adrenalina": "cura", "elixir do martir": "cura", "balsamo regenerativo": "cura",
}

_REGRAS = [
    ("picaretas", r"\bpicareta"),
    ("municao", r"^(flechas?|virotes?|balas?|dardos?|projeteis)\b"),
    ("escudos", r"\bescudo\b"),
    ("vestes", r"\b(armadura|tunica|vestido|traje|manto|capa|bota|botas|luvas?|manopla|elmo|capacete|veste|roupa|cinto|capuz|colete|amuleto)\b"),
    ("instrumentos", r"\b(flauta|tambor|banjo|alaude|violino|harpa|lira|gaita|trombeta|pandeiro|violao)\b"),
    ("focos", r"\b(cajado|varinha|grimorio|livro de feitico|papiro de feitico|orbe)\b"),
    ("armas", r"\b(espada|machado|adaga|lanca|martelo|glaive|tridente|chicote|katana|foice|clava|maca|arco|besta|pistola|rifle|florete|cimitarra|alabarda|punhal|krag|dagnus|raio de aco)\b"),
    ("cura", r"\b(pocao|pocoes|elixir|balsamo|antidoto|unguento|curativo|remedio|seringa)\b"),
    ("bebidas", r"\b(cerveja|vinho|hidromel|rum|licor|aguardente|cidra|whisky|vodka)\b"),
    ("comida", r"\b(espeto|pao|torta|ensopado|assado|sopa|racao|bolo|queijo|guisado|churrasco|biscoito|mingau|pastel)\b"),
    ("ferramentas", r"\b(ferramenta|cesto|vara|pa|enxada|serra|pinca|bigorna)\b"),
]


def chave(nome, descricao=""):
    n = _n(nome)
    if n in _EXATOS:
        return _EXATOS[n]
    for k, rx in _REGRAS:
        if re.search(rx, n):
            return k
    d = _n(descricao)
    if "municao" in d:
        return "municao"
    if re.match(r"^\W*arma\b", d) or " arma " in f" {d} ":
        return "armas"
    if "consumivel" in d or "recupera" in d and "hp" in d:
        return "cura"
    if "utilitario" in d or "rastreamento" in d:
        return "utilitarios"
    return None


def categoria(nome, descricao=""):
    k = chave(nome, descricao)
    return NOME_POR_CHAVE.get(k) if k else None


def eh_generica(cat):
    return _n(cat) in GENERICAS
