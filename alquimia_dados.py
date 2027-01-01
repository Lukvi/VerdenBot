"""
alquimia_dados.py — receitas novas do Alquimista e o efeito de cada poção. Só dados (sem imports do bot).

NOVAS_RECEITAS : somadas às receitas do crafting_sistema.
ITENS          : descrição e preço de venda de cada item novo (o bot cria no banco se faltar).
EFEITOS        : o que cada poção faz ao ser usada. Tipos:
   cura       cura HP na hora (entra na tabela de curas)
   regen      cura `valor` HP a cada `passo` segundos durante `dur`
   drop       +valor% de chance de itens extras nas coletas (prof = profissão ou "*" para todas) por `dur`
   craft      +valor pontos de chance de sucesso ao criar itens por `dur`
   xp         +valor% de XP de profissão ao criar itens por `dur`
   narrativo  efeito de mesa: aparece como "efeito ativo" por `dur` e o Mestre aplica
   uso        uso único com rolagem: o jogador rola `dado` e o Mestre aplica
A qualidade da poção (Boa/Superior/Perfeita) aumenta o valor e a duração.
"""


def _r(nome, cat, nivel, mats, chance):
    return {"nome": nome, "categoria": cat, "profissao": "alquimista", "nivel_min": nivel, "materiais": mats, "chance_base": chance}


NOVAS_RECEITAS = [
    # ---- Componentes ----
    _r("Essência de Ervas", "Componentes", 2, {"Erva Medicinal": 2, "Água Pura": 1}, 80),
    _r("Extrato de Cogumelo", "Componentes", 3, {"Cogumelo Comum": 2, "Água Pura": 1}, 75),
    _r("Sal Alquímico", "Componentes", 5, {"Areia": 2, "Enxofre": 1}, 70),
    _r("Pó de Gema", "Componentes", 9, {"Ametista": 1, "Sal Alquímico": 1}, 60),
    _r("Quintessência", "Componentes", 13, {"Essência Mágica": 2, "Essência Vital": 1, "Cristal Energético": 1}, 50),
    # ---- Cura ----
    _r("Antídoto", "Consumíveis", 4, {"Erva Medicinal": 1, "Extrato de Cogumelo": 1, "Água Pura": 1}, 75),
    _r("Poção de Regeneração", "Consumíveis", 7, {"Essência de Ervas": 2, "Seiva Dourada": 1, "Frasco de Vidro": 1}, 65),
    _r("Poção de Cura Suprema", "Consumíveis", 15, {"Poção de Cura Grande": 2, "Essência Vital": 2, "Quintessência": 1}, 45),
    _r("Elixir da Vida", "Consumíveis", 15, {"Poção de Cura Suprema": 1, "Fruto da Lua": 3, "Diamante": 1, "Quintessência": 1}, 35),
    # ---- Para as profissões (o bot aplica) ----
    _r("Poção do Colhedor", "Consumíveis", 5, {"Essência de Ervas": 1, "Baga Roxa": 2, "Frasco de Vidro": 1}, 70),
    _r("Poção da Maré", "Consumíveis", 6, {"Água Pura": 2, "Sal Alquímico": 1, "Frasco de Vidro": 1}, 70),
    _r("Poção do Rastreador", "Consumíveis", 6, {"Extrato de Cogumelo": 1, "Pele de Lobo": 1, "Frasco de Vidro": 1}, 70),
    _r("Poção do Lenhador", "Consumíveis", 6, {"Resina": 2, "Casca de Árvore": 2, "Frasco de Vidro": 1}, 70),
    _r("Poção de Maestria", "Consumíveis", 9, {"Essência de Ervas": 2, "Pó de Gema": 1, "Frasco de Vidro": 1}, 60),
    _r("Poção de Aprendizado", "Consumíveis", 11, {"Essência de Ervas": 2, "Safira": 1, "Frasco de Vidro": 1}, 55),
    _r("Elixir da Fortuna", "Consumíveis", 12, {"Essência de Ervas": 2, "Seiva Dourada": 1, "Topázio": 1, "Frasco de Vidro": 1}, 55),
    _r("Elixir do Artífice", "Consumíveis", 14, {"Quintessência": 1, "Pó de Gema": 1, "Rubi": 1, "Frasco de Vidro": 1}, 50),
    # ---- De mesa (o Mestre aplica) ----
    _r("Elixir de Coragem", "Consumíveis", 7, {"Flor Selvagem": 2, "Álcool Destilado": 1, "Frasco de Vidro": 1}, 65),
    _r("Poção de Visão Noturna", "Consumíveis", 6, {"Baga Roxa": 2, "Extrato de Cogumelo": 1, "Frasco de Vidro": 1}, 65),
    _r("Poção de Força de Urso", "Consumíveis", 8, {"Garra de Urso": 1, "Essência de Ervas": 1, "Frasco de Vidro": 1}, 60),
    _r("Poção de Agilidade", "Consumíveis", 8, {"Pena de Ave": 2, "Essência de Ervas": 1, "Frasco de Vidro": 1}, 60),
    _r("Poção de Resistência ao Fogo", "Consumíveis", 10, {"Carvão": 2, "Sal Alquímico": 1, "Obsidiana": 1, "Frasco de Vidro": 1}, 55),
    _r("Poção de Resistência ao Frio", "Consumíveis", 10, {"Pele de Lobo": 1, "Seiva Dourada": 1, "Sal Alquímico": 1, "Frasco de Vidro": 1}, 55),
    _r("Poção de Respirar na Água", "Consumíveis", 11, {"Água Pura": 2, "Fruto da Lua": 1, "Frasco de Vidro": 1}, 55),
    _r("Poção da Invisibilidade", "Consumíveis", 15, {"Quintessência": 1, "Ametista": 1, "Pena de Ave": 2, "Frasco de Vidro": 1}, 40),
    # ---- Frascos de combate ----
    _r("Frasco de Ácido", "Consumíveis", 8, {"Enxofre": 2, "Álcool Destilado": 1, "Frasco de Vidro": 1}, 60),
    _r("Bomba de Fumaça", "Consumíveis", 5, {"Pólvora": 1, "Carvão": 1, "Frasco de Vidro": 1}, 70),
    _r("Óleo Inflamável", "Consumíveis", 9, {"Resina": 2, "Álcool Destilado": 1, "Frasco de Vidro": 1}, 60),
]

H, D = 3600, 7200
EFEITOS = {
    "Antídoto": {"tipo": "narrativo", "dur": 0, "texto": "Neutraliza veneno e toxinas leves no alvo. O Mestre aplica."},
    "Poção de Cura Suprema": {"tipo": "cura", "valor": 60},
    "Elixir da Vida": {"tipo": "cura", "valor": 100},
    "Poção de Regeneração": {"tipo": "regen", "valor": 3, "passo": 300, "dur": H, "texto": "Recupera 3 HP a cada 5 minutos durante 1 hora."},
    "Poção do Colhedor": {"tipo": "drop", "prof": "herborista", "valor": 12, "dur": H, "texto": "+12% de chance de itens extras na colheita de ervas por 1 hora."},
    "Poção da Maré": {"tipo": "drop", "prof": "pescador", "valor": 15, "dur": H, "texto": "+15% de chance de pescaria dupla por 1 hora."},
    "Poção do Rastreador": {"tipo": "drop", "prof": "cacador", "valor": 15, "dur": H, "texto": "+15% de chance de drops raros na caça por 1 hora."},
    "Poção do Lenhador": {"tipo": "drop", "prof": "lenhador", "valor": 15, "dur": H, "texto": "+15% de chance de itens extras ao cortar árvores por 1 hora."},
    "Elixir da Fortuna": {"tipo": "drop", "prof": "*", "valor": 10, "dur": D, "texto": "+10% de chance de itens extras em todas as coletas por 2 horas."},
    "Poção de Maestria": {"tipo": "craft", "valor": 5, "dur": H, "texto": "+5% de chance de sucesso ao criar itens por 1 hora."},
    "Elixir do Artífice": {"tipo": "craft", "valor": 10, "dur": D, "texto": "+10% de chance de sucesso ao criar itens por 2 horas."},
    "Poção de Aprendizado": {"tipo": "xp", "valor": 25, "dur": H, "texto": "+25% de XP de profissão ao criar itens por 1 hora."},
    "Elixir de Coragem": {"tipo": "narrativo", "dur": H, "texto": "Imune a medo e intimidação por 1 hora. O Mestre aplica."},
    "Poção de Visão Noturna": {"tipo": "narrativo", "dur": H, "texto": "Enxerga no escuro como se fosse dia por 1 hora."},
    "Poção de Força de Urso": {"tipo": "narrativo", "dur": H, "texto": "+2 em testes de Força por 1 hora."},
    "Poção de Agilidade": {"tipo": "narrativo", "dur": H, "texto": "+2 em testes de Agilidade por 1 hora."},
    "Poção de Resistência ao Fogo": {"tipo": "narrativo", "dur": H, "texto": "Metade do dano de fogo por 1 hora."},
    "Poção de Resistência ao Frio": {"tipo": "narrativo", "dur": H, "texto": "Imune ao frio e metade do dano de gelo por 1 hora."},
    "Poção de Respirar na Água": {"tipo": "narrativo", "dur": H, "texto": "Respira debaixo d'água por 1 hora."},
    "Poção da Invisibilidade": {"tipo": "narrativo", "dur": 600, "texto": "Fica invisível por 10 minutos (quebra se atacar)."},
    "Frasco de Ácido": {"tipo": "uso", "dado": "2d6", "texto": "Arremessa o frasco: causa 2d6 de dano ácido ao alvo. Role e o Mestre aplica."},
    "Bomba de Fumaça": {"tipo": "uso", "texto": "Uma nuvem de fumaça cobre a área: visão bloqueada por alguns turnos. O Mestre define o alcance."},
    "Óleo Inflamável": {"tipo": "narrativo", "dur": 600, "texto": "A arma causa +1d4 de dano de fogo por 10 minutos."},
}

_E = lambda e, d, p: {"emoji": e, "desc": d, "preco": p}
ITENS = {
    "Essência de Ervas": _E("🌿", "Extrato concentrado de ervas medicinais, base de várias poções", 9),
    "Extrato de Cogumelo": _E("🍄", "Extrato espesso de cogumelos, usado em antídotos e poções de visão", 8),
    "Sal Alquímico": _E("🧂", "Sal refinado com enxofre, estabiliza misturas alquímicas", 12),
    "Pó de Gema": _E("💎", "Gema moída com sal alquímico, amplifica poções", 45),
    "Quintessência": _E("🔮", "Essência pura de vida e magia. Ingrediente das poções supremas", 120),
    "Antídoto": _E("🧪", "Neutraliza veneno e toxinas leves", 14),
    "Poção de Regeneração": _E("💚", "Recupera 3 HP a cada 5 minutos durante 1 hora", 35),
    "Poção de Cura Suprema": _E("❤️", "Recupera 60 de HP imediatamente", 90),
    "Elixir da Vida": _E("✨", "Recupera 100 de HP imediatamente", 260),
    "Poção do Colhedor": _E("🌱", "+12% de itens extras na colheita de ervas por 1 hora", 30),
    "Poção da Maré": _E("🎣", "+15% de chance de pescaria dupla por 1 hora", 30),
    "Poção do Rastreador": _E("🏹", "+15% de drops raros na caça por 1 hora", 30),
    "Poção do Lenhador": _E("🪓", "+15% de itens extras ao cortar árvores por 1 hora", 30),
    "Elixir da Fortuna": _E("🍀", "+10% de itens extras em todas as coletas por 2 horas", 85),
    "Poção de Maestria": _E("⚒️", "+5% de chance de sucesso ao criar itens por 1 hora", 60),
    "Elixir do Artífice": _E("🛠️", "+10% de chance de sucesso ao criar itens por 2 horas", 150),
    "Poção de Aprendizado": _E("📚", "+25% de XP de profissão ao criar itens por 1 hora", 70),
    "Elixir de Coragem": _E("🦁", "Imune a medo e intimidação por 1 hora", 32),
    "Poção de Visão Noturna": _E("🌙", "Enxerga no escuro por 1 hora", 28),
    "Poção de Força de Urso": _E("🐻", "+2 em testes de Força por 1 hora", 50),
    "Poção de Agilidade": _E("🪶", "+2 em testes de Agilidade por 1 hora", 50),
    "Poção de Resistência ao Fogo": _E("🔥", "Metade do dano de fogo por 1 hora", 65),
    "Poção de Resistência ao Frio": _E("❄️", "Imune ao frio e metade do dano de gelo por 1 hora", 65),
    "Poção de Respirar na Água": _E("🌊", "Respira debaixo d'água por 1 hora", 70),
    "Poção da Invisibilidade": _E("👻", "Invisível por 10 minutos (quebra se atacar)", 240),
    "Frasco de Ácido": _E("🧫", "Arremessável: 2d6 de dano ácido", 55),
    "Bomba de Fumaça": _E("💨", "Bloqueia a visão numa área", 22),
    "Óleo Inflamável": _E("🛢️", "A arma causa +1d4 de fogo por 10 minutos", 48),
}
