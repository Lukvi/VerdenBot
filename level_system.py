# level_system.py
"""
Sistema de XP / Level modular.
Uso simples:
    from level_system import add_xp
    add_xp(user, 50)   # user pode ser discord.User, discord.Member, ou um inteiro (id)

Integração:
- Usa a coleção `usuarios` do seu database.py (adiciona campos "xp" e "nivel").
- Usa a coleção `vida` para aplicar o aumento de HP quando o jogador sobe de nível.
- Projetado para ser extensível: hooks em `on_level_up` para adicionar efeitos extras.
"""

from typing import Union, Dict, Any
from datetime import datetime

# importa as coleções já definidas no seu database.py
# database.py exporta: usuarios, vida, inventarios, etc.
from database import usuarios, vida, novo_usuario  # novo_usuario garante a criação de documento base

# CONFIGURÁVEL: troque se quiser
LEVEL_CONFIG = {
    "hp_per_level": 5,            # quanto de HP total ganha ao subir 1 nível
    "monters_reward_levels": {},  # {5: 500} -> ao subir pro nível 5, ganha 500 moedas (opcional)
    "announce_level_up": False,   # deixar True se quiser que o sistema faça algum print/log interno
}

def xp_for_next(level: int) -> int:
    """
    Fórmula de XP necessária para o próximo nível.
    Você pode ajustar essa fórmula sem mudar o restante do sistema.
    Padrão: 50 * level^2 + 100 * level
    """
    if level < 1:
        level = 1
    return 50 * (level ** 2) + 100 * level


def _ensure_player_doc(user_id: int):
    """
    Garante que exista um documento em `usuarios` para esse discord_id.
    Se não existir, usa novo_usuario (do seu database.py) para criar a base e
    em seguida adiciona campos xp e nivel se necessário.
    """
    filtro = {"discord_id": user_id}
    doc = usuarios.find_one(filtro)
    if doc is None:
        # usa seu helper para criar usuário básico (monters, etc)
        # novo_usuario espera um objeto com .id (discord.User), mas se não houver, cria manual
        try:
            novo_usuario_obj = type("U", (), {"id": user_id})
            novo_usuario(novo_usuario_obj)  # cria o documento com monters
        except Exception:
            # fallback: cria documento mínimo
            usuarios.insert_one({"discord_id": user_id, "monters": 0})
        doc = usuarios.find_one(filtro)

    # adiciona campos xp/nivel se não existirem
    updates = {}
    if "xp" not in doc:
        updates["xp"] = 0
    if "nivel" not in doc and "level" not in doc:
        updates["nivel"] = 1

    # permissão de compatibilidade: se já tem "level" (outro nome), converte
    if "level" in doc and "nivel" not in doc:
        updates["nivel"] = doc.get("level", 1)

    if updates:
        usuarios.update_one(filtro, {"$set": updates})
    return usuarios.find_one(filtro)  # retorna documentos atuais


def get_profile(user: Union[int, Any]) -> Dict[str, Any]:
    """
    Retorna o documento do usuário com xp e nivel (garante existência).
    user pode ser discord.User/Member ou int (id).
    """
    user_id = user.id if hasattr(user, "id") else int(user)
    doc = _ensure_player_doc(user_id)
    return doc


def add_xp(user: Union[int, Any], amount: int, reason: str = None) -> Dict[str, Any]:
    """
    Adiciona XP ao jogador. Uso simples e direto:
        add_xp(user, 50)

    Retorna um dict com infos:
    {
        "discord_id": id,
        "xp_before": x,
        "xp_after": y,
        "nivel_before": n,
        "nivel_after": m,
        "leveled_up": True/False,
        "levels_gained": k,
        "timestamp": "...",
    }

    NOTAS:
    - A função persiste no banco (coleção usuarios).
    - Se o jogador subir de nível, on_level_up é chamado para efeitos adicionais.
    """
    if amount <= 0:
        raise ValueError("amount must be > 0")

    user_id = user.id if hasattr(user, "id") else int(user)
    player = get_profile(user_id)

    xp_before = player.get("xp", 0)
    nivel_before = player.get("nivel", 1)

    xp_total = xp_before + int(amount)
    current_level = nivel_before
    levels_gained = 0

    # loop para suportar múltiplos níveis de uma só vez
    while xp_total >= xp_for_next(current_level):
        xp_needed = xp_for_next(current_level)
        xp_total -= xp_needed
        current_level += 1
        levels_gained += 1
        # chama hook de level up (interno) para aplicar aumentos imediatos
        _apply_level_up_effects(user_id, current_level)

    # grava no banco
    usuarios.update_one(
        {"discord_id": user_id},
        {"$set": {"xp": xp_total, "nivel": current_level}}
    )

    result = {
        "discord_id": user_id,
        "xp_before": xp_before,
        "xp_after": xp_total,
        "nivel_before": nivel_before,
        "nivel_after": current_level,
        "leveled_up": levels_gained > 0,
        "levels_gained": levels_gained,
        "timestamp": datetime.utcnow().isoformat(),
        "reason": reason,
    }

    # opcional: log/announce
    if result["leveled_up"] and LEVEL_CONFIG.get("announce_level_up"):
        print(f"[LEVEL UP] {user_id} subiu {levels_gained} níveis -> {current_level}")

    return result


def _apply_level_up_effects(user_id: int, new_level: int):
    """
    Efeitos padrões (aplicados automaticamente ao subir de nível):
    - aumenta HP máximo em LEVEL_CONFIG['hp_per_level']
    - dá recompensa em moedas se estiver configurado em LEVEL_CONFIG['monters_reward_levels']
    - hook para efeitos futuros (ex.: desbloquear missões, roles, anúncios, itens)
    """
    # 1) Aumenta HP máximo no collection `vida`
    filtro_vida = {"_id": str(user_id)}
    dados_vida = vida.find_one(filtro_vida)
    hp_gain = LEVEL_CONFIG.get("hp_per_level", 5)

    if dados_vida:
        hp_total = dados_vida.get("hp_total", 10)
        hp_atual = dados_vida.get("hp_atual", hp_total)
        novo_total = hp_total + hp_gain
        # opcional: incrementa também o HP atual pelo mesmo ganho (ou não; escolha sua mecânica)
        novo_atual = min(hp_atual + hp_gain, novo_total)
        vida.update_one(filtro_vida, {"$set": {"hp_total": novo_total, "hp_atual": novo_atual}})
    else:
        # se não há registro de vida, cria com valores iniciais coerentes
        vida.insert_one({"_id": str(user_id), "hp_total": 10 + hp_gain, "hp_atual": 10 + hp_gain})

    # 2) Recompensa de moedas (opcional)
    rewards = LEVEL_CONFIG.get("monters_reward_levels", {})
    if new_level in rewards:
        quant = rewards[new_level]
        usuarios.update_one({"discord_id": user_id}, {"$inc": {"monters": quant}})

    # 3) Hook extensível: você pode adicionar aqui integrações (ex: liberar missões)
    # Exemplo (comentado):
    # liberar_missoes_para_nivel(user_id, new_level)
    pass


def xp_status(user: Union[int, Any]) -> Dict[str, Any]:
    """
    Retorna status de XP/nivel para exibir:
    {
      "nivel": int,
      "xp": int,
      "xp_para_proximo": int,
      "percent": float
    }
    """
    user_id = user.id if hasattr(user, "id") else int(user)
    player = get_profile(user_id)
    nivel = player.get("nivel", 1)
    xp = player.get("xp", 0)
    needed = xp_for_next(nivel)
    percent = (xp / needed) * 100 if needed > 0 else 0.0
    return {
        "discord_id": user_id,
        "nivel": nivel,
        "xp": xp,
        "xp_para_proximo": needed,
        "percent": round(percent, 2)
    }


# ---- UTILIDADES E EXEMPLOS DE INTEGRAÇÃO ----

def format_status_message(status: Dict[str, Any]) -> str:
    """Formata string amigável para chat (usar em comandos)."""
    return (f"📊 Nível: {status['nivel']} — XP: {status['xp']}/{status['xp_para_proximo']} "
            f"({status['percent']}%)")

# Exemplo de uso rápido:
# from level_system import add_xp, xp_status, format_status_message
# result = add_xp(user, 50, reason="completar missão")
# status = xp_status(user)
# msg = format_status_message(status)
