# clickedu-mcp

Un servidor [MCP](https://modelcontextprotocol.io) local para que un docente lleve su
día a día en **Clickedu** desde un asistente de IA (Claude, ChatGPT, Antigravity,
Gemini CLI o cualquier cliente MCP): pasar lista, marcar deberes y observaciones,
consultar y poner notas, escribir los comentarios del boletín, seguir a tu grupo de
tutoría y consultar tu horario, el calendario, los mensajes y los archivos. Cada
cambio es una acción que confirmas en el momento.

[Clickedu](https://clickedu.eu) es una plataforma de gestión escolar que usan muchos
centros, cada uno en su propio subdominio (`https://tucentro.clickedu.eu`). Esto se
conecta a **tu propia cuenta de docente** con el mismo inicio de sesión en dos pasos
que usa la web.

Está pensado para funcionar **en tu propio ordenador**. Maneja datos de tus alumnos,
así que funciona en local (stdio) y guarda tus credenciales, el archivo de paso y la
cookie de sesión en tu disco. No se envía nada a ningún sitio salvo al propio
Clickedu.

## Ética y alcance

- Úsalo solo con **tu propia** cuenta y con los permisos que ya te da tu centro.
- Cada cambio es **una acción explícita que confirmas en el momento**. No hay modo
  masivo, ni bucles sobre una clase, ni ejecuciones programadas o autónomas.
- La suplantación de alumnos (`popup_suplantar_alu` de Clickedu) **no está
  implementada** y no se aceptará como contribución.
- Eres responsable de cumplir las normas de protección de datos de tu centro y de tu
  país.

## Instalación para docentes (5 minutos)

Funciona con **Claude** (app de escritorio o Claude Code), **ChatGPT** (app de
escritorio o Codex; la web no) y **Gemini** (Antigravity o Gemini CLI; la app de
Gemini no). Antes de empezar, ten a mano la dirección del Clickedu de tu centro, tu
usuario y contraseña, y el **archivo de paso** (el fichero que subes a Clickedu como
segundo paso para entrar).

**1. Abre el terminal y pega una línea.**

Mac: abre la app *Terminal* (Cmd+Espacio, escribe "Terminal") y pega:

```sh
curl -LsSf https://raw.githubusercontent.com/elehmanndev/clickedu-mcp/main/install.sh | sh
```

Windows: abre *PowerShell* (botón Inicio, escribe "PowerShell") y pega:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://raw.githubusercontent.com/elehmanndev/clickedu-mcp/main/install.ps1 | iex"
```

Te pedirá el idioma, el centro, el usuario, la contraseña y el archivo de paso
(arrástralo a la ventana). Comprobará que puedes entrar y conectará Clickedu a todas
las apps de IA que tengas instaladas.

**2. Cierra del todo la app de IA y vuelve a abrirla.**

**3. Pega este mensaje al asistente:**

```text
Comprueba que tienes conectado Clickedu: dime qué clases tengo hoy y explícame en pocas líneas qué te puedo pedir. Recuerda que cualquier cambio en Clickedu me lo tienes que enseñar antes y no puedes hacerlo sin que yo te lo confirme.
```

Si prefieres hablarle en catalán:

```text
Comprova que tens connectat Clickedu: digues-me quines classes tinc avui i explica'm en poques línies què et puc demanar. Recorda que qualsevol canvi a Clickedu me l'has d'ensenyar abans i no el pots fer sense que jo t'ho confirmi.
```

Para actualizar, vuelve a ejecutar la misma línea del paso 1. Si cambias la
contraseña de Clickedu, ejecuta `clickedu-mcp setup` en el terminal.

### Qué hace el instalador

`install.sh` / `install.ps1` instalan [uv](https://docs.astral.sh/uv/) si no está,
instalan `clickedu-mcp` como herramienta de uv directamente desde el archivo de
GitHub (no hace falta git; uv descarga Python 3.14) y ejecutan `clickedu-mcp setup`.
El setup guarda el inicio de sesión en `~/.clickedu-mcp/` (permisos 600), lo prueba y
después ejecuta `clickedu-mcp connect`, que añade un servidor `clickedu` a cada app
que encuentra. Lo lanza con su ruta absoluta, porque las apps de escritorio no ven el
PATH del terminal.

| App | Configuración MCP | Skills copiadas a |
| --- | --- | --- |
| Claude Desktop | `claude_desktop_config.json` | (usa las instrucciones integradas del servidor) |
| Claude Code | `claude mcp add --scope user` | `~/.claude/skills/` |
| Codex (app de escritorio de ChatGPT, CLI, IDE) | `~/.codex/config.toml` | `~/.agents/skills/` |
| Antigravity (app, CLI, IDE) | `~/.gemini/config/mcp_config.json` | `~/.gemini/config/skills/` |
| Gemini CLI | `~/.gemini/settings.json` | `~/.agents/skills/` |

Antes de editar un archivo guarda una copia `<archivo>.bak`, y si no puede leer un
archivo no lo toca. Si instalas otra app después, vuelve a ejecutar
`clickedu-mcp connect`. Para desinstalarlo: `uv tool uninstall clickedu-mcp`, borra
`~/.clickedu-mcp/`, la entrada `clickedu` de cada app y las carpetas de skills
`clickedu-*`.

> La app de escritorio de ChatGPT funciona: se detecta aunque no la hayas abierto
> nunca y lee el mismo `~/.codex/config.toml` que Codex. Las webs de ChatGPT y de
> Gemini, y la app de escritorio de Gemini, no pueden arrancar un programa en tu
> ordenador, así que no pueden usar esto. Para Gemini, usa Antigravity, la app de
> escritorio de Google que sí puede.

## Qué puede hacer

| Tarea | Puedes pedirle | Herramientas |
| --- | --- | --- |
| Tu día | "qué tengo hoy", "mi horario", "el calendario de la semana" | `get_schedule`, `get_calendar`, `get_session_detail` |
| Clases y alumnos | "mis clases", "la lista de 4º D" | `get_subjects_and_rosters`, `get_roster` |
| Pasar lista | "pasar lista", "pon falta a", "ha llegado tarde" | `get_attendance`, `mark_attendance` |
| Durante la sesión | "no ha hecho los deberes", "ponle una observación y avisa a la familia" | `get_session_notes`, `mark_homework`, `add_observation` |
| Notas | "las notas de la 1ª evaluación", "ponle un 7", "recalcula la nota final" | `get_evaluation`, `set_grade`, `calculate_grades` |
| Columnas de notas | "añade una columna", "cambia el porcentaje", "borra la columna" | `create_evaluation_item`, `update_evaluation_item`, `delete_evaluation_item` |
| Boletín | "comentario del boletín", "con mis frases" | `get_evaluation_phrases`, `set_subject_remark` |
| Un alumno | "el día a día de", "qué faltas tiene" | `get_student_daily` |
| Grupo de tutoría | "resumen mensual acumulado", "indicadores de la clase", "notas de todas las materias", "resumen de la 1ª evaluación", "quién tiene PI", "anotaciones del grupo" | `get_monthly_attendance`, `get_class_behaviour`, `get_class_indicators`, `get_class_grades`, `get_class_term_summary`, `get_class_notes`, `get_class_personal_data` |
| Acciones de tutor | "anota la entrevista", "justifica las faltas de" | `add_tutor_conversation`, `justify_absences` |
| Mensajes y archivos | "mensajes recibidos", "envía un mensaje a la familia de", "documentos" | `get_inbox`, `get_chat_contacts`, `list_message_recipients`, `send_message`, `get_documents`, `get_files` |

## Herramientas

### Lectura

Las lecturas devuelven JSON limpio y nunca cambian nada.

| Herramienta | Página de Clickedu |
| --- | --- |
| **Tu día** | |
| `get_schedule` | `assignatures/el_meu_horari.php` |
| `get_calendar` | `calendari/index.php` (eventos con sus fechas) |
| `get_session_detail(assig, sessio)` | `assignatures/sessio.php` |
| **Clases y asistencia** | |
| `get_subjects_and_rosters` | `go/Index.php?ctr=Subjects/Subjects` |
| `get_roster(class_id)` | `go/Index.php?ctr=Classes/Students&id=` |
| `get_attendance(cgap, sessio, n)` | `assistencia/index.php` (estado actual) |
| `get_session_notes(cgap, sessio)` | `assistencia/index.php` (deberes, observaciones y las demás vistas por alumno de una sesión) |
| **Notas** | |
| `get_evaluation(subject_id, term_id)` | `go/Index.php?ctr=Evaluate/EvaluateTermly` (apartados, actividades, pesos y notas) |
| `get_evaluation_phrases()` | `assignatures/frases_avaluacio.php` (tus frases para los comentarios) |
| **Alumnos y tutoría** | |
| `get_student_daily(alu_id, class_id, date_from, date_to)` | ficha del alumno, "Dia a dia" (cada falta, retraso, deberes y observación por fecha) |
| `get_monthly_attendance(class_id, months)` | `go/Index.php?ctr=Classes/Attendance&do=MonthlyAccumulated` (A / AJ / R / RJ por alumno y mes) |
| `get_class_behaviour(class_id, date_from, date_to)` | `go/Index.php?ctr=Classes/Behaviour` (incidencias y méritos) |
| `get_class_indicators(class_id, term_id)` | `go/Index.php?ctr=Classes/Indicators` (parámetros de aula, deberes y faltas del grupo) |
| `get_class_grades(class_id, term_ids, student_ids, subject_ids)` | `go/Index.php?ctr=Classes/GridItems` (las notas de los ítems de todas las materias por alumno) |
| `get_class_term_summary(class_id, term_id)` | `assignatures/resum_avaluacio.php` ("Resum de l'avaluació": la nota final de cada alumno en cada materia de una evaluación, con los recuentos de Clickedu) |
| `get_class_notes(class_id)` | `go/Index.php?ctr=Classes/Notes` (notas que los docentes han dejado al grupo) |
| `get_class_personal_data(class_id)` | `go/Index.php?ctr=Classes/PersonalData` (medidas de atención a la diversidad, medicación, autorizaciones, entrevistas) |
| **Mensajes y archivos** | |
| `get_inbox` | `go/Index.php?ctr=Communication/Communication` |
| `get_chat_contacts` | `go/Index.php?ctr=Messaging/Chat` |
| `list_message_recipients(query)` | directorio para redactar |
| `get_documents` | `go/Index.php?ctr=Documents/DocumentsRegistry&do=Last` |
| `get_files` | `files/index.php` |

Cada lectura responde con un `status`: `ok` (hay datos), `empty` (se ha leído bien y
no hay nada) o `error` (no se ha podido leer: inicio de sesión, un aviso de Clickedu
como "No disposeu de permisos", una de las pantallas de error de Clickedu o un
problema al interpretar la página). Un error nunca parece una lista vacía.

### Escritura

Las escrituras tienen un control: la primera llamada devuelve una vista previa y solo
una segunda llamada con `confirm=true` guarda. Un alumno, un ítem, una acción cada
vez. Después de guardar, cada escritura vuelve a leer la página para comprobar el
cambio.

| Herramienta | Acción |
| --- | --- |
| **Asistencia y sesión** | |
| `mark_attendance(cgap, sessio, alu_id, status, reason_code, justified, confirm)` | marca a un alumno como `absent`, `late` o `present` en una sesión |
| `mark_homework(cgap, sessio, alu_id, status, note, notify_family, confirm)` | marca los deberes de un alumno como `fets` / `no fets` / `no demanats` en una sesión |
| `add_observation(cgap, sessio, alu_id, text, notify_family, confirm)` | escribe la observación de un alumno en una sesión; opcionalmente marca "Enviar correu electrònic" (envía un correo a la familia) |
| **Notas y boletín** | |
| `set_grade(subject_id, alu_id, item, grade, term_id, confirm)` | pone o borra la nota de un alumno en una actividad, un apartado o la nota final (Avaluar, Guardar); los apartados y la final no se recalculan |
| `calculate_grades(subject_id, alu_id, term_id, confirm)` | recalcula las notas de apartado y la final de un alumno (el botón "calcular" por alumno) y las guarda |
| `set_subject_remark(subject_id, alu_id, text, kind, block, term_id, confirm)` | escribe el comentario de final de evaluación de un alumno, para el boletín (`butlleti`, lo leen las familias) o para el tutor |
| `create_evaluation_item(subject_id, name, code, parent, weight, term_id, confirm)` | añade una columna a la página Avaluar: un apartado, o una actividad dentro de un apartado, con un peso opcional |
| `update_evaluation_item(subject_id, item, name, code, weight, term_id, confirm)` | cambia el nombre, el código o el peso (%) de una columna |
| `delete_evaluation_item(subject_id, item, term_id, confirm)` | borra una columna; Clickedu borra sus notas con ella y la vista previa las cuenta |
| **Tutoría** | |
| `add_tutor_conversation(alu_id, title, text, participants, confirm)` | registra el resumen de una entrevista en la ficha de un alumno tutorado (Converses del tutor); los participantes se marcan pero nunca se les avisa |
| `justify_absences(alu_id, date_from, date_to, keys, include_not_taken, note, confirm)` | justifica las faltas o retrasos de un alumno tutorado en un rango de fechas (Justificar en bloc); opcionalmente también las sesiones en que no se pasó lista |
| **Mensajes** | |
| `send_message(recipient_id, subject, body, confirm)` | envía un mensaje a un destinatario |

`mark_attendance` vuelve a leer todo el formulario de la sesión y cambia solo a ese
alumno, así que no toca la asistencia de nadie más, y después relee la página para
comprobar el cambio.

## Notas

- Los parsers se validaron con el Clickedu de un centro. El inicio de sesión y la
  estructura de las páginas son comunes a todo Clickedu, pero si una página sale vacía
  en tu centro, abre un issue con el HTML (sin datos personales) y se puede ajustar.
- `get_inbox` / `get_chat_contacts` pueden añadir una `note` cuando un módulo es un
  tablón de avisos o una SPA en JSON sin nada que mostrar para tu cuenta.
- `get_class_behaviour` solo se validó con una clase sin nada registrado; los informes
  con datos se leen de forma genérica a partir de las cabeceras de la tabla. Avisa si
  ves algo raro.
- Las escrituras de notas (`set_grade`, `calculate_grades`, `set_subject_remark`) y las
  herramientas de columnas nunca usan "Guardar i tancar matèria", que bloquea la
  materia.
- `get_class_grades` de un grupo entero y de todas las evaluaciones es una respuesta
  muy grande; pide una evaluación o un alumno cada vez.
- Aún no implementado: incidencias y méritos, notas de sesión y de grupo, citas con
  familias, historial de familias y adjuntos.
- `add_observation`, `mark_homework` y `mark_attendance` guardan todo el formulario de
  la sesión como lo hace el botón Guardar de la página, reenviando sin cambios al resto
  de alumnos. Con `notify_family`, es Clickedu quien envía el correo al guardar; la
  página no confirma la entrega.

## Skills para el agente

`skills/` incluye una Agent Skill por tarea docente, para que el asistente se active
con lo que el docente dice de verdad (en catalán y en castellano) y sepa qué
herramientas usar y con qué límites. `clickedu-mcp connect` las copia a todas las apps
instaladas que leen skills (Claude Code, Codex, Antigravity, Gemini CLI).

| Skill | El docente dice | Cubre |
| --- | --- | --- |
| `clickedu-assistencia` | pasar lista · passar llista · marcar falta · quién ha faltado | leer la asistencia y marcar falta o presente (vista previa → confirmación) |
| `clickedu-retards` | marcar retraso/tardanza · posar un retard · ha llegado tarde | marcar retraso (vista previa → confirmación) |
| `clickedu-horari` | mi horario · el meu horari · qué tengo hoy | el horario semanal |
| `clickedu-classes` | mis clases · mis alumnos · lista de clase | materias y listas de clase |
| `clickedu-sessio` | la sesión de · qué toca · contenido de la sesión | el detalle de una sesión |
| `clickedu-missatges` | enviar mensaje a la familia · avisar a | enviar un mensaje (vista previa → confirmación) |
| `clickedu-safata` | mensajes recibidos · mi bandeja · chat | leer la bandeja de entrada y los contactos del chat |
| `clickedu-calendari` | calendario · eventos | eventos del calendario |
| `clickedu-documents` | documentos · archivos · ficheros | documentos y archivos |
| `clickedu-observacions` | pon una observación · avisa a la familia · posa una observació | la observación de un alumno en una sesión, con correo opcional a la familia (vista previa → confirmación) |
| `clickedu-converses` | anota la entrevista · resumen de la entrevista · conversa del tutor | el resumen de una entrevista en la ficha de un alumno tutorado (vista previa → confirmación) |
| `clickedu-justificar` | justificar faltas · justifica les faltes de · justificar en bloque | las faltas o retrasos de un alumno tutorado en un rango de fechas (vista previa → confirmación) |
| `clickedu-deures` | no ha hecho los deberes · falta de deberes · marca deures | los deberes de un alumno en una sesión (vista previa → confirmación) |
| `clickedu-tutoria` | resumen mensual acumulado · indicadores de la clase · notas de todas las materias · quién tiene PI · anotaciones del grupo | grupo de tutoría: A/AJ/R/RJ mensual, conducta, indicadores, notas de todas las materias, notas y datos personales (solo lectura) |
| `clickedu-resum-avaluacio-tutoria` | resumen de evaluación de tutoría · resumen de la 1ª evaluación · cuántas suspende · preparar la junta | grupo de tutoría: la nota final de cada materia por alumno en una evaluación, suspensos, medias por materia y % de insuficientes (solo lectura) |
| `clickedu-alumne` | seguimiento del alumno · día a día · qué faltas tiene · ha hecho los deberes | el día a día de un alumno (solo lectura) |
| `clickedu-avaluacio` | las notas de · ponle un 7 en · posa-li un 7 a · notas de la 1ª evaluación | apartados, actividades, pesos y notas; una nota o el recálculo de un alumno cada vez (vista previa → confirmación) |
| `clickedu-columnes` | añade una columna · cambia el peso · borra la columna · afegeix una columna | crear, renombrar, cambiar el peso o borrar una columna de evaluación cada vez (vista previa → confirmación); borrarla también borra sus notas |
| `clickedu-butlleti` | comentario del boletín · observació del butlletí · nota para el tutor | el comentario de final de evaluación de un alumno, opcionalmente con tus frases guardadas (vista previa → confirmación) |

Las skills de escritura (`clickedu-assistencia`, `clickedu-retards`,
`clickedu-observacions`, `clickedu-deures`, `clickedu-converses`, `clickedu-justificar`,
`clickedu-avaluacio`, `clickedu-columnes`, `clickedu-butlleti`, `clickedu-missatges`)
incluyen la regla de vista previa y confirmación por acción, y las de nada masivo y
nada de suplantación.

## Desarrollo

```sh
git clone https://github.com/elehmanndev/clickedu-mcp
cd clickedu-mcp
uv sync
cp .env.example .env    # o ejecuta: uv run clickedu-mcp setup
uv run python -c "from clickedu_mcp.session import get_session; get_session(); print('login ok')"
```

Las credenciales se leen primero de las variables de entorno, después de
`~/.clickedu-mcp/config.env` y por último de `./.env`. Para registrar una copia local
en una app, apúntala a `uv --directory /RUTA/ABSOLUTA/A/clickedu-mcp run clickedu-mcp`.
El servidor hace el inicio de sesión en dos pasos (usuario y contraseña, y después la
subida del archivo de paso), reutiliza las cookies y vuelve a entrar cuando la sesión
caduca.

## Contribuir

Los PR son bienvenidos, con una regla: eres el autor de lo que envías, puedes
explicarlo y lo has ejecutado. No pongas secretos en el código, los tests ni los
fixtures. No añadas escrituras masivas, ejecuciones autónomas ni suplantación.
Consulta [AGENTS.md](AGENTS.md) para las convenciones de herramientas y skills.

## Licencia

MIT, ver [LICENSE](LICENSE).
