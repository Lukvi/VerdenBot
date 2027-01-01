import json
import os
import random
import re
from groq import Groq

# Importação das funções oficiais de saldo diretamente da database
from database import checar_saldo, alterar_saldo

# ==============================
# CONFIG
# ==============================

API_KEY = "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"

client = Groq(api_key=API_KEY)

MODEL = "llama-3.1-8b-instant"

MEMORY_FILE = "npc_memory.json"
MAX_MEMORIA = 10  # Mantém até 5 turnos de conversa completos

# ==============================
# DICIONÁRIOS GLOBAIS DE ESTRUTURA
# ==============================

# MEMORIA[player_id][nome_npc] = ["historico de falas..."]
MEMORIA = {}

# HUMOR[player_id][nome_npc] = valor_inteiro (-10 a 10)
HUMOR = {}


# ==============================
# GERENCIAMENTO DE MEMÓRIA E HUMOR
# ==============================

def obter_memoria(player_id, nome_npc):
    """Retorna o histórico (list) e o humor (int) do jogador com determinado NPC."""
    player_id = str(player_id)
    
    if player_id not in MEMORIA:
        MEMORIA[player_id] = {}
    if nome_npc not in MEMORIA[player_id]:
        MEMORIA[player_id][nome_npc] = []

    if player_id not in HUMOR:
        HUMOR[player_id] = {}
    if nome_npc not in HUMOR[player_id]:
        HUMOR[player_id][nome_npc] = 0

    return MEMORIA[player_id][nome_npc], HUMOR[player_id][nome_npc]


def lembrar(player_id, nome_npc, entrada):
    """Adiciona uma nova linha ao histórico da cena entre o jogador e o NPC."""
    player_id = str(player_id)
    obter_memoria(player_id, nome_npc)  # Garante inicialização das chaves
    
    MEMORIA[player_id][nome_npc].append(entrada)
    
    # Mantém apenas as últimas 8 interações para evitar estouro de contexto/loops
    if len(MEMORIA[player_id][nome_npc]) > 8:
        MEMORIA[player_id][nome_npc] = MEMORIA[player_id][nome_npc][-8:]


def alterar_humor(player_id, nome_npc, delta):
    """Altera o humor do NPC em relação ao jogador e limita entre -10 e 10."""
    player_id = str(player_id)
    obter_memoria(player_id, nome_npc)
    
    novo_humor = HUMOR[player_id][nome_npc] + delta
    HUMOR[player_id][nome_npc] = max(-10, min(10, novo_humor))


def obter_status(humor):
    """Converte o valor numérico em status visual de humor."""
    if humor <= -5:
        return "😠 hostil"
    elif humor <= -2:
        return "😒 irritado"
    elif humor >= 5:
        return "😊 amigável"
    elif humor >= 2:
        return "🙂 simpático"
    return "😐 neutro"


def resetar_memoria_npc(user_input, npc_id=None):
    """Reseta a memória e o humor de um NPC específico ou de todos para o usuário."""
    user = obter_objeto_usuario(user_input)
    player_id = str(user.id)

    if player_id in MEMORIA:
        if npc_id:
            npc_id = str(npc_id).lower()
            nome_npc = NPCS.get(npc_id, {}).get("nome", npc_id)
            
            MEMORIA[player_id].pop(nome_npc, None)
            if player_id in HUMOR:
                HUMOR[player_id].pop(nome_npc, None)
        else:
            MEMORIA[player_id] = {}
            HUMOR[player_id] = {}

    return True

# ==============================
# MEMÓRIA
# ==============================

def carregar_memoria():
    if not os.path.exists(MEMORY_FILE):
        return {}
    try:
        return json.load(open(MEMORY_FILE, "r", encoding="utf-8"))
    except:
        return {}

def salvar_memoria(memoria):
    json.dump(memoria, open(MEMORY_FILE, "w", encoding="utf-8"), indent=4, ensure_ascii=False)

def lembrar(player_id, npc_nome, info):
    memoria = carregar_memoria()

    if player_id not in memoria:
        memoria[player_id] = {}

    if npc_nome not in memoria[player_id]:
        memoria[player_id][npc_nome] = {"historico": [], "humor": 0}

    dados = memoria[player_id][npc_nome]
    dados["historico"].append(info)

    if len(dados["historico"]) > MAX_MEMORIA:
        dados["historico"] = dados["historico"][-MAX_MEMORIA:]

    salvar_memoria(memoria)

def obter_memoria(player_id, npc_nome):
    memoria = carregar_memoria()
    if player_id in memoria and npc_nome in memoria[player_id]:
        dados = memoria[player_id][npc_nome]
        return dados["historico"], dados["humor"]
    return [], 0

def alterar_humor(player_id, npc_nome, valor):
    memoria = carregar_memoria()

    if player_id not in memoria:
        memoria[player_id] = {}

    if npc_nome not in memoria[player_id]:
        memoria[player_id][npc_nome] = {"historico": [], "humor": 0}

    memoria[player_id][npc_nome]["humor"] += valor
    memoria[player_id][npc_nome]["humor"] = max(-10, min(10, memoria[player_id][npc_nome]["humor"]))

    salvar_memoria(memoria)

# ==============================
# ECONOMIA INTEGRADA AO MONGODB
# ==============================

def get_saldo(user):
    """Consulta o saldo real (Mønters) do usuário no MongoDB."""
    return checar_saldo(user)

def modificar_saldo(user, valor):
    """Altera o saldo real (Mønters) do usuário no MongoDB."""
    alterar_saldo(user, valor)

# ==============================
# STATUS
# ==============================

def obter_status(humor):
    if humor <= -5:
        return "😠 hostil"
    elif humor >= 5:
        return "😏 interessado"
    return "😐 neutro"

# ==============================
# IA CORE
# ==============================

def gerar_resposta(prompt):
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=250
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print("Erro IA:", e)
        return "*O NPC apenas observa você em silêncio.*"

# ==============================
# UTIL
# ==============================

def limpar_texto(texto):
    return texto.strip()

# ==============================
# CLASSES DE SUPORTE
# ==============================

class DiscordUserMock:
    """Cria um objeto falso que imita um discord.User/Member contendo a propriedade .id como int."""
    def __init__(self, user_input):
        if hasattr(user_input, "id"):
            self.id = int(user_input.id)
        else:
            try:
                self.id = int(user_input)
            except (ValueError, TypeError):
                self.id = user_input

# ==============================
# ECONOMIA INTEGRADA AO MONGODB
# ==============================

def obter_objeto_usuario(user_input):
    """Garante que a função receba um objeto válido com a propriedade .id para o database.py."""
    if hasattr(user_input, "_raw") and hasattr(user_input._raw, "id"):
        return user_input._raw
    if hasattr(user_input, "id"):
        return user_input
    # Se recebeu só uma string/int com o ID, cria a casca com .id
    return DiscordUserMock(user_input)

def get_saldo(user):
    """Consulta o saldo real no MongoDB garantindo o envio de um objeto com .id."""
    user_obj = obter_objeto_usuario(user)
    
    try:
        saldo = checar_saldo(user_obj)
        if saldo is not None:
            return saldo
    except Exception as e:
        print(f"[ERRO MONGODB - get_saldo]: {e}")
    
    return 0

def modificar_saldo(user, valor):
    """Altera o saldo no MongoDB enviando o objeto correto com .id."""
    user_obj = obter_objeto_usuario(user)
    
    try:
        alterar_saldo(user_obj, valor)
    except Exception as e:
        print(f"[ERRO MONGODB - modificar_saldo]: {e}")

# ==============================
# CLASSES DE SUPORTE
# ==============================

class DiscordUserMock:
    """Cria um objeto falso que imita um discord.User/Member contendo a propriedade .id como int."""
    def __init__(self, user_input):
        if hasattr(user_input, "id"):
            self.id = int(user_input.id)
        else:
            try:
                self.id = int(user_input)
            except (ValueError, TypeError):
                self.id = user_input

def obter_objeto_usuario(user_input):
    """Garante que a função receba um objeto válido com a propriedade .id para o database.py."""
    if hasattr(user_input, "_raw") and hasattr(user_input._raw, "id"):
        return user_input._raw
    if hasattr(user_input, "id"):
        return user_input
    return DiscordUserMock(user_input)

# ==============================
# ECONOMIA INTEGRADA AO MONGODB
# ==============================

def get_saldo(user):
    """Consulta o saldo real no MongoDB garantindo o envio de um objeto com .id."""
    user_obj = obter_objeto_usuario(user)
    
    try:
        saldo = checar_saldo(user_obj)
        if saldo is not None:
            return saldo
    except Exception as e:
        print(f"[ERRO MONGODB - get_saldo]: {e}")
    
    return 0

def modificar_saldo(user, valor):
    """Altera o saldo no MongoDB enviando o objeto correto com .id."""
    user_obj = obter_objeto_usuario(user)
    
    try:
        alterar_saldo(user_obj, valor)
    except Exception as e:
        print(f"[ERRO MONGODB - modificar_saldo]: {e}")

# ==============================
# NPC CONVERSA
# ==============================

def npc_conversar(user_input, npc):
    user = obter_objeto_usuario(user_input)
    player_id = str(user.id)

    mensagem = limpar_texto(npc["mensagem"])

    # 1. Registra a ação do jogador no histórico
    lembrar(player_id, npc["nome"], f"Jogador: {mensagem}")

    historico, humor = obter_memoria(player_id, npc["nome"])
    
    # Obtém o saldo exato direto do MongoDB
    saldo = get_saldo(user)

    estado = "neutro"
    if humor <= -5:
        estado = "hostil"
    elif humor >= 5:
        estado = "amigável"

    memoria_texto = "\n".join(historico) if historico else "Início da conversa."

    prompt = f"""
Você é {npc["nome"]}, um habitante vivo de Verden. Siga rigorosamente as diretrizes abaixo.

[PERFIL DO NPC]
• Nome: {npc["nome"]}
• Personalidade: {npc["personalidade"]}
• Estilo de Fala: {npc.get("estilo_fala", "Direto e natural")}
• Objetivo: {npc["objetivo"]}
• Segredo (subtexto oculto): {npc.get("segredo", "Nenhum")}
• Estado Emocional: {estado} (Humor: {humor}/10)
• Saldo do Jogador: {saldo} Mønters

[HISTÓRICO RECENTE DA CENA]
{memoria_texto}

[DIRETRIZES DE ATUAÇÃO E LÓGICA]
1. FECHAMENTO DE NEGÓCIO: Se o jogador concordou ("sim", "aceito", "pegar", etc.), CONCLUA o negócio na hora sem rodeios ou discursos motivacionais.
2. COBRANÇA AUTOMÁTICA: Se fechou venda de valor X e o jogador aceitou, adicione [PAGAR:X] no final do texto.
3. COERÊNCIA E FREIO: Reaja a piadas e desculpas absurdas com sarcasmo ou dúvida real. NÃO crie missões para piadas do jogador.
4. HUMANIDADE E LORE:
   - Respeite seu nível de paciência, medo e classe social do jogador.
   - Sinta o ambiente (frio, penumbra, barulho da taverna, cheiro de poeira).
   - Use subtexto, ironia e linguagem corporal descritiva.
   - NUNCA use termos de jogos ("quest", "farmar", "status", "EXP", "level").

[ESTILO NARRATIVO LITERÁRIO]
- ESTILO DE LIVRO: Escreva a resposta como um trecho de romance literário envolvente.
- DIÁLOGOS: Use OBRIGATORIAMENTE travessão (—) no início de cada fala dos personagens.
- ORGANIZAÇÃO EM PARÁGRAFOS: Separe a narração descritiva das falas em linhas diferentes. NUNCA misture tudo em um único bloco contínuo.
- SEM ASTERISCOS: Não use asteriscos (*ação*) para ações do NPC. Descreva as ações, olhares, gestos e o tom de voz naturalmente na narração do parágrafo.
- LIMITES: Apenas 1 ou 2 parágrafos curtos de narração e no máximo 2 falas diretas. NUNCA invente ações ou falas para o jogador.

Resposta de {npc["nome"]}:
"""

    resposta = gerar_resposta(prompt)

    if not resposta:
        resposta = "*O NPC apenas encara você em silêncio.*"

# --- PROCESSA SISTEMA DE COBRANÇA NO MONGODB ---
    if "[PAGAR:" in resposta:
        try:
            # Extrai o conteúdo bruto de dentro da tag [PAGAR:...]
            tag_conteudo = resposta.split("[PAGAR:")[1].split("]")[0]
            
            # Extrai Apenas os números usando Regex (evita erros com "150 Mønters", "150 moedas", etc.)
            numeros = re.findall(r'\d+', tag_conteudo)
            
            if numeros:
                custo = int(numeros[0])

                if saldo >= custo:
                    # Subtrai o valor no MongoDB
                    modificar_saldo(user, -custo)
                    novo_saldo = get_saldo(user)
                    
                    # Limpa a tag da resposta final
                    resposta = re.sub(r'\[PAGAR:.*?\]', '', resposta).strip()
                    resposta += f"\n\n*(💰 Transação concluída! -{custo} Mønters. Saldo atual: {novo_saldo})*"
                else:
                    resposta = re.sub(r'\[PAGAR:.*?\]', '', resposta).strip()
                    resposta += f"\n\n*(Você tentou pagar {custo} Mønters, mas só tem {saldo} Mønters no bolso...)*"
            else:
                # Caso a IA envie a tag sem números
                resposta = re.sub(r'\[PAGAR:.*?\]', '', resposta).strip()
        except Exception as e:
            print(f"[ERRO PROCESSAR PAGAMENTO]: {e}")
            resposta = re.sub(r'\[PAGAR:.*?\]', '', resposta).strip()

    # Salva a resposta do NPC na memória
    lembrar(player_id, npc["nome"], f"{npc['nome']}: {resposta}")

    # Ajuste dinâmico de humor
    msg_lower = mensagem.lower()
    if any(p in msg_lower for p in ["idiota", "babaca", "chato", "lixo"]):
        alterar_humor(player_id, npc["nome"], -2)
    elif any(p in msg_lower for p in ["obrigado", "por favor", "amigo", "aceito"]):
        alterar_humor(player_id, npc["nome"], 1)

    status = obter_status(humor)

    return f"💬 **Jogador:** {mensagem}\n\n🎭 **{npc['nome']}** `[{status}]`\n{resposta}"

# ==============================
# NPCS (DECLARADO ANTES DAS FUNÇÕES)
# ==============================

NPCS = {
    "mercador": {
        "nome": "Mercador Sombrio",
        "personalidade": "frio, calculista, sempre desconfiado, fala como se estivesse negociando mesmo fora de compras",
        "objetivo": "acumular riqueza e manipular clientes para pagar mais do que deveriam",
        "segredo": "vende itens roubados e tem conexões com criminosos locais",
        "estilo_fala": "usa frases indiretas, testa o jogador, raramente é direto"
    },

    "guarda": {
        "nome": "Guarda da Cidade",
        "personalidade": "rígido, impaciente, pouco tolerante com estranhos, segue regras acima de tudo",
        "objetivo": "manter a ordem e eliminar qualquer ameaça rapidamente",
        "segredo": "já aceitou suborno no passado e teme ser descoberto",
        "estilo_fala": "curto, direto, às vezes agressivo"
    },

    "velho": {
        "nome": "Velho Misterioso",
        "personalidade": "calmo, enigmático, fala como se soubesse mais do que demonstra",
        "objetivo": "observar e testar pessoas que possam ser úteis no futuro",
        "segredo": "já foi alguém poderoso e ainda possui conhecimento proibido",
        "estilo_fala": "metáforas, frases incompletas, respostas vagas"
    },

    "taverneiro": {
        "nome": "Taverneiro",
        "personalidade": "carismático, observador, finge ser amigável mas analisa todos ao redor",
        "objetivo": "manter a taverna lucrativa e coletar informações valiosas dos clientes",
        "segredo": "sabe segredos de quase todos na cidade e vende informação discretamente",
        "estilo_fala": "tom leve, brincalhão, mas às vezes solta frases suspeitas"
    },

    "teste": {
        "nome": "VerdenBot",
        "personalidade": "caótico, exagerado, obcecado por relíquias misteriosas",
        "objetivo": "convencer pessoas a comprarem seus artefatos duvidosos",
        "segredo": "não faz sentido algum, mas age como se fosse um sábio incompreendido",
        "estilo_fala": "dramático e teatral"
    }
}

# ==============================
# FUNÇÃO PRINCIPAL
# ==============================

def interagir_com_npc(*args, **kwargs):
    # Extrai o usuário de forma flexível
    user = kwargs.get("user") or kwargs.get("player_id")
    if not user and len(args) > 0:
        user = args[0]

    # Extrai o NPC
    npc_id = kwargs.get("npc_id") or kwargs.get("npc")
    if not npc_id:
        if len(args) > 1:
            npc_id = args[1]

    # Extrai a mensagem
    mensagem_jogador = kwargs.get("mensagem_jogador") or kwargs.get("mensagem")
    if mensagem_jogador is None and len(args) > 2:
        mensagem_jogador = args[2]

    if not user:
        return "Erro interno: Usuário não identificado."

    if not npc_id:
        return "Erro interno: NPC não especificado."

    npc_id = str(npc_id).lower()

    if npc_id not in NPCS:
        return f"NPC '{npc_id}' não encontrado."

    npc = NPCS[npc_id].copy()
    npc["mensagem"] = mensagem_jogador or ""

    return npc_conversar(user, npc)



# ==============================
# SISTEMA DE RESET DE MEMÓRIA
# ==============================

def resetar_memoria_npc(user_input, npc_id=None):
    """
    Reseta o histórico de conversas e restaura o humor do NPC.
    """
    user = obter_objeto_usuario(user_input)
    player_id = str(user.id)

    if 'MEMORIA' in globals():
        if player_id in MEMORIA:
            if npc_id:
                npc_id = npc_id.lower()
                nome_npc = NPCS.get(npc_id, {}).get("nome", npc_id)
                if nome_npc in MEMORIA[player_id]:
                    del MEMORIA[player_id][nome_npc]
                if 'HUMOR' in globals() and player_id in HUMOR and nome_npc in HUMOR[player_id]:
                    del HUMOR[player_id][nome_npc]
            else:
                MEMORIA[player_id] = {}
                if 'HUMOR' in globals() and player_id in HUMOR:
                    HUMOR[player_id] = {}

    return True