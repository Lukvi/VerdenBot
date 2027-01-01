"""
clima_profissoes.py — o clima de Verden (o que o Mestre escolhe no site) mexe nas profissões.

  * lê o clima atual a cada minuto (tabela mundo_config do site);
  * `bonus(profissao)` soma/subtrai chance nos drops (ou na pescaria dupla);
  * `nota(profissao)` devolve a frase que aparece no resultado da atividade;
  * `quebra_tempestade(user_id, ferramenta)`: na tempestade há 5% de chance da ferramenta quebrar.

Desligar:  CLIMA_PROFISSOES=0  no .env.
"""
import os
import random
from types import SimpleNamespace

from discord.ext import tasks

# clima -> profissão -> (bônus na chance, frase)
EFEITOS = {
    "chuva": {
        "pescador": (0.15, "🌧️ A chuva agitou os peixes: mais chance de pescaria dupla."),
        "herborista": (0.15, "🌧️ A chuva fez as plantas brotarem: mais chance de itens extras."),
        "cacador": (-0.05, "🌧️ A chuva lavou os rastros: menos chance de drops raros."),
    },
    "tempestade": {
        "pescador": (0.10, "⛈️ A tempestade revolve o fundo do rio: mais chance de pescaria dupla."),
        "herborista": (0.10, "⛈️ Após a tempestade, as ervas estão viçosas: mais itens extras."),
        "cacador": (-0.10, "⛈️ Os animais se esconderam da tempestade: menos drops raros."),
    },
    "primavera": {
        "herborista": (0.15, "🌸 Primavera: as plantas estão no auge, mais itens extras."),
        "lenhador": (0.05, "🌸 Primavera: a seiva corre, um pouco mais de itens extras."),
        "pescador": (0.05, "🌸 Primavera: peixes ativos."),
    },
    "verao": {
        "cacador": (0.10, "☀️ Verão: animais ativos, mais drops raros."),
        "lenhador": (0.05, "☀️ Verão: boa luz na floresta, mais itens extras."),
        "herborista": (0.05, "☀️ Verão: ervas abundantes."),
        "pescador": (-0.05, "☀️ Verão: a água quente deixa os peixes preguiçosos."),
    },
    "outono": {
        "lenhador": (0.15, "🍂 Outono: a madeira está no ponto, mais itens extras."),
        "cacador": (0.10, "🍂 Outono: os animais engordam para o inverno, mais drops raros."),
        "herborista": (0.05, "🍂 Outono: cogumelos e frutos por toda parte."),
    },
    "inverno": {
        "cacador": (-0.15, "❄️ Inverno: caça escassa, menos drops raros."),
        "pescador": (-0.10, "❄️ Inverno: o rio está frio e os peixes fundos, menos pescaria dupla."),
        "herborista": (-0.10, "❄️ Inverno: quase nada brota, menos itens extras."),
        "lenhador": (-0.05, "❄️ Inverno: a madeira está dura de cortar."),
    },
    "guerra": {
        "cacador": (-0.10, "⚔️ Guerra: os caminhos estão cheios de soldados e a caça fugiu."),
    },
}
CHANCE_QUEBRA = 0.05
_FERRAMENTAS = {"lenhador": "Machado de Lenhador", "herborista": "Cesto de Colheita", "pescador": "Vara de Pescar", "cacador": "Arco de Caça"}
ESTADO = {"clima": "nenhum"}


def _ligado():
    return os.getenv("CLIMA_PROFISSOES", "1").strip() not in ("0", "false", "nao", "não")


def atual():
    return ESTADO["clima"] if _ligado() else "nenhum"


def bonus(profissao, uid=None):
    """Bônus de chance: clima + poção ativa do jogador (se `uid` for dado)."""
    b = EFEITOS.get(atual(), {}).get(profissao, (0.0, ""))[0]
    if uid is not None:
        try:
            import pocoes
            b += pocoes.valor(uid, "drop", profissao) / 100
        except Exception:
            pass
    return b


def nota(profissao):
    """Texto (com quebra de linha no início) para somar ao resultado; vazio se o clima não mexe nessa profissão."""
    f = EFEITOS.get(atual(), {}).get(profissao)
    return ("\n" + f[1]) if f else ""


def quebra_tempestade(user_id, ferramenta=None, profissao=None):
    """Chance de a ferramenta quebrar na tempestade. Devolve a frase (ou vazio)."""
    if atual() != "tempestade":
        return ""
    ferramenta = ferramenta or _FERRAMENTAS.get(profissao)
    if not ferramenta or random.random() >= CHANCE_QUEBRA:
        return ""
    try:
        from database import remover_item_inventario
        if remover_item_inventario(SimpleNamespace(id=user_id), ferramenta, 1):
            return f"\n⚡ A tempestade danificou sua **{ferramenta}**: ela quebrou!"
    except Exception as e:
        print(f"[CLIMA] erro ao quebrar ferramenta: {e}")
    return ""


@tasks.loop(seconds=60)
async def _ciclo_clima():
    try:
        import ponte_economia as E
        r = await E._rest("GET", "mundo_config?chave=eq.clima&select=valor")
        v = ((r or [{}])[0].get("valor") or {}).get("clima") if r else None
        ESTADO["clima"] = v if v in EFEITOS or v == "nenhum" or v == "festival" else "nenhum"
    except Exception:
        pass


def iniciar():
    if not _ligado():
        return
    if not _ciclo_clima.is_running():
        _ciclo_clima.start()
    print("[CLIMA] 🌦️ clima de Verden ligado às profissões.")
