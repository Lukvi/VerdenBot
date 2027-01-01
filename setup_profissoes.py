# setup_profissoes.py
"""
Itens novos das profissões (Lenhador e Caçador) + ferramentas.

Você NÃO precisa rodar nada à mão: o floresta_painel chama `garantir_itens()` quando o bot liga e
insere no banco só o que ainda não existe (pode chamar quantas vezes quiser).
Se preferir rodar manualmente:  python setup_profissoes.py
"""
from database import bancodedados

# ---------------- ferramentas (também aparecem na Loja) ----------------
FERRAMENTAS_PROFISSAO = [
    {"nome": "Machado de Lenhador", "descricao": "🪓 Ferramenta de lenhador. Necessária para usar /cortar.", "preco": 40},
    {"nome": "Cesto de Colheita", "descricao": "🧺 Cesto de vime para colher ervas. Necessário para usar /colher.", "preco": 30},
    {"nome": "Arco de Caça", "descricao": "🏹 Arco de madeira para caçar. Necessário para usar /cacar.", "preco": 50},
]

# ---------------- drops do Lenhador ----------------
ITENS_LENHADOR = [
    {"nome": "Madeira Nobre", "descricao": "🪵 Madeira rara e resistente, usada em arcos e móveis finos.", "preco": 10},
    {"nome": "Resina", "descricao": "🍯 Seiva grudenta de pinheiro, usada em tochas e colas.", "preco": 6},
    {"nome": "Casca de Árvore", "descricao": "🌰 Casca grossa de carvalho, usada em tintas e curtimento.", "preco": 4},
    {"nome": "Seiva Dourada", "descricao": "✨ Seiva brilhante de árvores antigas. Muito valiosa.", "preco": 35},
]

# ---------------- drops do Caçador ----------------
ITENS_CACADOR = [
    {"nome": "Carne Fresca", "descricao": "🥩 Cura: +3 HP. Estraga se demorar demais.", "preco": 4},
    {"nome": "Couro", "descricao": "🟫 Pele curtida de animal, base de roupas e bolsas.", "preco": 5},
    {"nome": "Osso", "descricao": "🦴 Osso resistente, útil em ferramentas e rituais.", "preco": 3},
    {"nome": "Presa Afiada", "descricao": "🦷 Presa de javali ou lobo, afiada como uma lâmina.", "preco": 12},
    {"nome": "Pena de Ave", "descricao": "🪶 Pena leve usada em flechas e adornos.", "preco": 2},
    {"nome": "Chifre de Cervo", "descricao": "🦌 Chifre imponente, valorizado por artesãos.", "preco": 15},
    {"nome": "Pele de Lobo", "descricao": "🐺 Pele espessa e quente. Muito valorizada.", "preco": 30},
    {"nome": "Garra de Urso", "descricao": "🐻 Garra enorme de urso. Troféu raro de caçadores.", "preco": 45},
]

# ---------------- itens criados pelas receitas novas ----------------
ITENS_CRIADOS = [
    {"nome": "Corda", "descricao": "🪢 Corda resistente de fibra vegetal.", "preco": 8},
    {"nome": "Tocha", "descricao": "🔥 Tocha de madeira e resina. Ilumina o caminho.", "preco": 12},
    {"nome": "Tinta Natural", "descricao": "🎨 Tinta feita de casca de árvore e resina.", "preco": 18},
    {"nome": "Cabo Reforçado", "descricao": "🛠️ Cabo de madeira nobre trançado com corda. Para ferramentas finas.", "preco": 40},
    {"nome": "Tecido Limpo", "descricao": "🧻 Pano de couro tratado, limpo e macio.", "preco": 8},
    {"nome": "Bolsa de Couro", "descricao": "👜 Bolsa resistente feita à mão.", "preco": 25},
    {"nome": "Amuleto de Presa", "descricao": "🧿 Amuleto de caçador feito com presas e osso.", "preco": 60},
]

# ---------------- ingredientes e produtos do Alquimista ----------------
ITENS_ALQUIMIA = [
    {"nome": "Erva Comum", "descricao": "🌿 Erva simples, base de muitas misturas. Cai ao cortar árvores.", "preco": 3},
    {"nome": "Planta Fermentável", "descricao": "🌾 Planta que fermenta fácil. Cai ao cortar carvalhos.", "preco": 5},
    {"nome": "Enxofre", "descricao": "🟡 Pó amarelo e fedido. Encontrado ao minerar.", "preco": 9},
    {"nome": "Essência Mágica", "descricao": "🔮 Essência rara condensada em minérios.", "preco": 40},
    {"nome": "Essência Vital", "descricao": "💗 Essência de vida pura. Rara: árvores antigas e grandes predadores.", "preco": 55},
    {"nome": "Frasco de Vidro", "descricao": "🧪 Frasco para poções.", "preco": 8},
    {"nome": "Erva Medicinal", "descricao": "🌱 Erva processada. Cura: +5 HP.", "preco": 8},
    {"nome": "Álcool Destilado", "descricao": "🧴 Álcool concentrado para curativos.", "preco": 20},
    {"nome": "Pólvora", "descricao": "💥 Pó explosivo de enxofre e carvão.", "preco": 18},
    {"nome": "Cristal Energético", "descricao": "💎 Cristal carregado de energia.", "preco": 70},
    {"nome": "Poção de Cura Pequena", "descricao": "🧪 Cura: +10 HP.", "preco": 25},
    {"nome": "Poção de Cura Média", "descricao": "🧪 Cura: +20 HP.", "preco": 55},
    {"nome": "Poção de Cura Grande", "descricao": "🧪 Cura: +35 HP.", "preco": 110},
    {"nome": "Kit de Primeiros Socorros", "descricao": "🩹 Cura: +25 HP.", "preco": 80},
    {"nome": "Elixir Revigorante", "descricao": "⚗️ Cura: +15 HP e energia.", "preco": 130},
]

# ---------------- Etapa 6: ingredientes de loja, pratos e joias ----------------
INGREDIENTES_BASICOS = [   # também ficam à venda na Loja
    {"nome": "Sal Grosso", "descricao": "🧂 Tempero básico para qualquer prato.", "preco": 3},
    {"nome": "Farinha", "descricao": "🌾 Farinha de trigo para pães e tortas.", "preco": 4},
    {"nome": "Água Pura", "descricao": "💧 Água limpa de nascente. Cura: +2 HP. Usada em poções, chás e tintas.", "preco": 3},
]
PRATOS = [   # nome, cura (a cura de cada prato também está em itens_painel.CURAS), preço
    ("Carne Assada", 8, 14), ("Peixe Grelhado", 8, 14), ("Sopa de Ervas", 7, 12), ("Pão Rústico", 6, 10),
    ("Caldo de Raiz Doce", 10, 18), ("Ensopado de Caça", 14, 28), ("Torta de Peixe", 12, 32),
    ("Banquete do Caçador", 20, 50), ("Festim Real", 30, 110), ("Banquete dos Deuses", 45, 260),
]
ITENS_PRATOS = [{"nome": n, "descricao": f"🍽️ Prato caseiro. Cura: +{c} HP.", "preco": p} for n, c, p in PRATOS]
JOIAS = [
    ("Anel de Cobre", "💍", 25), ("Anel de Prata", "💍", 45), ("Anel de Ouro", "💍", 80),
    ("Colar de Ametista", "📿", 130), ("Brinco de Esmeralda", "💎", 190), ("Pingente de Safira", "📿", 220),
    ("Diadema de Rubi", "👑", 350), ("Coroa de Diamante", "👑", 600),
]
ITENS_JOIAS = [{"nome": n, "descricao": f"{e} Joia feita à mão. Quanto melhor a qualidade, mais vale.", "preco": p}
               for n, e, p in JOIAS]

# ---------------- Herborista e Escriba ----------------
PRODUTOS_HERBORISTA = [  # nome, descrição, preço
    ("Chá de Ervas", "🍵 Chá simples e reconfortante. Cura: +6 HP.", 12),
    ("Infusão de Cogumelo", "🍄 Infusão terrosa. Cura: +8 HP.", 16),
    ("Unguento Curativo", "🧴 Pomada de ervas e resina. Cura: +10 HP.", 22),
    ("Tintura Verde", "🌿 Tintura concentrada de ervas. Componente.", 20),
    ("Bálsamo de Flores", "🌸 Bálsamo perfumado. Cura: +14 HP.", 40),
    ("Essência Herbal", "🍃 Essência pura das ervas. Componente raro.", 45),
    ("Elixir do Bosque", "🧪 Elixir das florestas. Cura: +25 HP.", 90),
    ("Panaceia Verde", "💚 Remédio lendário dos herboristas. Cura: +40 HP.", 240),
]
PRODUTOS_ESCRIBA = [
    ("Papel Rústico", "📄 Folha de papel de fibra. Componente.", 6),
    ("Tinta Escura", "🖤 Tinta de casca. Componente.", 8),
    ("Pergaminho em Branco", "📜 Pergaminho pronto para receber escrita.", 18),
    ("Pergaminho de Cura Menor", "📜 Ao ler, cura +12 HP.", 38),
    ("Mapa Ilustrado", "🗺️ Mapa desenhado à mão. Colecionável.", 60),
    ("Tinta Arcana", "🔮 Tinta carregada de magia. Componente raro.", 70),
    ("Pergaminho de Cura Maior", "📜 Ao ler, cura +30 HP.", 120),
    ("Pergaminho Arcano", "✨ Pergaminho com runas ativas. Muito valioso.", 300),
]
ITENS_HERBORISTA = [{"nome": n, "descricao": d, "preco": p} for n, d, p in PRODUTOS_HERBORISTA]
ITENS_ESCRIBA = [{"nome": n, "descricao": d, "preco": p} for n, d, p in PRODUTOS_ESCRIBA]


def _todos():
    itens = FERRAMENTAS_PROFISSAO + ITENS_LENHADOR + ITENS_CACADOR + ITENS_CRIADOS + ITENS_ALQUIMIA + INGREDIENTES_BASICOS + ITENS_PRATOS + ITENS_JOIAS + ITENS_HERBORISTA + ITENS_ESCRIBA
    try:  # materiais de criação que podem estar faltando no banco (Fibra Vegetal, Corda, Aço...)
        from setup_itens import ITENS_CRAFT
        itens = itens + list(ITENS_CRAFT)
    except Exception:
        pass
    return itens


def garantir_itens() -> int:
    """Insere no banco os itens que ainda não existem. Devolve quantos foram inseridos."""
    col = bancodedados["itens"]
    novos = 0
    for item in _todos():
        if not col.find_one({"nome": item["nome"]}):
            col.insert_one(dict(item))
            novos += 1
            print(f"[PROFISSOES] Item inserido: {item['nome']}")
    return novos


if __name__ == "__main__":
    print(f"{garantir_itens()} item(ns) novo(s) inserido(s).")
