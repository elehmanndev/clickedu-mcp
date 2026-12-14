# clickedu-mcp

A local [MCP](https://modelcontextprotocol.io) server that lets a teacher run their
**Clickedu** daily workflow from an AI assistant (Claude, Codex in the ChatGPT app, Antigravity,
Gemini CLI, or any MCP client): pass the register, mark homework and observations, read and enter
grades, write report-card remarks, follow your tutor group, and read your
schedule, calendar, messages and files. Every write is one action you confirm in
the moment.

[Clickedu](https://clickedu.eu) is a school management platform used by many schools,
each on its own subdomain (`https://yourschool.clickedu.eu`). This talks to **your own
staff account** over the same two-step login the website uses.

It is built to run **on your own machine**. It handles your students' data, so it runs
locally over stdio and keeps your credentials, pass file and session cookie on your own
disk. Nothing is sent anywhere except Clickedu itself.

## Ethics and scope

- Use it only with **your own** account and the access your school already grants you.
- Every write is **one explicit action you confirm in the moment**. There is no bulk
  mode, no loop over a class, and no scheduled/autonomous run.
- Student impersonation (Clickedu's `popup_suplantar_alu`) is **not implemented** and
  will not be accepted as a contribution.
- You are responsible for complying with your school's and your country's data rules.

## Instal·lació per a docents (5 minuts)

Funciona amb **Claude** (app d'escriptori o Claude Code), **ChatGPT** (app
d'escriptori o Codex; la web no) i **Gemini** (Antigravity o Gemini CLI; l'app de Gemini no).
Abans de començar, tingues a mà l'adreça del Clickedu de l'escola, el teu usuari i
contrasenya, i l'**arxiu de pas** (el fitxer que puges a Clickedu com a segon pas per
entrar).

**1. Obre el terminal i enganxa una línia.**

Mac: obre l'app *Terminal* (Cmd+Espai, escriu "Terminal") i enganxa:

```sh
curl -LsSf https://raw.githubusercontent.com/elehmanndev/clickedu-mcp/main/install.sh | sh
```

Windows: obre *PowerShell* (botó Inici, escriu "PowerShell") i enganxa:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/elehmanndev/clickedu-mcp/main/install.ps1 | iex"
```

Et demanarà l'escola, l'usuari, la contrasenya i l'arxiu de pas (arrossega'l a la
finestra). Comprova que pots entrar i connecta Clickedu a totes les apps d'IA que
tinguis instal·lades.

**2. Tanca del tot l'app d'IA i torna-la a obrir.**

**3. Enganxa aquest missatge a l'assistent:**

```text
Comprova que tens connectat Clickedu: digues-me quines classes tinc avui i explica'm en poques línies què et puc demanar. Recorda que qualsevol canvi a Clickedu me l'has d'ensenyar abans i no el pots fer sense que jo t'ho confirmi.
```

Per actualitzar, torna a executar la mateixa línia del pas 1. Si canvies la
contrasenya de Clickedu, executa `clickedu-mcp setup` al terminal.

<details>
<summary><b>Instalación para docentes (castellano)</b></summary>

Funciona con **Claude** (app de escritorio o Claude Code), **ChatGPT** (app
de escritorio o Codex; la web no) y **Gemini** (Antigravity o Gemini CLI; la app de Gemini no).
Ten a mano la dirección del Clickedu del centro, tu usuario y contraseña, y el
**archivo de paso** (el fichero que subes a Clickedu como segundo paso para entrar).

**1. Abre el terminal y pega una línea.** Mac: app *Terminal*. Windows: *PowerShell*.
Usa la misma línea de arriba según tu sistema. Te pedirá el centro, el usuario, la
contraseña y el archivo de paso (arrástralo a la ventana), comprobará que puedes entrar
y conectará Clickedu a las apps de IA que tengas instaladas.

**2. Cierra del todo la app de IA y vuelve a abrirla.**

**3. Pega este mensaje al asistente:**

```text
Comprueba que tienes conectado Clickedu: dime qué clases tengo hoy y explícame en pocas líneas qué te puedo pedir. Recuerda que cualquier cambio en Clickedu me lo tienes que enseñar antes y no puedes hacerlo sin que yo te lo confirme.
```

Para actualizar, vuelve a ejecutar la misma línea del paso 1. Si cambias la contraseña
de Clickedu, ejecuta `clickedu-mcp setup` en el terminal.

</details>

### What the installer does

`install.sh` / `install.ps1` install [uv](https://docs.astral.sh/uv/) if it is
missing, install `clickedu-mcp` as a uv tool straight from the GitHub archive (no git
needed, Python 3.14 is fetched by uv), and run `clickedu-mcp setup`. Setup stores the
login under `~/.clickedu-mcp/` (permissions 600), tests it, and then runs
`clickedu-mcp connect`, which adds a `clickedu` server, launched by its absolute path
because desktop apps do not see the terminal's PATH, to every app it finds:

| App | MCP config | Skills copied to |
| --- | --- | --- |
| Claude Desktop | `claude_desktop_config.json` | (uses the server's built-in instructions) |
| Claude Code | `claude mcp add --scope user` | `~/.claude/skills/` |
| Codex (ChatGPT desktop app, CLI, IDE) | `~/.codex/config.toml` | `~/.agents/skills/` |
| Antigravity (app, CLI, IDE) | `~/.gemini/config/mcp_config.json` | `~/.gemini/config/skills/` |
| Gemini CLI | `~/.gemini/settings.json` | `~/.agents/skills/` |

Every file it edits is backed up as `<file>.bak` first, and a file it cannot parse is
left untouched. Run `clickedu-mcp connect` again after installing a new app. To remove
it: `uv tool uninstall clickedu-mcp`, delete `~/.clickedu-mcp/`, the `clickedu` entry
in each app and the `clickedu-*` skill folders.

> The ChatGPT desktop app works (it is detected even if never opened, and reads the
> same `~/.codex/config.toml` as Codex). The ChatGPT and Gemini websites, and the
> Gemini desktop app, cannot start a program on your computer, so they cannot use
> this; for Gemini use Antigravity, Google's desktop app that can.

## What it does

| Task | You can ask | Tools |
| --- | --- | --- |
| Your day | "què tinc avui", "el meu horari", "calendari de la setmana" | `get_schedule`, `get_calendar`, `get_session_detail` |
| Classes and students | "les meves classes", "llista de 4t D" | `get_subjects_and_rosters`, `get_roster` |
| Register | "passar llista", "marca falta a", "ha arribat tard" | `get_attendance`, `mark_attendance` |
| During a session | "no ha fet els deures", "posa-li una observació i avisa la família" | `get_session_notes`, `mark_homework`, `add_observation` |
| Grades | "les notes de la 1a avaluació", "posa-li un 7", "recalcula la nota final" | `get_evaluation`, `set_grade`, `calculate_grades` |
| Grade columns | "afegeix una columna", "canvia el percentatge", "esborra la columna" | `create_evaluation_item`, `update_evaluation_item`, `delete_evaluation_item` |
| Report card | "observació del butlletí", "amb les meves frases" | `get_evaluation_phrases`, `set_subject_remark` |
| One student | "dia a dia de", "quines faltes té" | `get_student_daily` |
| Tutor group | "resum mensual acumulat", "indicadors de la classe", "notes de totes les matèries", "resum de la 1a avaluació", "qui té PI", "anotacions del grup" | `get_monthly_attendance`, `get_class_behaviour`, `get_class_indicators`, `get_class_grades`, `get_class_term_summary`, `get_class_notes`, `get_class_personal_data` |
| Tutor actions | "anota l'entrevista", "justifica les faltes de" | `add_tutor_conversation`, `justify_absences` |
| Messages and files | "missatges rebuts", "envia un missatge a la família de", "documents" | `get_inbox`, `get_chat_contacts`, `list_message_recipients`, `send_message`, `get_documents`, `get_files` |

## Tools

### Read

Reads return clean JSON and never change anything.

| Tool | Clickedu page |
| --- | --- |
| **Your day** | |
| `get_schedule` | `assignatures/el_meu_horari.php` |
| `get_calendar` | `calendari/index.php` (events with their dates) |
| `get_session_detail(assig, sessio)` | `assignatures/sessio.php` |
| **Classes and register** | |
| `get_subjects_and_rosters` | `go/Index.php?ctr=Subjects/Subjects` |
| `get_roster(class_id)` | `go/Index.php?ctr=Classes/Students&id=` |
| `get_attendance(cgap, sessio, n)` | `assistencia/index.php` (current state) |
| `get_session_notes(cgap, sessio)` | `assistencia/index.php` (homework, observation and other per-student views of a session) |
| **Grades** | |
| `get_evaluation(subject_id, term_id)` | `go/Index.php?ctr=Evaluate/EvaluateTermly` (sections, activities, weights, grades) |
| `get_evaluation_phrases()` | `assignatures/frases_avaluacio.php` (your own phrases for remarks) |
| **Students and tutor group** | |
| `get_student_daily(alu_id, class_id, date_from, date_to)` | student file "Dia a dia" (each absence, late, homework, observation by date) |
| `get_monthly_attendance(class_id, months)` | `go/Index.php?ctr=Classes/Attendance&do=MonthlyAccumulated` (A / AJ / R / RJ per student and month) |
| `get_class_behaviour(class_id, date_from, date_to)` | `go/Index.php?ctr=Classes/Behaviour` (incidents and merits) |
| `get_class_indicators(class_id, term_id)` | `go/Index.php?ctr=Classes/Indicators` (classroom parameters, homework and absences of the group) |
| `get_class_grades(class_id, term_ids, student_ids, subject_ids)` | `go/Index.php?ctr=Classes/GridItems` (every subject's item grades per student) |
| `get_class_term_summary(class_id, term_id)` | `assignatures/resum_avaluacio.php` ("Resum de l'avaluació": every student's final grade per subject for one term, with Clickedu's counts) |
| `get_class_notes(class_id)` | `go/Index.php?ctr=Classes/Notes` (notes teachers left for the group) |
| `get_class_personal_data(class_id)` | `go/Index.php?ctr=Classes/PersonalData` (diversity measures, medications, authorisations, interviews) |
| **Messages and files** | |
| `get_inbox` | `go/Index.php?ctr=Communication/Communication` |
| `get_chat_contacts` | `go/Index.php?ctr=Messaging/Chat` |
| `list_message_recipients(query)` | compose directory |
| `get_documents` | `go/Index.php?ctr=Documents/DocumentsRegistry&do=Last` |
| `get_files` | `files/index.php` |

Every read answers with a `status`: `ok` (has data), `empty` (read fine, nothing
there) or `error` (could not read: login, a Clickedu alert such as "No disposeu de
permisos", one of Clickedu's full-page error screens, or a parsing problem). An
error never looks like an empty list.

### Write

Writes are gated: the first call returns a preview, and only a second call with
`confirm=true` saves. One student, one item, one action at a time. Each write
re-reads the page afterwards to verify the change.

| Tool | Action |
| --- | --- |
| **Register and session** | |
| `mark_attendance(cgap, sessio, alu_id, status, reason_code, justified, confirm)` | set one student `absent`, `late` or `present` for one session |
| `mark_homework(cgap, sessio, alu_id, status, note, notify_family, confirm)` | set one student's homework `fets` / `no fets` / `no demanats` for one session |
| `add_observation(cgap, sessio, alu_id, text, notify_family, confirm)` | write one student's observation for one session; optionally tick "Enviar correu electrònic" (emails the family) |
| **Grades and report card** | |
| `set_grade(subject_id, alu_id, item, grade, term_id, confirm)` | set or clear one student's grade for one activity, section or the final grade (Avaluar, Guardar); sections and final are not recalculated |
| `calculate_grades(subject_id, alu_id, term_id, confirm)` | recalculate one student's section and final grades (the per-student "calcular" button) and save them |
| `set_subject_remark(subject_id, alu_id, text, kind, block, term_id, confirm)` | write one student's end-of-term subject remark, for the report card (`butlleti`, families read it) or the tutor |
| `create_evaluation_item(subject_id, name, code, parent, weight, term_id, confirm)` | add one column to the Avaluar page: a section, or an activity inside a section, with an optional weight |
| `update_evaluation_item(subject_id, item, name, code, weight, term_id, confirm)` | rename one column, change its code or its weight (%) |
| `delete_evaluation_item(subject_id, item, term_id, confirm)` | delete one column; Clickedu deletes its grades with it, and the preview counts them |
| **Tutor** | |
| `add_tutor_conversation(alu_id, title, text, participants, confirm)` | record one interview summary in a tutored student's file (Converses del tutor); participants ticked, never notified |
| `justify_absences(alu_id, date_from, date_to, keys, include_not_taken, note, confirm)` | justify one tutored student's absences/lates in a date range (Justificar en bloc); optionally also sessions where the register was not taken |
| **Messages** | |
| `send_message(recipient_id, subject, body, confirm)` | send one message to one recipient |

`mark_attendance` re-reads the whole session form and flips only the one student, so
no one else's attendance is touched, then re-reads the page to verify the change.

## Notes

- Parsers were validated against one school's Clickedu instance. The login flow and
  page structure are shared across Clickedu, but if a page parses empty on your school,
  open an issue with the (redacted) HTML and it can be adjusted.
- `get_inbox` / `get_chat_contacts` may add a `note` when a module is a broadcast hub
  or a JSON SPA with nothing to show for your account.
- `get_class_behaviour` was only validated on a class with nothing recorded; filled
  reports are read generically from their table headers. Report any odd output.
- Grade writes (`set_grade`, `calculate_grades`, `set_subject_remark`) and the
  column tools never use "Guardar i tancar matèria", which locks the subject.
- `get_class_grades` for a whole group over every term is a large answer; ask for
  one term or one student at a time.
- Not implemented yet: behaviour incidents and merits, session and group notes,
  parent interview scheduling, family history and attachments.
- `add_observation`, `mark_homework` and `mark_attendance` save the whole session
  form the way the page's Guardar button does, replaying every other student
  unchanged. With `notify_family`, Clickedu itself sends the email on save; the page
  does not confirm delivery.

## Agent skills

`skills/` ships one Agent Skill per teacher task, so the assistant is triggered by
what a teacher actually says (in Catalan and Spanish) and knows the right tool
chain and guardrails. `clickedu-mcp connect` copies them to every installed app that
reads skills (Claude Code, Codex, Antigravity, Gemini CLI).

| Skill | Teacher says | Covers |
| --- | --- | --- |
| `clickedu-assistencia` | passar llista · pasar lista · marcar falta · qui ha faltat | read attendance + mark absent/present (preview → confirm) |
| `clickedu-retards` | posar un retard · marcar retraso/tardanza · ha arribat tard | mark late (preview → confirm) |
| `clickedu-horari` | el meu horari · mi horario · què tinc avui | the weekly schedule |
| `clickedu-classes` | les meves classes · mis alumnos · llista de classe | subjects and class rosters |
| `clickedu-sessio` | la sessió de · què toca · contingut de la sessió | one session's detail |
| `clickedu-missatges` | enviar missatge a família · avisar a | send one message (preview → confirm) |
| `clickedu-safata` | missatges rebuts · mi bandeja · xat | read inbox and chat contacts |
| `clickedu-calendari` | calendari · eventos | calendar events |
| `clickedu-documents` | documents · arxius · ficheros | documents and files |
| `clickedu-observacions` | posa una observació · avisa la família · pon una observación | one student's session observation, optional family email (preview → confirm) |
| `clickedu-converses` | anota l'entrevista · resum de l'entrevista · conversa del tutor | one interview summary in a tutored student's file (preview → confirm) |
| `clickedu-justificar` | justifica les faltes de · justificar en bloc · justificar faltas | one tutored student's absences/lates in a date range (preview → confirm) |
| `clickedu-deures` | no ha fet els deures · falta de deberes · marca deures | one student's homework for a session (preview → confirm) |
| `clickedu-tutoria` | resum mensual acumulat · indicadors de la classe · notes de totes les matèries · qui té PI · anotacions del grup | tutor group: monthly A/AJ/R/RJ, behaviour, indicators, cross-subject grades, notes and personal data (read-only) |
| `clickedu-resum-avaluacio-tutoria` | resum avaluació tutoria · resum de la 1a avaluació · quantes suspeses porta · preparar la junta | tutor group: every subject's final grade per student for one term, failed counts, per-subject averages and % insufficient (read-only) |
| `clickedu-alumne` | seguiment de l'alumne · dia a dia · quines faltes té · ha fet els deures | one student's day-by-day log (read-only) |
| `clickedu-avaluacio` | les notes de · posa-li un 7 a · ponle un 7 en · notas de la 1ª evaluación | sections, activities, weights and grades; one grade or one student's recalculation at a time (preview → confirm) |
| `clickedu-columnes` | afegeix una columna · canvia el percentatge · esborra la columna · añade una columna · cambia el peso | create, rename, reweight or delete one evaluation column at a time (preview → confirm); deleting also deletes its grades |
| `clickedu-butlleti` | observació del butlletí · comentario del boletín · nota per al tutor | one student's end-of-term subject remark, optionally in your saved phrases (preview → confirm) |

Write skills (`clickedu-assistencia`, `clickedu-retards`, `clickedu-observacions`, `clickedu-deures`, `clickedu-converses`, `clickedu-justificar`, `clickedu-avaluacio`, `clickedu-columnes`, `clickedu-butlleti`, `clickedu-missatges`)
encode the per-action preview-then-confirm and the no-bulk / no-impersonation rules.

## Development

```sh
git clone https://github.com/elehmanndev/clickedu-mcp
cd clickedu-mcp
uv sync
cp .env.example .env    # or run: uv run clickedu-mcp setup
uv run python -c "from clickedu_mcp.session import get_session; get_session(); print('login ok')"
```

Credentials are read from real environment variables first, then
`~/.clickedu-mcp/config.env`, then `./.env`. To register a checkout in an app, point
it at `uv --directory /ABSOLUTE/PATH/TO/clickedu-mcp run clickedu-mcp`. The server
performs the two-step login (username/password, then pass-file upload), reuses the
cookie jar, and re-logs in when the session expires.

## Contributing

PRs welcome, with one rule: you are the author of what you submit and can explain and
have run it. Keep secrets out of code, tests and fixtures. Do not add bulk writes,
autonomous runs, or impersonation. See [AGENTS.md](AGENTS.md) for the tool and skill
conventions.

## License

MIT, see [LICENSE](LICENSE).
