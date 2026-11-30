---
name: clickedu-tutoria
allowed-tools: [mcp__clickedu__get_subjects_and_rosters, mcp__clickedu__get_monthly_attendance, mcp__clickedu__get_class_behaviour, mcp__clickedu__get_class_indicators, mcp__clickedu__get_class_grades, mcp__clickedu__get_class_term_summary, mcp__clickedu__get_class_notes, mcp__clickedu__get_class_personal_data]
description: >-
  Resum de tutoria d'un grup a Clickedu: faltes i retards acumulats per mes o de
  tot el curs, i el registre de comportament. Usa-la quan el profe digui "resum
  mensual acumulat", "resumen de faltas/retrasos", "quants retards porta el
  grup", "acumulat del curs", "qui passa de 5 retards", "incidències del grup /
  conductes de la classe", "informe de tutoria", "indicadors de la classe",
  "com van les notes del grup", "notes de totes les matèries", "resum de
  l'avaluació", "notes finals de la 1a avaluació", "resumen de la evaluación",
  "notas finales del trimestre", "quantes
  suspeses porta", "notas de mi tutoría", "anotacions de la classe", "feina que
  van deixar", "qui té PI", "mesures de diversitat", "medicacions",
  "autoritzacions", "entrevistes concertades", "preparar la junta / sessió
  d'avaluació".
---

# Resum de tutoria (només lectura)

Aquesta skill **no escriu res**. No decideix ni registra sancions: només llegeix
i resumeix perquè el profe decideixi.

## Faltes i retards acumulats

`get_monthly_attendance(class_id, months)` és el «Resum mensual acumulat»:

- Inclou **tots** els alumnes, també els que no tenen cap incidència.
- Per alumne i per mes: `A` (faltes sense justificar), `AJ` (justificades),
  `R` (retards sense justificar), `RJ` (retards justificats) i `sessions`; més
  `totals` i `percentages`. Fila de grup a `class_total`.
- **`R` i `RJ` van separats: no els sumis** per comparar amb llindars de
  retards (els llindars de retards sense justificar es comproven només amb `R`).
- `months`: llista de mesos de dos dígits. Per l'acumulat de tot el curs, passa
  tots els mesos des de `"09"` fins a l'actual (p. ex. `["09","10","11"]`). Sense
  `months`, surt la selecció per defecte de Clickedu, que pot no ser tot el curs.
- El `class_id` surt de `get_subjects_and_rosters` (`clickedu-classes`).

## Comportament del grup

`get_class_behaviour(class_id, date_from, date_to)` retorna els informes de
«Comportament» (incidències i mèrits) del grup per a un rang de dates
(YYYY-MM-DD; per defecte, el curs actual). `status="empty"` vol dir que la
pàgina s'ha llegit i no hi ha res registrat.

Per l'historial dia a dia d'un sol alumne (dates exactes de cada falta, retard,
deures i observacions) usa `clickedu-alumne`.

## Indicadors del grup

`get_class_indicators(class_id, term_id)`: quantes vegades s'ha marcat cada
paràmetre de control de l'aula al grup (comportament, treball, lectura...),
deures fets i no fets (amb %), i faltes i retards del grup. `term_id` (dels
`terms` de la resposta) el limita a una avaluació; sense, tot el curs.

## Notes de totes les matèries

`get_class_grades(class_id, term_ids, student_ids, subject_ids)` és la vista de
tutor: la nota de cada ítem avaluatiu de **totes** les matèries, per alumne.
Per una sola matèria en detall (pesos, notes finals) usa `get_evaluation`.

- Sense filtres: tot el grup, totes les matèries, l'avaluació que Clickedu
  preselecciona. És una resposta gran: per preparar la junta, demana-la per
  avaluació i, si cal, alumne per alumne.
- Els ids vàlids tornen a `options`. Un id que no és del grup dona error, no una
  llista buida.
- `is_section: true` marca els ítems de primer nivell (apartats o ítems sense
  apartat). Una nota buida (`grade: null`) vol dir que no està posada.
- No calculis mitjanes ni suspeses si el profe no t'ho demana, i digues sempre
  de quina avaluació són les notes.

## Resum de l'avaluació (notes finals de totes les matèries)

`get_class_term_summary(class_id, term_id)` és el «Resum de l'avaluació» de
Clickedu (Matèries > Avaluacions > totes les matèries > seleccionar totes >
resum: veure). És la vista per preparar la junta:

- Per alumne, la nota final de cada matèria (`grade`) i el literal (`literal`:
  AE, AN, AS, NA...), amb `failed: true` on Clickedu la marca com a suspesa.
  Les matèries que l'alumne no cursa no hi surten. Una nota buida vol dir que la
  matèria encara no l'ha posada.
- `totals` per alumne són els comptadors de Clickedu: `Tot.` (matèries),
  `N.Ap.` (aprovades), `N.Su.` (suspeses), `N.NA.` (sense nota), `Mit`
  (mitjana) i `P. Ins.` (% d'insuficients). Fes-los servir tal qual; no els
  recalculis.
- `subject_totals` té, per matèria, alumnes, aprovats, suspesos, sense nota,
  nota mitjana i % d'insuficients del grup.
- `term_id` surt de `terms` (1a, 2a, 3a avaluació); sense, la primera.
- Si una matèria té molts alumnes sense nota, digues-ho: el resum encara no és
  complet.

Per les notes de cada ítem avaluatiu (no la final), usa `get_class_grades`.

## Anotacions del grup

`get_class_notes(class_id)`: les anotacions generals que els professors han
deixat al grup (títol, data, professor, matèria, sessió i text), per exemple la
feina per a una sessió de guàrdia.

## Dades personals del grup

`get_class_personal_data(class_id)`: mesures d'atenció a la diversitat (PI,
adaptacions...), medicacions, autoritzacions i entrevistes concertades. Són
dades sensibles: respon només el que el profe pregunta i no les copiïs a cap
altre lloc.
