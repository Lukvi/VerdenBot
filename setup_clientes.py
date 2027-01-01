from pymongo import MongoClient

# Substitua aqui pelo seu URI do Atlas, com usuário e senha corretos
mongo = MongoClient("mongodb+srv://Lukvi:Davicb3014.@bancodedados.x0trisc.mongodb.net/?retryWrites=true&w=majority&appName=BancoDeDados")

bancodedados = mongo["verden_af"]
clientes_pedidos_col = bancodedados["clientes_pedidos"]

clientes_pedidos = [
    {"nome": "Baldor Rocha-Lenta", "personalidade": "quieto", "descricao": "Anão quieto, aprecia boas cervejas e más decisões.", "tags": ["anão", "bêbado", "cliente_frequente"]},
    {"nome": "Senhora Mirtha", "personalidade": "fofoqueira", "descricao": "Velha fofoqueira, vigia tudo e todos com olhos de águia.", "tags": ["idosa", "curiosa", "intrometida"]},
    {"nome": "Klenn dos Sete Ventos", "personalidade": "exótico", "descricao": "Viajante exótico, ama bebidas apimentadas e histórias.", "tags": ["viajante", "aventureiro", "misterioso"]},
    {"nome": "Eyla de Zhar", "personalidade": "exigente", "descricao": "Ex-nobre misteriosa, extremamente exigente e elegante.", "tags": ["nobre", "exigente", "misteriosa"]},
    {"nome": "Barril", "personalidade": "bêbado", "descricao": "Bêbado local. Ninguém sabe o nome real.", "tags": ["alcoólatra", "habitual", "engraçado"]},
    {"nome": "Mirka Passodourado", "personalidade": "sarcástica", "descricao": "Elfa comerciante, sarcástica e impaciente.", "tags": ["comerciante", "elfa", "impaciente"]},
    {"nome": "Noric Tembré", "personalidade": "enigmático", "descricao": "Ladino enigmático, fala pouco, observa muito.", "tags": ["silencioso", "sombrio", "ladino"]},
    {"nome": "Frido Surrapada", "personalidade": "metido", "descricao": "Adolescente metido a valentão.", "tags": ["jovem", "encrenqueiro", "valentão"]},
    {"nome": "Grota Garganta de Pedra", "personalidade": "barulhenta", "descricao": "Orca barulhenta, adora desafios e bebedeiras.", "tags": ["orca", "forte", "bêbada"]},
    {"nome": "Sibilina", "personalidade": "enigmática", "descricao": "Adivinha que só fala por enigmas.", "tags": ["vidente", "excêntrica", "enigmática"]},
    {"nome": "Mestre Volarn", "personalidade": "esquecido", "descricao": "Magista idoso, confunde nomes e pedidos.", "tags": ["idoso", "mago", "desatento"]},
    {"nome": "Xella", "personalidade": "honrada", "descricao": "Guerreira forasteira, respeita quem a encara nos olhos.", "tags": ["guerreira", "forasteira", "respeitosa"]},
    {"nome": "Padre Halvin", "personalidade": "hipócrita", "descricao": "Clérigo hipócrita, julga os outros mas bebe escondido.", "tags": ["clérigo", "religioso", "falso"]},
    {"nome": "Dente Quebrado", "personalidade": "provocador", "descricao": "Mercenário risonho, vive testando a paciência do taverneiro.", "tags": ["mercenário", "bêbado", "trapaceiro"]},
    {"nome": "Freka dos Frascos", "personalidade": "desastrada", "descricao": "Alquimista que mistura tudo — até o que não deve.", "tags": ["alquimista", "desastrada", "caótica"]},
    {"nome": "Tissara Melaroma", "personalidade": "sedutora", "descricao": "Sedutora refinada, adora provocar.", "tags": ["sedutora", "fina", "jogadora"]},
    {"nome": "Brond Silvatório", "personalidade": "barulhento", "descricao": "Lenhador honesto, bom coração, fala alto demais.", "tags": ["lenhador", "honesto", "barulhento"]},
    {"nome": "Zinthir", "personalidade": "trapaceiro", "descricao": "Ilusionista que paga com truques — ou tenta.", "tags": ["mágico", "ilusionista", "enganador"]},
    {"nome": "Elgana", "personalidade": "triste", "descricao": "Viúva misteriosa, sempre de luto e com cheiro de lavanda.", "tags": ["viúva", "triste", "calada"]},
    {"nome": "Jorken do Relincho", "personalidade": "engraçado", "descricao": "Criador de cavalos, conta piadas ruins, fala cuspindo.", "tags": ["camponês", "piadista", "gritão"]},
    {"nome": "Irdan Sombraviva", "personalidade": "introspectivo", "descricao": "Caçador introspectivo, prefere silêncio e respeito.", "tags": ["caçador", "reservado", "respeitoso"]},
    {"nome": "Madame Geleia", "personalidade": "doce", "descricao": "Cozinheira enorme e afável, vive rindo e oferecendo petiscos.", "tags": ["cozinheira", "gentil", "generosa"]},
    {"nome": "Hekk Tarugão", "personalidade": "lento", "descricao": "Gigante gentil, fala devagar mas bebe como dez.", "tags": ["gigante", "gentil", "lerdo"]},
    {"nome": "Kaleth dos Ossos", "personalidade": "macabro", "descricao": "Necromante disfarçado, educado e sempre de preto.", "tags": ["necromante", "sério", "sombrio"]},
    {"nome": "Pelga Ranzinza", "personalidade": "amargurada", "descricao": "Mulher de meia-idade amargurada, reclama de tudo.", "tags": ["ranzinza", "impaciente", "mal-humorada"]},
    {"nome": "Domi Douradinha", "personalidade": "esperta", "descricao": "Criança esperta, aparece para pegar doces escondida.", "tags": ["criança", "travessa", "rápida"]},
    {"nome": "Neru Toca-Cinzas", "personalidade": "melancólico", "descricao": "Bardo depressivo, canta lamentos e paga com poesias.", "tags": ["bardo", "triste", "poético"]},
    {"nome": "Hadwen Veios-Largos", "personalidade": "rústico", "descricao": "Ferreiro com mãos calejadas e um bom coração.", "tags": ["ferreiro", "humilde", "forte"]},
    {"nome": "Zaza", "personalidade": "falante", "descricao": "Gnoma falante demais, sempre quer contar 'só mais uma coisa'.", "tags": ["gnoma", "tagarela", "inofensiva"]},
    {"nome": "Sir Elmore", "personalidade": "orgulhoso", "descricao": "Cavaleiro aposentado que vive no passado.", "tags": ["cavaleiro", "orgulhoso", "velho"]},
    {"nome": "Letra", "personalidade": "curiosa", "descricao": "Jovem que escreve tudo o que ouve — inclusive fofocas.", "tags": ["escriba", "curiosa", "atenta"]},
    {"nome": "Marnak Fúria Leve", "personalidade": "instável", "descricao": "Meio-orc explosivo, fica feliz ou violento em segundos.", "tags": ["meio-orc", "temperamental", "perigoso"]},
    {"nome": "Lysandra", "personalidade": "calma", "descricao": "Herborista calma, fala com plantas e não com pessoas.", "tags": ["herborista", "reservada", "pacata"]},
    {"nome": "Olgryn Nheco-Nheco", "personalidade": "risonho", "descricao": "Goblin que fala rimando, irrita facilmente.", "tags": ["goblin", "ranzinza", "falante"]},
    {"nome": "Sister Rayla", "personalidade": "arrependida", "descricao": "Monja que 'largou a fé' e agora só quer se embebedar.", "tags": ["ex-religiosa", "bêbada", "liberta"]},
    {"nome": "Jeno", "personalidade": "interesseiro", "descricao": "Ratoide esperto, aparece quando sente cheiro de queijo ou ouro.", "tags": ["ratoide", "trapaceiro", "ganancioso"]},
    {"nome": "Cássia da Guarda", "personalidade": "vigilante", "descricao": "Patrulheira honesta, mas adora um cochicho.", "tags": ["guarda", "atenta", "discreta"]},
    {"nome": "Thorgar Punho de Vento", "personalidade": "nostálgico", "descricao": "Aposentado da guerra, só fala de combates antigos.", "tags": ["guerreiro", "velho", "orgulhoso"]},
    {"nome": "Lira de Cinza", "personalidade": "amarga", "descricao": "Artista fracassada, se sente injustiçada por tudo.", "tags": ["artista", "amargurada", "drama"]},
    {"nome": "Grumpo", "personalidade": "fechado", "descricao": "Cliente sombrio, fala baixo e paga com pedras preciosas.", "tags": ["sombrio", "misterioso", "rico"]},
    {"nome": "Enfys do Luar", "personalidade": "filosófica", "descricao": "Andarilha élfica, filosofa sobre tudo, mesmo sem ser chamada.", "tags": ["elfa", "filosófica", "inconveniente"]},
    {"nome": "Dom Pança", "personalidade": "grosseiro", "descricao": "Dono de armazém, grosso e arrogante, mas paga bem.", "tags": ["comerciante", "rico", "arrogante"]},
    {"nome": "Greta Estalos", "personalidade": "orgulhosa", "descricao": "Vidente frustrada, vive dizendo 'eu já sabia!'.", "tags": ["vidente", "teimosa", "dramática"]},
    {"nome": "Nuno Quatro-Pernas", "personalidade": "excêntrico", "descricao": "Ex-acrobata de circo, sempre com uma história absurda.", "tags": ["acrobata", "excêntrico", "mentiroso"]},
    {"nome": "Shava das Agulhas", "personalidade": "fofoqueira", "descricao": "Costureira que escuta tudo e espalha ainda mais.", "tags": ["costureira", "intrometida", "faladora"]},
    {"nome": "Zeff Broto-Roxo", "personalidade": "naturalista", "descricao": "Druida que cheira mal, mas é gentil.", "tags": ["druida", "fedorento", "bondoso"]},
    {"nome": "Ladrilho", "personalidade": "arredio", "descricao": "Anão ladrão reformado, ajuda a limpar copos — ou tenta.", "tags": ["anão", "ex-ladrão", "desastrado"]},
    {"nome": "Mari Corações", "personalidade": "romântica", "descricao": "Tem dez namorados e nenhum senso de limite.", "tags": ["romântica", "carismática", "caótica"]},
    {"nome": "Holan Sem Rosto", "personalidade": "misterioso", "descricao": "Mercador mascarado, fala com voz abafada, nunca tira o capuz.", "tags": ["mercador", "mascarado", "estranho"]},
    {"nome": "Renga", "personalidade": "filosófica", "descricao": "Antiga campeã de luta, hoje só bebe e filosofa sobre o fracasso.", "tags": ["ex-guerreira", "melancólica", "filosófica"]}
]

def popular_clientes():
    # Limpa a coleção para evitar duplicatas
    clientes_pedidos_col.delete_many({})
    clientes_pedidos_col.insert_many(clientes_pedidos)
    print("Clientes inseridos com sucesso!")

if __name__ == "__main__":
    popular_clientes()




