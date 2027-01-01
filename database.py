import pymongo
from dotenv import load_dotenv
import os

load_dotenv(override=True)

# URI do MongoDB (pegando do .env ou padrão local)
MONGO_URI = os.getenv("MONGODB_TOKEN") or "mongodb://localhost:27017"

# Cliente MongoDB com TLS e ignorando certificados inválidos
client = pymongo.MongoClient(
    MONGO_URI,
    tls=True,                      # habilita TLS
    tlsAllowInvalidCertificates=True  # ignora certificados inválidos
)

# Bancos de dados
bancodedados = client["economia"]  # banco para economia, inventários mágicos, usuários etc
try:                               # porteiro da mochila (limite de slots + catálogo de descobertas)
    import inventario_guarda as _guarda
    bancodedados = _guarda.envolver(bancodedados)
    print("[MOCHILA] 🎒 porteiro da mochila ligado.")
except Exception as _e:
    print(f"[MOCHILA] ⚠️ porteiro da mochila não ligou: {_e}")
db_vida = client["verden"]          # banco para vida, inventários normais, etc

# Coleções usadas
usuarios = bancodedados["usuarios"]
inventarios_magia = bancodedados["inventarios_magia"]
itens = bancodedados["itens"]

inventarios = db_vida["inventarios"]  # inventários normais (vida, roupas etc)
vida = db_vida["vida"]                 # dados de HP

# Logs do Relógio Comunicador
db_logs = bancodedados["logs_rel_com"]


# === Funções auxiliares para banco de dados MongoDB ===

def pegar_dados_usuario(usuario):
    id_usuario = str(usuario.id)
    dados = vida.find_one({"_id": id_usuario})
    if dados is None:
        dados = {
            "_id": id_usuario,
            "hp_atual": 10,
            "hp_total": 10,
            "inventario": {}
        }
        vida.insert_one(dados)
    return dados

def pegar_hp(usuario):
    return pegar_dados_usuario(usuario).get("hp_atual", 10)

def pegar_hp_maximo(usuario):
    return pegar_dados_usuario(usuario).get("hp_total", 10)

def salvar_hp(usuario, novo_hp):
    vida.update_one({"_id": str(usuario.id)}, {"$set": {"hp_atual": novo_hp}})

def pegar_inventario(usuario):
    dados = pegar_dados_usuario(usuario)
    inventario = dados.get("inventario", {})

    # Se for lista, converta para dicionário
    if isinstance(inventario, list):
        novo_inventario = {}
        for item in inventario:
            nome = item.get("nome")
            qtd = item.get("quantidade", 0)
            if nome:
                novo_inventario[nome] = qtd
        return novo_inventario

    # Caso já seja dicionário
    return inventario


def salvar_inventario(usuario, novo_inventario):
    vida.update_one({"_id": str(usuario.id)}, {"$set": {"inventario": novo_inventario}})

# --- Funções economia ---

def novo_usuario(usuario):
    filtro = {"discord_id": usuario.id}
    if usuarios.count_documents(filtro) == 0:
        objeto = {
            "discord_id": usuario.id,
            "monters": 500
        }
        usuarios.insert_one(objeto)
        return objeto
    return None

def checar_saldo(usuario):
    novo_usuario(usuario)
    filtro = {"discord_id": usuario.id}
    resultado = usuarios.find_one(filtro)
    if resultado:
        return resultado["monters"]
    return 0

def alterar_saldo(usuario, quantidade):
    novo_usuario(usuario)
    moedas_atuais = checar_saldo(usuario)
    filtro = {"discord_id": usuario.id}
    atualizacao = {"$set": {"monters": moedas_atuais + quantidade}}
    usuarios.update_one(filtro, atualizacao)

def listar_itens_loja():
    return list(bancodedados["itens"].find({}))

def buscar_item_por_nome(nome):
    return bancodedados["itens"].find_one({"nome": nome})

def adicionar_item_inventario(usuario, nome_item):
    colecao = bancodedados["inventarios"]
    filtro = {"discord_id": usuario.id}
    colecao.update_one(filtro, {"$push": {"itens": nome_item}}, upsert=True)

def pegar_inventario(usuario):
    doc = bancodedados["inventarios"].find_one({"discord_id": usuario.id})
    if doc and "itens" in doc:
        return doc["itens"]
    return []

# --- Habilidades do Grimório ---

habilidades_disponiveis = [
    {"nome": "Pirocinese", "preco": 300},
    {"nome": "Hidrocinese", "preco": 300},
    {"nome": "Geocinese", "preco": 300},
    {"nome": "Aerocinese", "preco": 300},
    {"nome": "Teletransporte", "preco": 500},
    {"nome": "Domínio da Eletricidade", "preco": 600},
    {"nome": "Controle das Temperaturas", "preco": 600},
    {"nome": "Hipnose", "preco": 700},
    {"nome": "Ilustrador Mágico", "preco": 800},
    {"nome": "Visionário", "preco": 600},
    {"nome": "Mediunidade", "preco": 600},
    {"nome": "Controle da Natureza", "preco": 500},
    {"nome": "Evolução", "preco": 900},
    {"nome": "Defesa Nível 1", "preco": 400},
    {"nome": "Defesa Nível 2", "preco": 800},
    {"nome": "Invisibilidade", "preco": 800},
    {"nome": "Indreskader", "preco": 800},
    {"nome": "Controlador da Areia", "preco": 900},
    {"nome": "Aura Explosiva", "preco": 900},
    {"nome": "Magia Negra", "preco": 10000},
    {"nome": "Magia da Luz", "preco": 10000},
    {"nome": "Defesa Nível 3", "preco": 2000},
    {"nome": "Conjurador de Névoas", "preco": 2500},
    {"nome": "Controle de Pragas", "preco": 1500},
    {"nome": "Cura", "preco": 1200},
    {"nome": "Ossos de Aço", "preco": 1200},
    {"nome": "Thu'um", "preco": 0},  # Requer missão especial
    {"nome": "Reversão", "preco": 0}  # Habilidade única
    
]

inventarios_magia = bancodedados["inventarios_magia"]

def buscar_habilidade_por_nome(nome):
    nome = nome.strip().lower()
    for hab in habilidades_disponiveis:
        if hab["nome"].strip().lower() == nome:
            return hab
    return None

# Garante que o usuário não possa comprar a mesma habilidade duas vezes
def verificar_usuario_tem_habilidade(usuario, nome_habilidade):
    nome_habilidade = nome_habilidade.strip().lower()
    documentos = inventarios_magia.find({"discord_id": usuario.id})
    habilidades = [doc["habilidade"].lower() for doc in documentos]
    return nome_habilidade in habilidades

def adicionar_habilidade_usuario(usuario, nome_habilidade):
    if not verificar_usuario_tem_habilidade(usuario, nome_habilidade):
        inventarios_magia.insert_one({
            "discord_id": usuario.id,
            "habilidade": nome_habilidade
        })

def pegar_habilidades_usuario_sync(usuario):
    documentos = inventarios_magia.find({"discord_id": usuario.id})
    return [doc["habilidade"] for doc in documentos]

def pegar_colecao_inventarios():
    return bancodedados["inventarios"]

def remover_item_inventario(usuario, item, quantidade=1):
    """Remove só `quantidade` cópias (antes o $pull apagava todas)."""
    colecao = bancodedados["inventarios"]
    for _ in range(3):
        doc = colecao.find_one({"discord_id": usuario.id})
        itens = list(doc.get("itens", [])) if doc else []
        if itens.count(item) < quantidade:
            return False
        novo, resta = [], quantidade
        for x in itens:
            if x == item and resta > 0:
                resta -= 1
                continue
            novo.append(x)
        r = colecao.update_one({"discord_id": usuario.id, "itens": itens}, {"$set": {"itens": novo}})
        if r.modified_count == 1:
            return True
    return False

# --- Peixes disponíveis ---

peixes_disponiveis = [
    {
        "nome": "Peixe Jhœt",
        "cura_hp": 2,
        "tempo_validade_dias": 3,
        "dano_estragado_hp": 2,
        "preco_medio_monter": 5,
        "descricao": "Sua carne pode ser cozida ou assada e cura 2 de HP. Porém, se a carne fora pescada há mais de 3 dias, ela já estará estragada. Caso estragada ou crua, ela removerá 2 de HP de quem se alimentou da mesma."
    },
    {
        "nome": "Peixe Dėll Ænder",
        "cura_hp": 3,
        "tempo_validade_dias": 1,
        "dano_estragado_hp": 3,
        "preco_medio_monter": 10,
        "descricao": "Sua carne pode ser cozida e cura 3 de HP. Porém, se a carne fora pescada há mais de 1 dia, ela já estará estragada. Caso estragada ou crua, ela removerá 3 de HP de quem se alimentou da mesma."
    },
    {
        "nome": "Peixe Oroke",
        "cura_hp": 2,
        "tempo_validade_dias": 6,
        "dano_estragado_hp": 2,
        "preco_medio_monter": 10,
        "descricao": "Peixe muito nutritivo que habita todos os rios. É inofensivo. Sua carne pode ser assada e cura 2 de HP. Porém, se a carne fora pescada há mais de 6 dias, ela já estará estragada. Caso estragada ou crua, ela removerá 2 de HP de quem se alimentou da mesma."
    },
    {
        "nome": "Peixe Leverkle",
        "cura_hp": 3,
        "tempo_validade_dias": 4,
        "dano_estragado_hp": 3,
        "preco_medio_monter": 5,
        "descricao": "Pequeno peixe inofensivo e nutritivo que habita todos os mares. Sua carne pode ser assada e cura 3 de HP. Porém, se a carne fora pescada há mais de 4 dias, ela já estará estragada. Caso estragada ou crua, ela removerá 3 de HP de quem se alimentou da mesma."
    },
    {
        "nome": "Okdre Pixinil",
        "cura_hp": 3,
        "tempo_validade_dias": 4,
        "dano_estragado_hp": 3,
        "preco_medio_monter": 5,
        "descricao": "Okdre Pixinil, espécie larga do peixe Okdre. Sua carne pode ser assada e cura 3 de HP. Porém, se a carne fora pescada há mais de 4 dias, ela já estará estragada. Caso estragada ou crua, ela removerá 3 de HP de quem se alimentou da mesma."
    },
    {
        "nome": "Okdre Turingui",
        "cura_hp": 3,
        "tempo_validade_dias": 4,
        "dano_estragado_hp": 3,
        "preco_medio_monter": 5,
        "descricao": "Okdre Turingui, espécie pequena do peixe Okdre. Sua carne pode ser assada e cura 3 de HP. Porém, se a carne fora pescada há mais de 4 dias, ela já estará estragada. Caso estragada ou crua, ela removerá 3 de HP de quem se alimentou da mesma."
    },
    {
        "nome": "Okdre Quinronem",
        "cura_hp": 3,
        "tempo_validade_dias": 4,
        "dano_estragado_hp": 3,
        "preco_medio_monter": 5,
        "descricao": "Okdre Quinronem, espécie comum do peixe Okdre. Sua carne pode ser assada e cura 3 de HP. Porém, se a carne fora pescada há mais de 4 dias, ela já estará estragada. Caso estragada ou crua, ela removerá 3 de HP de quem se alimentou da mesma."
    },
    {
        "nome": "Peixe Wæralhiquintus",
        "cura_hp": 15,
        "tempo_validade_dias": 6,
        "dano_estragado_hp": 7,
        "preco_medio_monter": 25,
        "descricao": "Belo peixe encontrado no fundo de todos os mares e rios. São inofensivos a ponto de vista, mas se atacado, libera um veneno em todo o seu redor que, se não tratado (Tomando uma poção Antídoto por 14 dias), morrerá. Sua carne pode ser assada e cura 15 de HP (não aumenta a vida. Se o limite de vida for cinco e você estiver com 3, ele só curará até 5). Porém, se a carne fora pescada há mais de 6 dias, ela já estará estragada. Caso estragada ou crua, ela removerá 7 de HP de quem se alimentou da mesma."
    }
]

def encontrar_peixe(nome):
    for peixe in peixes_disponiveis:
        if peixe["nome"] == nome:
            return peixe
    return None

from pymongo import MongoClient

# Mesma URI do Atlas — use seu usuário, senha e cluster corretos
mongo = MongoClient("mongodb+srv://Lukvi:Davicb3014.@bancodedados.x0trisc.mongodb.net/?retryWrites=true&w=majority&appName=BancoDeDados")

bancodedados = mongo["verden_af"]

clientes_pedidos_col = bancodedados["clientes_pedidos"]
colecao_itens = bancodedados["itens"]  # Supondo que sua coleção de itens chama "itens"

