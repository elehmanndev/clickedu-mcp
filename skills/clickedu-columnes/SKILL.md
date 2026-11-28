---
name: clickedu-columnes
allowed-tools: [mcp__clickedu__get_subjects_and_rosters, mcp__clickedu__get_evaluation, mcp__clickedu__create_evaluation_item, mcp__clickedu__update_evaluation_item, mcp__clickedu__delete_evaluation_item]
description: >-
  Crear, modificar i esborrar columnes (ítems, apartats, activitats) de
  l'avaluació d'una assignatura a Clickedu, i canviar-ne els percentatges.
  Usa-la quan el profe digui "afegeix una columna", "crea una activitat",
  "nou ítem", "nou apartat", "canvia el nom de la columna", "canvia el
  percentatge", "posa-li un 20%", "esborra la columna", "elimina l'activitat",
  "añade una columna", "crea una actividad", "cambia el peso", "cambia el
  porcentaje", "renombra la columna", "borra la columna", "elimina la columna".
---

# Columnes de l'avaluació

Les columnes de la pàgina «Avaluar» són els ítems: **apartats** (nivell
superior, pesen sobre la nota final) i **activitats** (dins d'un apartat, pesen
dins de l'apartat).

1. `get_subjects_and_rosters` → `subject_id` de l'assignatura.
2. `get_evaluation(subject_id, term_id)` → `items` amb `item_id`, `code`, `name`,
   `level`, `parent_id` i `weight_percent`.

## Crear

`create_evaluation_item(subject_id, name, code, parent, weight, term_id)`

- `code` és la capçalera de la columna (màxim 20 caràcters, no repetit).
- Sense `parent` crea un apartat; amb `parent` (codi o id d'un apartat) crea
  una activitat dins seu.
- `weight` és opcional (0-100).

## Modificar

`update_evaluation_item(subject_id, item, name, code, weight, term_id)`

- Només canvia el que li passes; la resta queda igual.
- Pes d'un apartat = % sobre la nota final; d'una activitat = % dins l'apartat.
- Clickedu **no reequilibra** els altres percentatges ni recalcula les notes
  guardades (per això hi ha `calculate_grades`, a la skill d'avaluació).
  Si cal que sumin 100, digues-ho al profe i canvia'ls un a un.

## Esborrar

`delete_evaluation_item(subject_id, item, term_id)`

- **Esborra també totes les notes, comentaris i competències de la columna, i
  no es pot desfer.** La previsualització diu quantes notes es perdrien
  (`grades_that_would_be_deleted`): ensenya-ho sempre al profe.
- Un apartat amb activitats dins no es pot esborrar: primer les activitats.

## Regles (totes tres)

- Primer sense `confirm` → **previsualització**, no canvia res. Ensenya-la al
  profe i només si diu que sí, torna a cridar amb `confirm=true`.
- **Una columna per acció i per confirmació.** Mai un bucle ni diverses
  columnes amb un sol "sí".
- La resposta diu `verified: true` quan la relectura mostra el canvi.
