---
name: clickedu-resum-avaluacio-tutoria
allowed-tools: [mcp__clickedu__get_subjects_and_rosters, mcp__clickedu__get_class_term_summary]
description: >-
  Resum de l'avaluació de la tutoria a Clickedu: la nota final de cada alumne a
  totes les matèries en una avaluació, amb suspeses, mitjanes i % d'insuficients
  per matèria. Usa-la quan el profe digui "resum avaluació tutoria", "resum de
  l'avaluació", "resum de la 1a / 2a / 3a avaluació", "notes finals de 4t D",
  "quantes suspeses porta", "qui suspèn més de 3", "quina matèria té més
  suspesos", "preparar la junta / sessió d'avaluació", "resumen de la
  evaluación de la tutoría", "notas finales de la primera evaluación", "cuántas
  suspende cada alumno", "preparar la junta de evaluación".
---

# Resum de l'avaluació (només lectura)

És el «Resum de l'avaluació» de Clickedu: Matèries > Avaluacions > totes les
matèries > seleccionar totes > resum: veure. Aquesta skill **no escriu res**: no
canvia notes ni fa cap acció d'acta (preacta, escriure, tancar, bloquejar).

1. `get_subjects_and_rosters` → el `class_id` de la tutoria («la meva classe:
   Quart d'ESO-D»). Si el profe en tutoritza més d'una i no diu quina, pregunta.
2. `get_class_term_summary(class_id, term_id)`. `term_id` surt de `terms` (1a,
   2a, 3a avaluació); sense, la primera. Digues sempre de quina avaluació és.

## Què torna

- `students`: per alumne, `grades` per codi de matèria amb `grade` (número),
  `literal` (AE, AN, AS, NA...) i `failed: true` si Clickedu la marca com a
  suspesa. Les matèries que no cursa no hi surten; una nota buida vol dir que la
  matèria encara no l'ha posada.
- `totals` per alumne, els comptadors de Clickedu: `Tot.` (matèries), `N.Ap.`
  (aprovades), `N.Su.` (suspeses), `N.NA.` (sense nota), `Mit` (mitjana) i
  `P. Ins.` (% d'insuficients). Fes-los servir tal qual; no els recalculis.
- `subject_totals`: per matèria, total alumnes, aprovats, suspesos, sense nota,
  nota mitjana i % d'insuficients del grup.
- `subjects`: codi i nom de cada matèria (MAT → Matemàtiques).

## Com presentar-ho

- Per defecte, un resum curt: quants alumnes ho aproven tot i quants en
  suspenen 1, 2, 3 o més; i una taula de matèries amb suspesos, % d'insuficients
  i mitjana, ordenada per suspesos.
- Si alguna matèria té alumnes sense nota (`total no avaluats / sense nota`),
  avisa-ho primer: el resum encara no és complet i les suspeses poden pujar.
- Noms d'alumnes només quan el profe els demana ("qui suspèn més de 3"). Són
  dades d'alumnes: respon al profe i no les copiïs enlloc més.

Per la nota de cada ítem avaluatiu (no la final), o el detall d'una sola matèria,
això és `clickedu-tutoria` (`get_class_grades`) o `clickedu-avaluacio`.
