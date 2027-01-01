# oficina_painel.py
"""
/forjar (Ferreiro) e /preparar (Alquimista) — criação COM minigame de botões.

Funciona como a Mesa de Criação (/criar), mas você "joga" a produção:
  * Cada rodada mostra o estado do metal (forja) ou da mistura (alquimia). Escolha o botão certo.
  * Quanto melhor o desempenho, maior a chance de sucesso, melhor a qualidade e mais XP de profissão.
  * Desempenho perfeito pode render uma unidade grátis.
  * 1 minigame vale para o lote inteiro (quantidade de 1 a 5).
  * Os materiais são gastos ao começar (sair no meio conta como erro).
O /criar continua existindo como "criação rápida" (sem bônus, sem minigame).

Como usar (no FINAL do main.py, depois do floresta_painel, antes do `if __name__ == "__main__":`):

    import oficina_painel
    oficina_painel.instalar(bot)

Sem argumento, o comando abre uma lista com as receitas que você consegue fazer agora.
"""
import random

import discord
from discord import app_commands

from profissoes_sistema import pegar_profissao_ativa, pegar_nivel
from crafting_sistema import (
    RECEITAS, receitas_da_profissao, receitas_do_jogador, calcular_chance, pode_craftar, consumir_materiais,
    finalizar_craft_jogo, qualidade_do_nome,
)
from atividades_painel import _EM_JOGO, _add_itens, _cartao, _publicar, _Btn, COR_OK, COR_FALHA

COR_FORJA = discord.Colour(0xE67E22)
COR_ALQ = discord.Colour(0x9B59B6)
MAX_QTD = 5

# ---------------- configuração dos dois minigames ----------------
# estado -> (textos possíveis, ação certa)
CONFIGS = {
    "forja": {
        "prof": "ferreiro", "titulo": "⚒️ Forja", "cor": COR_FORJA, "rotulo": "Ferreiros",
        "acoes": [("fole", "Soprar o fole", "🌬️", discord.ButtonStyle.primary),
                  ("martelo", "Martelar", "🔨", discord.ButtonStyle.success),
                  ("agua", "Resfriar", "💧", discord.ButtonStyle.secondary)],
        "estados": {
            "frio": (["O metal está cinza e frio. Não dá para moldar assim.",
                      "A peça perdeu o brilho. As brasas estão fracas."], "fole"),
            "quente": (["O metal brilha em laranja, macio e pronto para o golpe.",
                        "A peça está vermelho-viva e maleável. Hora de moldar!"], "martelo"),
            "demais": (["O metal está branco, quase derretendo! Vai estragar se continuar.",
                        "Faíscas voam por todo lado: a peça está quente demais."], "agua"),
        },
    },
    "cozinha": {
        "prof": "cozinheiro", "titulo": "🍲 Cozinha", "cor": discord.Colour(0xE74C3C), "rotulo": "Cozinheiros",
        "acoes": [("mexer", "Mexer", "🥄", discord.ButtonStyle.primary),
                  ("temperar", "Temperar", "🧂", discord.ButtonStyle.success),
                  ("baixar", "Baixar o fogo", "🔽", discord.ButtonStyle.secondary),
                  ("subir", "Aumentar o fogo", "🔥", discord.ButtonStyle.danger)],
        "estados": {
            "gruda": (["O fundo da panela está grudando. Alguém esqueceu de mexer!",
                       "A comida começa a formar uma crosta no fundo."], "mexer"),
            "inspido": (["Você prova e... está sem graça nenhuma.",
                         "O cheiro é fraco. Falta tempero."], "temperar"),
            "queimando": (["Fumaça preta sobe da panela! O fogo está alto demais.",
                           "Cheiro de queimado. Tire a panela do calor forte!"], "baixar"),
            "cru": (["A comida ainda está crua e a panela mal esquentou.",
                     "O fogo quase apagou. Nada está cozinhando."], "subir"),
        },
    },
    "joalheria": {
        "prof": "joalheiro", "titulo": "💍 Bancada de Joalheria", "cor": discord.Colour(0x1ABC9C), "rotulo": "Joalheiros",
        "acoes": [("cortar", "Cortar", "✂️", discord.ButtonStyle.primary),
                  ("polir", "Polir", "✨", discord.ButtonStyle.success),
                  ("resfriar", "Resfriar", "🧊", discord.ButtonStyle.secondary),
                  ("inspecionar", "Inspecionar", "🔍", discord.ButtonStyle.secondary)],
        "estados": {
            "facetas": (["A gema tem uma faceta torta que rouba o brilho.",
                         "O corte está irregular de um lado só."], "cortar"),
            "opaca": (["A superfície está fosca, sem o menor brilho.",
                       "Riscos finos cobrem a gema. Ela precisa de acabamento."], "polir"),
            "quente": (["O atrito esquentou a pedra: uma rachadura ameaça aparecer!",
                        "A gema está quente demais para continuar."], "resfriar"),
            "duvida": (["Há uma sombra escura dentro da gema. Onde está a falha?",
                        "Você não sabe de que lado cortar. Olhe com a lupa."], "inspecionar"),
        },
    },
    "herbario": {
        "prof": "herborista", "titulo": "🌿 Mesa de Ervas", "cor": discord.Colour(0x27AE60), "rotulo": "Herboristas",
        "acoes": [("macerar", "Macerar", "🌿", discord.ButtonStyle.success),
                  ("coar", "Coar", "🫗", discord.ButtonStyle.primary),
                  ("infundir", "Infundir", "⏳", discord.ButtonStyle.primary),
                  ("esfriar", "Esfriar", "🧊", discord.ButtonStyle.secondary)],
        "estados": {
            "grosso": (["A mistura está cheia de fibras grossas. Falta triturar as folhas.",
                        "Pedaços inteiros de erva boiam no líquido."], "macerar"),
            "turvo": (["O líquido está turvo, com resíduos de folhas por todo lado.",
                       "Sujeira de casca e talos deixa a infusão com gosto ruim."], "coar"),
            "fraco": (["O líquido mal tem cor. As ervas ainda não soltaram suas propriedades.",
                       "O cheiro é fraco: precisa de mais tempo."], "infundir"),
            "quente": (["A mistura está fervendo e o aroma das ervas está evaporando!",
                        "Quente demais: as propriedades se perdem."], "esfriar"),
        },
    },
    "escrita": {
        "prof": "escriba", "titulo": "✒️ Escrivaninha", "cor": discord.Colour(0x7F8C8D), "rotulo": "Escribas",
        "acoes": [("absorver", "Absorver a tinta", "📄", discord.ButtonStyle.primary),
                  ("firmar", "Firmar a mão", "✋", discord.ButtonStyle.success),
                  ("molhar", "Molhar a pena", "🖋️", discord.ButtonStyle.primary),
                  ("concentrar", "Concentrar-se", "🔮", discord.ButtonStyle.secondary)],
        "estados": {
            "borrao": (["Uma gota de tinta pinga e começa a borrar o texto!",
                        "A tinta está úmida demais e escorrendo pelas letras."], "absorver"),
            "torta": (["Suas letras saem tortas e tremidas. Falta firmeza.",
                       "A linha desce a cada palavra. A mão está cansada."], "firmar"),
            "falha": (["A pena arranha o papel sem deixar marca: a tinta acabou.",
                       "O traço sai cada vez mais fraco e falhado."], "molhar"),
            "runa": (["As runas brilham fraco e apagam. Falta foco mágico.",
                      "O símbolo que você desenhou não ativa. Respire e concentre-se."], "concentrar"),
        },
    },
    "alquimia": {
        "prof": "alquimista", "titulo": "⚗️ Caldeirão", "cor": COR_ALQ, "rotulo": "Alquimistas",
        "acoes": [("base", "Base", "🧂", discord.ButtonStyle.primary),
                  ("agua", "Água", "💧", discord.ButtonStyle.primary),
                  ("fogo", "Aquecer", "🔥", discord.ButtonStyle.danger),
                  ("essencia", "Essência", "✨", discord.ButtonStyle.success)],
        "estados": {
            "acida": (["A mistura borbulha e solta uma fumaça ácida que arde nos olhos.",
                       "O líquido está verde-limão e corrói a colher."], "base"),
            "instavel": (["Faíscas saltam do caldeirão. A mistura está instável!",
                          "O líquido vibra e ameaça transbordar."], "agua"),
            "inerte": (["A mistura está parada, fria e sem reação.",
                        "Nada acontece. O líquido está morno e sem vida."], "fogo"),
            "turva": (["O líquido está turvo e sem brilho. Falta algo que una tudo.",
                       "A mistura está enlameada, com os ingredientes separados."], "essencia"),
        },
    },
}


def _rodadas(nivel: int) -> int:
    return 3 + (1 if nivel >= 8 else 0)


def _tempo(nivel: int) -> int:
    return max(7, 12 - nivel // 3)


def _montar(tipo: str, n: int) -> list:
    estados = list(CONFIGS[tipo]["estados"].keys())
    out, ant = [], None
    for _ in range(n):
        opc = [e for e in estados if e != ant] or estados   # evita repetir o mesmo estado em seguida
        e = random.choice(opc)
        ant = e
        texto, certa = CONFIGS[tipo]["estados"][e]
        out.append({"texto": random.choice(texto), "certa": certa})
    return out


def _lista(feitos: dict) -> str:
    return ", ".join(f"{n}x {nome}" for nome, n in feitos.items())


class OficinaJogo:
    def __init__(self, interaction, canal, tipo, receita, qtd):
        self.i = interaction
        self.user = interaction.user
        self.canal = canal
        self.tipo, self.cfg = tipo, CONFIGS[tipo]
        self.receita, self.qtd = receita, qtd
        self.nivel = pegar_nivel(self.user, self.cfg["prof"])
        self.n = _rodadas(self.nivel)
        self.tempo = _tempo(self.nivel)
        self.rodadas = _montar(tipo, self.n)
        self.idx = 0
        self.acertos = 0
        self.log = ""
        self.fim = False

    async def agir(self, i, acao):
        """acao = chave do botão, ou None se o tempo da rodada acabou."""
        if self.fim:
            return
        if acao is not None and acao == self.rodadas[self.idx]["certa"]:
            self.acertos += 1
            self.log = "✅ Boa! Foi a decisão certa."
        else:
            self.log = "❌ Tempo esgotado!" if acao is None else "❌ Não era isso..."
        self.idx += 1
        if self.idx >= self.n:
            if i is not None:
                await i.response.defer()
            res = await self.finalizar()
        else:
            res = OficinaLayout(self)
        if i is not None:
            if i.response.is_done():
                await i.edit_original_response(view=res)
            else:
                await i.response.edit_message(view=res)
        else:
            try:
                await self.i.edit_original_response(view=res)
            except Exception as e:
                print(f"[OFICINA] Erro ao avançar por tempo: {e}")

    async def finalizar(self):
        self.fim = True
        _EM_JOGO.discard(self.user.id)
        perf = self.acertos / self.n
        r = finalizar_craft_jogo(self.user, self.receita, self.qtd, perf)
        titulo = self.cfg["titulo"]
        resumo = (f"🎯 **Desempenho:** {self.acertos}/{self.n} · chance de sucesso: {r['chance']}%")
        nome = self.receita["nome"]

        if not r["feitos"]:
            texto = (f"Tudo deu errado e **{nome}** não saiu como esperado. Os materiais se perderam.\n{resumo}\n"
                     f"✨ +{r['xp']} XP de profissão"
                     + (f"\n📈 Nível **{r['nivel']}**!" if r["upou"] else ""))
            return _cartao(f"# {titulo} · falhou!", texto, COR_FALHA)

        extra = "\n🍀 **Obra-prima!** Você ganhou uma unidade grátis." if r.get("gratis") else ""
        falhas = f"\n⚠️ {r['falhas']} falharam." if r["falhas"] else ""
        texto = (f"{self.user.display_name} criou **{_lista(r['feitos'])}**!{extra}{falhas}\n{resumo}\n"
                 f"✨ +{r['xp']} XP de profissão"
                 + (f"\n📈 Nível **{r['nivel']}**!" if r["upou"] else ""))
        melhor = any(qualidade_do_nome(n) in ("Superior", "Perfeita") for n in r["feitos"])
        if r.get("gratis") or melhor or perf >= 1.0:
            await _publicar(self.canal, f"# {titulo} · sucesso!", texto, COR_OK)
        return _cartao(f"# {titulo} · sucesso!", texto, COR_OK)


class OficinaLayout(discord.ui.LayoutView):
    def __init__(self, jogo: OficinaJogo):
        super().__init__(timeout=jogo.tempo)
        self.jogo = jogo
        self.rodada = jogo.idx
        r = jogo.rodadas[jogo.idx]
        c = discord.ui.Container(accent_colour=jogo.cfg["cor"])
        c.add_item(discord.ui.TextDisplay(
            f"# {jogo.cfg['titulo']} · {jogo.receita['nome']} x{jogo.qtd}\n"
            f"**Rodada {jogo.idx + 1}/{jogo.n}** · acertos {jogo.acertos} · {jogo.tempo}s\n\n"
            f"{r['texto']}" + (f"\n\n{jogo.log}" if jogo.log else "")))
        row = discord.ui.ActionRow()
        for chave, rot, em, est in jogo.cfg["acoes"]:
            row.add_item(_Btn(rot, em, est, lambda i, k=chave: self._clicou(i, k)))
        c.add_item(row)
        self.add_item(c)

    async def _clicou(self, i, k):
        self.stop()
        await self.jogo.agir(i, k)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.jogo.user.id:
            await interaction.response.send_message("Essa oficina não é sua.", ephemeral=True)
            return False
        return True

    async def on_timeout(self):
        if not self.jogo.fim and self.jogo.idx == self.rodada:
            await self.jogo.agir(None, None)


# ---------------- seletor de receita (quando o comando vem sem argumento) ----------------
class EscolhaLayout(discord.ui.LayoutView):
    def __init__(self, user, tipo, canal):
        super().__init__(timeout=180)
        self.user, self.tipo, self.canal = user, tipo, canal
        cfg = CONFIGS[tipo]
        nivel = pegar_nivel(user, cfg["prof"])
        prontas = [r for r in receitas_da_profissao(cfg["prof"], user.id)
                   if nivel >= r["nivel_min"] and pode_craftar(user, r, 1)[0]]
        c = discord.ui.Container(accent_colour=cfg["cor"])
        if not prontas:
            c.add_item(discord.ui.TextDisplay(
                f"# {cfg['titulo']}\nVocê não tem materiais para nenhuma receita disponível.\n"
                f"-# Veja `/criar` para conferir o que cada receita pede."))
        else:
            c.add_item(discord.ui.TextDisplay(
                f"# {cfg['titulo']}\nEscolha o que criar (1 unidade). Para fazer vários de uma vez, "
                f"use o comando com o campo **quantidade**.\n-# Mostrando receitas que você consegue fazer agora."))
            opcoes = [discord.SelectOption(
                label=r["nome"][:100], value=r["nome"][:100],
                description=f"Nível {r['nivel_min']} · chance {calcular_chance(user, r)}%")
                for r in prontas[:25]]
            sel = discord.ui.Select(placeholder="Escolha a receita...", options=opcoes)

            async def cb(i: discord.Interaction):
                rec = next((r for r in receitas_do_jogador(i.user.id) if r["nome"] == sel.values[0]
                            and r["profissao"] == cfg["prof"]), None)
                if rec is None:
                    return await i.response.send_message("Receita não encontrada.", ephemeral=True)
                await _iniciar(i, self.tipo, rec, 1, self.canal, editar=True)
            sel.callback = cb
            r = discord.ui.ActionRow()
            r.add_item(sel)
            c.add_item(r)
        self.add_item(c)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user.id:
            await interaction.response.send_message("Essa mesa não é sua.", ephemeral=True)
            return False
        return True


async def _validar(interaction, tipo) -> bool:
    cfg = CONFIGS[tipo]
    user = interaction.user
    if pegar_profissao_ativa(user) != cfg["prof"]:
        await interaction.response.send_message(
            f"❌ Apenas **{cfg['rotulo']}** podem usar este comando.\nUse `/profissao` para trocar.", ephemeral=True)
        return False
    if user.id in _EM_JOGO:
        await interaction.response.send_message("Você já está com um minigame aberto. Termine-o primeiro.", ephemeral=True)
        return False
    return True


async def _iniciar(interaction, tipo, receita, qtd, canal, editar=False):
    user = interaction.user
    if user.id in _EM_JOGO:
        return await interaction.response.send_message("Você já está com um minigame aberto.", ephemeral=True)
    if pegar_nivel(user, receita["profissao"]) < receita["nivel_min"]:
        return await interaction.response.send_message(
            f"Você precisa do nível {receita['nivel_min']} para **{receita['nome']}**.", ephemeral=True)
    ok, motivo = pode_craftar(user, receita, qtd)
    if not ok:
        return await interaction.response.send_message(f"❌ {motivo}.", ephemeral=True)
    if not consumir_materiais(user, receita, qtd):
        return await interaction.response.send_message("❌ Materiais insuficientes (o inventário mudou).", ephemeral=True)

    _EM_JOGO.add(user.id)
    try:
        jogo = OficinaJogo(interaction, canal, tipo, receita, qtd)
        view = OficinaLayout(jogo)
        if editar:
            await interaction.response.edit_message(view=view)
        else:
            await interaction.response.send_message(view=view, ephemeral=True)
    except Exception as e:
        # não deu para abrir o jogo: devolve os materiais
        _EM_JOGO.discard(user.id)
        _add_itens(user.id, [m for m, q in receita["materiais"].items() for _ in range(q * qtd)])
        print(f"[OFICINA] Erro ao iniciar (materiais devolvidos): {e}")


# ============================================================
# INSTALAÇÃO
# ============================================================
def instalar(bot):
    def registrar(nome, tipo, descricao, emoji, rotulo):
        bot.tree.remove_command(nome)
        prof = CONFIGS[tipo]["prof"]

        async def completar(interaction: discord.Interaction, atual: str):
            nivel = pegar_nivel(interaction.user, prof)
            nomes = [r["nome"] for r in receitas_da_profissao(prof, interaction.user.id) if nivel >= r["nivel_min"]]
            return [app_commands.Choice(name=n, value=n) for n in nomes if atual.lower() in n.lower()][:25]

        @bot.tree.command(name=nome, description=descricao)
        @app_commands.describe(receita="O que criar (deixe vazio para escolher numa lista)",
                               quantidade=f"Quantas unidades (1 a {MAX_QTD}); um minigame vale para todas")
        @app_commands.autocomplete(receita=completar)
        async def comando(interaction: discord.Interaction, receita: str = None,
                          quantidade: app_commands.Range[int, 1, MAX_QTD] = 1):
            if not await _validar(interaction, tipo):
                return
            if not receita:
                return await interaction.response.send_message(
                    view=EscolhaLayout(interaction.user, tipo, interaction.channel), ephemeral=True)
            rec = next((r for r in receitas_da_profissao(prof, interaction.user.id) if r["nome"].lower() == receita.lower()), None)
            if rec is None:
                return await interaction.response.send_message("Receita não encontrada.", ephemeral=True)
            await _iniciar(interaction, tipo, rec, quantidade, interaction.channel)

        try:
            import painel_jogador
            painel_jogador.registrar("atividades", rotulo, emoji, comando=nome, linha=1)
        except Exception as e:
            print(f"[OFICINA] Não indexei /{nome} no /painel: {e}")

    registrar("forjar", "forja", "Forje itens num minigame (Ferreiro).", "⚒️", "Forjar")
    registrar("cozinhar", "cozinha", "Cozinhe pratos que curam num minigame (Cozinheiro).", "🍲", "Cozinhar")
    registrar("lapidar", "joalheria", "Crie joias numa bancada de joalheria (Joalheiro).", "💍", "Lapidar")
    registrar("misturar", "herbario", "Prepare chás, unguentos e tinturas num minigame (Herborista).", "🌿", "Misturar")
    registrar("escrever", "escrita", "Escreva pergaminhos, tintas e mapas num minigame (Escriba).", "✒️", "Escrever")
    registrar("preparar", "alquimia", "Prepare poções e componentes num minigame (Alquimista).", "⚗️", "Preparar")
