from database import bancodedados

# Itens de ataque
itens_comuns = [
    {"nome": "Espada Longa", "descricao": "💥 Dano: 1d14", "preco": 5},
    {"nome": "Espada", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Machado (uma mão)", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Cajado", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Varinha", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Livro de Feitiço", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Papiro de Feitiço", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Escudo", "descricao": "🛡️ Se o bloqueio falhar, reduz 1d10 do dano", "preco": 5},
    {"nome": "Lança", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Adaga", "descricao": "💥 Dano: 1d8", "preco": 5},
    {"nome": "Martelo", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Arco", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Besta", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Chave de Mecanismo", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Pistola / Rifle", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Flauta", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Tambor", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Banjo", "descricao": "⚔️ Arma. O dado de dano está no Livro do Jogador.", "preco": 5},
    {"nome": "Baralho", "descricao": "🔮 Ferramenta básica para leituras e conjurações simples", "preco": 5},
    {"nome": "Flechas", "descricao": "🏹 Munição: 1 compra = 20 flechas (5 Mønters). Gasta 1 por disparo.", "preco": 5},
    {"nome": "Virotes", "descricao": "🏹 Munição: 1 compra = 20 virotes (5 Mønters). Gasta 1 por disparo.", "preco": 5},
    {"nome": "Balas", "descricao": "🔫 Munição: 1 compra = 20 balas (5 Mønters). Gasta 1 por disparo.", "preco": 5},
    {"nome": "Vara de Pescar", "descricao": "🎣 Permite pescar alimentos ou itens raros em rios e lagos.", "preco": 10},
]

# Vestes comuns
vestes_comuns = [
    {"nome": "Armadura Pesada", "descricao": "❤️ Vida extra: +30 pontos (parte de conjunto)", "preco": 10},
    {"nome": "Túnica", "descricao": "❤️ Vida extra: +10 pontos (parte de conjunto)", "preco": 5},
    {"nome": "Traje de Sereia", "descricao": "❤️ Vida extra: +10 pontos (parte de conjunto)", "preco": 5},
    {"nome": "Vestido", "descricao": "❤️ Vida extra: +10 pontos (parte de conjunto)", "preco": 5},
]

# Itens de Cura
itens_cura = [
    {"nome": "Poção de Cura Pequena", "descricao": "❤️ Recupera 10 de HP imediatamente", "preco": 8},
    {"nome": "Poção de Cura Média", "descricao": "❤️ Recupera 20 de HP imediatamente", "preco": 15},
    {"nome": "Poção de Cura Grande", "descricao": "❤️ Recupera 35 de HP imediatamente", "preco": 25},
    {"nome": "Álcool Destilado", "descricao": "🧪 Líquido purificado usado em curas e processos alquímicos", "preco": 6},
    {"nome": "Cristal Energético", "descricao": "🔮 Cristal com energia estabilizada — componente alquímico avançado", "preco": 22},
    {"nome": "Erva Medicinal", "descricao": "🌿 Cura leve: +5 de HP — item simples, porém útil", "preco": 4},
    {"nome": "Kit de Primeiros Socorros", "descricao": "🩹 Recupera 25 de HP — uso único", "preco": 18},
    {"nome": "Elixir Revigorante", "descricao": "✨ Recupera 15 de HP e remove efeitos leves (atordoamento/fraqueza)", "preco": 20},
    {"nome": "Espeto de peixe", "descricao": "Um espeto de madeira firme, ainda levemente escurecido pelo fogo, atravessando um peixe pequeno de rio.", "preco": 10},
]

# Bebidas alcoólicas fudidas
bebidas_alcoólicas = [
    {"nome": "Cerveja Escarlate", "descricao": "Líquido vermelho espumante, considerada uma bebida de homem", "preco": 15},
    {"nome": "Vinho Velho", "descricao": "🍷 Cura: +2 HP, mas pode causar confusão temporária.", "preco": 6},

]

if __name__ == "__main__":
    # Só roda uma vez para popular o banco
    bancodedados["itens"].insert_many(itens_comuns + vestes_comuns + itens_cura + bebidas_alcoólicas)
    print("Itens inseridos no banco!")

# minérios que podem ser encontrados na mineração (bem valiosos)
MINERIOS = [
    {"nome": "Ferro", "descricao": "Metal comum e resistente. Usado para forjar ferramentas básicas e armas simples. Pode ser vendido por 20 moedas.", "preco": 20},
    {"nome": "Carvão", "descricao": "Combustível essencial para fundição. Usado em forjas e processos de criação. Pode ser vendido por 15 moedas.", "preco": 15},
    {"nome": "Cobre", "descricao": "Metal maleável, usado em ferramentas, ligas e condução de energia. Pode ser vendido por 30 moedas.", "preco": 30},
    {"nome": "Prata", "descricao": "Metal precioso com propriedades mágicas. Usado em encantamentos e itens místicos. Pode ser vendido por 55 moedas.", "preco": 55},
    {"nome": "Ouro", "descricao": "Metal valioso e brilhante. Usado para moedas, joias e itens de luxo. Pode ser vendido por 70 moedas.", "preco": 70},
    {"nome": "Ametista", "descricao": "Cristal roxo com propriedades de proteção. Muito usado em joias e rituais. Pode ser vendido por 80 moedas.", "preco": 80},
    {"nome": "Esmeralda", "descricao": "Pedra verde rara. Muito valorizada por sua beleza e poder mágico. Pode ser vendido por 90 moedas.", "preco": 90},
    {"nome": "Rubi", "descricao": "Pedra vermelha poderosa. Usada em joias e para reforçar itens mágicos. Pode ser vendido por 100 moedas.", "preco": 100},
    {"nome": "Diamante", "descricao": "Pedra extremamente rara e resistente. Usada para criar itens lendários e ferramentas superiores. Pode ser vendido por 120 moedas.", "preco": 120},
    {"nome": "Topázio", "descricao": "Pedra amarela brilhante. Usada em joias e encantamentos de energia. Pode ser vendido por 75 moedas.", "preco": 75},
    {"nome": "Safira", "descricao": "Pedra azul profunda. Usada para itens de proteção e poder mental. Pode ser vendido por 85 moedas.", "preco": 85},
    {"nome": "Obsidiana", "descricao": "Vidro vulcânico negro. Muito resistente e usado para criar lâminas e ferramentas fortes. Pode ser vendido por 60 moedas.", "preco": 60},
]



# picaretas que podem ser criadas a partir dos minérios
PICARETAS = [
    {"nome": "Picareta de Cobre", "descricao": "Bônus +5% na mineração. Barata e básica, mas frágil. (chance maior de quebrar)", "preco": 90},
    {"nome": "Picareta de Ferro", "descricao": "Bônus +10% na mineração. Mais resistente e eficiente que o cobre.", "preco": 120},
    {"nome": "Picareta de Prata", "descricao": "Bônus +15% na mineração. Leve e precisa, ideal para minérios raros.", "preco": 200},
    {"nome": "Picareta de Ouro", "descricao": "Bônus +20% na mineração. Rara e valiosa, porém mais frágil que outras.", "preco": 260},
    {"nome": "Picareta de Obsidiana", "descricao": "Bônus +25% na mineração. Muito afiada, ótima para pedras duras.", "preco": 240},
    {"nome": "Picareta de Topázio", "descricao": "Bônus +30% na mineração. Ótima para achar minérios raros com mais facilidade.", "preco": 280},
    {"nome": "Picareta de Safira", "descricao": "Bônus +35% na mineração. Precisa e resistente, usada para mineração refinada.", "preco": 310},
    {"nome": "Picareta de Ametista", "descricao": "Bônus +40% na mineração. Encantada, com chance baixa de quebrar.", "preco": 300},
    {"nome": "Picareta de Esmeralda", "descricao": "Bônus +45% na mineração. Forte e estável, com alta durabilidade.", "preco": 330},
    {"nome": "Picareta de Rubi", "descricao": "Bônus +50% na mineração. Excelente para mineração intensa e longa.", "preco": 360},
    {"nome": "Picareta de Diamante", "descricao": "Bônus +60% na mineração. A melhor picareta, quase indestrutível.", "preco": 420},
]

#ITENS PARA CRAFTING

ITENS_CRAFT = [
{"nome": "Água Pura", "descricao": "💧 Água limpa e própria para preparo de poções e processos básicos", "preco": 2},
{"nome": "Aço", "descricao": "⚙️ Metal resistente usado na fabricação de armas e armaduras", "preco": 6},
{"nome": "Pólvora", "descricao": "🔥 Mistura explosiva usada em armas de fogo e armadilhas", "preco": 7},
{"nome": "Corda", "descricao": "🪢 Corda resistente usada para amarração, escalada e armadilhas", "preco": 4},
{"nome": "Frasco de Vidro", "descricao": "🧴 Recipiente de vidro usado para poções e elixires", "preco": 3},
{"nome": "Tecido Limpo", "descricao": "🩹 Tecido higienizado para curativos e kits médicos", "preco": 4},
{"nome": "Essência Mágica", "descricao": "✨ Energia mágica concentrada usada em alquimia avançada", "preco": 12},
{"nome": "Fibra Vegetal", "descricao": "🌱 Fibras naturais extraídas de plantas, usadas em cordas e tecidos simples", "preco": 2},
{"nome": "Areia", "descricao": "🏖️ Areia fina usada na fabricação de vidro e processos artesanais", "preco": 1},

]
# peixes que podem ser encontrados no /pescar
peixes = [
    {"nome": "Pedra Lisa", "descricao": "🪨 Macia ao toque. Usada em meditação e foco.", "preco": 1},
    {"nome": "Peixe Jhœt", "descricao": "Sua carne pode ser cozida ou assada e cura 2 de HP.", "preco": 5},
    {"nome": "Peixe Dėll Ænder", "descricao": "Sua carne pode ser cozida e cura 3 de HP.", "preco": 10},
    {"nome": "Peixe Oroke", "descricao": "Peixe muito nutritivo que habita todos os rios. É inofensivo. Sua carne pode ser assada e cura 2 de HP.", "preco": 10},
    {"nome": "Peixe Leverkle", "descricao": "Pequeno peixe inofensivo e nutritivo que habita todos os mares. Sua carne pode ser assada e cura 3 de HP.", "preco": 5},
    {"nome": "Okdre Pixinil", "descricao": "Okdre Pixinil, espécie larga do peixe Okdre. Sua carne pode ser assada e cura 3 de HP.", "preco": 5},
    {"nome": "Okdre Turingui", "descricao": "Okdre Turingui, espécie pequena do peixe Okdre. Sua carne pode ser assada e cura 3 de HP.", "preco": 5},
    {"nome": "Okdre Quinronem", "descricao": "Okdre Quinronem, espécie comum do peixe Okdre. Sua carne pode ser assada e cura 3 de HP.", "preco": 5},
    {"nome": "Peixe Wæralhiquintus", "descricao": "Belo peixe encontrado no fundo de todos os mares e rios. São inofensivos a ponto de vista, mas se atacado, libera um veneno em todo o seu redor que, se não tratado (Tomando uma poção Antídoto por 14 dias), morrerá. Sua carne pode ser assada e cura 15 de HP (não aumenta a vida. Se o limite de vida for cinco e você estiver com 3, ele só curará até 5).", "preco": 25}
]

itens_cidade_comuns = [
    {"nome": "Erva Curativa", "descricao": "🌿 Cura: +3 HP ao ser usada.", "preco": 5},
    {"nome": "Fruto Selvagem", "descricao": "🍎 Cura: +1 HP. Pode ser comido cru.", "preco": 2},
    {"nome": "Flor Selvagem", "descricao": "🌸 Cura: +1 HP e acalma a mente.", "preco": 2},
    {"nome": "Água Pura", "descricao": "💧 Cura: +2 HP ao beber.", "preco": 3},
    {"nome": "Ovo de Pássaro", "descricao": "🥚 Cura: +1 HP se cozido.", "preco": 3},
    {"nome": "Cascalho", "descricao": "🪨 Dano: pode causar 1 de dano ao ser arremessado.", "preco": 1},
    {"nome": "Madeira", "descricao": "🪵 Material útil para fogueiras, reparos ou construção.", "preco": 2},
    {"nome": "Dez Mønters", "descricao": "🟤 Moeda comum de pequeno valor. (10 Mønters)", "preco": 10},
    {"nome": "Chave Enferrujada", "descricao": "🗝️ Pode abrir baús antigos ou trancar algo esquecido.", "preco": 5},
    {"nome": "Corda Forte", "descricao": "🪢 Essencial para escalar, prender ou construir.", "preco": 6},
    {"nome": "Tinta Preta", "descricao": "🖋️ Essencial para inscrições mágicas ou feitiços de selo.", "preco": 4},
    {"nome": "Pedaço de Metal", "descricao": "🔩 Pode ser usado em consertos ou fundido em armas.", "preco": 3},
    {"nome": "Pó de Pedra", "descricao": "🪨 Pó usado em magias de terra ou alquimia pesada.", "preco": 4},
    {"nome": "Garrafas Vazias", "descricao": "🍾 Útil para armazenar líquidos ou mensagens.", "preco": 2},
    {"nome": "Caco de Espelho", "descricao": "🪞 Reflete luz. Pode ser usado em truques ou rituais menores.", "preco": 2},
    {"nome": "Pano Rasgado", "descricao": "🧣 Pode ser usado como bandagem improvisada.", "preco": 1},
    {"nome": "Botão de Roupa", "descricao": "🧵 Nada especial, mas pode ter utilidade em vestes.", "preco": 1},
    {"nome": "Tábua Solta", "descricao": "🪚 Útil para barricadas ou fogueiras improvisadas.", "preco": 1},
    {"nome": "Par de Sandálias", "descricao": "🥾 Gastas, mas usáveis. Evita penalidades de terreno urbano.", "preco": 3},
    {"nome": "Tampa de Barril", "descricao": "🛢️ Pode servir como escudo improvisado (dano -1).", "preco": 2},
]

itens_cidade_raros = [
    {"nome": "Cristal Místico", "descricao": "🔮 Cura: +1 HP ou pode ser usado em rituais.", "preco": 8},
    {"nome": "Livro Antigo", "descricao": "📖 Contém segredos esquecidos. Pode ensinar magias ou encantar itens.", "preco": 25},
    {"nome": "30 Mønters", "descricao": "⚪ Moeda valorizada usada em feiras e cidades. (30 Mønters)", "preco": 30},
    {"nome": "Poção de cura instantânea", "descricao": "✨ Cura: +20 HP.", "preco": 15},
    {"nome": "Amuleto", "descricao": "📿 Cura: +1 HP e protege contra maldições menores.", "preco": 12},
    {"nome": "Pena Branca", "descricao": "🕊️ Símbolo de paz. Dizem que atrai boa sorte em desafios.", "preco": 3},
    {"nome": "Runa Antiga", "descricao": "🌀 Dano: explode e causa 3 de dano.", "preco": 20},
    {"nome": "Mapa Rasgado", "descricao": "🗺️ Um pedaço de mapa antigo. Pode indicar tesouros ocultos.", "preco": 7},
    {"nome": "Relógio Quebrado", "descricao": "⏱️ Antigo, mas mágico. Às vezes atrasa o tempo em combate.", "preco": 18},
]

itens_cidade_valiosos = [
    {"nome": "100 Mønters", "descricao": "🟡 Moeda rara, usada para grandes trocas. (100 Mønters)", "preco": 100},
    {"nome": "Gema Brilhante", "descricao": "💠 Brilha com luz interna. Muito valiosa em comércios mágicos.", "preco": 30},
    {"nome": "50 Mønters", "descricao": "🟡 Moeda rara, usada para grandes trocas. (50 Mønters)", "preco": 50},
    {"nome": "Talismã", "descricao": "🔮 Cura: +1 HP ou bloqueia um ataque leve.", "preco": 10},
    {"nome": "Chave Nobre", "descricao": "🔐 Abre portas especiais ou cofres em grandes cidades.", "preco": 25},
    {"nome": "Contrato de Compra", "descricao": "📜 Documento mágico que transfere propriedade de imóveis.", "preco": 40},
    {"nome": "Olho de Corvo", "descricao": "👁️ Permite ver intenções hostis por 10 segundos.", "preco": 28},
    {"nome": "Tomo Proibido", "descricao": "📚 Um livro que revela magias negras. Extremamente perigoso.", "preco": 100},
    {"nome": "Símbolo de Guilda", "descricao": "🏅 Prova de filiação a uma guilda poderosa. Valor alto entre certos NPCs.", "preco": 50},
    {"nome": "Estatueta de Ouro", "descricao": "🗿 Obra de arte valiosa. Pode ser vendida por alto preço.", "preco": 75},
]

nada_encontrado_mensagens_cidade = [
    "Você revirou a área, mas não encontrou nada útil.",
    "A cidade estava movimentada demais para procurar algo.",
    "Você tropeçou num pedinte e acabou desistindo da busca.",
    "Nada de interessante por aqui... talvez mais tarde.",
    "As ruas estavam limpas demais hoje. Nenhum item à vista."
]

itens_floresta_comuns = [
    {"nome": "Fruto Selvagem", "descricao": "🍎 Cura: +1 HP. Pode ser comido cru.", "preco": 2},
    {"nome": "Erva Curativa", "descricao": "🌿 Cura: +3 HP ao ser usada.", "preco": 5},
    {"nome": "Flor Selvagem", "descricao": "🌸 Cura: +1 HP e acalma a mente.", "preco": 2},
    {"nome": "Casca de Árvore", "descricao": "🌲 Usada em rituais de proteção ou para criar pergaminhos primitivos.", "preco": 2},
    {"nome": "Galho Seco", "descricao": "🪵 Pode ser usado como arma improvisada ou para fazer fogueiras.", "preco": 1},
    {"nome": "Cogumelo Comum", "descricao": "🍄 Comestível, cura +1 HP. Pode ter efeito leve de relaxamento.", "preco": 2},
    {"nome": "Semente de Planta", "descricao": "🌱 Pode gerar recursos após crescimento ou cura +1 HP.", "preco": 3},
    {"nome": "Raiz Torcida", "descricao": "🌿 Usada em tônicos simples ou poções caseiras.", "preco": 2},
    {"nome": "Madeira", "descricao": "🪵 Material útil para fogueiras, reparos ou construção.", "preco": 2},
    {"nome": "Folha Grande", "descricao": "🍃 Pode servir de prato, curativo ou cobertura de abrigo.", "preco": 1},
    {"nome": "Teia de Aranha", "descricao": "🕸️ Grudenta. Usada para fazer armadilhas simples.", "preco": 2},
    {"nome": "Baga Roxa", "descricao": "🫐 Cura +1 HP, mas deixa a boca tingida por horas.", "preco": 1},
    {"nome": "Musgo Verde", "descricao": "🌿 Suave ao toque, ajuda a estancar sangramentos leves.", "preco": 2},
    {"nome": "Casulo Vazio", "descricao": "🪰 Estrutura orgânica leve, serve como recipiente.", "preco": 1},
    {"nome": "Orelha de Coelho", "descricao": "🐰 Amuleto de sorte usado por caçadores. Pode influenciar rolagens.", "preco": 5},
    {"nome": "Folhas Secas", "descricao": "🍂 Queimam fácil. Úteis para criar chamas rápidas.", "preco": 1},
    {"nome": "Carne Fresca", "descricao": "🥩 Cura: +3 HP quando preparada.", "preco": 6},
    {"nome": "Pedra Lisa", "descricao": "🪨 Macia ao toque. Usada em meditação e foco.", "preco": 1},
    {"nome": "Pena de Corvo", "descricao": "🪶 Usada em poções de visão ou magias de sombra.", "preco": 4},
    {"nome": "Espinho Rígido", "descricao": "🌵 Causa 1 de dano. Pode ser lançado ou usado em armadilhas.", "preco": 2},
]

itens_floresta_raros = [
    {"nome": "Fruto da Lua", "descricao": "🌕 Cura: +4 HP e remove efeitos negativos.", "preco": 12},
    {"nome": "Pó de Esmeralda", "descricao": "✨ Cura: +5 HP. Efeito mágico raro.", "preco": 15},
    {"nome": "Cristal de Orvalho", "descricao": "💧 Brilha ao luar. Usado em encantamentos naturais.", "preco": 10},
    {"nome": "Raiz Brilhante", "descricao": "🌟 Emete luz fraca. Ingrediente de magias luminosas.", "preco": 8},
    {"nome": "Fungo Azulado", "descricao": "🍄 Cura: +3 HP, mas pode causar tontura breve.", "preco": 6},
    {"nome": "Ossos Pequenos", "descricao": "🦴 Restos de animais pequenos. Usados em artesanato ou necromancia.", "preco": 2},
    {"nome": "Runa de Madeira", "descricao": "🔸 Ativada com sangue, causa dano leve em área.", "preco": 15},
    {"nome": "Sombra Presa em Frasco", "descricao": "🌫️ Usada em feitiços de ilusão ou fuga.", "preco": 20},
    {"nome": "Garra de Fera", "descricao": "🐾 Causa 2 de dano. Pode ser empunhada como arma rudimentar.", "preco": 8},
    {"nome": "Folha Dourada", "descricao": "🍂 Brilha como ouro. Muito usada em poções de visão.", "preco": 10},
]

itens_floresta_valiosos = [
    {"nome": "Pedra Rara", "descricao": "💎 Pode ter valor alto em negociações ou rituais.", "preco": 15},
    {"nome": "Relíquia Quebrada", "descricao": "🧱 Fragmento de um artefato antigo. Pode ser restaurada ou encantada.", "preco": 10},
    {"nome": "50 Mønters", "descricao": "🟡 Moeda rara, usada para grandes trocas. (50 Mønters)", "preco": 50},
    {"nome": "Gema Brilhante", "descricao": "💠 Brilha com luz interna. Muito valiosa em comércios mágicos.", "preco": 30},
    {"nome": "Coração de Árvore", "descricao": "🌳 Núcleo mágico. Pode ser usado em magias de vida ou proteção.", "preco": 45},
    {"nome": "Folha do Destino", "descricao": "🍁 Só cresce uma vez por século. Traz visões do futuro.", "preco": 60},
    {"nome": "Sangue de Lobo Alfa", "descricao": "🩸 Usado em rituais de força. Valioso para xamãs.", "preco": 35},
    {"nome": "Esporo Antigo", "descricao": "🌫️ Relíquia viva. Usado em alquimia vegetal poderosa.", "preco": 40},
    {"nome": "Estatueta de Madeira Viva", "descricao": "🪵 Pequena figura que se move sozinha. Enigmática e rara.", "preco": 50},
    {"nome": "Raiz de Mandrágora", "descricao": "🧿 Planta grita ao ser arrancada. Extremamente poderosa.", "preco": 75},
    {"nome": "Pau Robusto", "descricao": "🪵 Grosso e pesado.", "preco": 10},
]

mensagens_nada_floresta = [
    "Você vasculhou entre raízes e folhas... mas só encontrou silêncio.",
    "O farfalhar das árvores encobriu qualquer pista. Nada foi encontrado.",
    "Um esquilo te encarou e fugiu com algo brilhante. Que pena.",
    "Você se distraiu com o som de uma coruja. Quando percebeu, já era tarde demais.",
    "Pegadas frescas estavam por perto... mas quem as fez levou tudo consigo.",
    "Você tropeçou numa raiz e decidiu que hoje não era o seu dia.",
    "A floresta parecia respirar... mas não revelou nada a você.",
    "Seu instinto dizia que havia algo ali... mas seus olhos não encontraram.",
    "Tudo parecia quieto demais. Talvez algo estivesse te observando.",
    "A névoa cobriu o chão. Você hesitou... e voltou de mãos vazias.",
]

itens_congelante_comuns = [
    {"nome": "Neve Compacta", "descricao": "❄️ Pode ser usada para resfriar objetos ou apagar fogo.", "preco": 1},
    {"nome": "Galho Congelado", "descricao": "🌲 Frágil, mas útil para fogueiras rápidas.", "preco": 1},
    {"nome": "Fruta Invernal", "descricao": "🍇 Cura: +1 HP. Cresce em regiões frias.", "preco": 3},
    {"nome": "Cogumelo Branco", "descricao": "🍄 Cura leve, mas pode causar sonolência.", "preco": 2},
    {"nome": "Pele de Coelho Ártico", "descricao": "🐰 Usada para isolamento ou venda.", "preco": 5},
    {"nome": "Água Gelada", "descricao": "💧 Cura: +2 HP, mas reduz velocidade temporariamente.", "preco": 3},
    {"nome": "Pena de Corvo Nevado", "descricao": "🪶 Usada em poções contra o frio.", "preco": 4},
    {"nome": "Bloco de Gelo", "descricao": "🧊 Pode conservar alimentos ou ser usado como arma improvisada.", "preco": 2},
    {"nome": "Musgo Congelado", "descricao": "🌿 Reduz febres e acalma calafrios.", "preco": 3},
    {"nome": "Raiz Dura", "descricao": "🌱 Ingrediente amargo, mas resistente a venenos.", "preco": 2},
    {"nome": "Carne Congelada", "descricao": "🥩 Cura: +3 HP ao ser descongelada e preparada.", "preco": 6},
    {"nome": "Pedra Lisa", "descricao": "🪨 Comum, porém fria como o gelo. Boa para meditação.", "preco": 1},
    {"nome": "Garra de Raposa do Gelo", "descricao": "🦊 Causa 1 de dano. Muito leve.", "preco": 4},
    {"nome": "Fios de Lã Velha", "descricao": "🧶 Reaproveitáveis. Ajudam no isolamento térmico.", "preco": 2},
    {"nome": "Pedaço de Esqui Quebrado", "descricao": "⛷️ Pode ser usado como arma improvisada ou lenha.", "preco": 3},
    {"nome": "Pó de Gelo", "descricao": "❄️ Usado em poções de resfriamento ou conservação.", "preco": 2},
    {"nome": "Botas Furadas", "descricao": "🥾 Proporcionam pouca proteção contra o frio. Valor simbólico.", "preco": 1},
    {"nome": "Chifre de Alce", "descricao": "🦌 Decorativo ou usado como arma de 2 de dano.", "preco": 5},
    {"nome": "Lenço Congelado", "descricao": "🧣 Pode ser descongelado e reutilizado.", "preco": 2},
    {"nome": "Semente de Pinheiro", "descricao": "🌰 Planta de regiões frias. Tem uso ritualístico.", "preco": 3},
]

itens_congelante_raros = [
    {"nome": "Cristal de Gelo Eterno", "descricao": "💎 Nunca derrete. Muito usado em encantamentos.", "preco": 18},
    {"nome": "Fungo de Neve", "descricao": "🍄 Cura +4 HP, mas pode reduzir o calor corporal temporariamente.", "preco": 8},
    {"nome": "Lágrima Congelada", "descricao": "💧 Dizem que pertenceu a um espírito perdido.", "preco": 15},
    {"nome": "Runa do Vento Norte", "descricao": "🌀 Invoca uma rajada gelada (dano leve + empurrão).", "preco": 20},
    {"nome": "Pó de Nevasca", "descricao": "🌫️ Causa cegueira por 5 segundos se jogado ao vento.", "preco": 12},
    {"nome": "Véu da Bruma", "descricao": "🌁 Usado em rituais de invisibilidade no gelo.", "preco": 10},
    {"nome": "Olho de Coruja Branca", "descricao": "👁️ Permite visão noturna por 10 minutos.", "preco": 14},
    {"nome": "Casulo de Inseto Congelado", "descricao": "🪱 Usado em alquimia. Contém magia estagnada.", "preco": 9},
    {"nome": "Ramo Prateado", "descricao": "🌿 Brilha à noite. Usado como foco mágico.", "preco": 10},
    {"nome": "Fragmento de Espelho Gélido", "descricao": "🪞 Reflete memórias. Requer cuidado ao usar.", "preco": 18},
]

itens_congelante_valiosos = [
    {"nome": "Coração de Urso Polar", "descricao": "❤️ Usado em poções de força brutal. Muito raro.", "preco": 40},
    {"nome": "Fóssil Antigo", "descricao": "🦴 Pode ser vendido a estudiosos por bom preço.", "preco": 50},
    {"nome": "Gema Glacial", "descricao": "💠 Capaz de congelar pequenas quantidades de água ao toque.", "preco": 60},
    {"nome": "Olho de Tempestade", "descricao": "🌩️ Fragmento mágico de uma nevasca lendária.", "preco": 80},
    {"nome": "Colar do Norte", "descricao": "📿 Protege contra magias de frio. Item cobiçado.", "preco": 55},
    {"nome": "Mandíbula de Lobo Branco", "descricao": "🐺 Usada em armaduras mágicas e rituais xamânicos.", "preco": 48},
    {"nome": "Estátua de Gelo Vivo", "descricao": "🧊 Move-se levemente quando não olham. Artefato poderoso.", "preco": 100},
    {"nome": "Tecido de Neve Eterna", "descricao": "🧵 Roupas feitas dele anulam penalidades por frio.", "preco": 70},
    {"nome": "Chifre Congelado de Dragão", "descricao": "🐉 Usado em rituais antigos. Muito valioso.", "preco": 85},
    {"nome": "Coroa de Gelo", "descricao": "👑 Concede resistência mágica. Item lendário.", "preco": 500},
]

mensagens_nada_congelante = [
    "Você escorregou no gelo e perdeu a chance de vasculhar.",
    "A ventania era forte demais para continuar procurando.",
    "Seu corpo começou a tremer — era melhor voltar logo.",
    "O branco da neve escondia tudo... até suas esperanças.",
    "Você viu pegadas frescas, mas não encontrou o dono. Nem itens.",
    "Algo no ar te dizia para não mexer ali. Você obedeceu.",
    "Um lobo uivou ao longe, e você se afastou da trilha.",
    "O frio era tão denso que até seus pensamentos congelaram.",
    "O lugar parecia morto... e silenciosa demais.",
    "Tudo estava imóvel. Nada além de gelo e silêncio ao redor.",
]

itens_deserto_comuns = [
    {"nome": "Água Morna", "descricao": "💧 Cura: +1 HP. Não muito refrescante, mas útil.", "preco": 2},
    {"nome": "Areia Fina", "descricao": "🏜️ Inútil sozinha, mas usada em feitiços de ocultação.", "preco": 1},
    {"nome": "Cacto Pequeno", "descricao": "🌵 Pode ser espremido para obter água. Cura +1 HP.", "preco": 2},
    {"nome": "Raiz Seca", "descricao": "🌿 Pouco nutritiva, mas serve como material ritualístico.", "preco": 1},
    {"nome": "Pedra Escaldante", "descricao": "🪨 Causa 1 de dano se jogada. Arde na pele.", "preco": 1},
    {"nome": "Lenço Velho", "descricao": "🧣 Protege parcialmente do sol e do vento.", "preco": 3},
    {"nome": "Casca de Cacto", "descricao": "🌱 Usada como recipiente rústico.", "preco": 2},
    {"nome": "Escama Ressecada", "descricao": "🐍 Usada em poções de resistência ao calor.", "preco": 3},
    {"nome": "Espinho de Areia", "descricao": "🦴 Dano: +1 se usado como arma improvisada.", "preco": 2},
    {"nome": "Fogo-Fátuo Fraco", "descricao": "💡 Luz fraca que engana viajantes. Pode ser contido.", "preco": 4},
    {"nome": "Fruto do Sol", "descricao": "🍑 Cura +2 HP. Suco ácido e nutritivo.", "preco": 4},
    {"nome": "Poeira Ardente", "descricao": "🔥 Usada em armadilhas cegantes.", "preco": 3},
    {"nome": "Fósforo Rachado", "descricao": "🧨 Pode iniciar fogo com facilidade. Frágil.", "preco": 2},
    {"nome": "Flauta de Osso", "descricao": "🎶 Usada por andarilhos para espantar animais.", "preco": 5},
    {"nome": "Carne Seca", "descricao": "🥩 Cura: +3 HP. Longa duração.", "preco": 5},
    {"nome": "Sementes Duras", "descricao": "🌰 Extremamente resistentes. Usadas como alimento ou munição.", "preco": 2},
    {"nome": "Areia Negra", "descricao": "⚫ Misturada com cinzas. Material para alquimia.", "preco": 3},
    {"nome": "Tecido Rasgado", "descricao": "🧵 Pode servir como curativo improvisado.", "preco": 1},
    {"nome": "Fragmento de Cerâmica", "descricao": "🏺 Resto de jarros antigos. Pode ser valioso em conjuntos.", "preco": 2},
    {"nome": "Manto de Pó", "descricao": "🧥 Cobre o corpo contra tempestades. Baixa proteção.", "preco": 4},
]

itens_deserto_raros = [
    {"nome": "Garra de Escorpião", "descricao": "🦂 Usada em venenos. Dano: +2 se preparada.", "preco": 6},
    {"nome": "Olho de Lagarto Solar", "descricao": "👁️ Permite detectar calor por 5 minutos.", "preco": 10},
    {"nome": "Cristal do Despertar", "descricao": "🔮 Dissipa ilusões e revela magia próxima.", "preco": 15},
    {"nome": "Tecido de Luar", "descricao": "🌙 Reflete luz, útil em feitiços de camuflagem noturna.", "preco": 12},
    {"nome": "Perfume das Dunas", "descricao": "💨 Encanta temporariamente quem sente o aroma.", "preco": 100},
    {"nome": "Fóssil Espiritual", "descricao": "🦴 Dizem conter uma alma aprisionada. Usado em necromancia.", "preco": 14},
    {"nome": "Máscara de Cerâmica", "descricao": "🎭 Protege contra maldições menores. Uso ritualístico.", "preco": 13},
    {"nome": "Veneno de Areia", "descricao": "☠️ Dano: +3. Lentamente afeta o alvo por 1 minuto.", "preco": 16},
    {"nome": "Runa da Fadiga", "descricao": "🌀 Enfraquece alvos próximos em 2 de dano por 1 turno.", "preco": 18},
    {"nome": "Coroa de Areia", "descricao": "👑 Amuleto sagrado dos antigos Khans de Flerin.", "preco": 20},
]

itens_deserto_valiosos = [
    {"nome": "Joia do Sol Ardente", "descricao": "💠 Brilha com calor interno. Extremamente valiosa.", "preco": 60},
    {"nome": "Coração de Múmia", "descricao": "🫀 Usado em magias proibidas. Muito raro e perigoso.", "preco": 75},
    {"nome": "Elmo de Ouro Quebrado", "descricao": "🪖 Restos de uma antiga civilização. Tesouro arqueológico.", "preco": 85},
    {"nome": "Areia Temporal", "descricao": "⏳ Pode desacelerar ou acelerar um feitiço em 1 turno.", "preco": 70},
    {"nome": "Estatueta Esfinge", "descricao": "🗿 Objeto mágico que guarda segredos selados.", "preco": 90},
    {"nome": "Lança de Vidro do Deserto", "descricao": "⚔️ Arma cerimonial, incrivelmente afiada. Causa 5 de dano.", "preco": 100},
    {"nome": "Tecido dos Reis", "descricao": "👘 Concede +1 defesa contra ataques mágicos de calor.", "preco": 65},
    {"nome": "Ampulheta Selada", "descricao": "⌛ Item lendário que pausa o tempo por 3 segundos.", "preco": 120},
    {"nome": "Mapa das Ruínas Ocultas", "descricao": "🗺️ Leva a um local escondido cheio de relíquias.", "preco": 80},
    {"nome": "Alma Engarrafada", "descricao": "🫙 Sussurra quando sacudida. Pode ser libertada em rituais.", "preco": 95},
]

mensagens_nada_deserto = [
    "O calor era demais... você desistiu da busca.",
    "Tempestades de areia encobriram tudo.",
    "Você tropeçou num fóssil... mas ele se desfez ao toque.",
    "Nada além de dunas, vento e cansaço.",
    "Você cavou por minutos, mas só encontrou mais areia.",
    "A miragem te enganou. Não havia nada ali.",
    "Um escorpião quase te picou — você recuou.",
    "A areia queimava demais para continuar.",
    "Seus olhos ardiam e o suor cegava. Melhor parar.",
    "Silêncio, calor e o vazio... você voltou de mãos vazias.",
]

itens_templo_comuns = [
    {"nome": "Vela Gasta", "descricao": "🕯️ Ainda acende. Pode iluminar brevemente caminhos escuros.", "preco": 2},
    {"nome": "Pedaço de Mármore", "descricao": "🪨 Restos de escultura quebrada. Pode ser vendido como material.", "preco": 3},
    {"nome": "Tecido Sagrado Rasgado", "descricao": "🧵 Usado em rituais menores ou costura de amuletos.", "preco": 3},
    {"nome": "Incenso Apagado", "descricao": "🌫️ Tem cheiro agradável. Reacende com calor.", "preco": 2},
    {"nome": "Pétalas Secas", "descricao": "🌸 Ervas rituais usadas em bênçãos simples.", "preco": 2},
    {"nome": "Corda Cerimonial", "descricao": "🪢 Usada em cerimônias antigas. Valor simbólico.", "preco": 4},
    {"nome": "Cálice Quebrado", "descricao": "🍷 Relíquia de oferendas. Pode ter valor histórico.", "preco": 3},
    {"nome": "Areia de Templo", "descricao": "🏺 Usada em círculos de proteção e encantos.", "preco": 2},
    {"nome": "Estátua de Barro", "descricao": "🗿 Representa um espírito menor. Frágil, mas respeitada.", "preco": 4},
    {"nome": "Símbolo de Pedra", "descricao": "🔹 Usado por sacerdotes. Protege contra maldições leves.", "preco": 5},
    {"nome": "Fio de Ouro Falso", "descricao": "🪙 Usado em mantos sagrados. Bonito, mas frágil.", "preco": 3},
    {"nome": "Óleo Ritual", "descricao": "🪔 Serve para acender tochas e ungir objetos sagrados.", "preco": 4},
    {"nome": "Pena Cerimonial", "descricao": "🪶 Usada para invocar vento ou canalizar preces.", "preco": 4},
    {"nome": "Amuleto Quebrado", "descricao": "📿 Perdeu o poder, mas ainda pode ser reparado.", "preco": 3},
    {"nome": "Fragmento de Espelho", "descricao": "🪞 Usado em reflexões mágicas. Potencial ritualístico.", "preco": 3},
    {"nome": "Tábua com Inscrição", "descricao": "📜 Parte de uma profecia. Incompleta, mas intrigante.", "preco": 5},
    {"nome": "Pedra com Símbolos", "descricao": "🗿 Simboliza proteção ou julgamento. Pode repelir fantasmas.", "preco": 4},
    {"nome": "Água Benta Velha", "descricao": "💧 Cura: +2 HP. Fraca, mas ainda funcional.", "preco": 4},
    {"nome": "Cinto de Iniciado", "descricao": "🧣 Marca de status dentro do templo. Valor simbólico.", "preco": 2},
    {"nome": "Sineta Enferrujada", "descricao": "🔔 Usada para afastar espíritos ou chamar proteção.", "preco": 3},
]

itens_templo_raros = [
    {"nome": "Runa de Selo", "descricao": "🔏 Usada para trancar magias ou invocar barreiras.", "preco": 15},
    {"nome": "Fragmento de Relíquia", "descricao": "🧩 Parte de um artefato antigo. Ainda emana energia.", "preco": 14},
    {"nome": "Ídolo Antigo", "descricao": "🗿 Representa uma divindade esquecida. Muito cobiçado.", "preco": 18},
    {"nome": "Fita Purificadora", "descricao": "🎗️ Remove um efeito negativo ao ser amarrada.", "preco": 12},
    {"nome": "Luz Embotada", "descricao": "💡 Fonte fraca de luz sagrada. Dura 5 minutos.", "preco": 10},
    {"nome": "Selo Protetor", "descricao": "🧿 Bloqueia o próximo ataque mágico fraco.", "preco": 16},
    {"nome": "Manuscrito Antigo", "descricao": "📖 Contém uma oração ou feitiço sagrado parcial.", "preco": 20},
    {"nome": "Máscara Ritual", "descricao": "🎭 Usada em cultos secretos. Pode influenciar sonhos.", "preco": 14},
    {"nome": "Coroa de Ramos", "descricao": "👑 Antigo símbolo de sabedoria. Inspira respeito.", "preco": 13},
    {"nome": "Poeira Consagrada", "descricao": "🌬️ Espalhada no chão, repele entidades por 1 turno.", "preco": 15},
]

itens_templo_valiosos = [
    {"nome": "Relíquia do Primórdio", "descricao": "🕯️ Um dos primeiros objetos sagrados conhecidos. Extremamente raro.", "preco": 80},
    {"nome": "Livro Sagrado Lacrado", "descricao": "📚 Ninguém conseguiu abrir. Dizem que traz iluminação total.", "preco": 90},
    {"nome": "Cálice de Ouro Antigo", "descricao": "🏆 Usado em rituais esquecidos. Coberto de runas puras.", "preco": 100},
    {"nome": "Estatueta de Luz", "descricao": "💠 Emite uma luz constante que repele sombras.", "preco": 70},
    {"nome": "Túnica do Arcanjo", "descricao": "🧥 Concede defesa mágica +1 e impede possessão.", "preco": 110},
    {"nome": "Lágrima de Marine", "descricao": "💧 Cura: +10 HP. Só pode ser usada uma vez por vida.", "preco": 95},
    {"nome": "Coroa dos Justos", "descricao": "👑 Concede imunidade a maldições enquanto usada.", "preco": 220},
    {"nome": "Voz Engarrafada", "descricao": "🔊 Sussurra preces antigas quando destampada. Canalizador poderoso.", "preco": 85},
    {"nome": "Espelho dos Mortos", "descricao": "🪞 Permite ver um espírito por vez. Altamente perigoso.", "preco": 100},
    {"nome": "Selo de Casthiel", "descricao": "⚪ Usa-se para selar portais ou entidades maiores.", "preco": 90},
]

mensagens_nada_templo = [
    "Você vasculhou entre colunas e ruínas... e só achou silêncio.",
    "O santuário parecia vazio, como se já tivessem levado tudo.",
    "Você tocou uma estátua... e uma sensação fria percorreu sua espinha. Melhor parar.",
    "O altar estava limpo demais. Suspeito. E inútil.",
    "As inscrições nas paredes se apagaram quando você se aproximou.",
    "Um canto ecoou pelas paredes. Você se escondeu. Quando saiu, nada restava.",
    "Você sentiu que algo observava... e não ousou continuar.",
    "Os sinos tocaram sozinhos. Você recuou, de mãos vazias.",
    "Havia marcas de saque recente. Alguém passou antes de você.",
    "Nada respondeu às suas preces silenciosas — nem relíquias, nem recompensas.",
]

itens_inferno_comuns = [
    {"nome": "Cinzas Negras", "descricao": "🌫️ Restos de algo antigo. Usadas em feitiços profanos.", "preco": 2},
    {"nome": "Carvão Ardente", "descricao": "🔥 Ainda queima. Pode causar 1 de dano se usado.", "preco": 2},
    {"nome": "Pedra Queimada", "descricao": "🪨 Quente ao toque. Usada em rituais infernais.", "preco": 2},
    {"nome": "Fragmento de Corrente", "descricao": "⛓️ Parte de uma prisão espiritual.", "preco": 3},
    {"nome": "Olho Seco", "descricao": "👁️ Olho de criatura torturada. Pulsante de magia vil.", "preco": 4},
    {"nome": "Unha Demoníaca", "descricao": "💅 Pode ser usada em alquimia destrutiva.", "preco": 4},
    {"nome": "Sangue Coagulado", "descricao": "🩸 Espesso e tóxico. Tem valor ritualístico.", "preco": 3},
    {"nome": "Osso Estilhaçado", "descricao": "🦴 Fragmento de um servo derrotado. Frágil.", "preco": 2},
    {"nome": "Poeira de Ossos", "descricao": "🪶 Usada para invocar sombras.", "preco": 2},
    {"nome": "Chifre Rachado", "descricao": "🐏 Parte de um espírito condenado. Levemente mágico.", "preco": 5},
    {"nome": "Pergaminho Chamuscado", "descricao": "📜 Contém parte de um feitiço perdido.", "preco": 4},
    {"nome": "Pele Queimada", "descricao": "🩹 Usada em rituais de transmutação vil.", "preco": 3},
    {"nome": "Gosma Quente", "descricao": "🧪 Viscosa e fervente. Pode causar dano ao toque.", "preco": 3},
    {"nome": "Fragmento de Jaula", "descricao": "🪤 Usado para prender entidades menores.", "preco": 3},
    {"nome": "Trapo de Cultista", "descricao": "🧣 Tecido impregnado de maldição fraca.", "preco": 2},
    {"nome": "Fumaça Engarrafada", "descricao": "🫙 Libera fumaça densa por 10 segundos.", "preco": 4},
    {"nome": "Espinho de Chamas", "descricao": "🌵 Arremessável. Pode causar 1 de dano e queimar.", "preco": 3},
    {"nome": "Marreta Derretida", "descricao": "🔨 Inutilizada, mas pode ser derretida para encantamento.", "preco": 3},
    {"nome": "Sangue de Rato Infernal", "descricao": "🐀 Usado em rituais pequenos de invocação.", "preco": 2},
    {"nome": "Cinzas Vivas", "descricao": "🪶 Ainda se mexem. Podem repelir espectros.", "preco": 4},
]

itens_inferno_raros = [
    {"nome": "Língua de Fogo", "descricao": "🔥 Arde eternamente. Usada em magias de dano direto.", "preco": 12},
    {"nome": "Fragmento de Espada Profana", "descricao": "🗡️ Emana raiva. Pode ser forjada novamente.", "preco": 15},
    {"nome": "Olho de Salamandra Infernal", "descricao": "👁️ Confere visão térmica por 1 minuto.", "preco": 13},
    {"nome": "Raiz do Abismo", "descricao": "🌱 Planta que brota em solo condenado. Componente valioso.", "preco": 14},
    {"nome": "Chicote de Fogo Fraco", "descricao": "🔗 Arma que causa 2 de dano e chance de queimadura.", "preco": 16},
    {"nome": "Selo da Dor", "descricao": "🕸️ Marca maldita que amplifica magia ofensiva.", "preco": 18},
    {"nome": "Gema Vulcânica", "descricao": "💎 Usada para armazenar feitiços de fogo.", "preco": 20},
    {"nome": "Dente de Demônio", "descricao": "🦷 Extremamente duro. Usado em poções de força.", "preco": 14},
    {"nome": "Manto da Cinza", "descricao": "🧥 Cobre o usuário, tornando-o invisível em fumaça por 1 turno.", "preco": 17},
    {"nome": "Coração Enjaulado", "descricao": "❤️ Pulsante e aprisionado. Pode invocar um servo.", "preco": 19},
]

itens_inferno_valiosos = [
    {"nome": "Chave do Abismo", "descricao": "🗝️ Abre portões selados por forças demoníacas.", "preco": 80},
    {"nome": "Chifre de Mørke", "descricao": "🐉 Fragmento de um lorde demoníaco. Poder destrutivo latente.", "preco": 100},
    {"nome": "Cálice de Sangue Perpétuo", "descricao": "🏆 Gera sangue mágico. Item valioso em rituais negros.", "preco": 90},
    {"nome": "Relíquia dos Condenados", "descricao": "📿 Protege contra fogo, mas atrai espíritos.", "preco": 85},
    {"nome": "Fragmento de Alma", "descricao": "💠 Essência corrompida que pode alimentar magias sombrias.", "preco": 95},
    {"nome": "Espada de Cinzas Vivas", "descricao": "⚔️ Arma lendária. Dano: +5 e queima o inimigo.", "preco": 120},
    {"nome": "Máscara de Agonia", "descricao": "🎭 Confere resistência mental, mas induz pesadelos.", "preco": 70},
    {"nome": "Estátua Sussurrante", "descricao": "🗿 Transmite segredos esquecidos quando tocada à meia-noite.", "preco": 110},
    {"nome": "Fornalha Portátil", "descricao": "🔥 Pode fundir itens mágicos e criar encantamentos únicos.", "preco": 100},
    {"nome": "Olho do Inferno", "descricao": "👁️ Permite ver a essência verdadeira de qualquer coisa por 10 segundos.", "preco": 130},
]

mensagens_nada_inferno = [
    "As chamas te impediram de chegar mais perto.",
    "Você ouviu sussurros... e decidiu recuar.",
    "O chão estalou sob seus pés. Melhor não forçar a sorte.",
    "Uma sombra riu de você. Você saiu de mãos vazias.",
    "Você quase tocou algo... mas foi queimado pelo ar.",
    "Tudo parecia vivo. E faminto. Você se afastou.",
    "Seus olhos arderam. Era impossível continuar.",
    "O calor roubou sua força. Não encontrou nada.",
    "Algo olhava de dentro das chamas. Você hesitou.",
    "Você viu algo se mover... mas aquilo viu você primeiro.",
]

itens_agua_comuns = [
    {"nome": "Concha Pequena", "descricao": "🐚 Usada como moeda local ou decoração simples.", "preco": 2},
    {"nome": "Algas Frescas", "descricao": "🌿 Podem ser comidas ou usadas em poções leves.", "preco": 3},
    {"nome": "Pedra Lisa", "descricao": "🪨 Suave ao toque, útil para meditação.", "preco": 1},
    {"nome": "Peixe Pequeno", "descricao": "🐟 Cura: +1 HP se cozido.", "preco": 3},
    {"nome": "Pena de Garça", "descricao": "🪶 Usada em encantamentos de vento e água.", "preco": 4},
    {"nome": "Água Pura", "descricao": "💧 Cura: +2 HP ao beber.", "preco": 3},
    {"nome": "Ovo de Peixe", "descricao": "🥚 Pode ser cozido ou usado em alquimia.", "preco": 3},
    {"nome": "Areia Fina", "descricao": "🏖️ Comum nas margens. Usada em feitiços de terra.", "preco": 1},
    {"nome": "Pluma Molhada", "descricao": "🪶 Brilha com umidade. Útil para poções.", "preco": 3},
    {"nome": "Cascalho", "descricao": "🪨 Pode causar 1 de dano quando arremessado.", "preco": 1},
    {"nome": "Caramujo", "descricao": "🐌 Pequeno, mas seu casco é usado para rituais.", "preco": 2},
    {"nome": "Madeira Flutuante", "descricao": "🪵 Usada para fazer ferramentas ou embarcações simples.", "preco": 3},
    {"nome": "Folha Aquática", "descricao": "🍃 Pode ser usada em poções de cura leve.", "preco": 3},
    {"nome": "Pérola Pequena", "descricao": "⚪ Brilha fracamente, mas é valorizada.", "preco": 5},
    {"nome": "Casca de Ostra", "descricao": "🐚 Pode ser usada para fazer ferramentas rústicas.", "preco": 2},
    {"nome": "Garrafa Vazia", "descricao": "🍾 Para armazenar líquidos mágicos ou água.", "preco": 2},
    {"nome": "Tinta de Lula", "descricao": "🖋️ Usada para inscrições temporárias.", "preco": 4},
    {"nome": "Pó de Coral", "descricao": "🦠 Utilizado em magias de proteção.", "preco": 3},
    {"nome": "Casca de Árvore", "descricao": "🌲 Usada para fazer pergaminhos ou curativos.", "preco": 2},
    {"nome": "Pena de Garça Azul", "descricao": "🪶 Rara, usada em feitiços de cura.", "preco": 6},
]

itens_agua_raros = [
    {"nome": "Cristal de Água", "descricao": "💧 Armazena energia da água para magias.", "preco": 15},
    {"nome": "Gema do Mar", "descricao": "💎 Valoroso e raro, usado em joias e feitiços.", "preco": 20},
    {"nome": "Carapaça de Tartaruga", "descricao": "🛡️ Oferece proteção natural contra ataques físicos.", "preco": 18},
    {"nome": "Ovo de Fênix Aquática", "descricao": "🥚 Extremamente raro, traz vida e renascimento.", "preco": 25},
    {"nome": "Alga Luminescente", "descricao": "✨ Brilha no escuro, usada para iluminar cavernas.", "preco": 16},
    {"nome": "Pluma de Fênix", "descricao": "🔥 Pode ser usada em rituais poderosos.", "preco": 22},
    {"nome": "Pérola Negra", "descricao": "⚫ Muito rara e valorizada, pode ser vendida por alto preço.", "preco": 30},
    {"nome": "Fragmento de Naufrágio", "descricao": "🪦 Parte de navios antigos, pode conter segredos.", "preco": 17},
    {"nome": "Escama de animal marinho", "descricao": "🐉 Usada para criar armaduras resistentes.", "preco": 28},
    {"nome": "Semente de Nenúfar Gigante", "descricao": "🌱 Pode crescer em poucos dias e serve de escudo natural.", "preco": 20},
]

itens_agua_valiosos = [
    {"nome": "Tridente Antigo", "descricao": "🔱 Arma poderosa usada por reis do mar.", "preco": 100},
    {"nome": "Amuleto de Marine", "descricao": "📿 Protege contra a pressão das profundezas.", "preco": 90},
    {"nome": "Joia do Mar Profundo", "descricao": "💠 Emite luz azul que acalma criaturas aquáticas.", "preco": 110},
    {"nome": "Cálice do Oceano", "descricao": "🏆 Concede resistência a venenos aquáticos.", "preco": 95},
    {"nome": "Mapa Submerso", "descricao": "🗺️ Revela rotas secretas e tesouros escondidos.", "preco": 85},
    {"nome": "Pele de Leviatã", "descricao": "🐋 Material para armaduras quase impenetráveis.", "preco": 120},
    {"nome": "Sopro da Sereia", "descricao": "🌬️ Encanta e controla pequenas criaturas marinhas.", "preco": 105},
    {"nome": "Essência das Águas Eternas", "descricao": "💧 Pode curar feridas graves instantaneamente.", "preco": 115},
    {"nome": "Coroa dos Mares", "descricao": "👑 Concede domínio temporário sobre criaturas aquáticas.", "preco": 130},
    {"nome": "Lágrima do Kraken", "descricao": "🦑 Rara e mística, usada em poções de poder.", "preco": 125},
]

mensagens_nada_agua = [
    "Você remexeu na água e só encontrou bolhas de ar.",
    "Nada além de peixes fugindo de você.",
    "As águas estavam calmas demais, escondendo segredos que você não viu.",
    "Uma onda levou o que poderia ter sido um achado.",
    "Você sentiu algo se mexer... mas era só uma sombra.",
    "A água escorreu entre seus dedos, levando suas esperanças.",
    "Pequenas conchas foram sua única recompensa.",
    "O canto das aves não revelou nada de valor.",
    "O fundo do lago estava além do seu alcance.",
    "Você voltou com as mãos vazias, o silêncio das águas era absoluto.",
]

itens_pantano_comuns = [
    {"nome": "Lodo Espesso", "descricao": "🟤 Pegajoso e úmido, pode ser usado em poções simples.", "preco": 2},
    {"nome": "Cogumelo Verde", "descricao": "🍄 Pode ser comido cru para +1 HP ou usado em remédios.", "preco": 3},
    {"nome": "Folha Gigante", "descricao": "🍃 Usada para curar pequenos cortes.", "preco": 2},
    {"nome": "Inseto Luminoso", "descricao": "🐞 Brilha à noite, usado para iluminação temporária.", "preco": 3},
    {"nome": "Ramos de Juncos", "descricao": "🌾 Material para confecção de cordas e armadilhas.", "preco": 2},
    {"nome": "Água Barrenta", "descricao": "💧 Pode ser purificada para cura leve.", "preco": 1},
    {"nome": "Casca de Árvore Podre", "descricao": "🌲 Usada em feitiços de morte e decadência.", "preco": 3},
    {"nome": "Larva de Pântano", "descricao": "🦟 Ingrediente para poções venenosas.", "preco": 3},
    {"nome": "Garrafa Vazia", "descricao": "🍾 Para armazenar líquidos diversos.", "preco": 2},
    {"nome": "Pólen Pegajoso", "descricao": "🌸 Usado para atrair criaturas pequenas.", "preco": 3},
    {"nome": "Peixe de Água Parada", "descricao": "🐟 Cura: +2 HP se preparado corretamente.", "preco": 4},
    {"nome": "Pena Molhada", "descricao": "🪶 Útil para rituais de invocação da chuva.", "preco": 3},
    {"nome": "Pedra Lisa", "descricao": "🪨 Usada para amuletos simples.", "preco": 1},
    {"nome": "Raiz Fibrosa", "descricao": "🌱 Usada para curar feridas leves.", "preco": 3},
    {"nome": "Casca de Cipó", "descricao": "🪢 Para fazer laços ou amarras.", "preco": 2},
    {"nome": "Pó de Crisalida", "descricao": "🦋 Usado em poções de metamorfose simples.", "preco": 4},
    {"nome": "Pedra de Fogo Fraca", "descricao": "🔥 Pode causar 1 de dano e acender fogueiras pequenas.", "preco": 3},
    {"nome": "Mosquito Gigante Morto", "descricao": "🦟 Utilizado em feitiços para afastar insetos.", "preco": 2},
    {"nome": "Semente de Vitória-Régia", "descricao": "🌸 Pode crescer em poucas horas.", "preco": 3},
    {"nome": "Folha de Samambaia", "descricao": "🍃 Usada para curar dores musculares.", "preco": 3},
]

itens_pantano_raros = [
    {"nome": "Flor da Névoa", "descricao": "🌫️ Emite uma névoa que pode esconder aliados.", "preco": 15},
    {"nome": "Escama de Peixe Venenoso", "descricao": "🐠 Pode ser usada para criar venenos potentes.", "preco": 18},
    {"nome": "Gema de Lama", "descricao": "💎 Usada para encantamentos de terra e água.", "preco": 20},
    {"nome": "Coração de Jacaré", "descricao": "❤️ Usado em rituais de força e resistência.", "preco": 22},
    {"nome": "Pólen Luminoso", "descricao": "✨ Usado para feitiços de luz em áreas escuras.", "preco": 16},
    {"nome": "Raiz do Pântano", "descricao": "🌱 Essencial para poções de cura e veneno.", "preco": 18},
    {"nome": "Fruto de Mangue", "descricao": "🍎 Rico em nutrientes, cura +4 HP.", "preco": 17},
    {"nome": "Tinta de Sanguessuga", "descricao": "🖋️ Usada para inscrições mágicas e feitiços.", "preco": 20},
    {"nome": "Pena de Garça Pântano", "descricao": "🪶 Utilizada em magias de vento e invisibilidade.", "preco": 20},
    {"nome": "Semente de Cipó Venenoso", "descricao": "🌱 Pode ser usada para armadilhas.", "preco": 15},
]

itens_pantano_valiosos = [
    {"nome": "Amuleto do Guardião do Pântano", "descricao": "📿 Protege contra maldições locais.", "preco": 80},
    {"nome": "Espada de Ossos Enfeitiçada", "descricao": "⚔️ Causa dano +4 e veneno por 2 turnos.", "preco": 95},
    {"nome": "Manto da Névoa", "descricao": "🧥 Permite desaparecer em áreas úmidas.", "preco": 90},
    {"nome": "Gema da Vida Eterna", "descricao": "💠 Cura +10 HP uma vez por dia.", "preco": 100},
    {"nome": "Coroa do Rei do Pântano", "descricao": "👑 Confere comando sobre criaturas locais.", "preco": 110},
    {"nome": "Lágrima de Banshee", "descricao": "💧 Usada para feitiços poderosos de invocação.", "preco": 85},
    {"nome": "Livro das Sombras", "descricao": "📚 Contém magias proibidas do pântano.", "preco": 120},
    {"nome": "Máscara de Lama Mística", "descricao": "🎭 Concede resistência mágica.", "preco": 85},
    {"nome": "Relíquia do Ancião do Pântano", "descricao": "📿 Amplifica poderes naturais.", "preco": 100},
    {"nome": "Estátua de Barro Vivo", "descricao": "🗿 Ataca inimigos e protege aliados.", "preco": 130},
]

mensagens_nada_pantano = [
    "O lodo engoliu suas esperanças de encontrar algo.",
    "O silêncio do pântano foi sua única companhia.",
    "Você sentiu algo se mover, mas era só a névoa.",
    "As águas estagnadas não revelaram nenhum segredo.",
    "O cheiro forte te fez recuar, mãos vazias.",
    "Você ouviu barulhos, mas nada apareceu.",
    "As raízes entrelaçadas esconderam tudo.",
    "Nenhum tesouro pôde ser encontrado na lama.",
    "Os insetos zumbiram em resposta ao seu desespero.",
    "Você saiu do pântano com nada além de lama nos sapatos.",
]

itens_campos_comuns = [
    {"nome": "Erva Medicinal", "descricao": "🌿 Cura: +3 HP ao ser usada.", "preco": 4},
    {"nome": "Flor Silvestre", "descricao": "🌸 Usada para chás e poções leves.", "preco": 3},
    {"nome": "Semente de Trigo", "descricao": "🌱 Pode ser plantada ou usada para alimentação.", "preco": 2},
    {"nome": "Fruto Doce", "descricao": "🍎 Cura: +2 HP ao comer.", "preco": 3},
    {"nome": "Galho Seco", "descricao": "🪵 Usado para fazer fogo ou ferramentas.", "preco": 1},
    {"nome": "Pedra Rústica", "descricao": "🪨 Útil para construção simples ou armas.", "preco": 2},
    {"nome": "Inseto Dourado", "descricao": "🐞 Usado em poções de sorte.", "preco": 3},
    {"nome": "Folha Verde", "descricao": "🍃 Usada em remédios caseiros.", "preco": 2},
    {"nome": "Fruto Vermelho", "descricao": "🍓 Cura: +1 HP e é saboroso.", "preco": 2},
    {"nome": "Pena de Corvo", "descricao": "🪶 Utilizada para escrever e em magias de sombras.", "preco": 3},
    {"nome": "Casca de Carvalho", "descricao": "🌳 Usada para fazer tintas e curativos.", "preco": 3},
    {"nome": "Água Fresca", "descricao": "💧 Cura: +2 HP ao beber.", "preco": 3},
    {"nome": "Raiz Pequena", "descricao": "🌱 Pode ser usada para poções básicas.", "preco": 2},
    {"nome": "Pólen de Flor", "descricao": "🌸 Usado para atrair abelhas ou em poções.", "preco": 2},
    {"nome": "Cogumelo Comum", "descricao": "🍄 Pode ser comido cru para +1 HP.", "preco": 2},
    {"nome": "Feno Seco", "descricao": "🌾 Usado para alimentar animais ou fazer camas.", "preco": 1},
    {"nome": "Semente de Milho", "descricao": "🌽 Pode ser plantada para crescer comida.", "preco": 2},
    {"nome": "Grão de Trigo", "descricao": "🌾 Essencial para comida e comércio.", "preco": 1},
    {"nome": "Casca de Árvore", "descricao": "🌲 Usada para criar ferramentas básicas.", "preco": 2},
    {"nome": "Pedra Lisa", "descricao": "🪨 Suave, usada para amuletos simples.", "preco": 1},
]

itens_campos_raros = [
    {"nome": "Flor da Fortuna", "descricao": "🍀 Aumenta a sorte temporariamente.", "preco": 15},
    {"nome": "Semente de Planta Gigante", "descricao": "🌱 Pode crescer rapidamente para criar abrigo.", "preco": 18},
    {"nome": "Gema do Sol", "descricao": "💎 Brilha intensamente e é usada em magia solar.", "preco": 20},
    {"nome": "Fruto Encantado", "descricao": "🍎 Cura: +5 HP e remove malefícios.", "preco": 22},
    {"nome": "Pena de Fênix", "descricao": "🔥 Usada para feitiços poderosos de renascimento.", "preco": 25},
    {"nome": "Raiz Dourada", "descricao": "🌱 Cura doenças graves.", "preco": 20},
    {"nome": "Poção de Resistência", "descricao": "🧪 Aumenta a defesa por um tempo.", "preco": 18},
    {"nome": "Escama de Dragão Verde", "descricao": "🐉 Usada para armaduras resistentes.", "preco": 28},
    {"nome": "Pólen Luminoso", "descricao": "✨ Usado para iluminar áreas escuras.", "preco": 17},
    {"nome": "Flor da Serenidade", "descricao": "🌸 Acalma emoções e reduz ansiedade.", "preco": 16},
]

itens_campos_valiosos = [
    {"nome": "Coroa do Guardião da Floresta", "descricao": "👑 Concede proteção mágica contra ataques naturais.", "preco": 90},
    {"nome": "Espada da Luz Solar", "descricao": "⚔️ Causa dano +5 e queima inimigos das sombras.", "preco": 110},
    {"nome": "Manto da Brisa", "descricao": "🧥 Permite mover-se silenciosamente pelo campo.", "preco": 95},
    {"nome": "Gema da Vida", "descricao": "💠 Cura +15 HP uma vez por dia.", "preco": 120},
    {"nome": "Livro dos Segredos Naturais", "descricao": "📚 Contém magias e poções raras.", "preco": 100},
    {"nome": "Amuleto da Fertilidade", "descricao": "📿 Aumenta a produção de recursos naturais.", "preco": 85},
    {"nome": "Estátua do Espírito do Campo", "descricao": "🗿 Protege a área de invasores.", "preco": 130},
    {"nome": "Anel do Sol Poente", "descricao": "💍 Aumenta a resistência a magias de fogo.", "preco": 105},
    {"nome": "Flor da Eternidade", "descricao": "🌸 Nunca murcha, usada em rituais.", "preco": 115},
    {"nome": "Lança do Caçador", "descricao": "🔱 Causa 15 de dano, aumentado contra bestas.", "preco": 150},
]

mensagens_nada_campos = [
    "O vento levou tudo o que poderia ser encontrado.",
    "O campo parecia vazio e silencioso demais.",
    "Você pisou em flores, mas nada colheu.",
    "A grama balançou, mas não havia nada para recolher.",
    "Apenas folhas caídas foram sua recompensa.",
    "O sol brilhou forte, mas não trouxe nenhum tesouro.",
    "O canto dos pássaros não revelou nada novo.",
    "Você procurou entre as pedras, mas nada apareceu.",
    "O silêncio do campo foi sua única companhia.",
    "Você voltou de mãos vazias, o campo guardou seus segredos.",
]

itens_arena_comuns = [
    {"nome": "Escama Quebrada", "descricao": "🐉 Restos de armadura de batalha.", "preco": 3},
    {"nome": "Pedaço de Ferro", "descricao": "🪓 Usado para consertar armas ou fazer ferramentas.", "preco": 4},
    {"nome": "Bandana Rasgada", "descricao": "👕 Sinal de combate recente.", "preco": 2},
    {"nome": "Pedra de Impacto", "descricao": "🪨 Pode causar 1 de dano ao ser arremessada.", "preco": 1},
    {"nome": "Corda Resistentes", "descricao": "🪢 Usada para amarrar ou prender.", "preco": 3},
    {"nome": "Fragmento de Escudo", "descricao": "🛡️ Pode ser usado para consertos.", "preco": 5},
    {"nome": "Pena de Corvo", "descricao": "🪶 Usada em rituais ou amuletos de sorte.", "preco": 3},
    {"nome": "Peça de Armadura", "descricao": "⚔️ Protege contra danos leves.", "preco": 6},
    {"nome": "Elmo Danificado", "descricao": "🪖 Restos de proteção de combate.", "preco": 7},
    {"nome": "Garra de Fera", "descricao": "🐾 Usada como arma improvisada.", "preco": 4},
    {"nome": "Pó de Metal", "descricao": "🧪 Usado para reparar armas ou criar venenos.", "preco": 5},
    {"nome": "Fita de Combate", "descricao": "🎗️ Marca honra em batalhas passadas.", "preco": 3},
    {"nome": "Espada Curta", "descricao": "⚔️ Causa dano básico em combates.", "preco": 10},
    {"nome": "Flecha Quebrada", "descricao": "🏹 Útil para consertar ou fabricar novas flechas.", "preco": 3},
    {"nome": "Luvas de Couro", "descricao": "🧤 Protegem as mãos em combates.", "preco": 6},
    {"nome": "Pederneira", "descricao": "🔥 Usada para iniciar fogueiras.", "preco": 4},
    {"nome": "Faca de Caça", "descricao": "🔪 Causa dano leve em combate.", "preco": 8},
    {"nome": "Chave Enferrujada", "descricao": "🗝️ Pode abrir baús ou portões antigos.", "preco": 5},
    {"nome": "Lâmina de ferro", "descricao": "⚔️ Pequena, mas afiada.", "preco": 7},
    {"nome": "Pé de Cabra Pequeno", "descricao": "🛠️ Ferramenta para arrombar portas ou baús.", "preco": 6},
]

itens_arena_raros = [
    {"nome": "Escudo de Batalha", "descricao": "🛡️ Oferece proteção superior em combate.", "preco": 25},
    {"nome": "Elmo de Ferro", "descricao": "🪖 Proteção resistente para a cabeça.", "preco": 30},
    {"nome": "Espada Longa", "descricao": "⚔️ Causa dano aumentado em combates.", "preco": 35},
    {"nome": "Manto de Invisibilidade", "descricao": "🧥 Permite ficar invisível por curtos períodos.", "preco": 40},
    {"nome": "Anel de Força", "descricao": "💍 Aumenta a força do portador temporariamente.", "preco": 28},
    {"nome": "Poção de Velocidade", "descricao": "🧪 Aumenta a agilidade por alguns minutos.", "preco": 22},
    {"nome": "Luva de Combate", "descricao": "🧤 Melhora ataques corpo a corpo.", "preco": 25},
    {"nome": "Lança de Caça", "descricao": "🔱 Arma de longo alcance eficiente.", "preco": 30},
    {"nome": "Bracelete Mágico", "descricao": "📿 Fornece proteção mágica leve.", "preco": 27},
    {"nome": "Botas de Salto", "descricao": "👢 Permitem saltos maiores e mais rápidos.", "preco": 26},
]

itens_arena_valiosos = [
    {"nome": "Espada do Campeão", "descricao": "⚔️ Causa dano +7 e possui propriedades mágicas.", "preco": 100},
    {"nome": "Escudo Invulnerável", "descricao": "🛡️ Bloqueia ataques poderosos por tempo limitado.", "preco": 110},
    {"nome": "Armadura do Gladiador", "descricao": "🦾 Oferece alta defesa e resistência.", "preco": 120},
    {"nome": "Anel do Guerreiro", "descricao": "💍 Aumenta força e resistência em batalha.", "preco": 95},
    {"nome": "Capa da Sombra", "descricao": "🧥 Permite movimentos furtivos e evasivos.", "preco": 105},
    {"nome": "Elmo do Conquistador", "descricao": "🪖 Inspira aliados e amedronta inimigos.", "preco": 115},
    {"nome": "Lança de Luz", "descricao": "🔱 Causa 10 de dano e penetra defesas.", "preco": 125},
    {"nome": "Amuleto da Vitória", "descricao": "📿 Aumenta a chance de sucesso em combates.", "preco": 110},
    {"nome": "Bota do Vento", "descricao": "👢 Permite movimento rápido e esquiva.", "preco": 95},
    {"nome": "Livro de Estratégias", "descricao": "📖 Contém táticas que melhoram a defesa e ataque.", "preco": 130},
    
]

mensagens_nada_arena = [
    "O chão da arena pareceu engolir seus esforços.",
    "Os ecos das batalhas passadas não revelaram nada.",
    "Você procurou entre as pedras, mas nada encontrou.",
    "O silêncio após a luta trouxe apenas vazio.",
    "Nenhum tesouro restou das disputas ferozes.",
    "O sangue seco não guarda mais segredos.",
    "Você saiu da arena de mãos vazias.",
    "As marcas da batalha desapareceram sem deixar nada.",
    "Só o vento acompanhou sua busca.",
    "A poeira se assentou sem oferecer nada valioso.",
]

itens_escola_magia_comuns = [
    {"nome": "Papiro Envelhecido", "descricao": "📜 Folha antiga usada para anotações e rituais básicos.", "preco": 4},
    {"nome": "Varinha Simples", "descricao": "🪄 Uma varinha comum feita de madeira, ideal para iniciantes.", "preco": 7},
    {"nome": "Pena de Coruja", "descricao": "🪶 Usada para escrever em pergaminhos e feitiços simples.", "preco": 3},
    {"nome": "Livro de Feitiços Básicos", "descricao": "📖 Contém feitiços simples para alunos novatos.", "preco": 10},
    {"nome": "Tinta Mágica Azul", "descricao": "🖋️ Usada para inscrever runas e encantamentos.", "preco": 5},
    {"nome": "Ampola de Essência de Mandrágora", "descricao": "🧪 Ingrediente comum para poções básicas.", "preco": 6},
    {"nome": "Cajado de Madeira Comum", "descricao": "🪵 Auxilia na condução de energia mágica fraca.", "preco": 8},
    {"nome": "Bolsa de Ervas Secas", "descricao": "🌿 Contém ingredientes para rituais simples.", "preco": 5},
    {"nome": "Cristal de Foco Pequeno", "descricao": "🔮 Amplifica magias fracas temporariamente.", "preco": 7},
    {"nome": "Livro de Anotações", "descricao": "📓 Para registrar descobertas e feitiços.", "preco": 4},
]

itens_escola_magia_raros = [
    {"nome": "Varinha Entalhada", "descricao": "🪄 Varinha com runas gravadas que aumentam o poder mágico.", "preco": 30},
    {"nome": "Livro de Feitiços Avançados", "descricao": "📖 Contém magias complexas e raras.", "preco": 40},
    {"nome": "Pena de Fênix", "descricao": "🪶 Item raro usado em encantamentos poderosos.", "preco": 35},
    {"nome": "Tinta Mágica Dourada", "descricao": "🖋️ Usada para escrever feitiços que duram para sempre.", "preco": 28},
    {"nome": "Cristal de Foco Médio", "descricao": "🔮 Melhora a concentração mágica e o controle.", "preco": 33},
    {"nome": "Ampola de Essência de Dragão", "descricao": "🧪 Ingrediente raro para poções potentes.", "preco": 38},
    {"nome": "Pergaminho de Proteção", "descricao": "📜 Um pergaminho encantado que cria barreiras temporárias.", "preco": 32},
    {"nome": "Cajado Entalhado", "descricao": "🪵 Conduz magia com mais eficiência que o comum.", "preco": 36},
    {"nome": "Bolsa de Componentes Mágicos", "descricao": "🌿 Contém ingredientes raros para rituais avançados.", "preco": 29},
    {"nome": "Livro de Alquimia", "descricao": "📖 Guia para criar poções poderosas e transmutação.", "preco": 37},
]

itens_escola_magia_valiosos = [
    {"nome": "Varinha de Ébano com Núcleo de Dragão", "descricao": "🪄 Extremamente poderosa e rara, usada por mestres.", "preco": 120},
    {"nome": "Grimório do Arcanista Supremo", "descricao": "📖 Contém feitiços esquecidos e proibidos.", "preco": 150},
    {"nome": "Pena de Fênix Flamejante", "descricao": "🪶 Canaliza magias de fogo com grande eficiência.", "preco": 110},
    {"nome": "Tinta Mágica Prismática", "descricao": "🖋️ Permite criar feitiços que mudam conforme o desejo do usuário.", "preco": 130},
    {"nome": "Cristal de Foco Arcano", "descricao": "🔮 Amplifica a magia a níveis quase ilimitados.", "preco": 125},
    {"nome": "Ampola de Essência de Dragão Ancião", "descricao": "🧪 Ingrediente lendário para as poções mais poderosas.", "preco": 140},
    {"nome": "Pergaminho do Tempo", "descricao": "📜 Permite manipular pequenos fragmentos temporais.", "preco": 135},
    {"nome": "Cajado do Arcanjo", "descricao": "🪵 Imbuído com magia celestial, é um símbolo de poder supremo.", "preco": 145},
    {"nome": "Livro da Sabedoria Eterna", "descricao": "📖 Contém conhecimento ancestral e segredos mágicos.", "preco": 150},
    {"nome": "Bolsa de Componentes Mágicos Lendários", "descricao": "🌿 Ingredientes raríssimos usados em rituais supremos.", "preco": 130},
]

mensagens_nada_escola_magia = [
    "O silêncio dos pergaminhos revela apenas vazio e mistério.",
    "Nem mesmo a magia sussurrou segredos desta vez.",
    "As páginas antigas estavam em branco, sem resposta alguma.",
    "O brilho das runas se apagou, não restando nada além do escuro.",
    "O ar está pesado, mas nada se manifestou diante de seus olhos.",
    "Nem um vestígio das forças ocultas pode ser encontrado aqui.",
    "O silêncio mágico ecoa, deixando apenas a dúvida no ar.",
    "Os feitiços esquecidos recusam-se a se revelar.",
    "Nem um único traço da essência arcana foi detectado.",
    "As sombras das velhas magias se dissiparam, nada restou.",
]

#ESPAÇO PARA ADIÇÃO DE ITENS CUSTOMIZADOS---------------------

itens_customizados = [
    {"nome": "Raio de Aço", "descricao": "⚔️ Espada forjada de metal desconhecido, afiadíssima, resistente e capaz de rebater balas de pólvora. Absorve fogo para potencializar seus ataques e já cortou até aço comum. Famosa por sua rapidez em investidas, é símbolo da honra de Dan, Asas de Ferro.", "preco": 12000},
    {"nome": "Dagnus", "descricao": "⚔️ Adaga ancestral de poder incalculável passada de geração em geração pela família Le Fay. Extremamente ágil, operando de forma independente para proteger seu portador. Seus poderes incluem a criação de vórtices, a capacidade de paralisia por até 2 minutos ao contato, e a extensão de sua forma para o tamanho de uma espada.", "preco": 12000},
    {"nome": "Manopla do Brutus", "descricao": "Confere um +5 de dano em cada ataque, tornando-se um item crucial para quem prefere a força bruta e a letalidade rápida.", "preco": 0},
    {"nome": "Amuleto dos Coletores de Essência", "descricao": "Aumenta a perícia em Percepção, permitindo ao usuário captar sutilezas e mistérios.", "preco": 0},
    {"nome": "Armadura de Brutus", "descricao": "Confere +15 de HP enquanto ainda quebrada.", "preco": 0},
    {"nome": "Amuleto da Thaís", "descricao": "Permite que os personagens da jogadora Thaís jamais possam morrer. Caso algum de seus personagens tenha o HP rebaixado a zero, o item confere a permissão de restaurar o HP a 100%.", "preco": 0},
    {"nome": "Relógio Comunicador", "descricao": "Um relógio de bolso dourado que serve como comunicador mágico: cada número representa um aliado do Yann, e ao ajustar os ponteiros e apertar um botão oculto, ele projeta um holograma para falar com essa pessoa.", "preco": 0},
    {"nome": "Krag", "descricao": "🪓 Um machado lendário feito de um material que lembra madeira carbonizada, mas possui a dureza de relíquias celestiais. Forjado a partir de fragmentos comprimidos de antigos artefatos divinos, é leve, resistente e carrega um eco ancestral em cada golpe.", "preco": 15000},
    {"nome": "Manto Divino", "descricao": "🕊️ Um manto abençoado por magia dos deuses, tecido com energia sagrada que envolve diretamente a alma do usuário. Concede +50 de HP a praticantes de magia branca ou negra, fortalecendo seu elo espiritual e protegendo seu corpo contra o desgaste arcano.", "preco": 18000},

    # --- ITENS TÁTICOS DO RITO DE MORKE ---
    {"nome": "Seringa de Adrenalina", "descricao": "🧪 Consumível tático. Estimulante químico do Submundo que restaura instantaneamente 2 HP no calor do combate.", "preco": 0},
    {"nome": "Elixir do Mártir", "descricao": "🧪 Consumível tático. Fluido denso alquímico que recupera 5 HP e expurga penalidades fisicas recentes.", "preco": 0},
    {"nome": "Bálsamo Regenerativo", "descricao": "🧪 Consumível tático. Ungento de alto poder curativo. Restaura completamente o HP de ferimentos graves.", "preco": 0},
    {"nome": "Sinalizador Éter", "descricao": "📡 Utilitário. Dispara um feixe vermelho ao céu do Submundo para atrair ou emboscar oponentes na zona.", "preco": 0},
    {"nome": "Visão dos Caçados", "descricao": "📡 Rastreamento. Revela a posição exata e a zona atual de um participante alvo escolhido.", "preco": 0},
    {"nome": "Fumígeno de Fuga", "descricao": "📡 Utilitário. Dispara uma cortina de fumaça densa que oculta sua presença por 1 rodada e interrompe perseguições.", "preco": 0},
    {"nome": "Adaga de Obsidiana", "descricao": "🗡️ Arma leve. Lâmina vítrea forjada no calor das ruínas. Seus ataques ignoram defesas físicas e armaduras comuns.", "preco": 0},
    {"nome": "Besta de Projéteis Sombra", "descricao": "🏹 Arma de precisão. Dispara dardos silenciosos ideais para emboscadas, garantindo dano crítico em ataques furtivos.", "preco": 0},
    {"nome": "Glaive do Algoz", "descricao": "🪓 Arma pesada. Lâmina cerimonial de execução. Se você matar um alvo utilizando esta arma, absorve +25% de bônus em Pontos de Alma.", "preco": 0},
    {"nome": "Decreto Supremo", "descricao": "📜 Direito Legítimo. Permite promulgar uma nova regra permanente ao Rito de Morke que todos devem obedecer.", "preco": 0}
]



#Minigame da taverna --------------------------------------------------------------------------------












# ↓↓↓ ATUALIZE COM OS SEUS OUTROS ITENS AQUI ↓↓↓
from database import bancodedados

def inserir_itens_unicos(itens):
    colecao = bancodedados["itens"]
    for item in itens:
        if not colecao.find_one({"nome": item["nome"]}):
            colecao.insert_one(item)
            print(f"Inserido: {item['nome']}")
        else:
            print(f"Já existe: {item['nome']}")

if __name__ == "__main__":
    todos_os_itens = itens_comuns + vestes_comuns + itens_cura + bebidas_alcoólicas + peixes + itens_cidade_comuns + itens_cidade_raros + itens_cidade_valiosos + itens_floresta_comuns + itens_floresta_raros + itens_floresta_valiosos + itens_congelante_comuns + itens_congelante_raros + itens_congelante_valiosos + itens_deserto_comuns + itens_deserto_raros + itens_deserto_valiosos + itens_templo_comuns + itens_templo_raros + itens_templo_valiosos + itens_inferno_comuns + itens_inferno_raros + itens_inferno_valiosos + itens_agua_comuns + itens_agua_raros + itens_agua_valiosos + itens_pantano_comuns + itens_pantano_raros + itens_pantano_valiosos + itens_campos_comuns + itens_campos_raros + itens_campos_valiosos + itens_arena_comuns + itens_arena_raros + itens_arena_valiosos + itens_escola_magia_comuns + itens_escola_magia_raros + itens_escola_magia_valiosos + itens_customizados + MINERIOS + PICARETAS 
    inserir_itens_unicos(todos_os_itens)

def inserir_ou_atualizar_itens(itens):
    colecao = bancodedados["itens"]
    for item in itens:
        result = colecao.update_one(
            {"nome": item["nome"]},   # filtro pelo nome do item
            {"$set": item},           # atualiza os campos com os dados do dicionário
            upsert=True              # cria se não existir
        )
        if result.matched_count > 0:
            print(f"Atualizado: {item['nome']}")
        else:
            print(f"Inserido: {item['nome']}")

