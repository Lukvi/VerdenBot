# ponte_guilda.py — Guildas e Profissões pelo SITE (pedidos do tipo guilda_* e profissao_*).
# Usa as mesmas funções do guilda_painel.py e do profissoes_sistema.py, então as regras são as do Discord.
import asyncio
from types import SimpleNamespace

TIPOS = ("guilda_criar", "guilda_editar", "guilda_dissolver", "guilda_convidar", "guilda_aceitar", "guilda_recusar",
         "guilda_sair", "guilda_expulsar", "guilda_cargo", "guilda_lider", "guilda_depositar", "guilda_sacar",
         "profissao_trocar", "profissao_sair")


def _int(v, msg="Valor inválido."):
    try:
        n = int(v)
    except Exception:
        raise _pe()._Recusa(msg)
    return n


def _pe():
    import ponte_economia
    return ponte_economia


def _alvo_id(v):
    if not str(v or "").isdigit():
        raise _pe()._Recusa("Escolha uma pessoa com Discord ligado ao site.")
    return int(v)


def _executar(ped, mestre, uid, nome_sol):
    """Roda no thread: mexe no Mongo. Devolve (mensagem, avisos) onde avisos = [(discord_id, texto)]."""
    import guilda_painel as gp
    R = _pe()._Recusa
    tipo, d = ped["tipo"], ped.get("dados") or {}
    user = SimpleNamespace(id=uid)
    avisos = []

    # ---------------- profissões ----------------
    if tipo.startswith("profissao_"):
        import profissoes_sistema as ps
        if tipo == "profissao_trocar":
            ch = str(d.get("profissao") or "")
            if ch not in ps.PROFISSOES:
                raise R("Profissão desconhecida.")
            ps.trocar_profissao(user, ch)
            return f"Agora você é {ps.PROFISSOES[ch]}. Seus níveis nas outras profissões foram mantidos.", avisos
        ps._garantir_usuario(uid)
        ps.colecao_profissoes.update_one({"discord_id": uid}, {"$set": {"ativa": None}})
        return "Você saiu da profissão. Seus níveis ficam guardados para quando voltar.", avisos

    # ---------------- guildas ----------------
    if tipo == "guilda_criar":
        doc, erro = gp.criar_guilda(user, str(d.get("nome") or ""), str(d.get("tag") or ""), str(d.get("descricao") or ""), str(d.get("lema") or ""))
        if erro:
            raise R(erro.replace("**", ""))
        return f"Guilda {doc['nome']} criada. Você é o Líder.", avisos

    if tipo == "guilda_aceitar":
        g, erro = gp.aceitar_convite(user, str(d.get("convite_id") or ""))
        if erro:
            raise R(erro)
        for m in g["membros"]:
            if m.get("tipo") == "jogador" and m.get("cargo") in (gp.LIDER, gp.OFICIAL) and m["id"] != uid:
                avisos.append((m["id"], f"{nome_sol} entrou na guilda {g['nome']}."))
        return f"Você entrou na guilda {g['nome']}.", avisos
    if tipo == "guilda_recusar":
        gp.recusar_convite(user, str(d.get("convite_id") or ""))
        return "Convite recusado.", avisos

    # daqui em diante: precisa de uma guilda (a minha; o Mestre pode indicar outra pelo nome)
    nome_g = str(d.get("guilda") or "").strip()
    g = gp.guilda_por_nome(nome_g) if (mestre and nome_g) else gp.guilda_de(uid)
    if not g:
        raise R("Você não está em uma guilda.")
    staff = bool(mestre and nome_g)
    cargo = gp.cargo_de(g, uid)
    lider = staff or cargo == gp.LIDER
    gerente = lider or cargo == gp.OFICIAL
    if not (staff or cargo):
        raise R("Você não faz parte dessa guilda.")

    if tipo == "guilda_editar":
        if not lider:
            raise R("Só o Líder edita a guilda.")
        nome, tag = str(d.get("nome") or g["nome"]).strip(), str(d.get("tag") or g["tag"]).strip().upper()
        erro = gp._validar_nome(nome) or gp._validar_tag(tag)
        cor = gp._cor(d.get("cor")) if str(d.get("cor") or "").strip() else g.get("cor", gp.COR_PADRAO)
        if not erro and cor is None:
            erro = "Cor inválida. Use algo como #8E44AD."
        if not erro and gp.col_guildas.find_one({"$or": [{"nome_lower": nome.lower()}, {"tag_lower": tag.lower()}], "_id": {"$ne": g["_id"]}}):
            erro = "Já existe outra guilda com esse nome ou tag."
        if erro:
            raise R(erro)
        gp.col_guildas.update_one({"_id": g["_id"]}, {"$set": {
            "nome": nome, "nome_lower": nome.lower(), "tag": tag, "tag_lower": tag.lower(),
            "lema": gp._limpa(d.get("lema"), 80), "descricao": gp._limpa(d.get("descricao"), 300) or "Sem descrição ainda.", "cor": cor}})
        # imagens do SITE (links https). No Discord continuam valendo o ícone e o banner enviados por anexo.
        img = {}
        for campo in ("icone_url", "banner_url"):
            if campo in d:
                v = str(d.get(campo) or "").strip()
                if v and not (v.startswith("https://") and len(v) <= 500 and " " not in v):
                    raise R("O link da imagem precisa começar com https:// e não ter espaços.")
                img[campo] = v
        if img:
            gp.col_guildas.update_one({"_id": g["_id"]}, {"$set": img})
        return "Guilda atualizada.", avisos

    if tipo == "guilda_dissolver":
        if not lider:
            raise R("Só o Líder dissolve a guilda.")
        nomes = [m["id"] for m in g["membros"] if m.get("tipo") == "jogador" and m["id"] != uid]
        gp.dissolver(g)
        return f"A guilda {g['nome']} foi dissolvida.", [(i, f"A guilda {g['nome']} foi dissolvida.") for i in nomes]

    if tipo == "guilda_convidar":
        if not gerente:
            raise R("Só o Líder e os Oficiais convidam.")
        alvo = _alvo_id(d.get("alvo"))
        erro = gp.convidar(g, uid, alvo)
        if erro:
            raise R(erro)
        avisos.append((alvo, f"{nome_sol} convidou você para a guilda {g['nome']}. Responda na aba Guildas (vale por {gp.CONVITE_HORAS}h)."))
        return "Convite enviado.", avisos

    if tipo == "guilda_sair":
        if staff:
            raise R("O Mestre não está nessa guilda.")
        if cargo == gp.LIDER:
            raise R("O Líder não pode sair: passe a liderança ou dissolva a guilda.")
        gp.remover_jogador(g["_id"], uid)
        return f"Você saiu da guilda {g['nome']}.", avisos

    if tipo in ("guilda_expulsar", "guilda_cargo", "guilda_lider"):
        alvo = _alvo_id(d.get("alvo"))
        c_alvo = gp.cargo_de(g, alvo)
        if not c_alvo:
            raise R("Essa pessoa não está na guilda.")
        if tipo == "guilda_expulsar":
            if alvo == g["lider"]:
                raise R("O Líder não pode ser expulso.")
            if not (lider or (cargo == gp.OFICIAL and c_alvo == gp.MEMBRO)):
                raise R("Oficiais só expulsam Membros.")
            gp.remover_jogador(g["_id"], alvo)
            return "Membro removido da guilda.", [(alvo, f"Você foi removido da guilda {g['nome']}.")]
        if not lider:
            raise R("Só o Líder faz isso.")
        if tipo == "guilda_cargo":
            novo = str(d.get("cargo") or "")
            if novo not in (gp.OFICIAL, gp.MEMBRO) or alvo == g["lider"]:
                raise R("Cargo inválido.")
            gp.mudar_cargo(g["_id"], alvo, novo)
            return f"Cargo alterado para {novo}.", [(alvo, f"Seu cargo na guilda {g['nome']} agora é {novo}.")]
        if alvo == g["lider"]:
            raise R("Essa pessoa já é a Líder.")
        gp.passar_lideranca(g, alvo)
        return "Liderança transferida.", [(alvo, f"Você agora é o Líder da guilda {g['nome']}.")]

    if tipo == "guilda_depositar":
        if staff:
            raise R("O Mestre não deposita pela guilda de outros.")
        erro = gp.depositar(user, g, _int(d.get("valor")))
        if erro:
            raise R(erro.replace("**", ""))
        return f"{int(d['valor'])} Mønters depositados no cofre.", avisos

    if tipo == "guilda_sacar":
        if not gerente:
            raise R("Só o Líder e os Oficiais sacam do cofre.")
        limite = None if lider else gp.LIMITE_SAQUE_OFICIAL
        erro = gp.sacar(user, g, _int(d.get("valor")), limite)
        if erro:
            raise R(erro.replace("**", ""))
        return f"{int(d['valor'])} Mønters sacados do cofre.", avisos

    raise R("Tipo de pedido desconhecido.")


async def tratar(ped):
    pe = _pe()
    sol = await pe._perfil_ok(ped["solicitante"])
    if str(sol.get("discord_id") or "") != str(ped["discord_id"]) or not str(ped["discord_id"]).isdigit():
        raise pe._Recusa("O Discord deste pedido não bate com o seu perfil.")
    uid = int(ped["discord_id"])
    msg, avisos = await asyncio.to_thread(_executar, ped, sol.get("papel") == "mestre", uid, sol.get("nome") or "Alguém")
    # avisos no sino do site para quem tem perfil ligado
    for did, texto in avisos:
        try:
            alvo = await pe._um("profiles", f"discord_id=eq.{pe._q(str(did))}", "id")
            if alvo:
                await pe._avisar_sino([alvo["id"]], ped["solicitante"], "guilda", texto)
        except Exception:
            pass
    return msg
