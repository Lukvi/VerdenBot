"""Catálogo de descobertas (gerado). Categorias -> itens, e prêmios em Mønters."""
CATEGORIAS = {
 "Peixes": [
  "Peixe Jhœt",
  "Peixe Dėll Ænder",
  "Peixe Oroke",
  "Peixe Leverkle",
  "Okdre Pixinil",
  "Okdre Turingui",
  "Okdre Quinronem",
  "Peixe Wæralhiquintus"
 ],
 "Minérios": [
  "Ferro",
  "Carvão",
  "Cobre",
  "Prata",
  "Ouro",
  "Ametista",
  "Esmeralda",
  "Enxofre",
  "Rubi",
  "Diamante",
  "Topázio",
  "Safira",
  "Obsidiana"
 ],
 "Plantas": [
  "Erva Comum",
  "Cogumelo Comum",
  "Flor Selvagem",
  "Planta Fermentável",
  "Baga Roxa",
  "Fruto da Lua"
 ],
 "Caça": [
  "Carne Fresca",
  "Pena de Ave",
  "Couro",
  "Osso",
  "Chifre de Cervo",
  "Presa Afiada",
  "Pele de Lobo",
  "Essência Vital",
  "Garra de Urso"
 ],
 "Madeira e seivas": [
  "Madeira",
  "Resina",
  "Fibra Vegetal",
  "Casca de Árvore",
  "Madeira Nobre",
  "Seiva Dourada"
 ]
}
PREMIOS = {"Peixes": 400, "Minérios": 500, "Plantas": 250, "Caça": 350, "Madeira e seivas": 250}
PREMIO_TOTAL = 1000
TODOS = {n for v in CATEGORIAS.values() for n in v}
