# atividades_painel.py
"""
Novos /pescar e /minerar com minigames de BOTÕES (sem reações, sem lag).

Substitui os dois comandos antigos (mesmos nomes).

  /pescar   -> minigame de sequência: memorize as cores e repita na ordem. Nota de 0 a 100%.
  /minerar  -> 3 rodadas de "dica + escolha". Quanto mais acertos, mais e melhor minério.

Como usar (no FINAL do main.py, junto com os outros painéis, antes do `if __name__ == "__main__":`):

    import atividades_painel
    atividades_painel.instalar(bot, CANAL_PESCA, CANAL_MINERACAO)

`CANAL_PESCA` e `CANAL_MINERACAO` são os conjuntos de canais que já existem no seu main.py.
Precisa dos arquivos novos profissoes_sistema.py e crafting_sistema.py.

O que mudou em relação aos comandos antigos
  PESCA: sem reações de 3 segundos. Dificuldade cresce com o nível. A nota define se o peixe é fisgado
         e quão raro ele pode ser. Perfeito (sem erros) pode render peixe em dobro.
  MINERAÇÃO: sem os 20% de falha escondida (a nota decide). Usa SEMPRE a melhor picareta do inventário.
         O multiplicador da picareta agora faz efeito de verdade. A picareta só pode quebrar quando você
         erra (0 acertos = chance cheia, 1 acerto = metade). A qualidade da profissão aumenta a chance
         de minérios raros (antes ela "achatava" a raridade).
  Sem a gambiarra que apagava mensagens antigas do bot.
"""
import clima_profissoes as _CL
import asyncio
import random

import discord

from database import pegar_colecao_inventarios
from profissoes_sistema import (
    pegar_profissao_ativa, pegar_nivel, ganhar_xp_profissao, bonus_profissao, tem_ferramenta,
)
from crafting_sistema import nome_base

try:
    from level_system import add_xp
except Exception:
    add_xp = None

COR_OK = discord.Colour(0x2ECC71)
COR_FALHA = discord.Colour(0xE74C3C)
COR_PESCA = discord.Colour(0x3498DB)
COR_MINA = discord.Colour(0x95A5A6)

_EM_JOGO: set = set()   # jogadores com um minigame aberto (evita abrir dois ao mesmo tempo)


# ------------------------------------------------------------
# UTILIDADES
# ------------------------------------------------------------
def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


def _inv(user_id: int) -> list:
    doc = pegar_colecao_inventarios().find_one({"discord_id": user_id})
    return list(doc.get("itens", [])) if doc else []


def _add_itens(user_id: int, nomes: list):
    if nomes:
        pegar_colecao_inventarios().update_one(
            {"discord_id": user_id}, {"$push": {"itens": {"$each": list(nomes)}}}, upsert=True)


def _remover_um(user_id: int, nome: str) -> bool:
    """Remove UMA cópia do item (nunca apaga o estoque inteiro)."""
    col = pegar_colecao_inventarios()
    for _ in range(3):
        itens = _inv(user_id)
        if nome not in itens:
            return False
        novo = list(itens)
        novo.remove(nome)
        res = col.update_one({"discord_id": user_id, "itens": itens}, {"$set": {"itens": novo}})
        if res.modified_count == 1:
            return True
    return False


def _cartao(titulo: str, texto: str, cor) -> discord.ui.LayoutView:
    c = discord.ui.Container(accent_colour=cor)
    c.add_item(discord.ui.TextDisplay(titulo))
    c.add_item(_sep())
    c.add_item(discord.ui.TextDisplay(texto))
    v = discord.ui.LayoutView(timeout=None)
    v.add_item(c)
    return v


async def _publicar(canal, titulo: str, texto: str, cor):
    try:
        await canal.send(view=_cartao(titulo, texto, cor), allowed_mentions=discord.AllowedMentions.none())
    except Exception as e:
        print(f"[ATIVIDADES] Não consegui publicar no canal: {e}")


def _xp_geral(user, xp: int, motivo: str):
    if add_xp and xp > 0:
        try:
            add_xp(user, xp, reason=motivo)
        except Exception as e:
            print(f"[ATIVIDADES] Erro ao dar XP: {e}")


class _Btn(discord.ui.Button):
    def __init__(self, label, emoji, estilo, fn):
        super().__init__(label=label, emoji=emoji, style=estilo)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction)
        except Exception as e:
            print(f"[ATIVIDADES] Erro no botão: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Algo deu errado.", ephemeral=True)


# ============================================================
# PESCA
# ============================================================
PEIXES_COM_PESO = [
    ("Peixe Jhœt", 15), ("Peixe Dėll Ænder", 15), ("Peixe Oroke", 15), ("Peixe Leverkle", 15),
    ("Okdre Pixinil", 10), ("Okdre Turingui", 10), ("Okdre Quinronem", 15), ("Peixe Wæralhiquintus", 5),
]
PEIXES_RAROS = {"Okdre Pixinil", "Okdre Turingui", "Okdre Quinronem", "Peixe Wæralhiquintus"}
XP_PEIXE = {
    "Peixe Jhœt": 6, "Peixe Dėll Ænder": 7, "Peixe Oroke": 9, "Peixe Leverkle": 10,
    "Okdre Pixinil": 12, "Okdre Turingui": 14, "Okdre Quinronem": 18, "Peixe Wæralhiquintus": 30,
}
CORES = ["🔴", "🔵", "🟢", "🟡", "🟣", "🟠"]
MAX_ERROS = 3
NOTA_MIN_PESCA = 40


def _sequencia_len(nivel: int) -> int:
    return min(7, 3 + nivel // 4)      # nível 1-3: 3 · 4-7: 4 · 8-11: 5 · 12-15: 6


def _sortear_peixe(nota: int, qualidade: int) -> str:
    f = max(0.0, (nota - NOTA_MIN_PESCA) / (100 - NOTA_MIN_PESCA))
    mult_raro = 1 + 1.5 * f + qualidade / 40
    nomes = [n for n, _ in PEIXES_COM_PESO]
    pesos = [p * (mult_raro if n in PEIXES_RAROS else 1) for n, p in PEIXES_COM_PESO]
    return random.choices(nomes, weights=pesos, k=1)[0]


class PescaJogo:
    def __init__(self, interaction: discord.Interaction, canal):
        self.i = interaction
        self.user = interaction.user
        self.canal = canal
        self.nivel = pegar_nivel(self.user, "pescador")
        self.bonus = bonus_profissao(self.user, "pescador")
        self.n = _sequencia_len(self.nivel)
        self.seq = [random.choice(CORES) for _ in range(self.n)]
        self.pos = 0
        self.erros = 0
        self.fim = False

    @property
    def nota(self) -> int:
        if self.pos >= self.n:
            return max(NOTA_MIN_PESCA, 100 - 20 * self.erros)
        return int(39 * self.pos / self.n)

    async def clicar(self, i: discord.Interaction, cor: str):
        if self.fim:
            return
        if cor == self.seq[self.pos]:
            self.pos += 1
        else:
            self.erros += 1
        if self.pos >= self.n or self.erros >= MAX_ERROS:
            await i.response.defer()          # o fechamento mexe no banco: evita estourar os 3s do Discord
            res = await self.finalizar()
            return await i.edit_original_response(view=res)
        await i.response.edit_message(view=PescaLayout(self, "jogar"))

    async def timeout(self):
        if self.fim:
            return
        res = await self.finalizar(tempo_esgotado=True)
        try:
            await self.i.edit_original_response(view=res)
        except Exception as e:
            print(f"[PESCA] Erro ao encerrar por tempo: {e}")

    async def finalizar(self, tempo_esgotado=False):
        self.fim = True
        _EM_JOGO.discard(self.user.id)
        nota = self.nota
        concluiu = self.pos >= self.n
        resumo = f"🎯 **Nota:** {nota}% · Acertos {self.pos}/{self.n} · Erros {self.erros}"

        if not concluiu or nota < NOTA_MIN_PESCA:
            xp = random.randint(2, 5)
            _xp_geral(self.user, xp, "Falha em pesca")
            nivel, upou = ganhar_xp_profissao(self.user, "pescador", xp)
            motivo = "O tempo acabou e o peixe escapou!" if tempo_esgotado else "O peixe escapou!"
            texto = f"{motivo}\n{resumo}\n✨ +{xp} XP" + (f"\n📈 Pescador subiu para o **nível {nivel}**!" if upou else "")
            return _cartao("# 🎣 Pesca falhou!", texto, COR_FALHA)

        peixes = [_sortear_peixe(nota, self.bonus["qualidade"])]
        if nota == 100 and random.random() < 0.20 + 0.10 * self.bonus["extra"] + _CL.bonus("pescador", self.user.id):
            peixes.append(_sortear_peixe(nota, self.bonus["qualidade"]))
        _add_itens(self.user.id, peixes)

        xp = sum(XP_PEIXE.get(p, 8) for p in peixes)
        _xp_geral(self.user, xp, "Pescaria")
        nivel, upou = ganhar_xp_profissao(self.user, "pescador", xp)

        pescado = " e ".join(f"**{p}**" for p in peixes)
        extra = "\n🍀 **Pescaria dupla!**" if len(peixes) > 1 else ""
        texto = (f"{self.user.display_name} pescou {pescado}!{extra}\n{resumo}\n✨ +{xp} XP"
                 + (f"\n📈 Pescador subiu para o **nível {nivel}**!" if upou else ""))
        texto += _CL.nota("pescador") + _CL.quebra_tempestade(self.user.id, "Vara de Pescar")
        await _publicar(self.canal, "# 🎣 Pesca bem-sucedida!", texto, COR_OK)
        return _cartao("# 🎣 Pesca bem-sucedida!", texto, COR_OK)


class PescaLayout(discord.ui.LayoutView):
    def __init__(self, jogo: PescaJogo, fase: str):
        super().__init__(timeout=30 if fase == "jogar" else None)
        self.jogo = jogo
        c = discord.ui.Container(accent_colour=COR_PESCA)
        if fase == "mostrar":
            c.add_item(discord.ui.TextDisplay(
                f"# 🎣 Pescando...\nMemorize a sequência!\n\n## {'  '.join(jogo.seq)}"))
        else:
            prog = "▰" * jogo.pos + "▱" * (jogo.n - jogo.pos)
            c.add_item(discord.ui.TextDisplay(
                f"# 🎣 Repita a sequência!\n`{prog}` {jogo.pos}/{jogo.n} · "
                f"Erros {jogo.erros}/{MAX_ERROS}\n-# Você tem 30 segundos."))
            for metade in (CORES[:3], CORES[3:]):
                row = discord.ui.ActionRow()
                for cor in metade:
                    row.add_item(_Btn(None, cor, discord.ButtonStyle.secondary,
                                      lambda i, cor=cor: self.jogo.clicar(i, cor)))
                c.add_item(row)
        self.add_item(c)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.jogo.user.id:
            await interaction.response.send_message("Essa pescaria não é sua.", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        await self.jogo.timeout()


# ============================================================
# MINERAÇÃO
# ============================================================
MINERIOS_PESOS = [  # (nome, peso base)
    ("Ferro", 25), ("Carvão", 20), ("Cobre", 20), ("Prata", 15), ("Ouro", 10), ("Ametista", 4),
    ("Esmeralda", 3), ("Enxofre", 5), ("Essência Mágica", 1), ("Rubi", 2), ("Diamante", 1), ("Topázio", 2), ("Safira", 1), ("Obsidiana", 2),
]
MINERIOS_COMUNS = ["Ferro", "Carvão", "Cobre"]
LIMITE_RARO = 5   # minérios com peso base <= isso recebem o bônus de raridade

PICARETA_STATS = {
    "Picareta de Cobre": {"mult": 1.05, "quebra": 8}, "Picareta de Ferro": {"mult": 1.1, "quebra": 7},
    "Picareta de Prata": {"mult": 1.15, "quebra": 6}, "Picareta de Ouro": {"mult": 1.2, "quebra": 5},
    "Picareta de Obsidiana": {"mult": 1.25, "quebra": 4}, "Picareta de Topázio": {"mult": 1.3, "quebra": 4},
    "Picareta de Safira": {"mult": 1.35, "quebra": 3}, "Picareta de Ametista": {"mult": 1.4, "quebra": 3},
    "Picareta de Esmeralda": {"mult": 1.45, "quebra": 2}, "Picareta de Rubi": {"mult": 1.5, "quebra": 2},
    "Picareta de Diamante": {"mult": 1.6, "quebra": 1},
}
PADRAO_PICARETA = {"mult": 1.0, "quebra": 10}

# Perguntas por dificuldade: (dica, [opções], índice da certa 0-based)
_F, _P, _R, _S = "Bater forte", "Bater preciso", "Bater rápido", "Bater suave"
PERGUNTAS = {
    0: [  # fácil
        ("O minério é frágil. Não precisa de força excessiva.", [_F, _P, _R], 1),
        ("O minério é duro e resistente. Precisa de força, mas com cuidado.", ["Bater suave", _F, "Bater aleatório"], 1),
        ("Você precisa extrair rápido antes que a caverna desabe.", ["Bater devagar", _P, _R], 2),
        ("O minério está em uma parede alta. É melhor bater com precisão.", [_F, _P, _R], 1),
        ("O minério é muito sensível. Se bater forte, ele quebra.", [_F, _S, _R], 1),
        ("A rocha está firme e o minério fica bem à vista.", [_F, _S, "Bater aleatório"], 0),
        ("Há pouca luz e você enxerga mal o minério. Vá com cuidado.", [_R, "Bater devagar", _F], 1),
    ],
    1: [  # médio
        ("O minério está com rachaduras. Precisa de golpes repetidos e leves.", [_F, _S, _R], 1),
        ("A parede é escorregadia. Se bater rápido, você perde o controle.", [_R, _P, _S], 1),
        ("O minério é duro, mas tem um ponto fraco. A precisão é essencial.", [_F, "Bater aleatório", _P], 2),
        ("A vibração da caverna está alta. Melhor bater devagar e com calma.", [_R, "Bater devagar", _F], 1),
        ("O minério está preso em uma fenda estreita. Golpes largos não funcionam.", [_P, _F, _R], 0),
        ("O teto range e solta poeira. Não pode demorar.", ["Bater devagar", _R, _S], 1),
        ("O minério está cercado de cristais pequenos que estilhaçam fácil.", [_F, _S, _R], 1),
    ],
    2: [  # difícil
        ("Você sente que o minério reage ao ritmo. Siga o ritmo do coração: lento.", [_R, _S, _P], 1),
        ("O minério é quente. Golpes rápidos espalham o calor e quebram a ferramenta.", [_R, _F, _S], 2),
        ("O minério está coberto por uma camada fina. Um golpe forte quebra tudo.", [_F, _S, _P], 1),
        ("A superfície é irregular. Você precisa de precisão, mas sem força excessiva.", [_F, _P, _S], 1),
        ("O minério vibra com frequência alta. Se bater rápido, ele se solta com facilidade.", [_R, _P, _F], 0),
        ("A rocha ao redor é macia, mas o minério é duro. Mire só nele.", [_P, _F, _R], 0),
        ("O ponto fraco aparece só por um instante e some.", ["Bater devagar", _R, _S], 1),
    ],
    3: [  # extremo
        ("Há cristais no minério. Um golpe forte pode destruir o cristal e a sua picareta.", [_F, _P, _S], 1),
        ("O minério parece ser mágico. Ele reage a força bruta com explosão.", [_F, _R, _S], 2),
        ("Você precisa extrair com perfeição. Apenas um golpe no ponto certo.", [_P, _F, _R], 0),
        ("O minério está grudado. Só sai com repetição e calma.", [_R, _S, _P], 1),
        ("A camada exterior é frágil, mas o núcleo é duro. Um golpe só, no centro.", [_F, _P, _R], 1),
        ("O minério pulsa quente e frio em ciclos. Acompanhe o ritmo calmo.", [_S, _R, _F], 0),
    ],
}
RODADAS = 3
TEMPO_PERGUNTA = 15


def _melhor_picareta(inv: list):
    achadas = [i for i in inv if "Picareta" in i]
    if not achadas:
        return None, PADRAO_PICARETA
    melhor = max(achadas, key=lambda n: PICARETA_STATS.get(nome_base(n), PADRAO_PICARETA)["mult"])
    return melhor, PICARETA_STATS.get(nome_base(melhor), PADRAO_PICARETA)


def _montar_perguntas(nivel: int) -> list:
    """3 perguntas de dificuldade crescente; a partir do nível 8 começa um degrau acima."""
    deslocamento = 1 if nivel >= 8 else 0
    out = []
    for r in range(RODADAS):
        tier = min(3, r + deslocamento)
        dica, opcoes, certa = random.choice(PERGUNTAS[tier])
        ordem = list(range(3))
        random.shuffle(ordem)
        out.append({"dica": dica, "opcoes": [opcoes[k] for k in ordem], "certa": ordem.index(certa), "tier": tier})
    return out


def _sortear_minerios(qtd: int, fator_nota: float, qualidade: int) -> list:
    mult_raro = 1 + fator_nota + qualidade / 40
    nomes = [n for n, _ in MINERIOS_PESOS]
    pesos = [p * (mult_raro if p <= LIMITE_RARO else 1) for _, p in MINERIOS_PESOS]
    return random.choices(nomes, weights=pesos, k=qtd)


class MineracaoJogo:
    def __init__(self, interaction, canal, picareta, stats):
        self.i = interaction
        self.user = interaction.user
        self.canal = canal
        self.picareta, self.stats = picareta, stats
        self.nivel = pegar_nivel(self.user, "minerador")
        self.bonus = bonus_profissao(self.user, "minerador")
        self.perguntas = _montar_perguntas(self.nivel)
        self.idx = 0
        self.acertos = 0
        self.fim = False

    async def responder(self, i, escolha):
        """escolha = índice do botão, ou None se o tempo da pergunta acabou."""
        if self.fim:
            return
        if escolha is not None and escolha == self.perguntas[self.idx]["certa"]:
            self.acertos += 1
        self.idx += 1
        if self.idx >= RODADAS:
            if i is not None:
                await i.response.defer()      # o fechamento mexe no banco: evita estourar os 3s do Discord
            res = await self.finalizar()
        else:
            res = MineracaoLayout(self)
        if i is not None:
            if i.response.is_done():
                await i.edit_original_response(view=res)
            else:
                await i.response.edit_message(view=res)
        else:
            try:
                await self.i.edit_original_response(view=res)
            except Exception as e:
                print(f"[MINERAR] Erro ao avançar por tempo: {e}")

    async def finalizar(self):
        self.fim = True
        _EM_JOGO.discard(self.user.id)
        a = self.acertos
        b = self.bonus
        resumo = f"🎯 **Acertos:** {a}/{RODADAS} · ⛏️ {self.picareta}"

        if a == 0:
            xp = random.randint(2, 5)
            _xp_geral(self.user, xp, "Falha em mineração")
            quebra = max(1, self.stats["quebra"] - b["extra"])
            desc = "Você não conseguiu extrair nada."
            if random.randint(1, 100) <= quebra:
                _remover_um(self.user.id, self.picareta)
                desc = f"Sua **{self.picareta} quebrou**!"
            return _cartao("# ⛏️ Mineração falhou!", f"{desc}\n{resumo}\n✨ +{xp} XP", COR_FALHA)

        if a == 1:
            minerios = [random.choices(MINERIOS_COMUNS, weights=[25, 20, 20], k=1)[0]]
            fator = 0.0
            aviso = ""
            if random.randint(1, 100) <= max(1, self.stats["quebra"] - b["extra"]) / 2:
                _remover_um(self.user.id, self.picareta)
                aviso = f"\n💥 Sua **{self.picareta} quebrou** no esforço!"
        else:
            fator = 0.5 if a == 2 else 1.0
            bruto = (1 + b["extra"]) * (self.stats["mult"] + b["extra"] * 0.05) * (0.6 if a == 2 else 1.0)
            qtd = int(bruto) + (1 if random.random() < bruto - int(bruto) else 0)
            minerios = _sortear_minerios(max(1, qtd), fator, b["qualidade"])
            aviso = ""

        _add_itens(self.user.id, minerios)
        xp_geral = sum(random.randint(5, 10) for _ in minerios)
        _xp_geral(self.user, xp_geral, "Mineração")
        xp_prof = 10 + 5 * len(minerios)
        nivel, upou = ganhar_xp_profissao(self.user, "minerador", xp_prof)

        lista = ", ".join(f"{n}x {m}" for m, n in _contar(minerios))
        texto = (f"{self.user.display_name} encontrou **{lista}**!{aviso}\n{resumo}\n"
                 f"✨ +{xp_geral} XP · 🧰 +{xp_prof} XP de profissão"
                 + (f"\n📈 Minerador subiu para o **nível {nivel}**!" if upou else ""))
        texto += _CL.quebra_tempestade(self.user.id, self.picareta)
        await _publicar(self.canal, "# ⛏️ Mineração bem-sucedida!", texto, COR_OK)
        return _cartao("# ⛏️ Mineração bem-sucedida!", texto, COR_OK)


def _contar(lista):
    ordem, cont = [], {}
    for x in lista:
        if x not in cont:
            ordem.append(x)
            cont[x] = 0
        cont[x] += 1
    return [(x, cont[x]) for x in ordem]


class MineracaoLayout(discord.ui.LayoutView):
    def __init__(self, jogo: MineracaoJogo):
        super().__init__(timeout=TEMPO_PERGUNTA)
        self.jogo = jogo
        self.rodada = jogo.idx
        p = jogo.perguntas[jogo.idx]
        c = discord.ui.Container(accent_colour=COR_MINA)
        c.add_item(discord.ui.TextDisplay(
            f"# ⛏️ Mineração · rodada {jogo.idx + 1}/{RODADAS}\n**Dica:** {p['dica']}\n"
            f"-# Acertos até agora: {jogo.acertos} · você tem {TEMPO_PERGUNTA}s"))
        row = discord.ui.ActionRow()
        for k, op in enumerate(p["opcoes"]):
            row.add_item(_Btn(op, None, discord.ButtonStyle.primary, lambda i, k=k: self._clicou(i, k)))
        c.add_item(row)
        self.add_item(c)

    async def _clicou(self, i, k):
        self.stop()
        await self.jogo.responder(i, k)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.jogo.user.id:
            await interaction.response.send_message("Essa mineração não é sua.", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        if not self.jogo.fim and self.jogo.idx == self.rodada:
            await self.jogo.responder(None, None)


# ============================================================
# INSTALAÇÃO
# ============================================================
def instalar(bot, canais_pesca, canais_mineracao):
    for nome in ("pescar", "minerar"):
        bot.tree.remove_command(nome)

    @bot.tree.command(name="pescar", description="Tente pescar um peixe.")
    async def pescar(interaction: discord.Interaction):
        user = interaction.user
        if interaction.channel_id not in canais_pesca:
            return await interaction.response.send_message(
                "Este comando só pode ser usado em canais de pesca.", ephemeral=True)
        if pegar_profissao_ativa(user) != "pescador":
            return await interaction.response.send_message(
                "❌ Apenas **Pescadores** podem pescar.\nUse `/profissao` para trocar.", ephemeral=True)
        if not tem_ferramenta(_inv(user.id), "pescador"):
            return await interaction.response.send_message("Você precisa de uma **Vara de Pescar**!", ephemeral=True)
        if user.id in _EM_JOGO:
            return await interaction.response.send_message(
                "Você já está com um minigame aberto. Termine-o primeiro.", ephemeral=True)

        _EM_JOGO.add(user.id)
        try:
            jogo = PescaJogo(interaction, interaction.channel)
            await interaction.response.send_message(view=PescaLayout(jogo, "mostrar"), ephemeral=True)
            await asyncio.sleep(1.0 * jogo.n + 1.5)      # tempo para memorizar
            await interaction.edit_original_response(view=PescaLayout(jogo, "jogar"))
        except Exception as e:
            _EM_JOGO.discard(user.id)
            print(f"[PESCAR] Erro: {e}")

    @bot.tree.command(name="minerar", description="Tente minerar um minério.")
    async def minerar(interaction: discord.Interaction):
        user = interaction.user
        if pegar_profissao_ativa(user) != "minerador":
            return await interaction.response.send_message(
                "❌ Apenas **Mineradores** podem minerar.\nUse `/profissao` para trocar.", ephemeral=True)
        if interaction.channel_id not in canais_mineracao:
            return await interaction.response.send_message(
                "Este comando só pode ser usado em canais de mineração.", ephemeral=True)
        picareta, stats = _melhor_picareta(_inv(user.id))
        if not picareta:
            return await interaction.response.send_message("Você precisa de uma Picareta para minerar!", ephemeral=True)
        if user.id in _EM_JOGO:
            return await interaction.response.send_message(
                "Você já está com um minigame aberto. Termine-o primeiro.", ephemeral=True)

        _EM_JOGO.add(user.id)
        try:
            jogo = MineracaoJogo(interaction, interaction.channel, picareta, stats)
            await interaction.response.send_message(view=MineracaoLayout(jogo), ephemeral=True)
        except Exception as e:
            _EM_JOGO.discard(user.id)
            print(f"[MINERAR] Erro: {e}")

    # indexa no /painel (se o painel novo estiver instalado)
    try:
        import painel_jogador
        painel_jogador.registrar("atividades", "Pescar", "🎣", comando="pescar", linha=0)
        painel_jogador.registrar("atividades", "Minerar", "⛏️", comando="minerar", linha=0)
    except Exception as e:
        print(f"[ATIVIDADES] Não indexei no /painel: {e}")
