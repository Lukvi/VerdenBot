"""
ponte_cronista.py — O Cronista de Verden (IA do site).

Atende os pedidos `ia_*` que o site grava em bot_pedidos:
  ia_historia  (jogador)  modos: 1 escrever por respostas · 2 melhorar meu texto · 3 apresentação em uma frase · 4 pergunta de inspiração
  ia_npc       (Mestre)   cria um NPC (resumo + blocos secretos) a partir de uma descrição
  ia_item      (Mestre)   sugere um item (nome, descrição, raridade, preço) para a Forja
  ia_ganchos   (Mestre)   2–3 ganchos de aventura por personagem, lendo história e segredos
  ia_visao     (Mestre)   rascunho de visão/sonho para um personagem

Nada é salvo aqui: o texto volta no campo `resultado` do pedido e o site mostra para o jogador/Mestre aprovar.
A chave fica só no .env do bot (GEMINI_API_KEY). Variáveis opcionais no .env:
  GEMINI_MODEL (opcional; sem ele o bot escolhe sozinho o Gemini flash mais novo) · CRONISTA_LIMITE_DIA (padrão 5) · CRONISTA_LIMITE_MESTRE (padrão 60)
  CRONISTA_MUNDO (uma ou duas frases sobre o mundo, para a IA não inventar fora dele)
"""
import asyncio
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

import ponte_economia as E

_sem = asyncio.Semaphore(2)
_MUNDO = ("Verden é um mundo de fantasia sombria, de tom sóbrio e misterioso. Existe uma organização chamada Clave. "
          "Os personagens são pessoas comuns ou marcadas pelo mundo, não heróis lendários.")


class _IAErro(Exception):
    pass


def _mundo():
    return (os.getenv("CRONISTA_MUNDO") or _MUNDO).strip()[:600]


_MODELO = {"nome": None}
_RUINS = ("preview", "exp", "thinking", "image", "tts", "live", "audio", "embedding", "vision", "robotics", "learnlm", "gemma", "customtools")


def _listar_modelos(chave):
    """Lista os modelos 'flash' atuais da chave, do mais novo para o mais antigo."""
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                 headers={"x-goog-api-key": chave})
    with urllib.request.urlopen(req, timeout=20) as r:
        dados = json.loads(r.read().decode("utf-8"))
    achados = []
    for m in dados.get("models", []):
        nome = m.get("name", "").replace("models/", "")
        if ("generateContent" in m.get("supportedGenerationMethods", []) and "flash" in nome
                and not any(x in nome for x in _RUINS)):
            v = re.search(r"gemini-(\d+(?:\.\d+)?)", nome)
            achados.append((("lite" in nome), -(float(v.group(1)) if v else 0), nome))
    achados.sort()
    return [n for _, _, n in achados]


def _http(system, user, max_tokens, temp, json_mode):
    chave = os.getenv("GEMINI_API_KEY")
    if not chave:
        raise E._Recusa("A IA ainda não foi configurada pelo Mestre (falta a chave no bot).")
    cfg = {"temperature": temp, "maxOutputTokens": max_tokens}
    if json_mode:
        cfg["responseMimeType"] = "application/json"
    def montar(pensar):
        c = dict(cfg)
        c["maxOutputTokens"] = max(max_tokens, 1500) if json_mode else max_tokens
        if not pensar:
            c["thinkingConfig"] = {"thinkingBudget": 0}   # sem "pensar": a resposta não é cortada nem demora
        return json.dumps({"systemInstruction": {"parts": [{"text": system}]},
                           "contents": [{"role": "user", "parts": [{"text": user}]}],
                           "generationConfig": c}).encode("utf-8")

    def chamar(modelo):
        for pensar in (False, True):
            req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
                                         data=montar(pensar), method="POST", headers={"Content-Type": "application/json", "x-goog-api-key": chave})
            try:
                with urllib.request.urlopen(req, timeout=50) as r:
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code == 400 and not pensar:
                    continue                      # esse modelo não aceita desligar o "pensar": tenta normal
                raise

    candidatos = []
    for n in (_MODELO["nome"], (os.getenv("GEMINI_MODEL") or "").strip().replace("models/", "")):
        if n and n not in candidatos:
            candidatos.append(n)
    listou = False
    sobrecarga = False
    ultimo_erro = {"e": None}
    dados = None
    while True:
        if not candidatos:
            if listou:
                if sobrecarga:
                    raise E._Recusa("A IA do Google está sobrecarregada agora. Tente de novo em um minuto.")
                raise E._Recusa("Não achei nenhum modelo de IA disponível para a chave do bot.")
            listou = True
            try:
                candidatos = _listar_modelos(chave)[:4]
            except urllib.error.HTTPError as e:
                raise E._Recusa("A chave da IA foi recusada. Gere outra no Google AI Studio e confira o .env." if e.code in (400, 401, 403)
                                else f"Não consegui listar os modelos da IA (código {e.code}).")
            except Exception:
                raise E._Recusa("Não consegui falar com a IA agora. Tente de novo.")
            continue
        modelo = candidatos.pop(0)
        try:
            for tent in range(3):
                try:
                    dados = chamar(modelo)
                    break
                except urllib.error.HTTPError as e:
                    if e.code in (500, 502, 503, 504) and tent < 2:
                        time.sleep(2 + 2 * tent)     # servidor do Google ocupado: espera e tenta de novo
                        continue
                    raise
                except (urllib.error.URLError, OSError, ValueError) as e:   # rede caiu, timeout, resposta quebrada
                    ultimo_erro["e"] = f"{type(e).__name__}: {e}"
                    print(f"[CRONISTA] falha de rede ao falar com a IA ({modelo}, tentativa {tent + 1}/3): {ultimo_erro['e']}")
                    if tent < 2:
                        time.sleep(3 + 3 * tent)
                        continue
                    raise
            if _MODELO["nome"] != modelo:
                _MODELO["nome"] = modelo
                print(f"[CRONISTA] Usando o modelo de IA: {modelo}")
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                if _MODELO["nome"] == modelo:
                    _MODELO["nome"] = None
                continue                      # modelo aposentado/inexistente: tenta o próximo
            if e.code in (500, 502, 503, 504):
                sobrecarga = True
                continue                      # Google ocupado neste modelo: tenta outro
            if e.code == 429:
                raise E._Recusa("A IA atingiu o limite gratuito. Tente de novo em alguns minutos.")
            if e.code in (400, 401, 403):
                raise E._Recusa("A IA recusou a chave ou o pedido. Confira a GEMINI_API_KEY no .env.")
            raise E._Recusa(f"A IA recusou o pedido (código {e.code}).")
        except Exception as e:
            det = ultimo_erro["e"] or f"{type(e).__name__}: {e}"
            print(f"[CRONISTA] não consegui falar com a IA: {det}")
            raise E._Recusa(f"Não consegui falar com a IA agora ({det[:90]}). Tente de novo.")
    cands = dados.get("candidates") or []
    partes = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
    texto = "".join(p.get("text", "") for p in partes).strip()
    if not texto:
        raise E._Recusa("A IA não devolveu texto. Tente reformular.")
    return texto


async def _ia(system, user, max_tokens=900, temp=0.9, json_mode=False):
    async with _sem:
        return await asyncio.to_thread(_http, system, user, max_tokens, temp, json_mode)


def _json(texto):
    t = re.sub(r"^```(?:json)?|```$", "", texto.strip(), flags=re.M).strip()
    try:
        return json.loads(t)
    except ValueError:
        m = re.search(r"\{[\s\S]*\}", t)
        if m:
            try:
                return json.loads(m.group(0))
            except ValueError:
                pass
    raise E._Recusa("A IA devolveu um formato inesperado. Tente gerar de novo.")


def _limpo(t, n):
    t = str(t or "").replace("\r", "").strip().strip('"“”')
    return t[:n]


# ----------------------------------------------------------------------------
# Limite diário
# ----------------------------------------------------------------------------
def _hoje():
    return (datetime.now(timezone.utc) + timedelta(hours=-3)).strftime("%Y-%m-%d")


async def _reservar_uso(uid, mestre, insp):
    """Confere cooldown e limite do dia. Devolve (linha, campo) para somar depois que a IA responder."""
    campo = "qtd_insp" if insp else "qtd"
    lim = int(os.getenv("CRONISTA_LIMITE_MESTRE", "60")) if mestre else (20 if insp else int(os.getenv("CRONISTA_LIMITE_DIA", "5")))
    linha = await E._um("ia_uso", f"user_id=eq.{E._q(uid)}&dia=eq.{_hoje()}")
    if linha:
        try:
            ult = datetime.fromisoformat(str(linha["ultimo"]).replace("Z", "+00:00"))
            espera = (6 if insp else 15) - (datetime.now(timezone.utc) - ult).total_seconds()
            if not mestre and espera > 0:
                raise E._Recusa(f"Espere {int(espera) + 1}s antes de pedir de novo ao Cronista.")
        except ValueError:
            pass
        if int(linha.get(campo) or 0) >= lim:
            raise E._Recusa(f"Você já usou o Cronista {lim} vezes hoje. Ele volta amanhã.")
    return linha, campo


async def _somar_uso(uid, linha, campo):
    novo = {"user_id": uid, "dia": _hoje(), "qtd": int((linha or {}).get("qtd") or 0), "qtd_insp": int((linha or {}).get("qtd_insp") or 0),
            "ultimo": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    novo[campo] += 1
    await E._rest("POST", "ia_uso?on_conflict=user_id,dia", novo, {"Prefer": "resolution=merge-duplicates,return=minimal"})


# ----------------------------------------------------------------------------
# Ficha → texto de contexto
# ----------------------------------------------------------------------------
def _ficha_txt(f):
    f = f or {}
    campos = [("Nome", "nome"), ("Idade", "idade"), ("Raça", "raca"), ("Classe", "classe"), ("Subclasse", "subclasse"), ("Origem (de onde veio)", "faccao"),
              ("Signo", "signo"), ("Perícias", "pericias"), ("Medos", "medos"), ("Ambições", "ambicoes")]
    linhas = [f"{r}: {_limpo(f.get(k), 160)}" for r, k in campos if f.get(k)]
    for r, k in (("Sobre a raça", "raca_desc"), ("Sobre a classe", "classe_desc"), ("Sobre a origem", "faccao_desc")):
        if f.get(k):
            linhas.append(f"{r} (do Tomo do mundo): {_limpo(f.get(k), 400)}")
    return "\n".join(linhas) or "(ficha ainda quase vazia)"


_REGRAS = ("Regras: escreva em português do Brasil, tom sóbrio de fantasia sombria. Use SÓ o que está na ficha e no que o jogador escreveu. "
           "NÃO invente grandes eventos do mundo (guerras, reinos, catástrofes, personagens famosos, artefatos lendários) nem fatos que contradigam a ficha. "
           "Eventos pessoais pequenos (família, ofício, uma perda, um lugar) são permitidos quando combinam com as respostas. Não use markdown nem títulos.")


async def _historia(ped, sol, mestre):
    d = ped.get("dados") or {}
    modo = E._num(d.get("modo"), 1, 4, 1)
    ficha = _ficha_txt(d.get("ficha"))
    base = f"{_mundo()}\n\nFICHA DO PERSONAGEM:\n{ficha}\n"
    if modo == 1:
        r = d.get("respostas") or {}
        user = (base + f"\nRESPOSTAS DO JOGADOR:\nDe onde veio: {_limpo(r.get('origem'), 300)}\nO que quer: {_limpo(r.get('quer'), 300)}\n"
                f"O que teme: {_limpo(r.get('teme'), 300)}\nUm segredo: {_limpo(r.get('segredo'), 300)}\n\n"
                "Escreva a história de origem do personagem em 1 ou 2 parágrafos curtos, em terceira pessoa. O segredo NÃO deve ser revelado: "
                "deixe apenas uma sombra sutil dele no texto, pois a história é lida por todo o grupo.")
        system = "Você é o Cronista de Verden, que escreve histórias de personagens para uma mesa de RPG. " + _REGRAS
        txt = await _ia(system, user, 900, 0.9)
        return json.dumps({"texto": _limpo(txt, 2400)}, ensure_ascii=False)
    if modo == 2:
        orig = _limpo(d.get("texto"), 2400)
        if len(orig) < 20:
            raise E._Recusa("Escreva um pouco mais antes de pedir para melhorar.")
        user = base + f"\nTEXTO DO JOGADOR:\n{orig}\n\nMelhore este texto: corrija erros, deixe o ritmo mais fluido e mais evocativo. PRESERVE a voz, a pessoa gramatical, os fatos e as ideias do jogador; não acrescente fatos novos e não aumente muito o tamanho."
        system = "Você é o Cronista de Verden, um revisor que respeita a voz de quem escreveu. " + _REGRAS
        txt = await _ia(system, user, 1100, 0.6)
        return json.dumps({"texto": _limpo(txt, 2400)}, ensure_ascii=False)
    if modo == 3:
        hist = _limpo(d.get("texto"), 2400)
        user = base + (f"\nHISTÓRIA:\n{hist}\n" if hist else "") + "\nEscreva UMA frase de apresentação do personagem (máximo 140 caracteres), como uma legenda de carta ou de perfil. Só a frase, sem aspas."
        system = "Você é o Cronista de Verden. " + _REGRAS
        txt = await _ia(system, user, 200, 0.9)
        return json.dumps({"texto": _limpo(txt.split("\n")[0], 160)}, ensure_ascii=False)
    # modo 4: pergunta de inspiração, uma por vez
    ja = d.get("qa") or []
    hist = "\n".join(f"P: {_limpo(x.get('p'), 200)}\nR: {_limpo(x.get('r'), 300)}" for x in ja[-6:] if isinstance(x, dict))
    user = base + (f"\nJÁ PERGUNTADO E RESPONDIDO:\n{hist}\n" if hist else "") + "\nFaça UMA pergunta curta e instigante (uma frase) que ajude o jogador a descobrir algo novo sobre o passado ou o coração deste personagem. Não repita assuntos já perguntados. Só a pergunta."
    system = "Você é o Cronista de Verden, que ajuda jogadores a descobrir seus personagens com perguntas. Escreva em português do Brasil, sem markdown."
    txt = await _ia(system, user, 150, 1.0)
    return json.dumps({"texto": _limpo(txt.split("\n")[0], 220)}, ensure_ascii=False)


async def _npc(ped):
    desc = _limpo((ped.get("dados") or {}).get("descricao"), 600)
    if len(desc) < 8:
        raise E._Recusa("Descreva o NPC em pelo menos uma frase.")
    system = ("Você ajuda o Mestre de uma mesa de RPG a criar NPCs. Responda APENAS com JSON no formato "
              '{"nome": str, "resumo": str, "blocos": [{"titulo": str, "texto": str, "revelado": bool}]}. '
              "resumo: o que o grupo percebe ao conhecê-lo (até 280 caracteres). blocos: 3 a 5 blocos de informação que o Mestre poderá revelar aos poucos "
              "(ex.: Aparência e jeito, Motivação, Segredo, Ligação com os jogadores, Como interagir). O primeiro bloco é de conhecimento comum (revelado=true); "
              "os demais são secretos (revelado=false). Cada texto com até 400 caracteres. Português do Brasil, tom sóbrio. Não invente grandes eventos do mundo. " + _mundo())
    r = _json(await _ia(system, f"Descrição do Mestre: {desc}", 1400, 0.9, True))
    blocos = []
    for b in (r.get("blocos") or [])[:6]:
        if isinstance(b, dict) and b.get("titulo"):
            blocos.append({"titulo": _limpo(b.get("titulo"), 80), "texto": _limpo(b.get("texto"), 1200), "revelado": bool(b.get("revelado")) and not blocos})
    if not r.get("nome") or not blocos:
        raise E._Recusa("A IA não conseguiu montar o NPC. Tente de novo.")
    return json.dumps({"nome": _limpo(r["nome"], 60), "resumo": _limpo(r.get("resumo"), 400), "blocos": blocos}, ensure_ascii=False)


async def _item(ped):
    desc = _limpo((ped.get("dados") or {}).get("descricao"), 500)
    if len(desc) < 5:
        raise E._Recusa("Descreva o item em pelo menos uma frase.")
    system = ("Você ajuda o Mestre de uma mesa de RPG a criar itens. Responda APENAS com JSON: "
              '{"nome": str, "emoji": str (um emoji), "tipo": "arma"|"escudo"|"armadura"|"cura"|"item", "descricao": str (até 280 caracteres, sem números de regra), '
              '"raridade": "comum"|"raro"|"epico"|"lendario", "preco": int, "dado_qtd": int, "dado_faces": int, "dado_bonus": int, "valor": int}. '
              "Preço em Mønters: comum 10-200, raro 250-900, epico 1000-4000, lendario 5000-20000. arma: dado de dano (ex.: 1d6 comum, 2d8 lendária); "
              "escudo: dado de redução (ex.: 1d6); armadura: valor = vida extra (1-30); cura: valor = HP recuperado (5-60); item: sem números. "
              "Português do Brasil, tom sóbrio. " + _mundo())
    r = _json(await _ia(system, f"Ideia do Mestre: {desc}", 700, 0.8, True))
    tipo = r.get("tipo") if r.get("tipo") in ("arma", "escudo", "armadura", "cura", "item") else "item"
    rar = r.get("raridade") if r.get("raridade") in ("comum", "raro", "epico", "lendario") else "comum"
    nome = _limpo(r.get("nome"), 80)
    if not nome:
        raise E._Recusa("A IA não conseguiu montar o item. Tente de novo.")
    return json.dumps({"nome": nome, "emoji": _limpo(r.get("emoji"), 4), "tipo": tipo, "descricao": _limpo(r.get("descricao"), 300), "raridade": rar,
                       "preco": E._num(r.get("preco"), 0, 1_000_000), "dado_qtd": E._num(r.get("dado_qtd"), 1, 20, 1),
                       "dado_faces": E._num(r.get("dado_faces"), 2, 100, 6), "dado_bonus": E._num(r.get("dado_bonus"), -20, 99, 0),
                       "valor": E._num(r.get("valor"), 0, 999)}, ensure_ascii=False)


async def _carregar_pers(pid=None):
    filtro = f"id=eq.{E._q(pid)}" if pid else "order=atualizado.desc.nullslast"
    pers = await E._rest("GET", f"personagens?select=id,nome,dono_id,dados&{filtro}&limit=40") or []
    seg = {s["personagem_id"]: s["texto"] for s in (await E._rest("GET", "personagem_segredos?select=personagem_id,texto&limit=200") or [])}
    return pers, seg


def _linha_pers(p, seg):
    d = p.get("dados") or {}
    f = {"nome": p.get("nome"), "raca": d.get("Raca"), "classe": d.get("Classe"), "faccao": d.get("Faccao"), "signo": d.get("Signo"),
         "medos": d.get("Medos"), "ambicoes": d.get("Ambicoes")}
    t = _ficha_txt(f)
    h = _limpo(d.get("Historia"), 1500)
    s = _limpo(seg.get(p["id"]), 800)
    return t + (f"\nHistória: {h}" if h else "\nHistória: (não escrita)") + (f"\nSEGREDO (só o Mestre sabe): {s}" if s else "")


async def _ganchos(ped):
    d = ped.get("dados") or {}
    pers, seg = await _carregar_pers(d.get("personagem_id") or None)
    pers = [p for p in pers if (p.get("dados") or {}).get("Historia") or seg.get(p["id"])]
    if not pers:
        raise E._Recusa("Nenhum personagem tem história ou segredo escritos ainda.")
    blocos = "\n\n".join(f"### {p['nome']}\n{_linha_pers(p, seg)}" for p in pers[:12])
    system = ("Você ajuda o Mestre de uma mesa de RPG a criar aventuras personalizadas. Responda APENAS com JSON: "
              '{"ganchos": [{"personagem": str, "ideias": [str, str, str]}]}. Para cada personagem, 2 ou 3 ganchos de aventura curtos (1-2 frases cada) '
              "que usem a história e o segredo dele, sem ferir o que está escrito. Segredos são só do Mestre: pode usá-los nos ganchos. "
              "Não invente grandes eventos do mundo. Português do Brasil. " + _mundo())
    r = _json(await _ia(system, blocos, 1800, 0.9, True))
    saida = []
    for g in (r.get("ganchos") or [])[:12]:
        if isinstance(g, dict) and g.get("ideias"):
            saida.append({"personagem": _limpo(g.get("personagem"), 60), "ideias": [_limpo(x, 400) for x in g["ideias"][:3] if x]})
    if not saida:
        raise E._Recusa("A IA não gerou ganchos. Tente de novo.")
    return json.dumps({"ganchos": saida}, ensure_ascii=False)


async def _visao(ped):
    d = ped.get("dados") or {}
    if not d.get("personagem_id"):
        raise E._Recusa("Escolha um personagem.")
    pers, seg = await _carregar_pers(d["personagem_id"])
    if not pers:
        raise E._Recusa("Personagem não encontrado.")
    p = pers[0]
    tema = _limpo(d.get("tema"), 300)
    system = ("Você escreve visões e sonhos para jogadores de uma mesa de RPG, a pedido do Mestre. Responda APENAS com JSON: "
              '{"titulo": str (curto, evocativo), "texto": str (150 a 700 caracteres)}. Escreva em segunda pessoa ("você"), de forma onírica e simbólica, '
              "ligada à história, aos medos e ao segredo do personagem, mas NUNCA revele o segredo de forma explícita: só sugira. Termine deixando uma pergunta no ar. "
              "Não invente grandes eventos do mundo nem dê informações de regra. Português do Brasil. " + _mundo())
    r = _json(await _ia(system, f"PERSONAGEM:\n{_linha_pers(p, seg)}\n" + (f"\nTEMA/PEDIDO DO MESTRE: {tema}" if tema else ""), 900, 1.0, True))
    if not r.get("texto"):
        raise E._Recusa("A IA não gerou a visão. Tente de novo.")
    return json.dumps({"titulo": _limpo(r.get("titulo") or "Uma visão", 100), "texto": _limpo(r["texto"], 2000), "para_id": p.get("dono_id")}, ensure_ascii=False)


async def tratar(ped):
    tipo = ped["tipo"]
    mestre = tipo != "ia_historia"
    sol = await E._perfil_ok(ped["solicitante"], exigir_mestre=mestre)
    uid = sol["id"]
    if tipo == "ia_historia":
        if str(sol.get("discord_id") or "") != str(ped.get("discord_id")):
            raise E._Recusa("O Discord deste pedido não bate com o seu perfil.")
        insp = E._num((ped.get("dados") or {}).get("modo"), 1, 4, 1) == 4
    else:
        insp = False
    linha, campo = await _reservar_uso(uid, sol.get("papel") == "mestre", insp)
    if tipo == "ia_historia":
        r = await _historia(ped, sol, False)
    elif tipo == "ia_npc":
        r = await _npc(ped)
    elif tipo == "ia_item":
        r = await _item(ped)
    elif tipo == "ia_ganchos":
        r = await _ganchos(ped)
    elif tipo == "ia_visao":
        r = await _visao(ped)
    else:
        raise E._Recusa("Pedido desconhecido.")
    await _somar_uso(uid, linha, campo)
    return r
