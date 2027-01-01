# loja_painel.py
"""
Novo /loja (painel único, privado: Comprar · Inventário · Vender).

Substitui: /loja, /comprar, /vender e /inventario.
Os 4 nomes continuam existindo, mas todos abrem este painel.
(/venderitem, que vende para outro jogador, NÃO é alterado.)

Como usar (no FINAL do main.py, junto com o grimorio_painel,
antes do `if __name__ == "__main__":`):

    import loja_painel
    loja_painel.instalar(bot)

Catálogo da loja = as mesmas listas que o /loja antigo mostrava
(itens, vestes, cura, bebidas, picaretas). O preço real vem do banco
(coleção "itens"), igual ao /comprar antigo.
"""
import math
import re
from collections import Counter
from types import SimpleNamespace

import discord
from discord import app_commands

from database import (
    bancodedados,
    checar_saldo,
    alterar_saldo,
    pegar_colecao_inventarios,
)
from setup_itens import (
    itens_comuns,
    vestes_comuns,
    itens_cura,
    bebidas_alcoólicas,
    PICARETAS,
)

# ------------------------------------------------------------
# CONFIGURAÇÃO
# ------------------------------------------------------------
DONO_LOJA_ID = 1388935031942287380   # quem recebe o dinheiro das compras
COR = discord.Colour(0xC9A227)
MAX_QTD = 99
POR_PAGINA_SELECT = 25
POR_PAGINA_INV = 6

ABAS = [
    ("comprar", "Comprar", "🛒"),
    ("inv", "Inventário", "🎒"),
    ("vender", "Vender", "💰"),
]

try:
    from setup_profissoes import FERRAMENTAS_PROFISSAO as _FERR_PROF, INGREDIENTES_BASICOS as _INGR
    _FERR_PROF = list(_FERR_PROF) + list(_INGR)
except Exception:
    _FERR_PROF = []
try:
    from setup_itens import ITENS_CRAFT as _CRAFT_BASE
except Exception:
    _CRAFT_BASE = []

import loja_categorias as _LC


def prateleira():
    """Tudo o que se compra pronto (não precisa ser achado), sem repetir nomes."""
    vistos, out = set(), []
    for lst in (itens_comuns, vestes_comuns, itens_cura, bebidas_alcoólicas, PICARETAS, _FERR_PROF, _CRAFT_BASE):
        for it in lst:
            if it.get("nome") and it["nome"] not in vistos:
                vistos.add(it["nome"])
                out.append(it)
    return out


def _agrupar():
    grupos = {k: [] for k, _, _ in _LC.CATEGORIAS}
    for it in prateleira():
        k = _LC.chave(it["nome"], it.get("descricao", "")) or "utilitarios"
        grupos[k].append(it)
    return {k: v for k, v in grupos.items() if v}


_LISTAS = _agrupar()
CATS = [(k, n, e) for k, n, e in _LC.CATEGORIAS if k in _LISTAS]
_CAT_PADRAO = CATS[0][0] if CATS else "armas"


_SUFIXO_Q = re.compile(r"\s\((Boa|Superior|Perfeita)\)$")


# ------------------------------------------------------------
# DADOS
# ------------------------------------------------------------
def _fmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


def _nomes_catalogo() -> list:
    vistos, nomes = set(), []
    for lista in _LISTAS.values():
        for it in lista:
            if it["nome"] not in vistos:
                vistos.add(it["nome"])
                nomes.append(it["nome"])
    return nomes


def _dados_itens(nomes) -> dict:
    """{nome: {descricao, preco}} lido do banco em UMA consulta (peixes como reserva)."""
    nomes = list(set(nomes))
    out = {}
    if not nomes:
        return out
    try:
        for d in bancodedados["itens"].find({"nome": {"$in": nomes}}):
            out[d["nome"]] = {"descricao": d.get("descricao", ""), "preco": int(d.get("preco") or 0)}
        faltam = [n for n in nomes if n not in out]
        if faltam:
            for d in bancodedados["peixes"].find({"nome": {"$in": faltam}}):
                out[d["nome"]] = {
                    "descricao": d.get("descricao", ""),
                    "preco": int(d.get("preco") or d.get("preco_medio_monter") or 0),
                }
        # itens criados com qualidade ("Espada Longa (Boa)") usam o preço do item base, com bônus
        faltam = [n for n in nomes if n not in out]
        if faltam:
            bases = {n: _SUFIXO_Q.sub("", n) for n in faltam if _SUFIXO_Q.search(n)}
            if bases:
                dados_base = {}
                for d in bancodedados["itens"].find({"nome": {"$in": list(set(bases.values()))}}):
                    dados_base[d["nome"]] = d
                for n, b in bases.items():
                    if b in dados_base:
                        q = _SUFIXO_Q.search(n).group(1)
                        mult = {"Boa": 1.2, "Superior": 1.5, "Perfeita": 2.0}.get(q, 1.0)
                        out[n] = {"descricao": dados_base[b].get("descricao", ""),
                                  "preco": int(int(dados_base[b].get("preco") or 0) * mult)}
    except Exception as e:
        print(f"[LOJA] Erro ao ler itens: {e}")
    return out


def _catalogo() -> dict:
    """{categoria: [ {nome, descricao, preco} ]} com preço/descrição do banco quando existir."""
    todos = [it["nome"] for lista in _LISTAS.values() for it in lista]
    db = _dados_itens(todos)
    cat = {}
    for chave, lista in _LISTAS.items():
        itens = []
        for it in lista:
            d = db.get(it["nome"], {})
            preco = d.get("preco") if d.get("preco") else it.get("preco", 0)
            itens.append({
                "nome": it["nome"],
                "descricao": d.get("descricao") or it.get("descricao", ""),
                "preco": int(preco or 0),
            })
        cat[chave] = itens
    return cat


# Munição vendida em pacotes: 1 compra = 20 unidades no inventário (contadas uma a uma). Não se revende (evita lucro).
PACOTES = {"Flechas": 20, "Virotes": 20, "Balas": 20}


def _inv(user) -> list:
    try:
        doc = pegar_colecao_inventarios().find_one({"discord_id": user.id})
        return list(doc.get("itens", [])) if doc else []
    except Exception as e:
        print(f"[LOJA] Erro ao ler inventário: {e}")
        return []


def _add_n(user, nome: str, n: int):
    pegar_colecao_inventarios().update_one(
        {"discord_id": user.id},
        {"$push": {"itens": {"$each": [nome] * n}}},
        upsert=True,
    )


def _cabe(uid, nomes):
    try:
        import inventario_guarda as G
        from database import bancodedados as _bd
        return G.cabe(_bd, uid, nomes)
    except Exception:
        return True, ""


def _slots_txt(uid) -> str:
    try:
        import inventario_guarda as G
        from database import bancodedados as _bd
        r = G.resumo(_bd, uid)
        t = f"🎒 Mochila: **{r['usados']}/{r['max']}** slots (itens iguais empilham)"
        if r["excedente"]:
            t += f"\n⚠️ **{len(r['excedente'])} item(ns) na sacola de excedentes** — libere espaço para eles entrarem."
        return t
    except Exception:
        return ""


def _remover_n(user, nome: str, n: int) -> bool:
    """Remove exatamente n cópias (o antigo remover_item_inventario apagava TODAS)."""
    col = pegar_colecao_inventarios()
    for _ in range(3):
        doc = col.find_one({"discord_id": user.id})
        itens = list(doc.get("itens", [])) if doc else []
        if itens.count(nome) < n:
            return False
        novo, resta = [], n
        for x in itens:
            if x == nome and resta > 0:
                resta -= 1
                continue
            novo.append(x)
        # só grava se o inventário não mudou nesse meio tempo
        res = col.update_one({"discord_id": user.id, "itens": itens}, {"$set": {"itens": novo}})
        if res.modified_count == 1:
            return True
    return False


def _cortar(txt: str, n: int) -> str:
    txt = (txt or "").strip().replace("\n", " ")
    return txt if len(txt) <= n else txt[: n - 1] + "…"


async def _publicar(i: discord.Interaction, titulo: str, sub: str, texto: str):
    """Posta um cartão público no canal (sem botões)."""
    await i.response.defer(ephemeral=True)
    c = discord.ui.Container(accent_colour=COR)
    c.add_item(discord.ui.TextDisplay(f"## {titulo}\n-# {sub}"))
    c.add_item(_sep())
    c.add_item(discord.ui.TextDisplay(texto[:3500]))
    v = discord.ui.LayoutView(timeout=None)
    v.add_item(c)
    await i.channel.send(view=v, allowed_mentions=discord.AllowedMentions.none())
    await i.followup.send("✅ Publicado no canal.", ephemeral=True)


# ------------------------------------------------------------
# COMPONENTES
# ------------------------------------------------------------
class _Btn(discord.ui.Button):
    def __init__(self, label, emoji, estilo, fn, desligado=False):
        super().__init__(label=label, emoji=emoji, style=estilo, disabled=desligado)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction)
        except Exception as e:
            print(f"[LOJA] Erro no botão: {e}")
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
            print(f"[LOJA] Erro no menu: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


# ------------------------------------------------------------
# PAINEL
# ------------------------------------------------------------
class LojaLayout(discord.ui.LayoutView):
    def __init__(self, user, aba="comprar", cat=None, sel=None, qtd=1, pag=0,
                 confirmar=False, aviso="", alvo=None):
        super().__init__(timeout=600)
        self.user_id = user.id
        self.user = user
        self.aba = aba
        self.cat = cat if cat in _LISTAS else _CAT_PADRAO
        self.sel = sel
        self.qtd = max(1, min(MAX_QTD, int(qtd or 1)))
        self.pag = max(0, pag)
        self.alvo = alvo  # só preenchido ao ver o inventário de OUTRA pessoa

        B = discord.ButtonStyle
        c = discord.ui.Container(accent_colour=COR)

        # ---------- inventário de outra pessoa (somente leitura) ----------
        if alvo is not None:
            self.aba = "inv"
            inv = _inv(alvo)
            c.add_item(discord.ui.TextDisplay(
                f"# 🎒 Inventário de {alvo.display_name}\n-# {len(inv)} itens"))
            c.add_item(_sep())
            self._montar_inv(c, alvo, inv, proprio=False)
            c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
            self.add_item(c)
            return

        saldo = checar_saldo(user)
        inv = _inv(user)

        c.add_item(discord.ui.TextDisplay(
            f"# 🛒 Mercado\n-# 💰 Saldo: **{_fmt(saldo)}** Mønters · 🎒 {len(inv)} itens no inventário"))

        nav = discord.ui.ActionRow()
        for chave, nome, emoji in ABAS:
            nav.add_item(_Btn(nome, emoji, B.primary if chave == self.aba else B.secondary,
                              lambda i, k=chave: self._ir(i, aba=k, sel=None, qtd=1, pag=0)))
        c.add_item(nav)
        c.add_item(_sep())

        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))
            c.add_item(_sep())

        if self.aba == "comprar":
            self._montar_comprar(c, saldo, confirmar)
        elif self.aba == "vender":
            self._montar_vender(c, inv, confirmar)
        else:
            self._montar_inv(c, user, inv, proprio=True)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
        self.add_item(c)

    # ---------- navegação ----------
    def _estado(self) -> dict:
        return dict(aba=self.aba, cat=self.cat, sel=self.sel, qtd=self.qtd, pag=self.pag, alvo=self.alvo)

    async def _ir(self, i: discord.Interaction, **mudancas):
        est = self._estado()
        est.update(mudancas)
        await i.response.edit_message(view=LojaLayout(i.user, **est))

    def _linha_paginas(self, c, total_pag):
        if total_pag <= 1:
            return
        row = discord.ui.ActionRow()
        row.add_item(_Btn("Anterior", "◀️", discord.ButtonStyle.secondary,
                          lambda i: self._ir(i, pag=self.pag - 1), desligado=(self.pag <= 0)))
        row.add_item(_Btn(f"{self.pag + 1}/{total_pag}", None, discord.ButtonStyle.secondary,
                          lambda i: self._ir(i), desligado=True))
        row.add_item(_Btn("Próxima", "▶️", discord.ButtonStyle.secondary,
                          lambda i: self._ir(i, pag=self.pag + 1), desligado=(self.pag >= total_pag - 1)))
        c.add_item(row)

    def _linha_qtd(self, c, maximo, rotulo_max):
        B = discord.ButtonStyle
        row = discord.ui.ActionRow()
        row.add_item(_Btn("-1", None, B.secondary, lambda i: self._ir(i, qtd=self.qtd - 1), desligado=(self.qtd <= 1)))
        row.add_item(_Btn("+1", None, B.secondary, lambda i: self._ir(i, qtd=self.qtd + 1), desligado=(self.qtd >= maximo)))
        row.add_item(_Btn("+5", None, B.secondary, lambda i: self._ir(i, qtd=min(maximo, self.qtd + 5)), desligado=(self.qtd >= maximo)))
        row.add_item(_Btn("+10", None, B.secondary, lambda i: self._ir(i, qtd=min(maximo, self.qtd + 10)), desligado=(self.qtd >= maximo)))
        row.add_item(_Btn(rotulo_max, None, B.secondary, lambda i: self._ir(i, qtd=maximo), desligado=(maximo <= 1 or self.qtd == maximo)))
        c.add_item(row)

    # ============================================================
    # ABA COMPRAR
    # ============================================================
    def _montar_comprar(self, c, saldo, confirmar):
        B = discord.ButtonStyle
        catalogo = _catalogo()
        itens = catalogo[self.cat]
        por_nome = {it["nome"]: it for it in itens}
        if self.sel not in por_nome:
            self.sel = None

        for ini in range(0, len(CATS), 5):
            row = discord.ui.ActionRow()
            for chave, nome, emoji in CATS[ini:ini + 5]:
                row.add_item(_Btn(nome, emoji, B.primary if chave == self.cat else B.secondary,
                                  lambda i, k=chave: self._ir(i, cat=k, sel=None, qtd=1, pag=0)))
            c.add_item(row)

        total_pag = max(1, math.ceil(len(itens) / POR_PAGINA_SELECT))
        self.pag = min(self.pag, total_pag - 1)
        pagina = itens[self.pag * POR_PAGINA_SELECT:(self.pag + 1) * POR_PAGINA_SELECT]

        if not pagina:
            c.add_item(discord.ui.TextDisplay("Nenhum item disponível nesta categoria no momento."))
            return

        linhas = [f"**{it['nome']}** — {_fmt(it['preco'])} Mønters{' 💸' if it['preco'] > saldo else ''}"
                  for it in pagina]
        c.add_item(discord.ui.TextDisplay("\n".join(linhas) + "\n-# 💸 = você não tem saldo nem para 1 unidade"))
        c.add_item(_sep())

        opcoes = [discord.SelectOption(label=it["nome"][:100], value=it["nome"],
                                       description=f"{_fmt(it['preco'])} Mønters",
                                       default=(it["nome"] == self.sel)) for it in pagina]
        r = discord.ui.ActionRow()
        r.add_item(_Sel("Escolha um item para ver os detalhes...", opcoes,
                        lambda i, v: self._ir(i, sel=v, qtd=1)))
        c.add_item(r)
        self._linha_paginas(c, total_pag)

        if not self.sel:
            return

        item = por_nome[self.sel]
        preco = item["preco"]
        total = preco * self.qtd
        pode = preco > 0 and total <= saldo
        maximo = max(1, min(MAX_QTD, saldo // preco)) if preco > 0 else 1

        if self.qtd > maximo and preco > 0:
            self.qtd = maximo
            total = preco * self.qtd
            pode = total <= saldo

        if preco <= 0:
            situacao = "🔒 Este item não está à venda."
        elif pode:
            situacao = f"🟢 Saldo depois da compra: **{_fmt(saldo - total)}** Mønters"
        else:
            situacao = f"💸 Faltam **{_fmt(total - saldo)}** Mønters"

        c.add_item(_sep())
        c.add_item(discord.ui.TextDisplay(
            f"## {item['nome']}\n{_cortar(item['descricao'], 400)}\n\n"
            f"💰 **Preço:** {_fmt(preco)} Mønters cada\n"
            f"🔢 **Quantidade:** {self.qtd} → **{_fmt(total)}** Mønters\n"
            f"📌 {situacao}"))

        if confirmar and pode:
            c.add_item(discord.ui.TextDisplay(
                f"⚠️ **Confirmar compra?**\nVocê vai gastar **{_fmt(total)} Mønters** em "
                f"**{self.qtd}x {item['nome']}**."))
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Confirmar compra", "✅", B.success, self._comprar))
            r.add_item(_Btn("Cancelar", "✖️", B.secondary, lambda i: self._ir(i)))
            c.add_item(r)
            return

        self._linha_qtd(c, maximo, "Máx")
        r = discord.ui.ActionRow()
        r.add_item(_Btn("Comprar", "🛒", B.success, lambda i: self._ir(i, confirmar=True), desligado=not pode))
        r.add_item(_Btn("Mostrar no canal", "📤", B.secondary, self._mostrar_item))
        c.add_item(r)

    async def _comprar(self, i: discord.Interaction):
        nome, qtd = self.sel, self.qtd
        item = next((it for it in _catalogo()[self.cat] if it["nome"] == nome), None)
        if not item or item["preco"] <= 0:
            aviso = "❌ Esse item não está disponível para compra."
        else:
            total = item["preco"] * qtd
            ok_esp, msg_esp = _cabe(i.user.id, [nome])
            if not ok_esp:
                aviso = "❌ " + msg_esp
            elif checar_saldo(i.user) < total:
                aviso = "❌ Você não tem Mønters suficientes."
            else:
                # sem 'await' entre a checagem e a cobrança: não dá para comprar duas vezes ao mesmo tempo
                alterar_saldo(i.user, -total)
                alterar_saldo(SimpleNamespace(id=DONO_LOJA_ID), total)
                _add_n(i.user, nome, qtd * PACOTES.get(nome, 1))
                aviso = f"✅ Você comprou **{qtd}x {nome}** por **{_fmt(total)}** Mønters!" + (f" (+{qtd * PACOTES[nome]} unidades no inventário)" if nome in PACOTES else "")
        await self._ir(i, aviso=aviso, qtd=1, confirmar=False)

    async def _mostrar_item(self, i: discord.Interaction):
        item = next((it for it in _catalogo()[self.cat] if it["nome"] == self.sel), None)
        if not item:
            return await i.response.send_message("Escolha um item primeiro.", ephemeral=True)
        await _publicar(i, item["nome"], f"Mercado · mostrado por {i.user.display_name}",
                        f"{item['descricao']}\n\n💰 **Preço:** {_fmt(item['preco'])} Mønters")

    # ============================================================
    # ABA INVENTÁRIO
    # ============================================================
    def _montar_inv(self, c, dono, inv, proprio: bool):
        B = discord.ButtonStyle
        if not inv:
            msg = ("Seu inventário está vazio.\nCompre algo na aba **Comprar**."
                   if proprio else f"O inventário de {dono.display_name} está vazio.")
            c.add_item(discord.ui.TextDisplay(msg))
            return

        cont = sorted(Counter(inv).items(), key=lambda kv: kv[0].lower())
        total_pag = max(1, math.ceil(len(cont) / POR_PAGINA_INV))
        self.pag = min(self.pag, total_pag - 1)
        pagina = cont[self.pag * POR_PAGINA_INV:(self.pag + 1) * POR_PAGINA_INV]
        dados = _dados_itens([n for n, _ in pagina])
        slots = _slots_txt(dono.id)
        if slots and proprio:
            c.add_item(discord.ui.TextDisplay(slots))

        linhas = []
        for nome, q in pagina:
            desc = _cortar(dados.get(nome, {}).get("descricao", ""), 140) or "Sem descrição."
            linhas.append(f"**{nome}** ×{q}\n-# {desc}")
        c.add_item(discord.ui.TextDisplay("\n\n".join(linhas)))
        c.add_item(_sep())
        self._linha_paginas(c, total_pag)

        r = discord.ui.ActionRow()
        r.add_item(_Btn("Mostrar no canal", "📤", B.secondary, lambda i: self._publicar_inv(i, dono)))
        c.add_item(r)

    async def _publicar_inv(self, i: discord.Interaction, dono):
        inv = _inv(dono)
        if not inv:
            return await i.response.send_message("Inventário vazio.", ephemeral=True)
        cont = sorted(Counter(inv).items(), key=lambda kv: kv[0].lower())
        texto = "\n".join(f"**{n}** ×{q}" for n, q in cont)
        await _publicar(i, f"🎒 Inventário de {dono.display_name}", f"{len(inv)} itens", texto)

    # ============================================================
    # ABA VENDER
    # ============================================================
    def _montar_vender(self, c, inv, confirmar):
        B = discord.ButtonStyle
        if not inv:
            c.add_item(discord.ui.TextDisplay("Seu inventário está vazio. Não há nada para vender."))
            return

        cont = dict(sorted(Counter(inv).items(), key=lambda kv: kv[0].lower()))
        nomes = list(cont)
        total_pag = max(1, math.ceil(len(nomes) / POR_PAGINA_SELECT))
        self.pag = min(self.pag, total_pag - 1)
        pagina = nomes[self.pag * POR_PAGINA_SELECT:(self.pag + 1) * POR_PAGINA_SELECT]
        dados = _dados_itens(nomes if self.sel in cont else pagina)
        if self.sel not in cont:
            self.sel = None

        def preco_de(n):
            return 0 if n in PACOTES else int(dados.get(n, {}).get("preco") or 0)

        linhas = []
        for n in pagina:
            p = preco_de(n)
            linhas.append(f"**{n}** ×{cont[n]} — " + (f"💰 {_fmt(p)} cada" if p > 0 else "🔒 sem valor de venda"))
        c.add_item(discord.ui.TextDisplay(
            "## 💰 Vender itens\nA loja compra pelo valor cheio do item.\n\n" + "\n".join(linhas)))
        c.add_item(_sep())

        opcoes = [discord.SelectOption(
            label=n[:100], value=n,
            description=(f"×{cont[n]} · {_fmt(preco_de(n))} Mønters cada" if preco_de(n) > 0
                         else f"×{cont[n]} · sem valor de venda")[:100],
            default=(n == self.sel)) for n in pagina]
        r = discord.ui.ActionRow()
        r.add_item(_Sel("Escolha um item para vender...", opcoes, lambda i, v: self._ir(i, sel=v, qtd=1)))
        c.add_item(r)
        self._linha_paginas(c, total_pag)

        if not self.sel:
            return

        dono_qtd = cont[self.sel]
        preco = preco_de(self.sel)
        self.qtd = min(self.qtd, dono_qtd)
        total = preco * self.qtd
        pode = preco > 0

        c.add_item(_sep())
        c.add_item(discord.ui.TextDisplay(
            f"## {self.sel}\n{_cortar(dados.get(self.sel, {}).get('descricao', ''), 300)}\n\n"
            f"🎒 **Você tem:** {dono_qtd}\n"
            f"💰 **Valor:** " + (f"{_fmt(preco)} Mønters cada\n🔢 **Vender:** {self.qtd} → **{_fmt(total)}** Mønters"
                                   if pode else "este item não tem valor de venda.")))

        if confirmar and pode:
            c.add_item(discord.ui.TextDisplay(
                f"⚠️ **Confirmar venda?**\nVocê vai vender **{self.qtd}x {self.sel}** e receber "
                f"**{_fmt(total)} Mønters**."))
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Confirmar venda", "✅", B.success, self._vender))
            r.add_item(_Btn("Cancelar", "✖️", B.secondary, lambda i: self._ir(i)))
            c.add_item(r)
            return

        self._linha_qtd(c, dono_qtd, "Tudo")
        r = discord.ui.ActionRow()
        r.add_item(_Btn("Vender", "💰", B.success, lambda i: self._ir(i, confirmar=True), desligado=not pode))
        c.add_item(r)

    async def _vender(self, i: discord.Interaction):
        nome, qtd = self.sel, self.qtd
        dados = _dados_itens([nome]).get(nome) if nome else None
        preco = int(dados["preco"]) if dados and nome not in PACOTES else 0
        if preco <= 0:
            aviso = "❌ Esse item não tem valor de venda."
        elif not _remover_n(i.user, nome, qtd):
            aviso = "❌ Você não tem essa quantidade desse item (ou o inventário mudou). Tente de novo."
        else:
            total = preco * qtd
            alterar_saldo(i.user, total)
            aviso = f"💰 Você vendeu **{qtd}x {nome}** por **{_fmt(total)}** Mønters!"
        await self._ir(i, aviso=aviso, qtd=1, confirmar=False)

    # ---------- segurança ----------
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esse painel não é seu. Use `/loja`.", ephemeral=True)
            return False
        return True


# ------------------------------------------------------------
# INSTALAÇÃO DOS COMANDOS
# ------------------------------------------------------------
def instalar(bot):
    # remove as versões antigas antes de registrar as novas
    for nome in ("loja", "comprar", "vender", "inventario"):
        bot.tree.remove_command(nome)

    @bot.tree.command(name="loja", description="Abre o Mercado: compre, venda e veja seu inventário.")
    async def loja(interaction: discord.Interaction):
        await interaction.response.send_message(view=LojaLayout(interaction.user), ephemeral=True)

    @bot.tree.command(name="comprar", description="Atalho do Mercado: compre um item da loja.")
    @app_commands.describe(nome="Nome do item (não precisa ser exato)", quantidade="Quantidade (padrão 1)")
    async def comprar(interaction: discord.Interaction, nome: str = None, quantidade: int = 1):
        if not nome:
            return await interaction.response.send_message(view=LojaLayout(interaction.user), ephemeral=True)
        alvo = nome.strip().lower()
        achado = None
        for chave, itens in _catalogo().items():
            for it in itens:
                if it["nome"].lower() == alvo:
                    achado = (chave, it["nome"])
                    break
            if achado:
                break
        if not achado:
            for chave, itens in _catalogo().items():
                for it in itens:
                    if alvo in it["nome"].lower():
                        achado = (chave, it["nome"])
                        break
                if achado:
                    break
        if not achado:
            return await interaction.response.send_message(
                "Item não encontrado na loja. Tente escrever parte do nome ou use `/loja`.", ephemeral=True)
        await interaction.response.send_message(
            view=LojaLayout(interaction.user, "comprar", achado[0], achado[1], max(1, quantidade)), ephemeral=True)

    @comprar.autocomplete("nome")
    async def _ac_comprar(interaction: discord.Interaction, atual: str):
        atual = (atual or "").lower()
        return [app_commands.Choice(name=n[:100], value=n[:100])
                for n in _nomes_catalogo() if atual in n.lower()][:25]

    @bot.tree.command(name="vender", description="Atalho do Mercado: venda itens do seu inventário.")
    @app_commands.describe(nome="Opcional: parte do nome do item que deseja vender")
    async def vender(interaction: discord.Interaction, nome: str = None):
        sel = None
        if nome:
            alvo = nome.strip().lower()
            sel = next((n for n in dict.fromkeys(_inv(interaction.user)) if alvo in n.lower()), None)
            if not sel:
                return await interaction.response.send_message(
                    "Você não possui nenhum item com esse nome.", ephemeral=True)
        await interaction.response.send_message(
            view=LojaLayout(interaction.user, "vender", sel=sel), ephemeral=True)

    @vender.autocomplete("nome")
    async def _ac_vender(interaction: discord.Interaction, atual: str):
        atual = (atual or "").lower()
        return [app_commands.Choice(name=n[:100], value=n[:100])
                for n in dict.fromkeys(_inv(interaction.user)) if atual in n.lower()][:25]

    @bot.tree.command(name="inventario", description="Veja os itens que você possui ou de outra pessoa.")
    @app_commands.describe(usuario="Usuário para ver o inventário (opcional)")
    async def inventario(interaction: discord.Interaction, usuario: discord.User = None):
        if usuario is None or usuario.id == interaction.user.id:
            return await interaction.response.send_message(
                view=LojaLayout(interaction.user, "inv"), ephemeral=True)
        await interaction.response.send_message(
            view=LojaLayout(interaction.user, "inv", alvo=usuario), ephemeral=True)
