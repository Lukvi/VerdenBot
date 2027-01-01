# profissao_painel.py
"""
Novos /profissao e /criar (painéis privados).

  /profissao        -> cartão da sua profissão (nível, barra de XP, bônus, ferramenta), botão para
                       trabalhar, e troca de profissão com confirmação (os níveis são mantidos)
  /criar [nome]     -> mesa de criação: categorias, receitas com ✅/❌/🔒, materiais com o que você tem,
                       quantidade (até 20), chance de sucesso e confirmação

Como usar (no FINAL do main.py, junto com os outros painéis, antes do `if __name__ == "__main__":`):

    import profissao_painel
    profissao_painel.instalar(bot)

Precisa dos arquivos novos `profissoes_sistema.py` e `crafting_sistema.py` (substituem os antigos).
"""
import math

import discord
from discord import app_commands

from database import pegar_colecao_inventarios
from profissoes_sistema import (
    PROFISSOES, NIVEL_MAX, pegar_profissao_ativa, pegar_nivel, pegar_progresso,
    niveis_do_usuario, trocar_profissao, bonus_profissao, tem_ferramenta,
)
from crafting_sistema import (
    RECEITAS, MAX_LOTE, receitas_da_profissao, receitas_do_jogador, contagem_inventario, calcular_chance,
    executar_craft_lote, maximo_craftavel, CATEGORIAS_COM_QUALIDADE,
)

COR = discord.Colour(0xD35400)
POR_PAGINA = 25

# profissão -> (comando, rótulo do botão, emoji, descrição curta)
ATIVIDADES = {
    "pescador": ("pescar", "Pescar", "🎣", "Jogue a linha nos canais de pesca. Precisa de uma **Vara de Pescar**."),
    "minerador": ("minerar", "Minerar", "⛏️", "Entre nas minas e extraia minérios. Precisa de uma **Picareta**."),
    "ferreiro": ("forjar", "Forjar", "⚒️", "Forje picaretas, armas e materiais num minigame (bônus de chance e qualidade). `/criar` faz a criação rápida, sem bônus."),
    "alquimista": ("preparar", "Preparar", "⚗️", "Prepare poções e componentes no caldeirão (bônus de chance e qualidade). `/criar` faz a criação rápida, sem bônus."),
    "cozinheiro": ("cozinhar", "Cozinhar", "🍲", "Prepare pratos que curam HP, com carne, peixes, ervas e farinha. Bônus de chance e qualidade no minigame."),
    "joalheiro": ("lapidar", "Lapidar", "💍", "Transforme metais e gemas em joias valiosas. Qualidade melhor vale mais."),
    "herborista": ("colher", "Colher", "🌿", "Colha ervas e plantas raras nos canais de **Floresta** (precisa de um **Cesto de Colheita**). Depois prepare chás e unguentos com `/misturar`."),
    "escriba": ("escrever", "Escrever", "✒️", "Escreva papéis, tintas, mapas e pergaminhos de cura na escrivaninha. Bônus de chance e qualidade no minigame."),
    "lenhador": ("cortar", "Cortar", "🪓", "Derrube árvores nos canais de **Floresta**. Precisa de um **Machado de Lenhador**."),
    "cacador": ("cacar", "Caçar", "🏹", "Rastreie e cace nos canais de **Floresta**. Precisa de um **Arco de Caça**."),
}

FERRAMENTA_TXT = {"pescador": "Vara de Pescar", "minerador": "Picareta", "lenhador": "Machado de Lenhador", "cacador": "Arco de Caça", "herborista": "Cesto de Colheita"}


# ------------------------------------------------------------
# UTILIDADES
# ------------------------------------------------------------
def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


def _barra(atual, total, t=16):
    p = 100 if total <= 0 else int(max(0, min(100, atual / total * 100)))
    cheio = int(p / 100 * t)
    return "▰" * cheio + "▱" * (t - cheio)


def _inv(user) -> list:
    try:
        doc = pegar_colecao_inventarios().find_one({"discord_id": user.id})
        return list(doc.get("itens", [])) if doc else []
    except Exception as e:
        print(f"[PROFISSAO] Erro ao ler inventário: {e}")
        return []


async def _chamar(i: discord.Interaction, cmd: str, *args):
    c = i.client.tree.get_command(cmd)
    if c is None:
        return await i.response.send_message(f"⚠️ `/{cmd}` não está instalado.", ephemeral=True)
    await c.callback(i, *args)


class _Btn(discord.ui.Button):
    def __init__(self, label, emoji, estilo, fn, desligado=False):
        super().__init__(label=label, emoji=emoji, style=estilo, disabled=desligado)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction)
        except Exception as e:
            print(f"[PROFISSAO] Erro no botão: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


class _Sel(discord.ui.Select):
    def __init__(self, placeholder, opcoes, fn):
        super().__init__(placeholder=placeholder, options=opcoes)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction, self.values[0])
        except Exception as e:
            print(f"[PROFISSAO] Erro no menu: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


# ============================================================
# /profissao
# ============================================================
class ProfissaoLayout(discord.ui.LayoutView):
    def __init__(self, user, sel=None, confirmar=False, aviso=""):
        super().__init__(timeout=600)
        self.user = user
        self.user_id = user.id
        self.sel = sel if sel in PROFISSOES else None
        B = discord.ButtonStyle

        ativa = pegar_profissao_ativa(user)
        niveis = niveis_do_usuario(user)
        inv = _inv(user)

        c = discord.ui.Container(accent_colour=COR)
        c.add_item(discord.ui.TextDisplay("# 🧰 Profissão"))
        c.add_item(_sep())
        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))
            c.add_item(_sep())

        # ---------- cartão da profissão atual ----------
        if ativa:
            nivel, xp, precisa = pegar_progresso(user, ativa)
            b = bonus_profissao(user, ativa)
            if nivel >= NIVEL_MAX:
                barra = f"`{_barra(1, 1)}` **nível máximo!**"
            else:
                barra = f"`{_barra(xp, precisa)}` {xp}/{precisa} XP"
            ferr = ""
            if ativa in FERRAMENTA_TXT:
                achou = tem_ferramenta(inv, ativa)
                ferr = (f"\n🧰 **Ferramenta:** ✅ {achou}" if achou
                        else f"\n🧰 **Ferramenta:** ❌ você precisa de uma {FERRAMENTA_TXT[ativa]}")
            ativ = ATIVIDADES.get(ativa, (None, None, None, ""))
            try:
                import encomendas_painel
                resumo_enc = encomendas_painel.resumo(user, ativa)
            except Exception:
                resumo_enc = ""
            c.add_item(discord.ui.TextDisplay(
                f"## {PROFISSOES.get(ativa, ativa)}\n**Nível {nivel}/{NIVEL_MAX}**\n{barra}\n"
                f"🎯 Sucesso base {b['sucesso']}% · ✨ Qualidade +{b['qualidade']} · 🎁 Extra +{b['extra']}"
                f"{ferr}\n\n{ativ[3]}" + (f"\n\n{resumo_enc}" if resumo_enc else "")))
            cmd, rotulo, emoji, _ = ativ
            r = discord.ui.ActionRow()
            if cmd:
                r.add_item(_Btn(rotulo, emoji, B.success, lambda i, k=cmd: _chamar(i, k)))
            else:
                r.add_item(_Btn("Em breve", "⏳", B.secondary, lambda i: i.response.defer(), desligado=True))
            if resumo_enc:
                r.add_item(_Btn("Encomendas", "📦", B.primary, lambda i: _chamar(i, "encomendas")))
            c.add_item(r)
        else:
            c.add_item(discord.ui.TextDisplay(
                "## Você ainda não escolheu uma profissão\nEscolha uma abaixo para começar a trabalhar."))

        c.add_item(_sep())

        # ---------- todas as profissões ----------
        linhas = []
        for k, nome in PROFISSOES.items():
            n = niveis.get(k)
            marca = " ← atual" if k == ativa else ""
            linhas.append(f"{nome} — " + (f"nível {n}" if n else "nunca exercida") + marca)
        c.add_item(discord.ui.TextDisplay("### 🔄 Trocar de profissão\n" + "\n".join(linhas) +
                                          "\n-# Seus níveis ficam guardados: ao voltar, você continua de onde parou."))

        opcoes = [discord.SelectOption(
            label=nome.split(" ", 1)[1], value=k, emoji=nome.split(" ", 1)[0],
            description=(f"Nível {niveis[k]}" if k in niveis else "Nunca exercida")[:100],
            default=(k == self.sel)) for k, nome in PROFISSOES.items()]
        r = discord.ui.ActionRow()
        r.add_item(_Sel("Escolha uma profissão...", opcoes, lambda i, v: self._escolher(i, v)))
        c.add_item(r)

        if self.sel:
            if self.sel == ativa:
                c.add_item(discord.ui.TextDisplay(f"ℹ️ Você já é **{PROFISSOES.get(ativa, ativa)}**."))
            elif confirmar:
                n = niveis.get(self.sel)
                c.add_item(discord.ui.TextDisplay(
                    f"⚠️ **Trocar para {PROFISSOES[self.sel]}?**\n"
                    + (f"Você volta ao **nível {n}**." if n else "Você começa no **nível 1**.")))
                r = discord.ui.ActionRow()
                r.add_item(_Btn("Confirmar troca", "✅", B.success, self._trocar))
                r.add_item(_Btn("Cancelar", "✖️", B.secondary, lambda i: self._ir(i, sel=None)))
                c.add_item(r)
            else:
                r = discord.ui.ActionRow()
                r.add_item(_Btn(f"Tornar-se {PROFISSOES[self.sel].split(' ', 1)[1]}", "🔄", B.primary,
                                lambda i: self._ir(i, confirmar=True)))
                c.add_item(r)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
        self.add_item(c)

    async def _ir(self, i: discord.Interaction, **mud):
        est = dict(sel=self.sel)
        est.update(mud)
        await i.response.edit_message(view=ProfissaoLayout(i.user, **est))

    async def _escolher(self, i: discord.Interaction, valor: str):
        await self._ir(i, sel=valor)

    async def _trocar(self, i: discord.Interaction):
        if not self.sel or not trocar_profissao(i.user, self.sel):
            return await self._ir(i, aviso="❌ Não consegui trocar de profissão.", sel=None)
        nivel = pegar_nivel(i.user, self.sel)
        await self._ir(i, aviso=f"🔄 Agora você é **{PROFISSOES[self.sel]}** (nível {nivel}).", sel=None)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esse painel não é seu. Use `/profissao`.", ephemeral=True)
            return False
        return True


# ============================================================
# /criar
# ============================================================
class CriarLayout(discord.ui.LayoutView):
    def __init__(self, user, cat=None, sel=None, qtd=1, pag=0, confirmar=False, aviso=""):
        super().__init__(timeout=600)
        self.user = user
        self.user_id = user.id
        B = discord.ButtonStyle

        prof = pegar_profissao_ativa(user)
        receitas = receitas_da_profissao(prof, user.id) if prof else []
        nivel = pegar_nivel(user, prof) if prof else 0

        c = discord.ui.Container(accent_colour=COR)
        c.add_item(discord.ui.TextDisplay(
            "# 🛠️ Mesa de Criação" + (f"\n-# {PROFISSOES[prof]} · nível {nivel}" if prof else "")))
        c.add_item(_sep())
        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))
            c.add_item(_sep())

        if not prof:
            c.add_item(discord.ui.TextDisplay("Você não tem uma profissão ativa. Use `/profissao` para escolher."))
            self.add_item(c)
            return
        if not receitas:
            c.add_item(discord.ui.TextDisplay(
                f"**{PROFISSOES[prof]}** ainda não tem receitas liberadas. Elas chegam nas próximas atualizações!"))
            self.add_item(c)
            return

        cont = contagem_inventario(user)
        cats = sorted({r["categoria"] for r in receitas})
        self.cat = cat if cat in cats else cats[0]
        doc_cat = [r for r in receitas if r["categoria"] == self.cat]
        doc_cat.sort(key=lambda r: (r["nivel_min"], r["nome"]))
        por_nome = {r["nome"]: r for r in doc_cat}
        self.sel = sel if sel in por_nome else None
        self.pag = max(0, pag)

        def estado(r):
            if nivel < r["nivel_min"]:
                return "🔒"
            if any(cont[m] < q for m, q in r["materiais"].items()):
                return "❌"
            return "✅"

        # ---------- categorias ----------
        for n in range(0, len(cats), 5):
            row = discord.ui.ActionRow()
            for k in cats[n:n + 5]:
                row.add_item(_Btn(k, None, B.primary if k == self.cat else B.secondary,
                                  lambda i, k=k: self._ir(i, cat=k, sel=None, qtd=1, pag=0)))
            c.add_item(row)

        # ---------- lista + menu ----------
        total_pag = max(1, math.ceil(len(doc_cat) / POR_PAGINA))
        self.pag = min(self.pag, total_pag - 1)
        pagina = doc_cat[self.pag * POR_PAGINA:(self.pag + 1) * POR_PAGINA]
        linhas = [f"{estado(r)} **{r['nome']}** — nível {r['nivel_min']}" for r in pagina]
        c.add_item(discord.ui.TextDisplay(
            "\n".join(linhas) + "\n-# ✅ pode criar · ❌ faltam materiais · 🔒 nível insuficiente"))
        c.add_item(_sep())

        opcoes = [discord.SelectOption(label=r["nome"][:100], value=r["nome"], default=(r["nome"] == self.sel),
                                       description=f"Nível {r['nivel_min']} · chance {calcular_chance(user, r)}%")
                  for r in pagina]
        r_ = discord.ui.ActionRow()
        r_.add_item(_Sel("Escolha uma receita...", opcoes, lambda i, v: self._ir(i, sel=v, qtd=1)))
        c.add_item(r_)

        if total_pag > 1:
            row = discord.ui.ActionRow()
            row.add_item(_Btn("Anterior", "◀️", B.secondary, lambda i: self._ir(i, pag=self.pag - 1), self.pag <= 0))
            row.add_item(_Btn(f"{self.pag + 1}/{total_pag}", None, B.secondary, lambda i: self._ir(i), True))
            row.add_item(_Btn("Próxima", "▶️", B.secondary, lambda i: self._ir(i, pag=self.pag + 1),
                              self.pag >= total_pag - 1))
            c.add_item(row)

        if not self.sel:
            c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
            self.add_item(c)
            return

        # ---------- ficha da receita ----------
        r = por_nome[self.sel]
        maximo = max(1, maximo_craftavel(user, r))
        liberada = nivel >= r["nivel_min"]
        self.qtd = max(1, min(int(qtd or 1), maximo))
        pode = liberada and maximo_craftavel(user, r) >= self.qtd
        chance = calcular_chance(user, r)

        mats = []
        for m, q in r["materiais"].items():
            tem = cont[m]
            need = q * self.qtd
            mats.append(f"{'✅' if tem >= need else '❌'} {m} ×{need} (você tem {tem})")
        qual = " · pode sair com qualidade" if r["categoria"] in CATEGORIAS_COM_QUALIDADE else ""
        c.add_item(_sep())
        c.add_item(discord.ui.TextDisplay(
            f"## {r['nome']}\n{r['categoria']} · nível mínimo {r['nivel_min']} (o seu: {nivel}){qual}\n"
            f"🎯 **Chance de sucesso:** {chance}%\n"
            f"🔢 **Quantidade:** {self.qtd}\n\n**Materiais**\n" + "\n".join(mats)
            + ("\n\n🔒 Você ainda não tem o nível necessário." if not liberada else "")
            + "\n-# Se a criação falhar, os materiais daquela tentativa são perdidos."))

        if confirmar and pode:
            c.add_item(discord.ui.TextDisplay(f"⚠️ **Confirmar?** Criar **{self.qtd}x {r['nome']}**."))
            row = discord.ui.ActionRow()
            row.add_item(_Btn("Confirmar criação", "✅", B.success, self._criar))
            row.add_item(_Btn("Cancelar", "✖️", B.secondary, lambda i: self._ir(i)))
            c.add_item(row)
        else:
            row = discord.ui.ActionRow()
            row.add_item(_Btn("-1", None, B.secondary, lambda i: self._ir(i, qtd=self.qtd - 1), self.qtd <= 1))
            row.add_item(_Btn("+1", None, B.secondary, lambda i: self._ir(i, qtd=self.qtd + 1), self.qtd >= maximo))
            row.add_item(_Btn("+5", None, B.secondary, lambda i: self._ir(i, qtd=min(maximo, self.qtd + 5)),
                              self.qtd >= maximo))
            row.add_item(_Btn("Máx", None, B.secondary, lambda i: self._ir(i, qtd=maximo),
                              maximo <= 1 or self.qtd == maximo))
            c.add_item(row)
            row = discord.ui.ActionRow()
            row.add_item(_Btn("Criar", "🛠️", B.success, lambda i: self._ir(i, confirmar=True), not pode))
            c.add_item(row)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
        self.add_item(c)

    async def _ir(self, i: discord.Interaction, **mud):
        est = dict(cat=getattr(self, "cat", None), sel=getattr(self, "sel", None),
                   qtd=getattr(self, "qtd", 1), pag=getattr(self, "pag", 0))
        est.update(mud)
        await i.response.edit_message(view=CriarLayout(i.user, **est))

    async def _criar(self, i: discord.Interaction):
        r = next((x for x in receitas_do_jogador(i.user.id) if x["nome"] == self.sel), None)
        if not r:
            return await self._ir(i, aviso="❌ Receita não encontrada.", confirmar=False)
        res = executar_craft_lote(i.user, r, self.qtd)
        if "erro" in res:
            return await self._ir(i, aviso=f"❌ Não foi possível criar: {res['erro']}.", confirmar=False)

        partes = []
        if res["feitos"]:
            feitos = ", ".join(f"{n}x {nome}" for nome, n in res["feitos"].items())
            partes.append(f"✅ **Criado:** {feitos}")
        if res["falhas"]:
            partes.append(f"❌ **{res['falhas']} falha(s)** — materiais perdidos")
        partes.append(f"✨ +{res['xp']} XP de profissão")
        if res["upou"]:
            partes.append(f"📈 **Subiu para o nível {res['nivel']}!**")
        await self._ir(i, aviso="\n".join(partes), qtd=1, confirmar=False)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esse painel não é seu. Use `/criar`.", ephemeral=True)
            return False
        return True


# ------------------------------------------------------------
# INSTALAÇÃO
# ------------------------------------------------------------
def instalar(bot):
    for nome in ("profissao", "criar"):
        bot.tree.remove_command(nome)

    @bot.tree.command(name="profissao", description="Veja ou troque sua profissão.")
    async def profissao(interaction: discord.Interaction):
        await interaction.response.send_message(view=ProfissaoLayout(interaction.user), ephemeral=True)

    @bot.tree.command(name="criar", description="Criar itens através da sua profissão.")
    @app_commands.describe(nome="Opcional: receita que você quer criar")
    async def criar(interaction: discord.Interaction, nome: str = None):
        user = interaction.user
        prof = pegar_profissao_ativa(user)
        cat = sel = None
        if nome and prof:
            alvo = nome.strip().lower()
            rs = receitas_da_profissao(prof, user.id)
            r = next((x for x in rs if x["nome"].lower() == alvo), None) or \
                next((x for x in rs if alvo in x["nome"].lower()), None)
            if r:
                cat, sel = r["categoria"], r["nome"]
        await interaction.response.send_message(view=CriarLayout(user, cat=cat, sel=sel), ephemeral=True)

    @criar.autocomplete("nome")
    async def _ac_criar(interaction: discord.Interaction, atual: str):
        prof = pegar_profissao_ativa(interaction.user)
        a = (atual or "").lower()
        return [app_commands.Choice(name=r["nome"][:100], value=r["nome"][:100])
                for r in receitas_da_profissao(prof, interaction.user.id) if a in r["nome"].lower()][:25] if prof else []

    # indexa no /painel (se o painel novo estiver instalado)
    try:
        import painel_jogador
        painel_jogador.registrar("perfil", "Profissão", "🧰", comando="profissao", linha=0)
        painel_jogador.registrar("atividades", "Criar", "🛠️", comando="criar", linha=0)
    except Exception as e:
        print(f"[PROFISSAO] Não indexei no /painel: {e}")
