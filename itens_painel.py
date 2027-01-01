# itens_painel.py
"""
Novos /usar e /descartar (painéis privados, com confirmação).

Substitui: /usar e /descartar. Os 2 nomes continuam existindo, agora com
autocomplete do seu inventário:
  /usar [nome] [alvo]              -> abre o painel (já com o item escolhido, se informado)
  /descartar [item] [quantidade]   -> abre o painel (use "moeda" para Mønters)

Novidades principais
  * Corrige o bug que apagava TODAS as cópias do item ao usar/descartar (agora sai só o que foi usado).
  * /usar pode curar OUTRA pessoa (o parâmetro `alvo` antes era ignorado).
  * Descarte que ninguém pegou em 15 min volta para o dono.
  * A tabela de curas agora mora aqui (CURAS), num lugar só.

Limitação: se o bot reiniciar enquanto um descarte está aberto, o botão "Pegar"
deixa de funcionar e o item não volta sozinho (peça a um mestre para devolver).

Como usar (no FINAL do main.py, junto com os outros painéis,
antes do `if __name__ == "__main__":`):

    import itens_painel
    itens_painel.instalar(bot)
"""
import math
import re
import unicodedata
from collections import Counter
from datetime import datetime, timedelta, timezone

import discord
from discord import app_commands

from database import vida, checar_saldo, alterar_saldo, pegar_colecao_inventarios

# ------------------------------------------------------------
# CONFIGURAÇÃO
# ------------------------------------------------------------
COR = discord.Colour(0x3498DB)
FUSO_BR = timezone(timedelta(hours=-3))
TEMPO_DESCARTE = 900          # segundos até o descarte expirar e voltar para o dono
POR_PAGINA = 24               # itens por página no menu (+1 vaga fixa para "Mønters")
MOEDA = "__moeda__"
RELOGIO = "relogio comunicador"

# nome do item -> HP que cura
CURAS = {
    "Erva Curativa": 3, "Fruto Selvagem": 1, "Flor Selvagem": 1, "Água Pura": 2, "Ovo de Pássaro": 1,
    "Cristal Místico": 1, "Poção de cura instantânea": 20, "Espeto de peixe": 5, "Cerveja Escarlate": 2,
    "Vinho Velho": 2, "Amuleto": 1, "Talismã": 1, "Carne Fresca": 3, "Fruto da Lua": 4, "Pó de Esmeralda": 5,
    "Fungo Azulado": 3, "Fruta Invernal": 1, "Cogumelo Branco": 1, "Água Gelada": 2, "Carne Congelada": 3,
    "Fungo de Neve": 4, "Água Morna": 1, "Cacto Pequeno": 1, "Fruto do Sol": 2, "Carne Seca": 3,
    "Água Benta Velha": 2, "Lágrima de Marine": 10, "Peixe Jhœt": 2, "Peixe Dėll Ænder": 3, "Peixe Oroke": 4,
    "Peixe Leverkle": 4, "Okdre Pixinil": 5, "Okdre Turingui": 5, "Okdre Quinronem": 5,
    "Peixe Wæralhiquintus": 15, "Cogumelo Comum": 1, "Semente de Planta": 1, "Baga Roxa": 1,
    "Fruto de Mangue": 4, "Peixe de Água Parada": 2, "Raiz Fibrosa": 1, "Folha de Samambaia": 1,
    "Erva Medicinal": 5, "Fruto Doce": 2, "Fruto Vermelho": 1, "Água Fresca": 2, "Fruto Encantado": 5,
    "Gema da Vida": 15, "Peixe Pequeno": 1, "Folha Aquática": 1, "Essência das Águas Eternas": 15,
    "Gema da Vida Eterna": 10, "Poção de Cura Pequena": 10, "Poção de Cura Média": 20,
    "Poção de Cura Grande": 35, "Kit de Primeiros Socorros": 25, "Elixir Revigorante": 15,
    # pratos do Cozinheiro
    "Carne Assada": 8, "Peixe Grelhado": 8, "Sopa de Ervas": 7, "Pão Rústico": 6, "Caldo de Raiz Doce": 10,
    "Ensopado de Caça": 14, "Torta de Peixe": 12, "Banquete do Caçador": 20, "Festim Real": 30,
    "Banquete dos Deuses": 45,
    # Herborista e Escriba
    "Chá de Ervas": 6, "Infusão de Cogumelo": 8, "Unguento Curativo": 10, "Bálsamo de Flores": 14,
    "Elixir do Bosque": 25, "Panaceia Verde": 40, "Pergaminho de Cura Menor": 12, "Pergaminho de Cura Maior": 30,
    # consumíveis táticos do Rito de Morke
    "Seringa de Adrenalina": 2, "Elixir do Mártir": 5, "Bálsamo Regenerativo": 10000,
}


# ------------------------------------------------------------
# UTILIDADES
# ------------------------------------------------------------
def _norm(s) -> str:
    s = unicodedata.normalize("NFD", unicodedata.normalize("NFKC", str(s or "").strip()))
    return " ".join("".join(ch for ch in s if not unicodedata.combining(ch)).lower().split())


CURAS_NORM = {_norm(k): v for k, v in CURAS.items()}


def _fmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _sep():
    return discord.ui.Separator(visible=True, spacing=discord.SeparatorSpacing.small)


def _inv(user) -> list:
    try:
        doc = pegar_colecao_inventarios().find_one({"discord_id": user.id})
        return [str(x) for x in doc.get("itens", [])] if doc else []
    except Exception as e:
        print(f"[ITENS] Erro ao ler inventário: {e}")
        return []


def _add_n(user, nome: str, n: int):
    pegar_colecao_inventarios().update_one(
        {"discord_id": user.id}, {"$push": {"itens": {"$each": [nome] * n}}}, upsert=True)


def _remover_n(user, nome: str, n: int) -> bool:
    """Remove exatamente n cópias (o remover_item_inventario antigo apagava TODAS)."""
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
        res = col.update_one({"discord_id": user.id, "itens": itens}, {"$set": {"itens": novo}})
        if res.modified_count == 1:
            return True
    return False


_SUF_Q = re.compile(r"\s\((Boa|Superior|Perfeita)\)$")


def _sem_q(nome: str) -> str:
    return _SUF_Q.sub("", nome or "")


def _main():
    import sys
    return sys.modules.get("__main__")


def _forja_uso(nome: str):
    """Mensagem de /usar criada pelo Mestre na Forja (ou None)."""
    try:
        alvo = _norm(nome)
        for k, ef in (getattr(_main(), "USO_FORJA", {}) or {}).items():
            if _norm(k) == alvo:
                return ef
    except Exception:
        pass
    return None


def _rotulo_forja(nome: str) -> str:
    ef = _forja_uso(nome) or {}
    return {"cura": f"🧪 cura ({ef.get('dado') or '1d6'}): você rola, o Mestre aplica",
            "dano": f"⚔️ ataque ({ef.get('dado') or '1d6'}): você rola, o Mestre aplica"}.get(ef.get("modo"), "✨ efeito do item no chat")


def _cura_extra(nome: str) -> int:
    """Curas criadas na Forja (o bot as registra em curas do main)."""
    try:
        alvo = _norm(nome)
        for k, v in (getattr(_main(), "curas", {}) or {}).items():
            if _norm(k) == alvo:
                return int(v)
    except Exception:
        pass
    return 0


def _eh_pocao(nome: str) -> bool:
    try:
        import pocoes
        return pocoes.eh_buff(nome)
    except Exception:
        return False


def _rot_pocao(nome: str) -> str:
    import pocoes
    return pocoes.rotulo(nome)


def _usavel(nome: str) -> bool:
    n = _norm(_sem_q(nome))
    return n in CURAS_NORM or n == RELOGIO or bool(_forja_uso(nome)) or _cura_extra(nome) > 0 or _eh_pocao(nome)


def _cura_de(nome: str) -> int:
    return CURAS_NORM.get(_norm(_sem_q(nome)), 0) or _cura_extra(nome)


def _hp(user):
    d = vida.find_one({"_id": str(user.id)})
    if not d:
        return None
    return d.get("hp_atual", 0), d.get("hp_total", 0)


def _curar(user_id: int, valor: int):
    """Cura de forma atômica (nunca acima do máximo). Devolve (antes, depois)."""
    _id = str(user_id)
    antes = vida.find_one({"_id": _id})
    if antes is None:
        return None
    vida.update_one({"_id": _id}, [{"$set": {"hp_atual": {"$min": [
        {"$ifNull": ["$hp_total", 0]}, {"$add": [{"$ifNull": ["$hp_atual", 0]}, valor]}]}}}])
    depois = vida.find_one({"_id": _id})
    return antes.get("hp_atual", 0), depois.get("hp_atual", 0)


async def _publico(i: discord.Interaction, texto: str, cor=COR) -> bool:
    """Posta um cartão curto e público no canal (sem ping)."""
    try:
        c = discord.ui.Container(accent_colour=cor)
        c.add_item(discord.ui.TextDisplay(texto))
        v = discord.ui.LayoutView(timeout=None)
        v.add_item(c)
        await i.channel.send(view=v, allowed_mentions=discord.AllowedMentions.none())
        return True
    except Exception as e:
        print(f"[ITENS] Não consegui postar no canal: {e}")
        return False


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
            print(f"[ITENS] Erro no botão: {e}")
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
            print(f"[ITENS] Erro no menu: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


class _UserSel(discord.ui.UserSelect):
    def __init__(self, fn, alvo=None):
        kw = {"default_values": [alvo]} if alvo is not None else {}
        super().__init__(placeholder="Em quem usar? (padrão: você)", min_values=1, max_values=1, **kw)
        self.fn = fn

    async def callback(self, interaction: discord.Interaction):
        try:
            await self.fn(interaction, self.values[0])
        except Exception as e:
            print(f"[ITENS] Erro no seletor: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message("❌ Não consegui fazer isso agora.", ephemeral=True)


class _ModalQtd(discord.ui.Modal, title="Quantidade"):
    def __init__(self, painel):
        super().__init__()
        self.painel = painel
        self.campo = discord.ui.TextInput(label="Quantos?", placeholder="Ex.: 250", max_length=9)
        self.add_item(self.campo)

    async def on_submit(self, interaction: discord.Interaction):
        bruto = self.campo.value.strip().replace(".", "").replace(",", "")
        if not bruto.isdigit() or int(bruto) <= 0:
            return await interaction.response.send_message("❌ Digite um número inteiro maior que zero.", ephemeral=True)
        await self.painel._ir(interaction, qtd=int(bruto))


# ============================================================
# PAINEL /usar
# ============================================================
class UsarLayout(discord.ui.LayoutView):
    def __init__(self, user, sel=None, alvo=None, confirmar=False, aviso=""):
        super().__init__(timeout=600)
        self.user = user
        self.user_id = user.id
        self.sel = sel
        self.alvo = alvo
        B = discord.ButtonStyle

        inv = _inv(user)
        cont = Counter(n for n in inv if _usavel(n))
        nomes = sorted(cont, key=lambda n: n.lower())[:25]
        if self.sel not in cont:
            self.sel = None

        meu = _hp(user)
        c = discord.ui.Container(accent_colour=COR)
        c.add_item(discord.ui.TextDisplay(
            "# 🧪 Usar item" + (f"\n-# ❤️ Seu HP: **{meu[0]}/{meu[1]}**" if meu else "")))
        c.add_item(_sep())

        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))
            c.add_item(_sep())

        if not nomes:
            c.add_item(discord.ui.TextDisplay(
                "Você não tem nenhum item que possa ser usado agora (curas, poções, o Relógio Comunicador...)."))
            self.add_item(c)
            return

        linhas = []
        for n in nomes:
            efeito = ("🕒 mostra as horas" if _norm(n) == RELOGIO else _rot_pocao(n) if _eh_pocao(n) and not _cura_de(n)
                      else _rotulo_forja(n) if _forja_uso(n) and not _cura_de(n)
                      else f"❤️ cura {_fmt(_cura_de(n))} HP")
            linhas.append(f"**{n}** ×{cont[n]} — {efeito}")
        c.add_item(discord.ui.TextDisplay("\n".join(linhas)))
        c.add_item(_sep())

        opcoes = [discord.SelectOption(
            label=n[:100], value=n, default=(n == self.sel),
            description=((f"×{cont[n]} · mostra as horas") if _norm(n) == RELOGIO
                         else f"×{cont[n]} · {_rot_pocao(n)}" if _eh_pocao(n) and not _cura_de(n)
                         else f"×{cont[n]} · {_rotulo_forja(n)}" if _forja_uso(n) and not _cura_de(n)
                         else f"×{cont[n]} · cura {_fmt(_cura_de(n))} HP")[:100]) for n in nomes]
        r = discord.ui.ActionRow()
        r.add_item(_Sel("Escolha um item para usar...", opcoes, lambda i, v: self._ir(i, sel=v, alvo=None)))
        c.add_item(r)

        if not self.sel:
            c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
            self.add_item(c)
            return

        relogio = _norm(self.sel) == RELOGIO
        destino = self.alvo or user
        pode = True

        c.add_item(_sep())
        forja = None if (relogio or _cura_de(self.sel)) else _forja_uso(self.sel)
        if relogio:
            c.add_item(discord.ui.TextDisplay(f"## {self.sel}\n🕒 Mostra a hora para todo mundo no canal. O item não é consumido."))
        elif forja:
            rolar = forja.get("modo") in ("cura", "dano")
            c.add_item(discord.ui.TextDisplay(
                f"## {self.sel}\n{_rotulo_forja(self.sel)}\n"
                f"Envia a mensagem {'para todos no canal' if forja.get('publico', True) else 'só para você'}. "
                f"{'O item é gasto.' if forja.get('consome') else 'O item não é gasto.'}\n🎒 **Você tem:** {cont[self.sel]}"
                + (f"\n👤 **Alvo:** {destino.display_name}" if rolar else "")))
            if rolar:
                r = discord.ui.ActionRow()
                r.add_item(_UserSel(lambda i, u: self._ir(i, alvo=u), self.alvo))
                c.add_item(r)
        else:
            cura = _cura_de(self.sel)
            hp = _hp(destino)
            if destino.bot:
                status, pode = "❌ Não dá para usar em um bot.", False
            elif hp is None:
                status, pode = f"❌ {destino.display_name} ainda não tem HP registrado (use `/hp`).", False
            elif hp[0] >= hp[1]:
                status, pode = f"ℹ️ {destino.display_name} já está com o HP cheio.", False
            else:
                ganho = min(cura, hp[1] - hp[0])
                status = f"🟢 Recupera **{_fmt(ganho)} HP** → ficará com **{hp[0] + ganho}/{hp[1]}**"
            c.add_item(discord.ui.TextDisplay(
                f"## {self.sel}\n❤️ **Cura:** {_fmt(cura)} HP · 🎒 **Você tem:** {cont[self.sel]}\n"
                f"👤 **Em quem:** {destino.display_name}\n📌 {status}"))
            r = discord.ui.ActionRow()
            r.add_item(_UserSel(lambda i, u: self._ir(i, alvo=u), self.alvo))
            c.add_item(r)

        if confirmar and pode:
            c.add_item(discord.ui.TextDisplay(
                f"⚠️ **Confirmar?** Você vai gastar 1x **{self.sel}**."
                if (not relogio and not forja) else "⚠️ **Mostrar a hora no canal?**" if relogio
                else f"⚠️ **Usar {self.sel}?**" + (" O item será gasto." if forja.get("consome") else "")))
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Confirmar", "✅", B.success, self._usar))
            r.add_item(_Btn("Cancelar", "✖️", B.secondary, lambda i: self._ir(i)))
            c.add_item(r)
        else:
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Usar", "🧪", B.success, lambda i: self._ir(i, confirmar=True), desligado=not pode))
            c.add_item(r)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
        self.add_item(c)

    async def _ir(self, i: discord.Interaction, **mud):
        est = dict(sel=self.sel, alvo=self.alvo)
        est.update(mud)
        await i.response.edit_message(view=UsarLayout(i.user, **est))

    async def _usar(self, i: discord.Interaction):
        nome = self.sel
        user, destino = i.user, (self.alvo or i.user)
        if not nome or nome not in _inv(user):
            return await self._ir(i, aviso="❌ Você não possui mais esse item.", sel=None)

        # ---- Relógio Comunicador ----
        if _norm(nome) == RELOGIO:
            agora = datetime.now(FUSO_BR).strftime("%H:%M")
            await _publico(i, f"🕒 O **Relógio Comunicador** de {user.display_name} brilha e mostra as horas:\n## {agora}")
            return await self._ir(i, aviso="🕒 Hora mostrada no canal.")

        # ---- mensagem criada pelo Mestre na Forja ----
        ef = None if _cura_de(nome) else _forja_uso(nome)
        if ef:
            import ponte_economia
            gasto = False
            if ef.get("consome"):
                if not _remover_n(user, nome, 1):
                    return await self._ir(i, aviso="❌ Não consegui retirar o item do seu inventário. Tente de novo.")
                gasto = True
            try:
                emb = ponte_economia._embed_uso(nome, ef, user, destino.mention if (self.alvo or ef.get("modo") == "cura") else "")
                if ef.get("publico", True):
                    await i.channel.send(embed=emb, allowed_mentions=discord.AllowedMentions.none())
                    return await self._ir(i, aviso=f"✨ Você usou **{nome}**.", confirmar=False)
                await self._ir(i, aviso=f"✨ Você usou **{nome}**.", confirmar=False)
                await i.followup.send(embed=emb, ephemeral=True)
                return
            except Exception as e:
                print(f"[ITENS] Não consegui enviar o efeito de {nome}: {e}")
                if gasto:
                    _add_n(user, nome, 1)
                if not i.response.is_done():
                    return await self._ir(i, aviso="❌ Não consegui enviar a mensagem no canal. O item foi devolvido.")
                return

        # ---- poções com efeito (Alquimista) ----
        if _eh_pocao(nome) and not _cura_de(nome):
            if destino.bot:
                return await self._ir(i, aviso="❌ Não dá para usar em um bot.")
            if not _remover_n(user, nome, 1):
                return await self._ir(i, aviso="❌ Não consegui retirar o item do seu inventário. Tente de novo.")
            import pocoes
            try:
                msg = pocoes.aplicar(destino.id, nome)
            except Exception as e:
                print(f"[POCOES] erro ao aplicar {nome}: {e}")
                _add_n(user, nome, 1)
                return await self._ir(i, aviso="❌ Não consegui aplicar o efeito. A poção foi devolvida.")
            quem = f"**{user.display_name}** usou" if destino.id == user.id else f"**{user.display_name}** deu a **{destino.display_name}**"
            await _publico(i, f"🧪 {quem} {msg}", discord.Colour(0x8e44ad))
            return await self._ir(i, aviso=f"✅ Você usou **{nome}**.", confirmar=False)

        # ---- cura ----
        if destino.bot:
            return await self._ir(i, aviso="❌ Não dá para usar em um bot.")
        hp = _hp(destino)
        if hp is None:
            return await self._ir(i, aviso=f"❌ {destino.display_name} ainda não tem HP registrado.")
        if hp[0] >= hp[1]:
            return await self._ir(i, aviso=f"ℹ️ {destino.display_name} já está com o HP cheio. Nada foi gasto.")
        try:
            import ponte_economia
            ilimitado = ponte_economia._ilimitado(nome)
        except Exception:
            ilimitado = False
        if not ilimitado and not _remover_n(user, nome, 1):
            return await self._ir(i, aviso="❌ Não consegui retirar o item do seu inventário. Tente de novo.")

        antes, depois = _curar(destino.id, _cura_de(nome))
        ganho = depois - antes
        if destino.id == user.id:
            txt = f"💖 **{user.display_name}** usou **{nome}** e recuperou **{ganho}** de HP. Agora está com **{depois}/{hp[1]}**."
        else:
            txt = (f"💖 **{user.display_name}** usou **{nome}** em **{destino.display_name}**, que recuperou "
                   f"**{ganho}** de HP. Agora está com **{depois}/{hp[1]}**.")
        await _publico(i, txt, discord.Colour(0x2ECC71))
        await self._ir(i, aviso=f"✅ Você usou **{nome}** (+{ganho} HP)." + (" O item não foi gasto." if ilimitado else ""), confirmar=False)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esse painel não é seu. Use `/usar`.", ephemeral=True)
            return False
        return True


# ============================================================
# CARTÃO PÚBLICO DE DESCARTE
# ============================================================
class DropLayout(discord.ui.LayoutView):
    def __init__(self, dono, tipo: str, nome: str, qtd: int, estado="aberto", quem=None):
        super().__init__(timeout=TEMPO_DESCARTE if estado == "aberto" else None)
        self.dono, self.tipo, self.nome, self.qtd = dono, tipo, nome, qtd
        self.pego = False
        self.mensagem = None

        if tipo == "moeda":
            oque = f"**{_fmt(qtd)} Mønters**"
        else:
            oque = f"**{nome}**" if qtd == 1 else f"**{qtd}x {nome}**"

        c = discord.ui.Container(accent_colour=discord.Colour(0xFFAA00 if tipo == "moeda" else 0xE74C3C))
        if estado == "aberto":
            c.add_item(discord.ui.TextDisplay(
                f"## 📦 Algo foi descartado!\n**{dono.display_name}** descartou {oque}.\n"
                f"Clique em **Pegar** para coletar!"))
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Pegar", "✋", discord.ButtonStyle.success, self._pegar))
            c.add_item(r)
        elif estado == "pego":
            c.add_item(discord.ui.TextDisplay(f"## ✅ Coletado!\n**{quem.display_name}** pegou {oque}."))
        else:
            c.add_item(discord.ui.TextDisplay(
                f"## ⌛ O descarte expirou\n{oque} voltou para **{dono.display_name}**."))
        self.add_item(c)

    async def _pegar(self, i: discord.Interaction):
        # checa e marca ANTES de qualquer 'await': só uma pessoa consegue pegar
        if self.pego:
            return await i.response.send_message("Esse descarte já foi pego por alguém.", ephemeral=True)
        self.pego = True
        if self.tipo == "item":
            _add_n(i.user, self.nome, self.qtd)
        else:
            alterar_saldo(i.user, self.qtd)
        await i.response.edit_message(view=DropLayout(self.dono, self.tipo, self.nome, self.qtd, "pego", i.user))
        self.stop()

    async def on_timeout(self):
        if self.pego:
            return
        self.pego = True
        try:
            if self.tipo == "item":
                _add_n(self.dono, self.nome, self.qtd)
            else:
                alterar_saldo(self.dono, self.qtd)
        except Exception as e:
            print(f"[ITENS] Erro ao devolver descarte: {e}")
        if self.mensagem:
            try:
                await self.mensagem.edit(view=DropLayout(self.dono, self.tipo, self.nome, self.qtd, "expirado"))
            except Exception as e:
                print(f"[ITENS] Erro ao editar descarte expirado: {e}")


# ============================================================
# PAINEL /descartar
# ============================================================
class DescartarLayout(discord.ui.LayoutView):
    def __init__(self, user, sel=None, qtd=1, pag=0, confirmar=False, aviso=""):
        super().__init__(timeout=600)
        self.user = user
        self.user_id = user.id
        self.sel = sel
        self.qtd = max(0, int(qtd or 0))
        self.pag = max(0, pag)
        B = discord.ButtonStyle

        saldo = checar_saldo(user)
        inv = _inv(user)
        cont = dict(sorted(Counter(inv).items(), key=lambda kv: kv[0].lower()))
        nomes = list(cont)
        if self.sel not in cont and self.sel != MOEDA:
            self.sel = None

        c = discord.ui.Container(accent_colour=discord.Colour(0xE67E22))
        c.add_item(discord.ui.TextDisplay(
            f"# 🗑️ Descartar\n-# 💰 Saldo: **{_fmt(saldo)}** Mønters · 🎒 {len(inv)} itens"))
        c.add_item(_sep())
        if aviso:
            c.add_item(discord.ui.TextDisplay(aviso))
            c.add_item(_sep())

        c.add_item(discord.ui.TextDisplay(
            "Qualquer pessoa no canal poderá pegar o que você descartar. "
            f"Se ninguém pegar em {TEMPO_DESCARTE // 60} minutos, volta para você."))

        total_pag = max(1, math.ceil(len(nomes) / POR_PAGINA))
        self.pag = min(self.pag, total_pag - 1)
        pagina = nomes[self.pag * POR_PAGINA:(self.pag + 1) * POR_PAGINA]

        opcoes = [discord.SelectOption(label="Mønters", value=MOEDA, emoji="💰",
                                       description=f"Você tem {_fmt(saldo)}", default=(self.sel == MOEDA))]
        for n in pagina:
            opcoes.append(discord.SelectOption(label=n[:100], value=n, description=f"×{cont[n]}",
                                               default=(n == self.sel)))
        r = discord.ui.ActionRow()
        r.add_item(_Sel("Escolha o que descartar...", opcoes, self._escolher))
        c.add_item(r)

        if total_pag > 1:
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Anterior", "◀️", B.secondary, lambda i: self._ir(i, pag=self.pag - 1), desligado=self.pag <= 0))
            r.add_item(_Btn(f"{self.pag + 1}/{total_pag}", None, B.secondary, lambda i: self._ir(i), desligado=True))
            r.add_item(_Btn("Próxima", "▶️", B.secondary, lambda i: self._ir(i, pag=self.pag + 1),
                            desligado=self.pag >= total_pag - 1))
            c.add_item(r)

        if not self.sel:
            c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
            self.add_item(c)
            return

        moeda = self.sel == MOEDA
        maximo = saldo if moeda else cont[self.sel]
        self.qtd = min(self.qtd, maximo)
        pode = 1 <= self.qtd <= maximo

        c.add_item(_sep())
        if moeda:
            c.add_item(discord.ui.TextDisplay(
                f"## 💰 Mønters\n🔢 **Descartar:** {_fmt(self.qtd)} de {_fmt(saldo)}\n"
                + (f"🟢 Saldo depois: **{_fmt(saldo - self.qtd)}**" if pode else "-# Defina o valor nos botões abaixo.")))
        else:
            c.add_item(discord.ui.TextDisplay(
                f"## {self.sel}\n🎒 **Você tem:** {cont[self.sel]}\n🔢 **Descartar:** {self.qtd}"))

        if confirmar and pode:
            oque = f"{_fmt(self.qtd)} Mønters" if moeda else f"{self.qtd}x {self.sel}"
            c.add_item(discord.ui.TextDisplay(f"⚠️ **Confirmar?** Você vai descartar **{oque}** no canal."))
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Confirmar descarte", "✅", B.danger, self._descartar))
            r.add_item(_Btn("Cancelar", "✖️", B.secondary, lambda i: self._ir(i)))
            c.add_item(r)
        else:
            r = discord.ui.ActionRow()
            if moeda:
                for n in (10, 50, 100, 500):
                    r.add_item(_Btn(f"+{n}", None, B.secondary,
                                    lambda i, n=n: self._ir(i, qtd=min(maximo, self.qtd + n)),
                                    desligado=self.qtd >= maximo))
                r.add_item(_Btn("Outro", "✏️", B.secondary, lambda i: i.response.send_modal(_ModalQtd(self))))
            else:
                r.add_item(_Btn("-1", None, B.secondary, lambda i: self._ir(i, qtd=self.qtd - 1), desligado=self.qtd <= 1))
                r.add_item(_Btn("+1", None, B.secondary, lambda i: self._ir(i, qtd=self.qtd + 1), desligado=self.qtd >= maximo))
                r.add_item(_Btn("+5", None, B.secondary, lambda i: self._ir(i, qtd=min(maximo, self.qtd + 5)), desligado=self.qtd >= maximo))
                r.add_item(_Btn("+10", None, B.secondary, lambda i: self._ir(i, qtd=min(maximo, self.qtd + 10)), desligado=self.qtd >= maximo))
                r.add_item(_Btn("Tudo", None, B.secondary, lambda i: self._ir(i, qtd=maximo), desligado=self.qtd == maximo))
            c.add_item(r)
            r = discord.ui.ActionRow()
            r.add_item(_Btn("Descartar", "🗑️", B.danger, lambda i: self._ir(i, confirmar=True), desligado=not pode))
            if moeda:
                r.add_item(_Btn("Zerar", "🔄", B.secondary, lambda i: self._ir(i, qtd=0), desligado=self.qtd == 0))
            c.add_item(r)

        c.add_item(discord.ui.TextDisplay("-# Painel privado · só você vê isto."))
        self.add_item(c)

    async def _ir(self, i: discord.Interaction, **mud):
        est = dict(sel=self.sel, qtd=self.qtd, pag=self.pag)
        est.update(mud)
        await i.response.edit_message(view=DescartarLayout(i.user, **est))

    async def _escolher(self, i: discord.Interaction, valor: str):
        await self._ir(i, sel=valor, qtd=0 if valor == MOEDA else 1)

    async def _descartar(self, i: discord.Interaction):
        user, sel, qtd = i.user, self.sel, self.qtd
        moeda = sel == MOEDA
        if moeda:
            if qtd <= 0 or checar_saldo(user) < qtd:
                return await self._ir(i, aviso="❌ Você não tem Mønters suficientes.", confirmar=False)
            alterar_saldo(user, -qtd)
        else:
            if qtd <= 0 or not _remover_n(user, sel, qtd):
                return await self._ir(i, aviso="❌ Você não tem essa quantidade desse item.", confirmar=False)

        tipo, nome = ("moeda", "Mønters") if moeda else ("item", sel)
        drop = DropLayout(user, tipo, nome, qtd)
        try:
            drop.mensagem = await i.channel.send(view=drop, allowed_mentions=discord.AllowedMentions.none())
        except Exception as e:
            # não conseguiu postar: devolve tudo
            print(f"[ITENS] Não consegui postar o descarte: {e}")
            if moeda:
                alterar_saldo(user, qtd)
            else:
                _add_n(user, sel, qtd)
            return await self._ir(i, aviso="❌ Não consegui postar no canal. Nada foi descartado.", confirmar=False)

        oque = f"{_fmt(qtd)} Mønters" if moeda else f"{qtd}x {sel}"
        await self._ir(i, aviso=f"✅ Você descartou **{oque}** no canal.", sel=None, qtd=1, confirmar=False)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.user_id:
            await interaction.response.send_message("Esse painel não é seu. Use `/descartar`.", ephemeral=True)
            return False
        return True


# ------------------------------------------------------------
# INSTALAÇÃO DOS COMANDOS
# ------------------------------------------------------------
def instalar(bot):
    for nome in ("usar", "descartar"):
        bot.tree.remove_command(nome)

    @bot.tree.command(name="usar", description="Abre o painel para usar um item do seu inventário, como uma cura.")
    @app_commands.describe(nome="Opcional: item que você quer usar", alvo="Opcional: quem vai receber (padrão: você)")
    async def usar(interaction: discord.Interaction, nome: str = None, alvo: discord.Member = None):
        sel = None
        if nome:
            alvo_n = _norm(nome)
            reais = list(dict.fromkeys(n for n in _inv(interaction.user) if _usavel(n)))
            sel = next((n for n in reais if _norm(n) == alvo_n), None) or \
                next((n for n in reais if alvo_n in _norm(n)), None)
            if not sel:
                return await interaction.response.send_message(
                    f"❌ Você não possui um item utilizável chamado **{nome}**.", ephemeral=True)
        await interaction.response.send_message(
            view=UsarLayout(interaction.user, sel=sel, alvo=alvo), ephemeral=True)

    @usar.autocomplete("nome")
    async def _ac_usar(interaction: discord.Interaction, atual: str):
        a = _norm(atual)
        return [app_commands.Choice(name=n[:100], value=n[:100])
                for n in dict.fromkeys(x for x in _inv(interaction.user) if _usavel(x)) if a in _norm(n)][:25]

    @bot.tree.command(name="descartar", description="Descarta um item ou uma quantia de Mønters no canal.")
    @app_commands.describe(item="Opcional: item a descartar, ou 'moeda'", quantidade="Opcional: quantidade")
    async def descartar(interaction: discord.Interaction, item: str = None, quantidade: int = 0):
        sel, qtd = None, 1
        if item:
            alvo_n = _norm(item)
            if alvo_n in ("moeda", "monter", "monters"):
                sel, qtd = MOEDA, max(0, quantidade)
            else:
                reais = list(dict.fromkeys(_inv(interaction.user)))
                sel = next((n for n in reais if _norm(n) == alvo_n), None) or \
                    next((n for n in reais if alvo_n in _norm(n)), None)
                if not sel:
                    return await interaction.response.send_message(
                        "❌ Você não possui esse item no seu inventário.", ephemeral=True)
                qtd = max(1, quantidade)
        await interaction.response.send_message(
            view=DescartarLayout(interaction.user, sel=sel, qtd=qtd), ephemeral=True)

    @descartar.autocomplete("item")
    async def _ac_descartar(interaction: discord.Interaction, atual: str):
        a = _norm(atual)
        nomes = ["Mønters (moeda)"] if a in _norm("moeda mønters") else []
        nomes += [n for n in dict.fromkeys(_inv(interaction.user)) if a in _norm(n)]
        return [app_commands.Choice(name=n[:100], value=("moeda" if n.startswith("Mønters") else n)[:100])
                for n in nomes][:25]
