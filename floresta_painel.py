# floresta_painel.py
"""
/cortar (Lenhador) e /cacar (Caçador) — minigames de BOTÕES, usados nos canais de Floresta.

  /cortar  -> você derruba uma árvore gerenciando FÔLEGO. Cada rodada traz uma dica sobre a madeira;
              escolha o golpe certo (Leve / Médio / Forte) ou descanse para recuperar fôlego.
              Derrubar rápido rende madeira extra. Árvores raras exigem nível.
  /colher  -> (Herborista) 3 rodadas de identificação de plantas: erva, cogumelos, flores raras.
  /cacar   -> 3 rodadas de rastreamento (dica + escolha). Quanto mais acertos, maior a caça
              (coelho -> cervo/javali -> lobo/urso) e melhores os drops.

Como usar (no FINAL do main.py, depois do atividades_painel, antes do `if __name__ == "__main__":`):

    import floresta_painel
    floresta_painel.instalar(bot, CANAL_POR_AMBIENTE.get("floresta"))

O segundo argumento pode ser um id de canal, uma lista/conjunto de ids, ou None (então vale em qualquer canal).
Precisa de atividades_painel.py (reaproveita os utilitários), profissoes_sistema.py e setup_profissoes.py.
Os itens novos (Machado de Lenhador, Arco de Caça, Madeira Nobre, Couro...) são criados no banco sozinhos.
"""
import clima_profissoes as _CL
import random

import discord

from profissoes_sistema import (
    pegar_profissao_ativa, pegar_nivel, ganhar_xp_profissao, bonus_profissao, tem_ferramenta,
)
from atividades_painel import (
    _EM_JOGO, _inv, _add_itens, _cartao, _publicar, _xp_geral, _Btn, _contar, COR_OK, COR_FALHA,
)

COR_LENHA = discord.Colour(0x27AE60)
COR_CACA = discord.Colour(0x8E5A2B)


def _canais(valor) -> set:
    if valor is None:
        return set()
    if isinstance(valor, (int, str)):
        valor = [valor]
    if isinstance(valor, dict):
        valor = list(valor.values())
    out = set()
    for v in valor:
        try:
            out.add(int(v))
        except Exception:
            pass
    return out


def _lista(itens) -> str:
    return ", ".join(f"{n}x {m}" for m, n in _contar(itens))


# ============================================================
# LENHADOR
# ============================================================
# golpe -> (custo de fôlego, dano base)
GOLPES = {"leve": (1, 3), "medio": (2, 6), "forte": (3, 10)}
GOLPE_ROTULO = {"leve": ("Leve", "🪓"), "medio": ("Médio", "🪓"), "forte": ("Forte", "💥")}
FOLEGO_GANHO = 3
MAX_RODADAS = 8

# dica -> multiplicador de dano por golpe (0 = o golpe falha e o fôlego é perdido mesmo assim)
DICAS = [
    ("🌿 A madeira está macia e úmida. Dá para golpear com vontade.", {"leve": 1.0, "medio": 1.3, "forte": 1.8}),
    ("🪨 Você vê um nó duro no tronco. Golpe forte vai ricochetear!", {"leve": 1.8, "medio": 1.0, "forte": 0.0}),
    ("🐦 Os galhos balançam. Um ritmo constante funciona melhor.", {"leve": 1.0, "medio": 1.8, "forte": 0.8}),
    ("🍂 O tronco está seco e rachado. Um golpe certeiro pode partir tudo.", {"leve": 0.8, "medio": 1.2, "forte": 2.0}),
    ("🕸️ Há um ninho de marimbondos no alto. Não faça barulho!", {"leve": 1.8, "medio": 0.8, "forte": 0.0}),
    ("🌬️ Ventos fortes. O tronco já está inclinado, só falta empurrar.", {"leve": 1.0, "medio": 1.6, "forte": 1.2}),
]

# (nome, emoji, resistência, nível mínimo, peso, drops fixos [(item,qtd)], drops com chance [(item,chance)])
ARVORES = [
    ("Pinheiro", "🌲", 16, 1, 50, [("Madeira", 2)], [("Resina", 0.60), ("Fibra Vegetal", 0.30), ("Erva Comum", 0.50)]),
    ("Carvalho", "🌳", 20, 1, 40, [("Madeira", 2)], [("Casca de Árvore", 0.60), ("Fibra Vegetal", 0.40), ("Planta Fermentável", 0.40), ("Erva Comum", 0.30)]),
    ("Árvore Antiga", "🌴", 28, 6, 10, [("Madeira Nobre", 1), ("Madeira", 2)], [("Seiva Dourada", 0.35), ("Resina", 0.50), ("Essência Vital", 0.20)]),
]


def _sortear_arvore(nivel: int, qualidade: int):
    possiveis = [a for a in ARVORES if nivel >= a[3]]
    pesos = [a[4] * (1 + qualidade / 40 if a[3] > 1 else 1) for a in possiveis]
    return random.choices(possiveis, weights=pesos, k=1)[0]


class LenhaJogo:
    def __init__(self, interaction, canal):
        self.i = interaction
        self.user = interaction.user
        self.canal = canal
        self.nivel = pegar_nivel(self.user, "lenhador")
        self.bonus = bonus_profissao(self.user, "lenhador")
        self.arvore = _sortear_arvore(self.nivel, self.bonus["qualidade"])
        self.resist_max = self.arvore[2]
        self.resist = self.resist_max
        self.folego_max = 10 + self.nivel // 3
        self.folego = self.folego_max
        self.rodada = 1
        self.dica, self.mult = random.choice(DICAS)
        self.log = ""
        self.fim = False

    async def agir(self, i: discord.Interaction, acao: str):
        if self.fim:
            return
        if acao == "descansar":
            self.folego = min(self.folego_max, self.folego + FOLEGO_GANHO)
            self.log = f"😮‍💨 Você respirou fundo e recuperou {FOLEGO_GANHO} de fôlego."
        else:
            custo, dano = GOLPES[acao]
            if self.folego < custo:
                return await i.response.send_message("Sem fôlego para esse golpe!", ephemeral=True)
            self.folego -= custo
            m = self.mult[acao]
            real = int(round(dano * m + self.bonus["extra"] * 0.5))
            if m == 0:
                real = 0
                self.log = "💢 O machado ricocheteou! Fôlego desperdiçado."
            else:
                self.resist = max(0, self.resist - real)
                tag = " 🎯 **golpe perfeito!**" if m >= 1.8 else ""
                self.log = f"🪓 Golpe {GOLPE_ROTULO[acao][0].lower()}: **-{real}** de resistência.{tag}"

        if self.resist <= 0 or self.rodada >= MAX_RODADAS or (self.folego <= 0 and acao != "descansar" and self.resist > 0):
            await i.response.defer()
            res = await self.finalizar()
            return await i.edit_original_response(view=res)

        self.rodada += 1
        self.dica, self.mult = random.choice(DICAS)
        await i.response.edit_message(view=LenhaLayout(self))

    async def timeout(self):
        if self.fim:
            return
        res = await self.finalizar(tempo_esgotado=True)
        try:
            await self.i.edit_original_response(view=res)
        except Exception as e:
            print(f"[CORTAR] Erro ao encerrar por tempo: {e}")

    async def finalizar(self, tempo_esgotado=False):
        self.fim = True
        _EM_JOGO.discard(self.user.id)
        nome, emoji, _, _, _, fixos, chances = self.arvore
        b = self.bonus

        if self.resist > 0:
            xp = random.randint(2, 5)
            _xp_geral(self.user, xp, "Falha ao cortar")
            nivel, upou = ganhar_xp_profissao(self.user, "lenhador", xp)
            motivo = "O tempo acabou e você desistiu da árvore." if tempo_esgotado else f"O {nome.lower()} resistiu e você se cansou."
            texto = (f"{motivo}\n🪵 Resistência restante: {self.resist}/{self.resist_max}\n✨ +{xp} XP"
                     + (f"\n📈 Lenhador subiu para o **nível {nivel}**!" if upou else ""))
            return _cartao(f"# {emoji} Corte falhou!", texto, COR_FALHA)

        rapido = self.rodada <= 4
        itens = []
        for item, qtd in fixos:
            total = qtd + (1 if rapido and item == "Madeira" else 0) + b["extra"] * (1 if item == "Madeira" else 0)
            itens += [item] * total
        for item, ch in chances:
            if random.random() < min(0.95, ch + b["qualidade"] / 200 + _CL.bonus("lenhador", self.user.id)):
                itens.append(item)
        _add_itens(self.user.id, itens)

        xp_geral = random.randint(6, 12)
        _xp_geral(self.user, xp_geral, "Corte de árvore")
        xp_prof = 12 + 3 * (self.arvore[3] if self.arvore[3] > 1 else 0) + (5 if rapido else 0)
        nivel, upou = ganhar_xp_profissao(self.user, "lenhador", xp_prof)

        bonus_txt = "\n⚡ **Corte rápido!** Madeira extra." if rapido else ""
        texto = (f"{self.user.display_name} derrubou um **{nome}** em {self.rodada} rodada(s) e coletou **{_lista(itens)}**!"
                 f"{bonus_txt}\n✨ +{xp_geral} XP · 🧰 +{xp_prof} XP de profissão"
                 + (f"\n📈 Lenhador subiu para o **nível {nivel}**!" if upou else ""))
        texto += _CL.nota("lenhador") + _CL.quebra_tempestade(self.user.id, "Machado de Lenhador")
        await _publicar(self.canal, f"# {emoji} Árvore derrubada!", texto, COR_OK)
        return _cartao(f"# {emoji} Árvore derrubada!", texto, COR_OK)


def _barra(atual, total, t=14):
    cheio = int(max(0, min(1, atual / total if total else 0)) * t)
    return "▰" * cheio + "▱" * (t - cheio)


class LenhaLayout(discord.ui.LayoutView):
    def __init__(self, jogo: LenhaJogo):
        super().__init__(timeout=45)
        self.jogo = jogo
        nome, emoji = jogo.arvore[0], jogo.arvore[1]
        c = discord.ui.Container(accent_colour=COR_LENHA)
        c.add_item(discord.ui.TextDisplay(
            f"# {emoji} Cortando {nome} · rodada {jogo.rodada}/{MAX_RODADAS}\n"
            f"🪵 Árvore `{_barra(jogo.resist, jogo.resist_max)}` {jogo.resist}/{jogo.resist_max}\n"
            f"💨 Fôlego `{_barra(jogo.folego, jogo.folego_max)}` {jogo.folego}/{jogo.folego_max}\n\n"
            f"**Dica:** {jogo.dica}"
            + (f"\n\n{jogo.log}" if jogo.log else "")
            + "\n-# Leve: 1 fôlego · Médio: 2 · Forte: 3 · Descansar: +3"))
        row = discord.ui.ActionRow()
        for k, (custo, _) in GOLPES.items():
            rot, em = GOLPE_ROTULO[k]
            row.add_item(_Btn(f"{rot} (-{custo})", em,
                              discord.ButtonStyle.danger if k == "forte" else discord.ButtonStyle.primary,
                              lambda i, k=k: self.jogo.agir(i, k)))
            row.children[-1].disabled = jogo.folego < custo
        row.add_item(_Btn("Descansar", "😮‍💨", discord.ButtonStyle.secondary, lambda i: self.jogo.agir(i, "descansar")))
        c.add_item(row)
        self.add_item(c)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.jogo.user.id:
            await interaction.response.send_message("Essa árvore não é sua.", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        await self.jogo.timeout()


# ============================================================
# CAÇADOR
# ============================================================
RODADAS_CACA = 3
TEMPO_CACA = 15
_A, _B, _C = "Seguir as pegadas", "Esperar em silêncio", "Montar armadilha"

# (dica, [opções], índice da certa)
RASTROS = {
    0: [
        ("As pegadas são frescas e vão em linha reta para o riacho.", ["Seguir as pegadas", "Esperar em silêncio", "Voltar ao acampamento"], 0),
        ("Há folhas mordidas num arbusto. O animal ainda está por perto.", ["Gritar para assustar", "Esperar em silêncio", "Acender fogueira"], 1),
        ("Vento soprando contra você, em direção ao animal.", ["Avançar devagar", "Correr", "Assobiar"], 0),
        ("Você ouve algo se mexendo no mato à frente.", ["Mirar com calma", "Atirar no escuro", "Recuar"], 0),
    ],
    1: [
        ("O vento sopra DO seu lado PARA o animal. Ele vai sentir seu cheiro.", ["Dar a volta por trás", "Avançar de frente", "Esperar parado"], 0),
        ("As pegadas se dividem em duas direções. Uma tem rastros mais fundos.", ["Seguir a mais funda", "Seguir a mais leve", "Tirar no cara ou coroa"], 0),
        ("Há uma clareira à frente e o animal pasta no meio.", ["Atirar da borda do mato", "Atravessar a clareira", "Fazer barulho"], 0),
        ("Galhos quebrados lá em cima: algo grande passou por aqui há pouco.", ["Procurar um ponto alto", "Deitar no chão", "Voltar"], 0),
    ],
    2: [
        ("Marcas de garra num tronco, na altura da sua cabeça. Predador grande.", ["Preparar a flecha e recuar devagar", "Subir na árvore", "Gritar"], 0),
        ("Silêncio total na floresta. Os pássaros pararam de cantar.", ["Ficar imóvel e escutar", "Correr", "Acender tocha"], 0),
        ("O predador te cerca por entre as árvores, mas ainda não atacou.", ["Manter contato visual e mirar", "Dar as costas", "Largar o arco"], 0),
        ("Um rosnado baixo vem da sua esquerda.", ["Girar e mirar na esquerda", "Atirar à direita", "Fugir sem olhar"], 0),
    ],
}

# tier -> (nome, emoji, [(item, qtd)], [(item, chance)])
CACAS = {
    1: [("Coelho", "🐇", [("Carne Fresca", 1)], [("Pena de Ave", 0.0), ("Couro", 0.35), ("Osso", 0.30)]),
        ("Perdiz", "🐦", [("Carne Fresca", 1), ("Pena de Ave", 2)], [("Osso", 0.25)])],
    2: [("Cervo", "🦌", [("Carne Fresca", 2), ("Couro", 1)], [("Chifre de Cervo", 0.30), ("Osso", 0.50)]),
        ("Javali", "🐗", [("Carne Fresca", 2), ("Couro", 1)], [("Presa Afiada", 0.40), ("Osso", 0.50)])],
    3: [("Lobo", "🐺", [("Carne Fresca", 2), ("Couro", 2)], [("Pele de Lobo", 0.50), ("Presa Afiada", 0.50), ("Osso", 0.50), ("Essência Vital", 0.20)]),
        ("Urso", "🐻", [("Carne Fresca", 3), ("Couro", 2), ("Osso", 1)], [("Garra de Urso", 0.45), ("Presa Afiada", 0.30), ("Essência Vital", 0.30)])],
}
XP_CACA = {1: 10, 2: 18, 3: 30}


def _montar_rastros(nivel: int) -> list:
    desloc = 1 if nivel >= 8 else 0
    out = []
    for r in range(RODADAS_CACA):
        tier = min(2, r + desloc)
        dica, opcoes, certa = random.choice(RASTROS[tier])
        ordem = list(range(3))
        random.shuffle(ordem)
        out.append({"dica": dica, "opcoes": [opcoes[k] for k in ordem], "certa": ordem.index(certa)})
    return out


def _sortear_caca(acertos: int, nivel: int, qualidade: int):
    if acertos <= 1:
        tier = 1
    elif acertos == 2:
        tier = 2
    else:
        tier = 3 if random.random() < min(0.9, 0.55 + qualidade / 100) else 2
    opcoes = CACAS[tier]
    if tier == 3 and nivel < 8:                 # urso só a partir do nível 8
        opcoes = [o for o in opcoes if o[0] != "Urso"]
    return tier, random.choice(opcoes)


class CacaJogo:
    def __init__(self, interaction, canal, arma):
        self.i = interaction
        self.user = interaction.user
        self.canal = canal
        self.arma = arma
        self.nivel = pegar_nivel(self.user, "cacador")
        self.bonus = bonus_profissao(self.user, "cacador")
        self.rastros = _montar_rastros(self.nivel)
        self.idx = 0
        self.acertos = 0
        self.fim = False

    async def responder(self, i, escolha):
        if self.fim:
            return
        if escolha is not None and escolha == self.rastros[self.idx]["certa"]:
            self.acertos += 1
        self.idx += 1
        if self.idx >= RODADAS_CACA:
            if i is not None:
                await i.response.defer()
            res = await self.finalizar()
        else:
            res = CacaLayout(self)
        if i is not None:
            if i.response.is_done():
                await i.edit_original_response(view=res)
            else:
                await i.response.edit_message(view=res)
        else:
            try:
                await self.i.edit_original_response(view=res)
            except Exception as e:
                print(f"[CACAR] Erro ao avançar por tempo: {e}")

    async def finalizar(self):
        self.fim = True
        _EM_JOGO.discard(self.user.id)
        a, b = self.acertos, self.bonus
        resumo = f"🎯 **Acertos:** {a}/{RODADAS_CACA} · 🏹 {self.arma}"

        if a == 0:
            xp = random.randint(2, 5)
            _xp_geral(self.user, xp, "Falha na caça")
            nivel, upou = ganhar_xp_profissao(self.user, "cacador", xp)
            texto = (f"A presa percebeu você e fugiu!\n{resumo}\n✨ +{xp} XP"
                     + (f"\n📈 Caçador subiu para o **nível {nivel}**!" if upou else ""))
            return _cartao("# 🏹 A presa escapou!", texto, COR_FALHA)

        tier, (nome, emoji, fixos, chances) = _sortear_caca(a, self.nivel, b["qualidade"])
        itens = []
        for item, qtd in fixos:
            itens += [item] * (qtd + (b["extra"] if item == "Carne Fresca" else 0))
        for item, ch in chances:
            if ch > 0 and random.random() < min(0.95, ch + b["qualidade"] / 200 + _CL.bonus("cacador", self.user.id)):
                itens.append(item)
        _add_itens(self.user.id, itens)

        xp_geral = random.randint(5, 10) + 3 * tier
        _xp_geral(self.user, xp_geral, "Caçada")
        xp_prof = XP_CACA[tier]
        nivel, upou = ganhar_xp_profissao(self.user, "cacador", xp_prof)

        texto = (f"{self.user.display_name} abateu {emoji} **{nome}** e obteve **{_lista(itens)}**!\n{resumo}\n"
                 f"✨ +{xp_geral} XP · 🧰 +{xp_prof} XP de profissão"
                 + (f"\n📈 Caçador subiu para o **nível {nivel}**!" if upou else ""))
        texto += _CL.nota("cacador") + _CL.quebra_tempestade(self.user.id, "Arco de Caça" if self.arma == "Arco de Caça" else "-")
        await _publicar(self.canal, "# 🏹 Caçada bem-sucedida!", texto, COR_OK)
        return _cartao("# 🏹 Caçada bem-sucedida!", texto, COR_OK)


class CacaLayout(discord.ui.LayoutView):
    def __init__(self, jogo: CacaJogo):
        super().__init__(timeout=TEMPO_CACA)
        self.jogo = jogo
        self.rodada = jogo.idx
        p = jogo.rastros[jogo.idx]
        c = discord.ui.Container(accent_colour=COR_CACA)
        c.add_item(discord.ui.TextDisplay(
            f"# 🏹 Caçada · rodada {jogo.idx + 1}/{RODADAS_CACA}\n**Rastro:** {p['dica']}\n"
            f"-# Acertos até agora: {jogo.acertos} · você tem {TEMPO_CACA}s"))
        row = discord.ui.ActionRow()
        for k, op in enumerate(p["opcoes"]):
            row.add_item(_Btn(op[:80], None, discord.ButtonStyle.primary, lambda i, k=k: self._clicou(i, k)))
        c.add_item(row)
        self.add_item(c)

    async def _clicou(self, i, k):
        self.stop()
        await self.jogo.responder(i, k)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.jogo.user.id:
            await interaction.response.send_message("Essa caçada não é sua.", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        if not self.jogo.fim and self.jogo.idx == self.rodada:
            await self.jogo.responder(None, None)


# ============================================================
# HERBORISTA  (/colher)
# ============================================================
COR_ERVAS = discord.Colour(0x16A085)
RODADAS_COLHEITA = 3
TEMPO_COLHEITA = 15
COLHEITAS = {
    0: [
        ("As folhas são verdes, macias e cheiram a menta. A planta está saudável.", ["Colher só as folhas de cima", "Arrancar pela raiz", "Deixar para lá"], 0),
        ("Há um canteiro de ervas bem juntinhas, todas do mesmo tamanho.", ["Colher uma de cada lado", "Pisar para abrir caminho", "Colher só as menores"], 0),
        ("A erva está úmida de orvalho da manhã.", ["Secar um pouco antes de guardar", "Guardar molhada no cesto", "Jogar fora"], 0),
        ("Você encontra uma erva conhecida, mas com folhas amareladas nas pontas.", ["Colher só as folhas verdes", "Colher tudo", "Ignorar a planta inteira"], 0),
    ],
    1: [
        ("Uma planta parecida com a erva medicinal, mas com cheiro forte e azedo.", ["Não colher: é uma imitação tóxica", "Colher mesmo assim", "Provar uma folha"], 0),
        ("Cogumelos crescem na base de um tronco. Alguns têm manchas vermelhas.", ["Colher só os sem manchas", "Colher todos", "Colher só os com manchas"], 0),
        ("Flores brotam ao lado de espinhos longos.", ["Colher com luvas e cuidado", "Puxar com força", "Pisotear os espinhos"], 0),
        ("O dia está seco e as ervas estão murchas.", ["Procurar perto da água", "Colher as murchas mesmo", "Voltar outro dia"], 0),
    ],
    2: [
        ("Uma flor rara só abre à luz da lua. Está fechada agora.", ["Esperar o brilho da lua", "Forçar a flor a abrir", "Arrancar fechada"], 0),
        ("Duas plantas de folhas idênticas. Uma tem seiva leitosa, a outra seiva clara.", ["Colher a de seiva clara", "Colher a leitosa", "Colher as duas"], 0),
        ("A raiz da planta é profunda e frágil. Se rasgar, perde o valor.", ["Cavar ao redor com cuidado", "Puxar de uma vez", "Cortar a raiz no meio"], 0),
        ("Um fruto brilha entre as folhas, e um inseto o rodeia.", ["Afastar o inseto sem machucar", "Matar o inseto", "Ignorar o fruto"], 0),
    ],
}
# (item, chance) por acertos
COLHEITA_DROPS = {
    1: ([("Erva Comum", 2)], []),
    2: ([("Erva Comum", 3)], [("Cogumelo Comum", 0.40), ("Flor Selvagem", 0.35), ("Planta Fermentável", 0.30), ("Baga Roxa", 0.30)]),
    3: ([("Erva Comum", 3), ("Flor Selvagem", 1)], [("Cogumelo Comum", 0.50), ("Planta Fermentável", 0.40), ("Fruto da Lua", 0.30), ("Baga Roxa", 0.40)]),
}


def _montar_colheita(nivel: int) -> list:
    desloc = 1 if nivel >= 8 else 0
    out = []
    for r in range(RODADAS_COLHEITA):
        tier = min(2, r + desloc)
        dica, opcoes, certa = random.choice(COLHEITAS[tier])
        ordem = list(range(3))
        random.shuffle(ordem)
        out.append({"dica": dica, "opcoes": [opcoes[k] for k in ordem], "certa": ordem.index(certa)})
    return out


class ColheitaJogo:
    def __init__(self, interaction, canal, ferramenta):
        self.i, self.user, self.canal, self.ferr = interaction, interaction.user, canal, ferramenta
        self.nivel = pegar_nivel(self.user, "herborista")
        self.bonus = bonus_profissao(self.user, "herborista")
        self.rodadas = _montar_colheita(self.nivel)
        self.idx = 0
        self.acertos = 0
        self.fim = False

    async def responder(self, i, escolha):
        if self.fim:
            return
        if escolha is not None and escolha == self.rodadas[self.idx]["certa"]:
            self.acertos += 1
        self.idx += 1
        if self.idx >= RODADAS_COLHEITA:
            if i is not None:
                await i.response.defer()
            res = await self.finalizar()
        else:
            res = ColheitaLayout(self)
        if i is not None:
            if i.response.is_done():
                await i.edit_original_response(view=res)
            else:
                await i.response.edit_message(view=res)
        else:
            try:
                await self.i.edit_original_response(view=res)
            except Exception as e:
                print(f"[COLHER] Erro ao avançar por tempo: {e}")

    async def finalizar(self):
        self.fim = True
        _EM_JOGO.discard(self.user.id)
        a, b = self.acertos, self.bonus
        resumo = f"🎯 **Acertos:** {a}/{RODADAS_COLHEITA} · 🧺 {self.ferr}"
        if a == 0:
            xp = random.randint(2, 5)
            _xp_geral(self.user, xp, "Falha na colheita")
            nivel, upou = ganhar_xp_profissao(self.user, "herborista", xp)
            texto = (f"Você escolheu mal e estragou as plantas. Nada aproveitável.\n{resumo}\n✨ +{xp} XP"
                     + (f"\n📈 Herborista subiu para o **nível {nivel}**!" if upou else ""))
            return _cartao("# 🌿 Colheita falhou!", texto, COR_FALHA)
        fixos, chances = COLHEITA_DROPS[a]
        itens = []
        for item, qtd in fixos:
            itens += [item] * (qtd + (b["extra"] if item == "Erva Comum" else 0))
        for item, ch in chances:
            if random.random() < min(0.95, ch + b["qualidade"] / 200 + _CL.bonus("herborista", self.user.id)):
                itens.append(item)
        _add_itens(self.user.id, itens)
        xp_geral = random.randint(4, 9) + 2 * a
        _xp_geral(self.user, xp_geral, "Colheita")
        xp_prof = 10 + 5 * a
        nivel, upou = ganhar_xp_profissao(self.user, "herborista", xp_prof)
        texto = (f"{self.user.display_name} colheu **{_lista(itens)}**!\n{resumo}\n"
                 f"✨ +{xp_geral} XP · 🧰 +{xp_prof} XP de profissão"
                 + (f"\n📈 Herborista subiu para o **nível {nivel}**!" if upou else ""))
        texto += _CL.nota("herborista") + _CL.quebra_tempestade(self.user.id, "Cesto de Colheita")
        await _publicar(self.canal, "# 🌿 Colheita bem-sucedida!", texto, COR_OK)
        return _cartao("# 🌿 Colheita bem-sucedida!", texto, COR_OK)


class ColheitaLayout(discord.ui.LayoutView):
    def __init__(self, jogo: ColheitaJogo):
        super().__init__(timeout=TEMPO_COLHEITA)
        self.jogo = jogo
        self.rodada = jogo.idx
        p = jogo.rodadas[jogo.idx]
        c = discord.ui.Container(accent_colour=COR_ERVAS)
        c.add_item(discord.ui.TextDisplay(
            f"# 🌿 Colheita · rodada {jogo.idx + 1}/{RODADAS_COLHEITA}\n**Você vê:** {p['dica']}\n"
            f"-# Acertos até agora: {jogo.acertos} · você tem {TEMPO_COLHEITA}s"))
        row = discord.ui.ActionRow()
        for k, op in enumerate(p["opcoes"]):
            row.add_item(_Btn(op[:80], None, discord.ButtonStyle.primary, lambda i, k=k: self._clicou(i, k)))
        c.add_item(row)
        self.add_item(c)

    async def _clicou(self, i, k):
        self.stop()
        await self.jogo.responder(i, k)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.jogo.user.id:
            await interaction.response.send_message("Essa colheita não é sua.", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        if not self.jogo.fim and self.jogo.idx == self.rodada:
            await self.jogo.responder(None, None)


# ============================================================
# INSTALAÇÃO
# ============================================================
def instalar(bot, canais_floresta=None):
    try:
        import setup_profissoes
        setup_profissoes.garantir_itens()
    except Exception as e:
        print(f"[FLORESTA] Não consegui criar os itens no banco: {e}")

    canais = _canais(canais_floresta)

    for nome in ("cortar", "cacar", "colher"):
        bot.tree.remove_command(nome)

    async def _checar(interaction, prof, rotulo):
        user = interaction.user
        if canais and interaction.channel_id not in canais:
            await interaction.response.send_message("Este comando só pode ser usado nos canais de **Floresta**.", ephemeral=True)
            return None
        if pegar_profissao_ativa(user) != prof:
            await interaction.response.send_message(
                f"❌ Apenas **{rotulo}** podem usar este comando.\nUse `/profissao` para trocar.", ephemeral=True)
            return None
        ferr = tem_ferramenta(_inv(user.id), prof)
        if not ferr:
            falta = {"lenhador": "um **Machado de Lenhador**", "cacador": "um **Arco de Caça** (ou Besta)",
                     "herborista": "um **Cesto de Colheita**"}[prof]
            await interaction.response.send_message(f"Você precisa de {falta}! Compre na `/loja`.", ephemeral=True)
            return None
        if user.id in _EM_JOGO:
            await interaction.response.send_message("Você já está com um minigame aberto. Termine-o primeiro.", ephemeral=True)
            return None
        return ferr

    @bot.tree.command(name="cortar", description="Derrube uma árvore e colete madeira (Lenhador).")
    async def cortar(interaction: discord.Interaction):
        if await _checar(interaction, "lenhador", "Lenhadores") is None:
            return
        _EM_JOGO.add(interaction.user.id)
        try:
            jogo = LenhaJogo(interaction, interaction.channel)
            await interaction.response.send_message(view=LenhaLayout(jogo), ephemeral=True)
        except Exception as e:
            _EM_JOGO.discard(interaction.user.id)
            print(f"[CORTAR] Erro: {e}")

    @bot.tree.command(name="cacar", description="Rastreie e cace um animal (Caçador).")
    async def cacar(interaction: discord.Interaction):
        arma = await _checar(interaction, "cacador", "Caçadores")
        if arma is None:
            return
        _EM_JOGO.add(interaction.user.id)
        try:
            jogo = CacaJogo(interaction, interaction.channel, arma)
            await interaction.response.send_message(view=CacaLayout(jogo), ephemeral=True)
        except Exception as e:
            _EM_JOGO.discard(interaction.user.id)
            print(f"[CACAR] Erro: {e}")

    @bot.tree.command(name="colher", description="Colha ervas e plantas na floresta (Herborista).")
    async def colher(interaction: discord.Interaction):
        ferr = await _checar(interaction, "herborista", "Herboristas")
        if ferr is None:
            return
        _EM_JOGO.add(interaction.user.id)
        try:
            jogo = ColheitaJogo(interaction, interaction.channel, ferr)
            await interaction.response.send_message(view=ColheitaLayout(jogo), ephemeral=True)
        except Exception as e:
            _EM_JOGO.discard(interaction.user.id)
            print(f"[COLHER] Erro: {e}")

    try:
        import painel_jogador
        painel_jogador.registrar("atividades", "Colher", "🌿", comando="colher", linha=0)
        painel_jogador.registrar("atividades", "Cortar", "🪓", comando="cortar", linha=0)
        painel_jogador.registrar("atividades", "Caçar", "🏹", comando="cacar", linha=0)
    except Exception as e:
        print(f"[FLORESTA] Não indexei no /painel: {e}")
