# ==========================================================================================
#  BLOCO ÚNICO DE INSTALAÇÃO — cole no FINAL do main.py, ANTES de `if __name__ == "__main__":`
#  (substitui todos os blocos de instalação parciais que eu te passei antes; apague os antigos)
#
#  Ordem importa só em dois pontos:
#    1) atividades_painel antes de floresta_painel/oficina_painel (eles reaproveitam as funções dele);
#    2) painel_jogador SEMPRE por último (ele junta os botões de todos os outros).
# ==========================================================================================

import grimorio_painel
import loja_painel
import hp_painel
import carteira_painel
import itens_painel
import procurar_painel
import progresso_painel
import profissao_painel
import atividades_painel
import floresta_painel
import oficina_painel
import encomendas_painel
import guilda_painel
import painel_jogador

grimorio_painel.instalar(bot)
loja_painel.instalar(bot)
hp_painel.instalar(bot)
carteira_painel.instalar(bot)
itens_painel.instalar(bot)
procurar_painel.instalar(bot, cooldowns, CANAL_POR_AMBIENTE, COOLDOWN_SEGUNDOS)
progresso_painel.instalar(bot)
profissao_painel.instalar(bot)
atividades_painel.instalar(bot, CANAL_PESCA, CANAL_MINERACAO)
floresta_painel.instalar(bot, CANAL_POR_AMBIENTE.get("floresta"))   # /cortar /cacar /colher
oficina_painel.instalar(bot)                                         # /forjar /preparar /cozinhar /lapidar /misturar /escrever
encomendas_painel.instalar(bot)
guilda_painel.instalar(bot)

painel_jogador.instalar(bot, globals())   # por último!

# ==========================================================================================
#  COMANDOS QUE EXISTEM DEPOIS DISSO
#   Painel/geral : /painel /grimorio /lojagrimorio /comprargrimorio /meugrimorio /loja /comprar /vender
#                  /inventario /usar /descartar /hp /adicionarhp /removerhp /carteira /level /top /pericia
#                  /procurar
#   Profissões   : /profissao /criar /encomendas
#                  /pescar /minerar            (canais de pesca/mineração)
#                  /cortar /cacar /colher      (canais de Floresta)
#                  /forjar /preparar /cozinhar /lapidar /misturar /escrever   (criação com minigame)
#   Guilda       : /guilda /guilda_criar /guilda_imagem /guilda_ver /guilda_ranking
#                  /guilda_personagem /guilda_personagem_remover
#
#  ARQUIVOS .py QUE PRECISAM ESTAR NA PASTA DO BOT (junto do main.py)
#   grimorio_painel  loja_painel  hp_painel  carteira_painel  itens_painel  procurar_painel
#   progresso_painel  painel_jogador  profissoes_sistema  crafting_sistema  profissao_painel
#   atividades_painel  floresta_painel  oficina_painel  encomendas_painel  guilda_painel  setup_profissoes
#   (os antigos ui_profissoes.py e crafting_ui.py não são mais usados pelos comandos novos)
#
#  DEPENDÊNCIA OPCIONAL: Pillow (pip install pillow) — reduz as imagens das guildas. Sem ele funciona,
#  mas o anexo precisa ter menos de 1,5 MB. No Discloud, coloque `pillow` no requirements.txt.
# ==========================================================================================
