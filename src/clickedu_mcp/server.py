"""Clickedu personal MCP server (stdio). Read tools + per-action-gated write tools.

Runs locally on the teacher's own machine against their own staff account.
No student impersonation. Every write requires an explicit confirm=True after a
preview; no bulk writes, no loops, no autonomous runs.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from mcp.server.fastmcp import FastMCP

from . import parse
from .session import ClickeduSession, LoginError, get_session

INSTRUCTIONS = """\
Clickedu tools for a teacher's own account. Answer in the teacher's language
(usually Catalan or Spanish) and in plain words: the teacher is not technical.

- Reads are free. Every write (attendance, homework, observations, grades,
  columns, remarks, messages, justifications) is one action: call it first
  without confirm, show the teacher the preview in plain words, and only call it
  again with confirm=true after the teacher says yes to that exact change.
- Never loop a write over a class or a list of students, never chain writes the
  teacher did not ask for one by one, and never impersonate a student.
- If a write offers to email the family, say so in the preview.
- A result with status "error" means Clickedu could not be read: say so, never
  present it as an empty list. A login error usually means the password changed:
  tell the teacher to run `clickedu-mcp setup` again in a terminal.
"""

mcp = FastMCP("clickedu", instructions=INSTRUCTIONS)


def _ok(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _err(msg: str) -> str:
    return json.dumps({"error": msg}, ensure_ascii=False, indent=2)


def _s() -> ClickeduSession:
    return get_session()


_LIST_KEYS = ("events", "sessions", "students", "subjects", "messages", "entries",
              "contacts", "documents", "items", "recipients", "incidents",
              "evaluations", "students")


def _read(path: str, parser, post: list | None = None) -> str:
    """Fetch a page and parse it, tagging the result with a status so the agent
    can tell 'nothing there' from 'could not read the page':
    status = "ok" (has data), "empty" (page read fine, no rows) or "error".
    If post is given, the page is requested with that form data (read-only
    search/filter forms only, never a save action)."""
    try:
        html = _s().post(path, data=post) if post is not None else _s().get(path)
    except LoginError as e:
        return _ok({"status": "error", "error": f"login: {e}"})
    err = parse.page_error(html) or parse.unexpected_error_page(html)
    if err:
        return _ok({"status": "error", "error": f"Clickedu said: {err}", "page": path})
    try:
        data = parser(html)
    except Exception as e:  # noqa: BLE001 - surface parser breakage, don't hide it
        return _ok({"status": "error", "error": f"could not parse the page: {e}", "page": path})
    lists = [data[k] for k in _LIST_KEYS if isinstance(data.get(k), list)]
    data["status"] = "empty" if lists and not any(lists) else "ok"
    return _ok(data)


# =====================================================================
# READ TOOLS
# =====================================================================
@mcp.tool()
def get_schedule() -> str:
    """Your weekly teaching timetable: each class session with day, time, subject,
    group, room, co-teachers, and a link to the session detail."""
    return _read("assignatures/el_meu_horari.php", parse.parse_schedule)


@mcp.tool()
def get_calendar(view: str = "week", date: str = "") -> str:
    """Your Clickedu calendar events, each with date (YYYY-MM-DD), time, title,
    owner and event_id. view is "week" (default) or "month"; date (YYYY-MM-DD)
    picks the week/month to show, default today."""
    if view not in ("week", "month"):
        return _err('view must be "week" or "month".')
    q = f"calendari/index.php?view={view}"
    if date:
        d = date.replace("-", "")
        if not re.fullmatch(r"\d{8}", d):
            return _err("date must be YYYY-MM-DD.")
        q += f"&date={d}"
    return _read(q, parse.parse_calendar)


@mcp.tool()
def get_subjects_and_rosters() -> str:
    """Your subjects and class groups, with the class_id for each so you can pull a
    roster with get_roster, plus your tutor/course tool links."""
    return _read("go/Index.php?ctr=Subjects/Subjects", parse.parse_subjects)


@mcp.tool()
def get_roster(class_id: str) -> str:
    """The student roster for one class group. class_id comes from
    get_subjects_and_rosters (the Classes/Students id)."""
    cid = str(class_id).strip()
    if not cid.isdigit():
        return _err("class_id must be numeric.")
    return _read(f"go/Index.php?ctr=Classes/Students&id={cid}", parse.parse_roster)


@mcp.tool()
def get_session_detail(assig: str, sessio: str) -> str:
    """Detail for one class session (content, valoracio fields, attendance link).
    assig and sessio come from a session_link in get_schedule."""
    a, se = str(assig).strip(), str(sessio).strip()
    if not (a.isdigit() and se.isdigit()):
        return _err("assig and sessio must be numeric.")
    return _read(f"assignatures/sessio.php?assig={a}&sessio={se}", parse.parse_session)


@mcp.tool()
def get_attendance(cgap: str, sessio: str, n: int = 0) -> str:
    """Read the CURRENT attendance state for one session: each student with their
    status (present / absent / late), reason, and justified flag. cgap and
    sessio come from the attendance_link in get_session_detail
    (assistencia/index.php?cgap=...&sessio=...&n=...). Read-only."""
    c, se = str(cgap).strip(), str(sessio).strip()
    if not (c.isdigit() and se.isdigit()):
        return _err("cgap and sessio must be numeric.")
    q = f"assistencia/index.php?cgap={c}&sessio={se}"
    if n:
        q += f"&n={int(n)}"
    return _read(q, parse.parse_attendance_state)


@mcp.tool()
def get_inbox() -> str:
    """Your communications inbox (Communication module)."""
    return _read("go/Index.php?ctr=Communication/Communication", parse.parse_messages)


@mcp.tool()
def get_chat_contacts() -> str:
    """Your chat contacts (Messaging/Chat)."""
    return _read("go/Index.php?ctr=Messaging/Chat", parse.parse_chat_contacts)


@mcp.tool()
def get_documents() -> str:
    """Your most recent documents (Documents registry)."""
    return _read("go/Index.php?ctr=Documents/DocumentsRegistry&do=Last", parse.parse_documents)


@mcp.tool()
def get_files() -> str:
    """Your files area (files/index.php)."""
    return _read("files/index.php", parse.parse_files)


@mcp.tool()
def get_student_daily(
    alu_id: str, class_id: str, date_from: str = "", date_to: str = ""
) -> str:
    """Day-by-day log of ONE student ('Dia a dia' in the student file): every
    recorded absence, justified absence, late, justified late, homework done/not
    done, work and behaviour item and teacher observation, each with date, time,
    subject and result, plus a count summary.

    alu_id comes from get_roster, class_id from get_subjects_and_rosters.
    date_from / date_to are YYYY-MM-DD; default is the whole current school year.
    Read-only."""
    alu, cid = str(alu_id).strip(), str(class_id).strip()
    if not (alu.isdigit() and cid.isdigit()):
        return _err("alu_id and class_id must be numeric.")
    dates = []
    for d in (date_from, date_to):
        if d and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            return _err("dates must be YYYY-MM-DD.")
        dates.append(d.replace("-", "/") if d else "")
    # The school-year id (ce) is the selected option of the student file.
    try:
        fitxa = _s().get(f"assignatures/fitxa_alumne.php?alum={alu}&p=diaadia")
    except LoginError as e:
        return _ok({"status": "error", "error": f"login: {e}"})
    err = parse.page_error(fitxa)
    if err:
        return _ok({"status": "error", "error": f"Clickedu said: {err}"})
    m = re.search(rf'value="(\d+)_{cid}"', fitxa)
    if not m:
        return _ok({"status": "error",
                    "error": f"student {alu} has no school year in class {cid}"})
    ce = m.group(1)
    start = dates[0] or ""
    end = dates[1] or ""
    form = [
        ("ajax", "continc_detalls"), ("id_usuari", alu),
        ("data_inicial", start), ("data_final", end),
        ("tipus_assistencia", "sessio"), ("materia_actual", ""),
        ("numero_avaluacio", ""), ("total_avaluacions_alumne", "3"),
        ("id_classe", cid), ("ce", ce), ("mostrartot", "true"),
        ("datainitriada", start), ("datafitriada", end),
    ] + [("array_tipus_parametres_mostrar[]", x) for x in ("4", "4", "1", "2", "4", "3")]
    return _read("includes/include_fitxa_alumne/diaadia_ajax.php",
                 parse.parse_student_daily, post=form)


@mcp.tool()
def get_class_behaviour(class_id: str, date_from: str = "", date_to: str = "") -> str:
    """Behaviour record ('Comportament': incidències and mèrits) of one class
    group for a date range, as Clickedu's reports. status "empty" means the page
    was read and there is nothing recorded in that range. Read-only: it never
    creates or changes an incident or sanction.

    class_id from get_subjects_and_rosters; dates YYYY-MM-DD, default the current
    school year. For one student's day-by-day items (behaviour notes included)
    use get_student_daily."""
    cid = str(class_id).strip()
    if not cid.isdigit():
        return _err("class_id must be numeric.")
    form = []
    for name, d in (("dataIni", date_from), ("dataFi", date_to)):
        if d:
            m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", d)
            if not m:
                return _err("dates must be YYYY-MM-DD.")
            form.append((name, f"{m.group(3)}/{m.group(2)}/{m.group(1)}"))
    path = f"go/Index.php?ctr=Classes/Behaviour&do=Index&id={cid}"
    return _read(path, parse.parse_class_behaviour, post=form or None)


@mcp.tool()
def get_evaluation(subject_id: str, term_id: str = "") -> str:
    """Read the 'Avaluar' page of one subject for one term: its sections and
    activities with their weights (%), and every grade already entered, per
    student and activity. Read-only; it never saves anything.

    subject_id is the assignatura id (the number in the 'EvaluateTermly&id='
    link that get_subjects_and_rosters returns, e.g. 3376). term_id picks the
    term (ids are listed in the answer as term_ids); omit it for the current one.
    Grades come from Clickedu as entered; a final grade that Clickedu computes in
    the page is not stored until the teacher saves, so it may be missing here."""
    sid, trm = str(subject_id).strip(), str(term_id).strip()
    if not sid.isdigit() or (trm and not trm.isdigit()):
        return _err("subject_id and term_id must be numeric.")
    q = f"go/Index.php?ctr=Evaluate/EvaluateTermly&id={sid}" + (f"&trm={trm}" if trm else "")
    try:
        page = _s().get(q)
        grades_raw = _s().get(f"go/Index.php?ctr=Evaluate/EvaluateTermly&do=GetGrades&id={sid}&&trm={trm}")
    except LoginError as e:
        return _ok({"status": "error", "error": f"login: {e}"})
    err = parse.page_error(page)
    if err:
        return _ok({"status": "error", "error": f"Clickedu said: {err}", "page": q})
    try:
        data = parse.parse_evaluation_structure(page)
        grades = json.loads(grades_raw or "[]")
    except Exception as e:  # noqa: BLE001
        return _ok({"status": "error", "error": f"could not parse the evaluation: {e}"})
    names = {i["item_id"]: (i["code"] or i["name"]) for i in data["items"]}
    names[sid] = "final"  # the subject-level grade is keyed by the subject id
    by_student: dict[str, dict] = {s["alu_id"]: {"name": s["name"], "grades": {}}
                                   for s in data["students"]}
    for g in grades if isinstance(grades, list) else []:
        alu = str(g.get("id_alumne"))
        item = str(g.get("id_criteri"))
        val = g.get("nota_mod") if g.get("nota_mod") is not None else g.get("nota")
        if val is None and g.get("text"):
            val = g.get("text")
        rec = by_student.setdefault(alu, {"name": "", "grades": {}})
        rec["grades"][names.get(item, item)] = val
    data["grades"] = [{"alu_id": k, **v} for k, v in by_student.items()]
    data["grades_entered"] = sum(
        1 for v in by_student.values() for g in v["grades"].values() if g is not None
    )
    data["status"] = "ok" if data["items"] else "empty"
    return _ok(data)


@mcp.tool()
def get_monthly_attendance(class_id: str, months: list[str] | None = None) -> str:
    """'Resum mensual acumulat' for one class group: every student on the list
    (also those with no incidents), per month and in total, with A (unjustified
    absences), AJ (justified absences), R (unjustified lates), RJ (justified
    lates) and number of sessions, plus percentages. R and RJ are separate.

    class_id comes from get_subjects_and_rosters. months is a list of two-digit
    month numbers ("09", "10", ...); omit it to get Clickedu's default selection.
    To get the whole school year so far, pass every month from "09" to the current
    one. Read-only."""
    cid = str(class_id).strip()
    if not cid.isdigit():
        return _err("class_id must be numeric.")
    path = f"go/Index.php?ctr=Classes/Attendance&do=MonthlyAccumulated&id={cid}"
    if not months:
        return _read(path, parse.parse_monthly_accumulated)
    ms = [str(m).strip().zfill(2) for m in months]
    if not all(re.fullmatch(r"(0[1-9]|1[0-2])", m) for m in ms):
        return _err('months must be two-digit month numbers, e.g. ["09","10","11"].')
    form = [("mesos[]", m) for m in ms] + [("export", "0")]
    return _read(path, parse.parse_monthly_accumulated, post=form)


def _class_id(class_id: str) -> str | None:
    cid = str(class_id).strip()
    return cid if cid.isdigit() else None

@mcp.tool()
def get_class_indicators(class_id: str, term_id: str = "") -> str:
    """'Indicadors generals de la classe' of a class you tutor: how many times
    each classroom control parameter was recorded for the group (behaviour,
    work, reading...), homework done / not done (with %), and the group's
    absences and lates (justified or not). term_id narrows it to one term
    (ids listed in the answer as terms); omit it for the whole school year.
    Read-only. class_id from get_subjects_and_rosters ('la meva classe')."""
    cid = _class_id(class_id)
    trm = str(term_id).strip()
    if not cid or (trm and not trm.isdigit()):
        return _err("class_id and term_id must be numeric.")
    path = f"go/Index.php?ctr=Classes/Indicators&do=Index&id={cid}"
    return _read(path, parse.parse_class_indicators, post=[("aval", trm)] if trm else None)

@mcp.tool()
def get_class_personal_data(class_id: str) -> str:
    """'Dades personals' of a class you tutor: attention-to-diversity measures
    (PI, adaptations, simultaneous studies...) with dates and remarks,
    medications, authorisations and arranged parent interviews. This is
    sensitive student data: use it to answer the teacher, do not copy it
    elsewhere. Read-only."""
    cid = _class_id(class_id)
    if not cid:
        return _err("class_id must be numeric.")
    return _read(f"go/Index.php?ctr=Classes/PersonalData&do=Index&id={cid}",
                 parse.parse_class_personal_data)

@mcp.tool()
def get_class_notes(class_id: str) -> str:
    """'Anotacions' of a class you tutor: the general notes teachers left for
    the group (title, date, teacher, subject, session and text), for example the
    work set for a session when the teacher was away. Read-only."""
    cid = _class_id(class_id)
    if not cid:
        return _err("class_id must be numeric.")
    return _read(f"go/Index.php?ctr=Classes/Notes&do=Index&id={cid}", parse.parse_class_notes)

@mcp.tool()
def get_class_grades(class_id: str, term_ids: list[str] | None = None,
                     student_ids: list[str] | None = None,
                     subject_ids: list[str] | None = None) -> str:
    """'Notes dels ítems avaluatius' of a class you tutor: every student's grade
    in every evaluation item of every subject (not only yours), per term. It is
    the tutor's cross-subject view; get_evaluation reads one subject in depth.

    Without filters it covers all students and subjects of the group for the
    first term Clickedu preselects (usually the current one). term_ids,
    student_ids and subject_ids narrow or widen it; valid ids come back as
    options. A whole class over all terms is large: ask for one student or one
    term at a time. Read-only: it runs the page's search, never a save."""
    cid = _class_id(class_id)
    if not cid:
        return _err("class_id must be numeric.")
    lists = {"term_ids": term_ids or [], "student_ids": student_ids or [], "subject_ids": subject_ids or []}
    for k, v in lists.items():
        if not all(str(x).strip().isdigit() for x in v):
            return _err(f"{k} must be numeric ids.")
    path = f"go/Index.php?ctr=Classes/GridItems&do=Index&id={cid}"
    try:
        page = _s().get(path)
    except LoginError as e:
        return _ok({"status": "error", "error": f"login: {e}"})
    err = parse.page_error(page) or parse.unexpected_error_page(page)
    if err:
        return _ok({"status": "error", "error": f"Clickedu said: {err}", "page": path})
    opts = parse.grid_items_options(page)
    valid = {"term_ids": {o["id"] for o in opts["terms"]},
             "student_ids": {o["id"] for o in opts["students"]},
             "subject_ids": {o["id"] for o in opts["subjects"]}}
    for k, v in lists.items():
        bad = [x for x in v if str(x).strip() not in valid[k]]
        if bad:
            return _ok({"status": "error", "error": f"{k} not in this class: {bad}", "options": opts})
    soup_terms = re.findall(r'name="avaluacions\[\]".*?</select>', page, re.S)
    preselected = re.findall(r'<option value="(\d+)" SELECTED', soup_terms[0]) if soup_terms else []
    terms = [str(x).strip() for x in lists["term_ids"]] or preselected[:1] or [o["id"] for o in opts["terms"]][:1]
    students = [str(x).strip() for x in lists["student_ids"]] or [o["id"] for o in opts["students"]]
    subjects = [str(x).strip() for x in lists["subject_ids"]] or [o["id"] for o in opts["subjects"]]
    form = ([("alumnes[]", a) for a in students] + [("avaluacions[]", t) for t in terms]
            + [("markType", "1"), ("showAll", "1")] + [("assignatures[]", s) for s in subjects])
    out = json.loads(_read(path, parse.parse_grid_items, post=form))
    if out.get("status") != "error":
        out["options"] = opts
        out["terms_read"] = terms
        if not any(i.get("grade") for st in out.get("students", []) for sb in st["subjects"] for i in sb["items"]):
            out["status"] = "empty"
    return json.dumps(out, ensure_ascii=False, separators=(",", ":"))

@mcp.tool()
def get_class_term_summary(class_id: str, term_id: str = "") -> str:
    """'Resum de l'avaluació' of a class you tutor: every student's final grade
    in every subject for one term, as Clickedu shows it in Matèries >
    Avaluacions > totes les matèries > seleccionar totes > resum: veure.

    Per student: grade and literal (AE, AN, AS, NA...) per subject code,
    failed=True where Clickedu marks a failed final grade, and Clickedu's own
    counts (Tot., N.Ap., N.Su., N.NA., Mit, P. Ins.). Subjects a student does not
    take are left out. subject_totals has the group's per-subject counts,
    averages and % insufficient. term_id from the answer's terms (omit for the
    first term). Read-only: it opens the summary, it never edits a grade."""
    cid = _class_id(class_id)
    trm = str(term_id).strip()
    if not cid or (trm and not trm.isdigit()):
        return _err("class_id and term_id must be numeric.")
    path = f"assignatures/avaluacions.php?c={cid}&t=tot"
    try:
        page = _s().get(path)
    except LoginError as e:
        return _ok({"status": "error", "error": f"login: {e}"})
    err = parse.page_error(page) or parse.unexpected_error_page(page)
    if err:
        return _ok({"status": "error", "error": f"Clickedu said: {err}", "page": path})
    form = parse.term_summary_form(page)
    terms = form["terms"]
    if not form["hidden"] or not terms:
        return _ok({"status": "error", "error": "no evaluations form for this class", "page": path})
    trm = trm or terms[0]["id"]
    if trm not in {t["id"] for t in terms}:
        return _ok({"status": "error", "error": f"term_id {trm} not in this class", "terms": terms})
    boxes = [b for b in form["checkboxes"] if b.endswith(f"_{trm}")]
    data = [(k, trm if k == "aval" else v) for k, v in form["hidden"]] + [(b, "1") for b in boxes]
    out = json.loads(_read("assignatures/resum_avaluacio.php", parse.parse_term_summary, post=data))
    if out.get("status") != "error":
        out["terms"] = terms
        out["term_read"] = next(t for t in terms if t["id"] == trm)
    return json.dumps(out, ensure_ascii=False, separators=(",", ":"))

@mcp.tool()
def get_evaluation_phrases() -> str:
    """Your own 'Frases d'avaluació': the phrases you saved for evaluation and
    report-card remarks (order, use, text). Use them to write remarks in your
    usual wording. status "empty" means you have none of your own yet.
    Read-only; it never copies phrases from a colleague."""
    return _read("assignatures/frases_avaluacio.php", parse.parse_evaluation_phrases)

# =====================================================================
# WRITE TOOLS (gated: preview unless confirm=True; single action only)
# =====================================================================

# The 'Avaluar' page keeps every grade of the subject and term in one JSON list
# (GetGrades) and its Guardar button posts that whole list back to do=Save. A
# browser edit only changes one entry of the list; set_grade does the same.
_GRADE_FINAL_TYPES = {"114", "120"}  # final grade, recuperacio (formatGrade in recuperar_notes.js)

def _grade_page(sid: str, trm: str) -> dict:
    """Read everything one grade edit needs: the page, its save action and
    settings, the editable cell inputs, and the current GetGrades list."""
    from datetime import datetime, timezone

    s = _s()
    q = f"go/Index.php?ctr=Evaluate/EvaluateTermly&id={sid}" + (f"&trm={trm}" if trm else "")
    page = s.get(q)
    err = parse.page_error(page)
    if err:
        raise ValueError(f"Clickedu said: {err}")
    # Timestamp of this read; Clickedu compares it with later saves (checkSaveRegister).
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + "000Z"
    grades = json.loads(s.get(
        f"go/Index.php?ctr=Evaluate/EvaluateTermly&do=GetGrades&id={sid}&&trm={trm}") or "[]")
    if not isinstance(grades, list):
        raise ValueError("GetGrades did not return a list.")
    m = re.search(r'<form[^>]*action="([^"]*do=Save&[^"]*)"[^>]*id="FormEvaluate"', page)
    if not m:
        raise ValueError("The Avaluar page has no FormEvaluate save form.")
    # Free-text cells (observations) are folded into the save by the page's own
    # script; replaying GetGrades alone could drop them, so stay out of those pages.
    if re.search(r"<textarea[^>]*attr-student", page):
        raise ValueError("This subject has per-student text fields in the Avaluar page; "
                         "set grades there in Clickedu.")
    def var(name):
        v = re.search(rf"var {name}\s*=\s*\"?([^\";\n]*)\"?;", page)
        return v.group(1) if v else ""
    return {
        "page": page,
        "save": m.group(1).replace("&amp;", "&").replace("../", ""),
        "stamp": stamp,
        "grades": grades,
        "trm_id": var("trmId"),
        "cgap_id": var("cgapId"),
        "item_format": var("tipusNotaItems"),      # E integer, D two decimals
        "final_format": var("tipusNotaFinalFormatCalcul"),
        "final_decimals": var("finalGradeDecimals"),
    }

def _grade_cell(page: str, alu: str, item: str) -> dict | None:
    """The editable input or select for one student and item, as the page shows it."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(page, "lxml")
    for el in soup.select(f'[name^="evalObject_{alu}_{item}_"]'):
        cls = el.get("class") or []
        if "InputEdit" not in cls or "InputGrades" not in cls or el.has_attr("disabled"):
            continue
        return {
            "type": el.get("attr-type"),
            "min": el.get("min"), "max": el.get("max"),
            "options": [o.get("value") for o in el.find_all("option") if o.get("value")]
            if el.name == "select" else None,
        }
    return None

def _format_grade(raw: str, cell: dict, info: dict):
    """Validate and format a grade the way the page's formatGrade() does."""
    if raw == "":
        return ""
    if cell["options"] is not None:
        if raw not in cell["options"]:
            raise ValueError(f"grade must be one of {cell['options']}.")
        return raw
    try:
        val = float(raw.replace(",", "."))
    except ValueError:
        raise ValueError("grade must be a number.") from None
    lo = float(cell["min"]) if cell["min"] else None
    hi = float(cell["max"]) if cell["max"] else None
    if (lo is not None and val < lo) or (hi is not None and val > hi):
        raise ValueError(f"grade must be between {cell['min']} and {cell['max']}.")
    if cell["type"] in _GRADE_FINAL_TYPES:
        if info["final_format"] == "TFNF":
            return int(val)
        if info["final_format"] == "ND":
            return f"{val:.{int(info['final_decimals'] or 2)}f}"
        return raw
    if info["item_format"] == "E":
        if val != int(val):
            raise ValueError("this subject takes whole-number grades.")
        return int(val)
    if info["item_format"] == "D":
        return f"{val:.2f}"
    return raw

def _same_grade(a, b) -> bool:
    if a in (None, "") or b in (None, ""):
        return a in (None, "") and b in (None, "")
    try:
        return abs(float(a) - float(b)) < 1e-9
    except (TypeError, ValueError):
        return str(a) == str(b)

def _find_grade(grades: list, alu: str, item: str, typ: str) -> dict:
    return next((g for g in grades if str(g.get("id_alumne")) == alu
                 and str(g.get("id_criteri")) == str(item) and str(g.get("type")) == str(typ)), {})

def _new_grade_object(info: dict, item: str, typ: str, alu: str, **fields) -> dict:
    """The object the page's generateGradeObject() builds for a cell that has
    no entry in GetGrades yet."""
    obj = {
        "id_criteri": item, "id_avaluacio": info["trm_id"],
        "id_classes_grups_assignatures_professor": info["cgap_id"],
        "type": typ, "id_alumne": alu, "nota": None, "nota_mod": None,
        "nota_actitud": None, "no_avaluat": None, "ind_acta": None, "text": None,
        "observacions_butlleti": None, "observacions_tutor": None,
        "id_quantifier": None, "text_observacio": None,
    }
    obj.update(fields)
    return obj

def _save_grades(sid: str, trm: str, info: dict, grades: list) -> dict:
    """Press Guardar: refuse if the page was saved elsewhere after info was read,
    post the whole list, and re-read it. Returns msg/clickedu_error/after, or error."""
    s = _s()
    try:
        chk = json.loads(s.get(
            f"go/Index.php?ctr=Evaluate/EvaluateAjax&do=checkSaveRegister&id={sid}"
            f"&timestamp={info['stamp']}&trm={trm}") or "{}")
    except (LoginError, json.JSONDecodeError) as e:
        return {"error": f"could not check for other saves: {e}"}
    if str(chk.get("saveAnteriorCheck", "1")) != "0":
        return {"error": "These grades were saved somewhere else after this read; "
                         "nothing was written. Run the tool again to see the current values."}
    try:
        resp = s.post(info["save"], data={"grades": json.dumps(grades, separators=(",", ":")),
                                          "evalInfo": ""})
        after = json.loads(s.get(
            f"go/Index.php?ctr=Evaluate/EvaluateTermly&do=GetGrades&id={sid}&&trm={trm}") or "[]")
    except LoginError as e:
        return {"error": f"login: {e}"}
    except json.JSONDecodeError:
        return {"error": "Saved, but the grades could not be re-read to verify; check Clickedu."}
    try:
        msg = json.loads(resp)
    except json.JSONDecodeError:
        msg = {"error": 1, "msg": (parse.page_error(resp) or resp[:200])}
    return {"msg": msg.get("msg"), "clickedu_error": str(msg.get("error")) == "1", "after": after}

@mcp.tool()
def set_grade(
    subject_id: str,
    alu_id: str,
    item: str,
    grade: str,
    term_id: str = "",
    confirm: bool = False,
) -> str:
    """Set ONE grade for ONE student in the 'Avaluar' page of one subject and
    term: one activity or section (item = its item_id or code, as get_evaluation
    lists them, or "final" for the final grade). grade "" clears it. Single
    action only, like typing in one cell and pressing Guardar (not "Guardar i
    tancar"); every other grade is posted back unchanged.

    Without confirm=True it returns a PREVIEW and changes nothing; call again
    with confirm=True only after the teacher approves. Clickedu does not
    recalculate section or final grades on save; that is the page's 'calcular'
    button, which this tool does not press. If the page was saved elsewhere after
    this read, the write stops instead of overwriting."""
    sid, alu, trm = str(subject_id).strip(), str(alu_id).strip(), str(term_id).strip()
    if not (sid.isdigit() and alu.isdigit()) or (trm and not trm.isdigit()):
        return _err("subject_id, alu_id and term_id must be numeric.")
    raw = str(grade).strip()
    try:
        info = _grade_page(sid, trm)
        structure = parse.parse_evaluation_structure(info["page"])
    except LoginError as e:
        return _err(f"login: {e}")
    except (ValueError, json.JSONDecodeError) as e:
        return _err(str(e))
    student = next((x for x in structure["students"] if x["alu_id"] == alu), None)
    if not student:
        return _err("That student is not on this subject's Avaluar page.")
    key = str(item).strip()
    if key.lower() == "final":
        it = {"item_id": sid, "code": "final", "name": "Nota final"}
    else:
        hits = [i for i in structure["items"]
                if key == i["item_id"] or (i["code"] and key.lower() == i["code"].lower())]
        if len(hits) != 1:
            return _err(f"item '{key}' matches {len(hits)} sections/activities; "
                        "use the item_id from get_evaluation.")
        it = hits[0]
    cell = _grade_cell(info["page"], alu, it["item_id"])
    if not cell:
        return _err("That grade is not editable on the Avaluar page (calculated or locked).")
    try:
        new = _format_grade(raw, cell, info)
    except ValueError as e:
        return _err(str(e))

    grades = info["grades"]
    idx = next((n for n, g in enumerate(grades)
                if str(g.get("id_alumne")) == alu and str(g.get("id_criteri")) == it["item_id"]
                and str(g.get("type")) == cell["type"]), None)
    before = grades[idx].get("nota_mod") if idx is not None else None
    preview = {
        "action": "set_grade",
        "subject": structure.get("subject"), "course": structure.get("course"),
        "term": structure.get("term"),
        "student": student["name"], "alu_id": alu,
        "item": {"item_id": it["item_id"], "code": it.get("code"), "name": it.get("name")},
        "grade": {"before": before, "after": new},
        "note": "Section and final grades are not recalculated by this save.",
    }
    if _same_grade(before, new):
        return _ok({**preview, "done": False, "result": "unchanged, nothing to save"})
    if not confirm:
        return _ok({**preview, "done": False,
                    "confirm": "Call again with confirm=true to save this one grade."})

    if idx is not None:
        grades[idx]["nota_mod"] = new
    else:
        grades.append(_new_grade_object(info, it["item_id"], cell["type"], alu, nota_mod=new))
    res = _save_grades(sid, trm, info, grades)
    if "error" in res:
        return _err(res["error"])
    now = _find_grade(res["after"], alu, it["item_id"], cell["type"]).get("nota_mod")
    return _ok({**preview, "done": True, "clickedu": res["msg"],
                "clickedu_error": res["clickedu_error"],
                "verified": _same_grade(now, new), "now": now})

def _student_or_error(structure: dict, alu: str):
    return next((x for x in structure["students"] if x["alu_id"] == alu), None)

@mcp.tool()
def calculate_grades(
    subject_id: str,
    alu_id: str,
    term_id: str = "",
    confirm: bool = False,
) -> str:
    """Recalculate ONE student's section and final grades in the 'Avaluar' page
    (the per-student 'calcular' button) and save the result (Guardar). Clickedu
    computes the values from the grades already entered and the weights; this
    tool only stores what Clickedu computed. Single student only.

    Without confirm=True it returns a PREVIEW of the computed values next to the
    stored ones and saves nothing; call again with confirm=True only after the
    teacher approves. The final grade the teacher chose by hand (the final select)
    is left as it is; only the calculated value next to it changes."""
    sid, alu, trm = str(subject_id).strip(), str(alu_id).strip(), str(term_id).strip()
    if not (sid.isdigit() and alu.isdigit()) or (trm and not trm.isdigit()):
        return _err("subject_id, alu_id and term_id must be numeric.")
    try:
        info = _grade_page(sid, trm)
        structure = parse.parse_evaluation_structure(info["page"])
    except LoginError as e:
        return _err(f"login: {e}")
    except (ValueError, json.JSONDecodeError) as e:
        return _err(str(e))
    student = _student_or_error(structure, alu)
    if not student:
        return _err("That student is not on this subject's Avaluar page.")
    grades = info["grades"]
    mine = [g for g in grades if str(g.get("id_alumne")) == alu]
    calc_url = (f"go/Index.php?ctr=Evaluate/EvaluateTermly&do=CalculateStudents"
                f"&id={sid}&trm={trm or info['trm_id']}")
    try:
        calc = json.loads(_s().post(calc_url, data={"grades": json.dumps(mine)}) or "[]")
    except LoginError as e:
        return _err(f"login: {e}")
    except json.JSONDecodeError:
        return _err("Clickedu did not return calculated grades for this student.")
    names = {i["item_id"]: (i["code"] or i["name"]) for i in structure["items"]}
    names[sid] = "final"
    changes = []
    for c in calc if isinstance(calc, list) else []:
        if "nota" not in c or str(c.get("id_alumne")) != alu:
            continue  # entries without "nota" echo grades the teacher typed
        item, typ = str(c.get("id_criteri")), str(c.get("type"))
        before = _find_grade(grades, alu, item, typ).get("nota")
        if _same_grade(before, c["nota"]):
            continue
        changes.append({"item_id": item, "type": typ, "item": names.get(item, item),
                        "before": before, "after": c["nota"], "text": c.get("text")})
    preview = {
        "action": "calculate_grades",
        "subject": structure.get("subject"), "course": structure.get("course"),
        "term": structure.get("term"), "student": student["name"], "alu_id": alu,
        "calculated": [{k: ch[k] for k in ("item", "before", "after")} for ch in changes],
    }
    if not changes:
        return _ok({**preview, "done": False, "result": "already up to date, nothing to save"})
    if not confirm:
        return _ok({**preview, "done": False,
                    "confirm": "Call again with confirm=true to save these calculated grades."})
    for ch in changes:  # what the page's updateCalcGrade() does before Guardar
        g = _find_grade(grades, alu, ch["item_id"], ch["type"])
        if g:
            g["nota"] = ch["after"]
        else:
            grades.append(_new_grade_object(info, ch["item_id"], ch["type"], alu,
                                            nota=ch["after"], text=ch["text"]))
    res = _save_grades(sid, trm, info, grades)
    if "error" in res:
        return _err(res["error"])
    ok = all(_same_grade(_find_grade(res["after"], alu, ch["item_id"], ch["type"]).get("nota"),
                         ch["after"]) for ch in changes)
    return _ok({**preview, "done": True, "clickedu": res["msg"],
                "clickedu_error": res["clickedu_error"], "verified": ok})

_REMARK_BLOCKS = {"observacions": "114", "aspectes": "123"}
_REMARK_KINDS = {"butlleti": ("observacions_butlleti", "ObservacionsButlleti"),
                 "tutor": ("observacions_tutor", "ObservacionsTutor")}

@mcp.tool()
def set_subject_remark(
    subject_id: str,
    alu_id: str,
    text: str,
    kind: str = "butlleti",
    block: str = "observacions",
    term_id: str = "",
    confirm: bool = False,
) -> str:
    """Write ONE student's subject remark for one term, in the 'Observacions
    de les notes' page of the subject (the remarks that go to the report card or
    to the tutor). Replaces that one text; every other remark and grade is posted
    back unchanged. text "" clears it.

    kind: "butlleti" (Observacions per al butlletí, printed on the report card
    the family sees) or "tutor" (Observacions per al tutor, internal).
    block: "observacions" (the subject's general remarks) or "aspectes"
    (Aspectes acadèmics, personals i evolutius).

    Without confirm=True it returns a PREVIEW with the current and the new text
    and saves nothing; call again with confirm=True only after the teacher
    approves the exact text."""
    sid, alu, trm = str(subject_id).strip(), str(alu_id).strip(), str(term_id).strip()
    if not (sid.isdigit() and alu.isdigit()) or (trm and not trm.isdigit()):
        return _err("subject_id, alu_id and term_id must be numeric.")
    k, b = str(kind).strip().lower(), str(block).strip().lower()
    if k not in _REMARK_KINDS:
        return _err('kind must be "butlleti" or "tutor".')
    if b not in _REMARK_BLOCKS:
        return _err('block must be "observacions" or "aspectes".')
    field, css = _REMARK_KINDS[k]
    typ = _REMARK_BLOCKS[b]
    new = str(text).replace("\r\n", "\n").strip()
    try:
        info = _grade_page(sid, trm)
        structure = parse.parse_evaluation_structure(info["page"])
        rq = (f"go/Index.php?ctr=Evaluate/EvaluateTermly&do=GradesRemarks&id={sid}"
              f"&trm={trm or info['trm_id']}")
        remarks_page = _s().get(rq)
    except LoginError as e:
        return _err(f"login: {e}")
    except (ValueError, json.JSONDecodeError) as e:
        return _err(str(e))
    err = parse.page_error(remarks_page)
    if err:
        return _err(f"Clickedu said: {err}")
    student = _student_or_error(structure, alu)
    if not student:
        return _err("That student is not on this subject's Avaluar page.")
    if f'name="evalObject{css}_{alu}_{sid}_{typ}"' not in remarks_page:
        return _err("That remark field does not exist for this student and subject "
                    "in Clickedu (the school may not use it).")
    grades = info["grades"]
    g = _find_grade(grades, alu, sid, typ)
    before = g.get(field) or ""
    preview = {
        "action": "set_subject_remark",
        "subject": structure.get("subject"), "course": structure.get("course"),
        "term": structure.get("term"), "student": student["name"], "alu_id": alu,
        "remark": {"kind": k, "block": b, "before": before, "after": new},
        "note": ("butlleti remarks are printed on the report card the family receives."
                 if k == "butlleti" else "tutor remarks are internal, for the tutor."),
    }
    if before.strip() == new:
        return _ok({**preview, "done": False, "result": "unchanged, nothing to save"})
    if not confirm:
        return _ok({**preview, "done": False,
                    "confirm": "Call again with confirm=true to save this one remark."})
    if g:
        g[field] = new
    else:
        # The remarks page ticks 'Visible a l'acta' by default for a new block.
        grades.append(_new_grade_object(info, sid, typ, alu, ind_acta=True, **{field: new}))
    res = _save_grades(sid, trm, info, grades)
    if "error" in res:
        return _err(res["error"])
    now = _find_grade(res["after"], alu, sid, typ).get(field) or ""
    return _ok({**preview, "done": True, "clickedu": res["msg"],
                "clickedu_error": res["clickedu_error"],
                "verified": now.strip() == new, "now": now})

# ---------------------------------------------------------------------------
# Evaluation items (the columns of the Avaluar page)
# ---------------------------------------------------------------------------
# Clickedu keeps them in 'Ítems avaluatius' (ctr=Subject/Items). Creating and
# editing go through the item form (ctr=Subject/Item/ItemDefault&do=Save), the
# weight is a separate AJAX call (ctr=Evaluate/EvaluateTermly&do=SavePercentage,
# answering "1"), and deleting posts the page's form_eliminar
# (ctr=Subject/Items&do=Delete) with items_eliminar="[<id>]". Clickedu warns that
# deleting an item also deletes its grades, comments and linked competences.

def _items_page(sid: str, trm: str) -> tuple[str, dict]:
    q = f"go/Index.php?ctr=Subject/Items&do=Index&id={sid}" + (f"&trm={trm}" if trm else "")
    page = _s().get(q)
    err = parse.page_error(page)
    if err:
        raise ValueError(f"Clickedu said: {err}")
    if 'id="form_eliminar"' not in page:
        raise ValueError("This is not the 'Ítems avaluatius' page; Clickedu may have changed it.")
    return page, parse.parse_items_page(page)


def _structure(sid: str, trm: str) -> dict:
    q = f"go/Index.php?ctr=Evaluate/EvaluateTermly&id={sid}" + (f"&trm={trm}" if trm else "")
    page = _s().get(q)
    err = parse.page_error(page)
    if err:
        raise ValueError(f"Clickedu said: {err}")
    data = parse.parse_evaluation_structure(page)
    m = re.search(r"var trmId\s*=\s*\"?(\d+)", page)
    data["trm_id"] = m.group(1) if m else ""
    return data


def _pick_item(structure: dict, key: str) -> dict | str:
    key = str(key).strip()
    hits = [i for i in structure["items"]
            if key == i["item_id"] or (i["code"] and key.lower() == i["code"].lower())]
    if len(hits) != 1:
        return (f"item '{key}' matches {len(hits)} sections/activities; "
                "use the item_id from get_evaluation.")
    return hits[0]


def _parse_weight(weight: str) -> float | None | str:
    w = str(weight).strip().replace(",", ".")
    if w == "":
        return None
    try:
        v = float(w)
    except ValueError:
        return "weight must be a number between 0 and 100."
    if not 0 <= v <= 100:
        return "weight must be between 0 and 100."
    return v


def _fmt_weight(v: float) -> str:
    return str(int(v)) if v == int(v) else str(v)


def _save_weight(sid: str, trm_id: str, w: dict, value: float) -> bool:
    """What the page does when a weight input changes (savePercentage)."""
    resp = _s().post(f"go/Index.php?ctr=Evaluate/EvaluateTermly&do=SavePercentage&id={sid}",
                     data={"itemId": w["item_id"], "percentage": _fmt_weight(value),
                           "itemType": w["item_type"], "parentItemType": w["parent_type"],
                           "parentItemId": w["parent_id"], "cgapId": sid, "avalId": trm_id})
    return resp.strip() == "1"


def _cells_with_grades(sid: str, trm: str, item_id: str) -> int:
    grades = json.loads(_s().get(
        f"go/Index.php?ctr=Evaluate/EvaluateTermly&do=GetGrades&id={sid}&&trm={trm}") or "[]")
    return sum(1 for g in grades if isinstance(g, dict) and str(g.get("id_criteri")) == item_id
               and any(g.get(k) not in (None, "") for k in ("nota", "nota_mod", "text")))


def _item_form(sid: str, item_id: str, trm_id: str) -> tuple[str, dict]:
    """The item form as the browser would submit it (new item when item_id is "")."""
    if item_id:
        q = f"go/Index.php?ctr=Subject/Item/Item&do=Edit&id={sid}&it={item_id}&trm={trm_id}"
    else:
        q = f"go/Index.php?ctr=Subject/Item/ItemDefault&do=New&id={sid}"
    page = _s().get(q)
    err = parse.page_error(page)
    if err:
        raise ValueError(f"Clickedu said: {err}")
    m = re.search(r'<form[^>]*id="formulari_items"[^>]*action="([^"]*)"', page) or \
        re.search(r'<form[^>]*action="([^"]*)"[^>]*id="formulari_items"', page)
    if not m:
        raise ValueError("The item form was not found; Clickedu may have changed it.")
    data = parse.collect_form_state(page, form_action_contains="ItemDefault&do=Save")
    if not data or "v_nom" not in data or "v_codi_criteri" not in data:
        raise ValueError("The item form is missing its name or code field.")
    # A browser never sends the competence picker list itself, only the hidden
    # "competencies" JSON, nor "Nota numèrica" (the page's script ticks and
    # disables it, so it is not submitted).
    data.pop("available_competencies", None)
    data.pop("selected_competencies", None)
    data.pop("selector_idioma", None)
    data.pop("tipus_avaluacio[]", None)
    # The quantifier group select is only enabled (and sent) when the item also
    # uses quantifiers; otherwise sending it empty makes Clickedu reject the save.
    quant = re.search(r'<input[^>]*name="tipus_avaluacio\[\]"[^>]*value="2"[^>]*checked', page)
    if quant:
        data["tipus_avaluacio[]"] = "2"
    else:
        data.pop("id_quantizer_group", None)
    data.setdefault("competencies", "")
    data["search"] = ""
    return m.group(1).replace("&amp;", "&").replace("../", ""), data


def _parent_choices(sid: str, item_id: str, trm_id: str) -> tuple[list[str], list[str]]:
    """Possible parents (itemPare[]) and the ones currently ticked."""
    page = _s().post(f"go/Index.php?ctr=Subject/Item/ItemDefault&do=StructureItems"
                     f"&id={sid}&it={item_id}", data={"id_avaluacio": trm_id})
    allowed, ticked = [], []
    for inp in re.findall(r'<input[^>]*name="itemPare\[\]"[^>]*>', page):
        v = re.search(r'value="(\d+)"', inp)
        if not v or "disabled" in inp:
            continue
        allowed.append(v.group(1))
        if re.search(r"\bCHECKED\b|\bchecked\b", inp):
            ticked.append(v.group(1))
    return allowed, ticked


def _item_summary(i: dict | None) -> dict | None:
    if not i:
        return None
    return {k: i.get(k) for k in ("item_id", "code", "name", "level", "parent_id",
                                  "weight_percent")}


@mcp.tool()
def create_evaluation_item(
    subject_id: str,
    name: str,
    code: str,
    parent: str = "",
    weight: str = "",
    term_id: str = "",
    confirm: bool = False,
) -> str:
    """Create ONE new column (evaluation item) in the 'Avaluar' page of one
    subject and term, like 'Nou ítem' in Clickedu: a numeric-grade item with a
    name and a short code (the column header, max 20 characters).

    parent: leave empty for a new section (top level, weighs on the final grade),
    or give the item_id or code of a section to make it an activity inside it.
    weight: optional percentage (0-100); for a section it is its weight in the
    final grade, for an activity its weight inside the section. Clickedu does not
    rebalance the other weights.

    Without confirm=True it returns a PREVIEW and creates nothing; call again with
    confirm=True only after the teacher approves. One item per call."""
    sid, trm = str(subject_id).strip(), str(term_id).strip()
    if not sid.isdigit() or (trm and not trm.isdigit()):
        return _err("subject_id and term_id must be numeric.")
    nm, cd = " ".join(str(name).split()), str(code).strip()
    if not nm or not cd:
        return _err("name and code are required.")
    if len(nm) > 2000 or len(cd) > 20:
        return _err("name can be at most 2000 characters and code at most 20.")
    w = _parse_weight(weight)
    if isinstance(w, str):
        return _err(w)
    try:
        structure = _structure(sid, trm)
        trm_id = trm or structure["trm_id"]
        if not trm_id:
            return _err("Could not tell which term the page is on; pass term_id.")
        if any(i["code"] and i["code"].lower() == cd.lower() for i in structure["items"]):
            return _err(f"There is already an item with code '{cd}' in this term.")
        par = None
        if str(parent).strip():
            par = _pick_item(structure, parent)
            if isinstance(par, str):
                return _err(par)
            if par["level"] != "section":
                return _err("parent must be a section (a top-level item), not an activity.")
        action, form = _item_form(sid, "", trm_id)
        allowed, _ = _parent_choices(sid, "", trm_id)
    except LoginError as e:
        return _err(f"login: {e}")
    except (ValueError, json.JSONDecodeError) as e:
        return _err(str(e))
    if par and par["item_id"] not in allowed:
        return _err("Clickedu does not allow that section as a parent.")
    preview = {
        "action": "create_evaluation_item",
        "subject": structure.get("subject"), "course": structure.get("course"),
        "term": structure.get("term"),
        "new_item": {"name": nm, "code": cd, "level": "activity" if par else "section",
                     "parent": _item_summary(par), "weight_percent": w},
        "note": "Clickedu does not rebalance the other weights.",
    }
    if not confirm:
        return _ok({**preview, "done": False,
                    "confirm": "Call again with confirm=true to create this one item."})

    form.update({"v_nom": nm, "v_codi_criteri": cd, "id_avaluacio": trm_id,
                 "tipus_item": "0"})
    pairs = list(form.items())
    if par:
        pairs.append(("itemPare[]", par["item_id"]))
    before_ids = {i["item_id"] for i in structure["items"]}
    try:
        resp = _s().post(action, data=pairs)
        after = _structure(sid, trm_id)
    except LoginError as e:
        return _err(f"login: {e}")
    except ValueError as e:
        return _err(f"Saved, but the page could not be re-read to verify: {e}")
    alert = parse.page_alert(resp)
    new = next((i for i in after["items"] if i["item_id"] not in before_ids
                and (i["code"] or "").lower() == cd.lower()), None)
    out = {**preview, "done": bool(new), "clickedu": alert, "created": _item_summary(new)}
    if not new:
        return _ok({**out, "verified": False,
                    "error": "The new item does not appear on the Avaluar page."})
    out["verified"] = (new["level"] == ("activity" if par else "section")
                       and (not par or new["parent_id"] == par["item_id"]))
    if w is not None:
        try:
            _, ip = _items_page(sid, trm_id)
            wi = ip["weights"].get(new["item_id"])
            ok = bool(wi) and _save_weight(sid, trm_id, wi, w)
            _, ip = _items_page(sid, trm_id)
            now = (ip["weights"].get(new["item_id"]) or {}).get("weight_percent")
        except (LoginError, ValueError) as e:
            return _ok({**out, "weight_saved": False, "weight_error": str(e)})
        out.update({"weight_saved": ok and (now or 0) == w, "weight_now": now})
    return _ok(out)


@mcp.tool()
def update_evaluation_item(
    subject_id: str,
    item: str,
    name: str = "",
    code: str = "",
    weight: str = "",
    term_id: str = "",
    confirm: bool = False,
) -> str:
    """Change ONE existing column (evaluation item) of the 'Avaluar' page: its
    name, its code (column header) and/or its weight (%). Fields left empty stay
    as they are; everything else about the item (parent, type, competences) is
    posted back unchanged. item is the item_id or code from get_evaluation.

    The weight of a section is its share of the final grade; of an activity, its
    share inside its section. Clickedu does not rebalance the other weights, and
    the stored section and final grades are not recalculated (calculate_grades).

    Without confirm=True it returns a PREVIEW and changes nothing; call again with
    confirm=True only after the teacher approves. One item per call."""
    sid, trm = str(subject_id).strip(), str(term_id).strip()
    if not sid.isdigit() or (trm and not trm.isdigit()):
        return _err("subject_id and term_id must be numeric.")
    nm, cd = " ".join(str(name).split()), str(code).strip()
    if len(nm) > 2000 or len(cd) > 20:
        return _err("name can be at most 2000 characters and code at most 20.")
    w = _parse_weight(weight)
    if isinstance(w, str):
        return _err(w)
    if not nm and not cd and w is None:
        return _err("Give a new name, code or weight.")
    try:
        structure = _structure(sid, trm)
        trm_id = trm or structure["trm_id"]
        it = _pick_item(structure, item)
        if isinstance(it, str):
            return _err(it)
        if cd and any(i["code"] and i["code"].lower() == cd.lower()
                      and i["item_id"] != it["item_id"] for i in structure["items"]):
            return _err(f"There is already another item with code '{cd}' in this term.")
        _, ip = _items_page(sid, trm_id)
        wi = ip["weights"].get(it["item_id"])
        if w is not None and not wi:
            return _err("That item's weight cannot be edited in Clickedu.")
        action, form, ticked = "", {}, []
        if nm or cd:
            action, form = _item_form(sid, it["item_id"], trm_id)
            if form.get("id_criteri_avaluacio") != it["item_id"]:
                return _err("The item form did not load that item; nothing was changed.")
            _, ticked = _parent_choices(sid, it["item_id"], trm_id)
    except LoginError as e:
        return _err(f"login: {e}")
    except (ValueError, json.JSONDecodeError) as e:
        return _err(str(e))
    old_w = wi["weight_percent"] if wi else it.get("weight_percent")
    changes = {}
    if nm and nm != form.get("v_nom"):
        changes["name"] = {"before": form.get("v_nom"), "after": nm}
    if cd and cd != form.get("v_codi_criteri"):
        changes["code"] = {"before": form.get("v_codi_criteri"), "after": cd}
    if w is not None and w != (old_w or 0):
        changes["weight_percent"] = {"before": old_w, "after": w}
    preview = {
        "action": "update_evaluation_item",
        "subject": structure.get("subject"), "course": structure.get("course"),
        "term": structure.get("term"), "item": _item_summary(it), "changes": changes,
        "note": ("Clickedu does not rebalance the other weights or recalculate stored "
                 "grades." if "weight_percent" in changes else None),
    }
    if not changes:
        return _ok({**preview, "done": False, "result": "unchanged, nothing to save"})
    if not confirm:
        return _ok({**preview, "done": False,
                    "confirm": "Call again with confirm=true to apply these changes."})

    out = {**preview, "done": True}
    try:
        if "name" in changes or "code" in changes:
            form["v_nom"] = changes.get("name", {}).get("after", form["v_nom"])
            form["v_codi_criteri"] = changes.get("code", {}).get("after", form["v_codi_criteri"])
            pairs = list(form.items()) + [("itemPare[]", p) for p in ticked]
            out["clickedu"] = parse.page_alert(_s().post(action, data=pairs))
        if "weight_percent" in changes:
            out["weight_saved"] = _save_weight(sid, trm_id, wi, w)
        after = _structure(sid, trm_id)
        _, ip = _items_page(sid, trm_id)
    except LoginError as e:
        return _err(f"login: {e}")
    except ValueError as e:
        return _err(f"Saved, but the page could not be re-read to verify: {e}")
    now = next((i for i in after["items"] if i["item_id"] == it["item_id"]), None)
    now_w = (ip["weights"].get(it["item_id"]) or {}).get("weight_percent")
    ok = bool(now)
    if now and "name" in changes:
        ok &= now["name"] == changes["name"]["after"]
    if now and "code" in changes:
        ok &= now["code"] == changes["code"]["after"]
    if "weight_percent" in changes:
        ok &= (now_w or 0) == w  # Clickedu shows a weight of 0 as an empty box
    if now:
        now = {**_item_summary(now), "weight_percent": now_w}
    return _ok({**out, "verified": ok, "now": now})


@mcp.tool()
def delete_evaluation_item(
    subject_id: str,
    item: str,
    term_id: str = "",
    confirm: bool = False,
) -> str:
    """Delete ONE column (evaluation item) from a subject, like ticking it in
    'Ítems avaluatius' and pressing 'Eliminar seleccionats'. item is the item_id
    or code from get_evaluation.

    Clickedu deletes everything linked to the item with it: its grades, comments
    and related competences. That cannot be undone. The preview counts the grades
    that would be lost. Clickedu only lets a teacher delete items without
    activities inside (delete those first) that are not shared or locked.

    Without confirm=True it returns a PREVIEW and deletes nothing; call again with
    confirm=True only after the teacher approves. One item per call."""
    sid, trm = str(subject_id).strip(), str(term_id).strip()
    if not sid.isdigit() or (trm and not trm.isdigit()):
        return _err("subject_id and term_id must be numeric.")
    try:
        structure = _structure(sid, trm)
        trm_id = trm or structure["trm_id"]
        it = _pick_item(structure, item)
        if isinstance(it, str):
            return _err(it)
        page, ip = _items_page(sid, trm_id)
        graded = _cells_with_grades(sid, trm_id, it["item_id"])
    except LoginError as e:
        return _err(f"login: {e}")
    except (ValueError, json.JSONDecodeError) as e:
        return _err(str(e))
    children = [i for i in structure["items"] if i.get("parent_id") == it["item_id"]]
    preview = {
        "action": "delete_evaluation_item",
        "subject": structure.get("subject"), "course": structure.get("course"),
        "term": structure.get("term"), "item": _item_summary(it),
        "grades_that_would_be_deleted": graded,
        "warning": ("Clickedu also deletes this item's grades, comments and related "
                    "competences. This cannot be undone."),
    }
    if children:
        return _err(f"'{it['code']}' has activities inside "
                    f"({', '.join(c['code'] or c['item_id'] for c in children)}); "
                    "delete those first.")
    if ip["deletable"].get(it["item_id"]) != "item":
        return _err("Clickedu does not let you delete this item from 'Ítems avaluatius' "
                    "(it may be shared, locked or created by the school).")
    if not confirm:
        return _ok({**preview, "done": False,
                    "confirm": "Call again with confirm=true to delete this one item."})

    data = parse.collect_form_state(page, form_action_contains="Subject/Items&do=Delete")
    if "items_eliminar" not in data:
        return _err("The delete form was not found; nothing was deleted.")
    data.update({f"criteri_avaluacio[{it['item_id']}]": "on",
                 "items_eliminar": f"[{it['item_id']}]",
                 "criteris_text_eliminar": "", "items_anteriors_eliminar": ""})
    try:
        resp = _s().post(f"go/Index.php?ctr=Subject/Items&do=Delete&id={sid}", data=data)
        after = _structure(sid, trm_id)
    except LoginError as e:
        return _err(f"login: {e}")
    except ValueError as e:
        return _err(f"Sent, but the page could not be re-read to verify: {e}")
    gone = not any(i["item_id"] == it["item_id"] for i in after["items"])
    return _ok({**preview, "done": gone, "clickedu": parse.page_alert(resp),
                "verified": gone})


@mcp.tool()
def mark_attendance(
    cgap: str,
    sessio: str,
    alu_id: str,
    status: str = "absent",
    reason_code: str = "",
    justified: bool = False,
    confirm: bool = False,
) -> str:
    """Set ONE student's attendance for ONE session. Single action only.

    Without confirm=True this returns a PREVIEW of the exact change and does not
    write anything. Call again with confirm=True only after the teacher approves.
    It replays every other student's current state unchanged and flips only this
    student, so no one else's attendance is touched.

    status is "absent", "late" (retard), or "present" (clears any absence/late).
    reason_code is the motive code for absent/late (e.g. 10=MALALT, 11=METGE,
    12=GESTIONS). justified marks an absent/late as justified.
    """
    c, se, alu = str(cgap).strip(), str(sessio).strip(), str(alu_id).strip()
    if not (c.isdigit() and se.isdigit() and alu.isdigit()):
        return _err("cgap, sessio and alu_id must be numeric.")
    status = status.strip().lower()
    _radio = {"absent": "1", "late": "2"}
    if status not in ("absent", "late", "present"):
        return _err('status must be "absent", "late" or "present".')
    s = _s()
    q = f"assistencia/index.php?cgap={c}&sessio={se}"
    try:
        html = s.get(q)
    except LoginError as e:
        return _err(str(e))

    state = parse.parse_attendance_state(html)
    target = next((st for st in state["students"] if st["alu_id"] == alu), None)
    if target is None:
        return _err(
            f"Student {alu} not found in this session. Available: "
            + ", ".join(f'{x["alu_id"]}={x["name"]}' for x in state["students"][:40])
        )
    key = target["key"]
    rbtn = f"rbtn_ar_{key}"
    motiu = f"cbtn_motiu_{key}"
    just = f"cbtn_just_{key}"

    # Full current form state of the attendance form, then flip only this student.
    data = parse.collect_form_state(html, form_name="frm_assistencia")
    problem = parse.check_session_form(html, data)
    if problem:
        return _err(f"Could not read the attendance form ({problem}); nothing was changed.")
    data["action"] = "guardar_assistencies"
    data["boto_guardar"] = "guardar"  # what the page's Guardar button adds
    data["menu_triat"] = ""  # main Assistència view
    before = {
        "status": target["status"],
        "reason": target["reason"],
        "justified": target["justified"],
    }
    val = _radio.get(status)  # "1" absent, "2" late, None present
    if val:
        data[rbtn] = val
        if reason_code:
            data[motiu] = str(reason_code)
        if justified:
            data[just] = "1"
        elif just in data:
            del data[just]
    else:
        data.pop(rbtn, None)
        data.pop(just, None)
        data[motiu] = ""

    preview = {
        "action": "mark_attendance",
        "student": {"alu_id": alu, "name": target["name"]},
        "session": {"cgap": c, "sessio": se},
        "change": {
            "before": before,
            "after": {
                "status": status,
                "reason_code": reason_code or None,
                "justified": justified if val else False,
            },
        },
        "endpoint": q,
        "fields_changed": [rbtn, motiu, just],
    }
    if not confirm:
        preview["note"] = "PREVIEW only. Nothing sent. Call again with confirm=true to apply."
        return _ok(preview)

    try:
        resp = s.post(q, data=data)
    except LoginError as e:
        return _err(str(e))
    # Verify by re-reading the state.
    after_state = parse.parse_attendance_state(s.get(q))
    now = next((st for st in after_state["students"] if st["alu_id"] == alu), None)
    verified = bool(now and now["status"] == status)
    preview.update(
        {
            "applied": True,
            "verified": verified,
            "current_state": now,
            "note": None if verified else "POST sent but re-read did not confirm the change.",
        }
    )
    return _ok(preview)


@mcp.tool()
def get_session_notes(cgap: str, sessio: str) -> str:
    """Read, for one class session, the per-student items besides attendance:
    homework (fets / no fets / no demanats) and its note, the free-text
    observation, and the other views the school has (Treball, Comportament,
    mobile use, reading...), with their available options. Also each student's
    "Enviar correu electrònic" (notify family) checkbox state. Read-only.

    cgap and sessio come from the attendance_link of get_session_detail. View ids
    are read from the page, so use the ids this tool returns."""
    c, se = str(cgap).strip(), str(sessio).strip()
    if not (c.isdigit() and se.isdigit()):
        return _err("cgap and sessio must be numeric.")
    return _read(f"assistencia/index.php?cgap={c}&sessio={se}", parse.parse_session_views)


def _apply_session_change(c: str, se: str, alu: str, apply, describe: dict,
                          notify_family: bool, confirm: bool, verify) -> str:
    """Shared preview/confirm/verify flow for one student's session change.

    apply(data, page) edits the replayed form in place and returns the list of
    fields it changed. verify(student_after) returns True if the re-read matches.
    """
    s = _s()
    q = f"assistencia/index.php?cgap={c}&sessio={se}"
    try:
        html = s.get(q)
    except LoginError as e:
        return _err(str(e))
    err = parse.page_error(html)
    if err:
        return _err(f"Clickedu said: {err}")
    page = parse.parse_session_views(html)
    student = next((x for x in page["students"] if x["alu_id"] == alu), None)
    if student is None:
        return _err(f"Student {alu} not found in this session. Available: "
                    + ", ".join(f'{x["alu_id"]}={x["name"]}' for x in page["students"][:40]))
    data = parse.collect_form_state(html, form_name="frm_assistencia")
    problem = parse.check_session_form(html, data)
    if problem:
        return _err(f"Could not read the session form ({problem}); nothing was changed.")
    data["action"] = "guardar_assistencies"
    data["boto_guardar"] = "guardar"
    data["menu_triat"] = ""
    try:
        changed = apply(data, page, student)
    except ValueError as e:
        return _err(str(e))
    if notify_family:
        if not student.get("email_field"):
            return _err("This student has no 'Enviar correu electrònic' checkbox here.")
        data[student["email_field"]] = "1"
        changed.append(student["email_field"])
    preview = {
        "student": {"alu_id": alu, "name": student["name"]},
        "session": {"cgap": c, "sessio": se},
        **describe,
        "notify_family_by_email": bool(notify_family),
        "fields_changed": changed,
    }
    if notify_family:
        preview["warning"] = (
            "Saving with notify_family sends a real email to this student's "
            "family from Clickedu."
        )
    if not confirm:
        preview["note"] = "PREVIEW only. Nothing saved or sent. Call again with confirm=true to apply."
        return _ok(preview)
    try:
        s.post(q, data=data)
    except LoginError as e:
        return _err(str(e))
    after = parse.parse_session_views(s.get(q))
    now = next((x for x in after["students"] if x["alu_id"] == alu), None)
    verified = bool(now and verify(now))
    preview.update({
        "applied": True,
        "verified": verified,
        "current_state": now,
        "note": None if verified else "Sent, but the re-read did not show the change. Check it in Clickedu.",
    })
    if notify_family:
        preview["email_note"] = (
            "Clickedu sends the email on save; the page does not confirm delivery. "
            "Check Clickedu's sent messages if needed."
        )
    return _ok(preview)


@mcp.tool()
def add_observation(
    cgap: str,
    sessio: str,
    alu_id: str,
    text: str,
    notify_family: bool = False,
    confirm: bool = False,
) -> str:
    """Write ONE student's free-text observation ('Observacions') for ONE
    session, optionally ticking "Enviar correu electrònic" so Clickedu emails the
    family. Single action only.

    Without confirm=True it returns a PREVIEW (session, student, the current and
    new text, whether the family gets an email) and changes nothing. Call again
    with confirm=True only after the teacher approves. Every other student's
    attendance, homework and observations are replayed unchanged.

    The text replaces this student's observation for this session; to add to an
    existing one, include the existing text (shown in the preview)."""
    c, se, alu = str(cgap).strip(), str(sessio).strip(), str(alu_id).strip()
    if not (c.isdigit() and se.isdigit() and alu.isdigit()):
        return _err("cgap, sessio and alu_id must be numeric.")
    text = (text or "").strip()
    if not text:
        return _err("text is required.")
    holder = {}

    def apply(data, page, student):
        view = next((v for v in page["views"] if v["kind"] == "text"), None)
        if view is None:
            raise ValueError("This session page has no free-text observation view.")
        field = f'param_{view["id"]}_{alu}'
        if field not in data:
            raise ValueError(f"Observation field {field} not found for this student.")
        holder["view"], holder["before"] = view, data[field]
        data[field] = text
        return [field]

    # apply() runs inside the shared flow, so view and 'before' text are known
    # only after it returns; they are added to the answer here.
    result = _apply_session_change(
        c, se, alu, apply, {}, notify_family, confirm,
        verify=lambda now: (now["views"].get(holder["view"]["id"]) or "").strip() == text,
    )
    out = json.loads(result)
    if "error" not in out:
        out = {"action": "add_observation",
               "view": holder["view"]["name"],
               "observation": {"before": holder["before"], "after": text},
               **out}
    return _ok(out)


@mcp.tool()
def mark_homework(
    cgap: str,
    sessio: str,
    alu_id: str,
    status: str = "no fets",
    note: str = "",
    notify_family: bool = False,
    confirm: bool = False,
) -> str:
    """Set ONE student's homework ('Deures') for ONE session: "fets", "no fets"
    or "no demanats", with an optional homework note, and optionally tick
    "Enviar correu electrònic" so Clickedu emails the family. Single action only.

    Without confirm=True it returns a PREVIEW and changes nothing; call again
    with confirm=True only after the teacher approves. Every other student's data
    is replayed unchanged. An empty note keeps the existing homework note."""
    c, se, alu = str(cgap).strip(), str(sessio).strip(), str(alu_id).strip()
    if not (c.isdigit() and se.isdigit() and alu.isdigit()):
        return _err("cgap, sessio and alu_id must be numeric.")
    wanted = (status or "").strip().lower()
    value = next((k for k, v in parse.HOMEWORK.items() if v == wanted), None)
    if value is None:
        return _err('status must be "fets", "no fets" or "no demanats".')
    holder = {}

    def apply(data, page, student):
        if not any(v["id"] == "deures" for v in page["views"]):
            raise ValueError("This session page has no Deures view.")
        field = f"deures_{alu}"
        holder["before"] = {"status": student.get("homework"), "note": student.get("homework_note")}
        data[field] = value
        changed = [field]
        # The note textarea is disabled until a homework option is ticked; once
        # ticked the browser sends it, so send the new note or the existing one.
        new_note = note.strip() or (student.get("homework_note") or "")
        data[f"deures_{alu}_obs"] = new_note
        if note.strip():
            changed.append(f"deures_{alu}_obs")
        return changed

    result = _apply_session_change(
        c, se, alu, apply, {}, notify_family, confirm,
        verify=lambda now: now.get("homework") == wanted,
    )
    out = json.loads(result)
    if "error" not in out:
        out = {"action": "mark_homework",
               "homework": {"before": holder["before"],
                            "after": {"status": wanted, "note": note.strip() or holder["before"]["note"]}},
               **out}
    return _ok(out)


@mcp.tool()
def add_tutor_conversation(
    alu_id: str,
    title: str,
    text: str,
    participants: list[str] | None = None,
    confirm: bool = False,
) -> str:
    """Record ONE tutor conversation (an interview summary) in a student's file:
    'Comunicació > Converses del tutor > Nova', with a title and a message, and
    the participants ticked. Only the student's tutor can do this.

    The 'Notificar als participants' box is NEVER ticked: nobody is emailed.

    text may be Markdown (e.g. a Granola summary): it is converted to plain text,
    because Clickedu shows the message literally. Headings, paragraphs, line
    breaks and list items are kept; #, ** and other markers are removed. The
    preview shows the exact text that will be saved.

    participants: who took part, matched against the names or roles on the form
    ("alumne", "pare", "mare", or a name). Omit it to tick everyone listed (the
    student and every linked parent); the preview shows who is ticked.

    Without confirm=True it returns a PREVIEW (student, participants, title, text)
    and saves nothing. Call again with confirm=True only after the teacher
    approves. After saving it re-reads the new conversation and checks title,
    message (accents included) and participants. alu_id comes from get_roster of
    the tutor's class."""
    from .session import _to_latin9

    alu = str(alu_id).strip()
    if not alu.isdigit():
        return _err("alu_id must be numeric.")
    title = parse.markdown_to_plain(title or "").replace("\n", " ").strip()
    text = parse.markdown_to_plain(text or "")
    if not title or not text:
        return _err("title and text are both required.")
    if len(title) > 255:
        return _err("title is longer than 255 characters.")
    # What Clickedu can store (ISO-8859-15): curly quotes become straight ones,
    # unsupported symbols become '?'. Shown in the preview and used to verify.
    title, text = _to_latin9(title), _to_latin9(text)
    s = _s()
    form_path = f"assignatures/conversa_tutor.php?accio=crear&alum={alu}"
    try:
        html = s.get(form_path)
    except LoginError as e:
        return _err(str(e))
    err = parse.page_error(html)
    if err:
        return _err(f"Clickedu said: {err}")
    form = parse.parse_tutor_conversation_form(html)
    if not form.get("found") or not form.get("title_field") or not form.get("text_field"):
        return _err("The 'Nova conversa' form was not found for this student "
                    "(only the class tutor can add tutor conversations).")
    people = form["participants"]
    if not people:
        return _err("The form lists no participants for this student.")

    def matches(p, w):
        return (w in p["name"].lower() or w == p["role"].lower()
                or (w in ("alumne", "alumna", "alumno", "student") and p["is_student"]))

    if participants:
        wanted = [p.strip().lower() for p in participants if p and p.strip()]
        chosen = [p for p in people if any(matches(p, w) for w in wanted)]
        missing = [w for w in wanted if not any(matches(p, w) for p in people)]
        if missing:
            return _err(f"No participant matches {missing}. On the form: "
                        + ", ".join(f'{p["name"]} ({p["role"]})' for p in people))
    else:
        chosen = people
    data = dict(form["hidden"])
    for p in chosen:
        data[p["field"]] = "1"
    if form.get("notify_field"):
        data.pop(form["notify_field"], None)  # never ticked: nobody is emailed
    data[form["title_field"]] = title
    data[form["text_field"]] = text
    if form.get("submit"):
        data[form["submit"]["name"]] = form["submit"]["value"]
    preview = {
        "action": "add_tutor_conversation",
        "student_id": alu,
        "tutor": form.get("tutor"),
        "participants": [f'{p["name"]} ({p["role"]})' for p in chosen],
        "not_ticked": [f'{p["name"]} ({p["role"]})' for p in people if p not in chosen],
        "notify_participants": False,
        "notify_field_sent": bool(form.get("notify_field") and form["notify_field"] in data),
        "title": title,
        "text": text,
    }
    if not confirm:
        preview["note"] = "PREVIEW only. Nothing saved. Call again with confirm=true to save."
        return _ok(preview)
    action = form["action"] or ""
    if not action.startswith("conversa_tutor.php?accio=insert_bd"):
        return _err(f"Unexpected form action {action!r}; nothing was saved.")
    list_path = f"assignatures/fitxa_alumne.php?alum={alu}&p=comunicacio"
    try:
        before_ids = set(re.findall(r"conversa_tutor\.php\?accio=llegir&(?:amp;)?id=(\d+)", s.get(list_path)))
        s.post("assignatures/" + action, data=data)  # relative to assignatures/
        after_ids = set(re.findall(r"conversa_tutor\.php\?accio=llegir&(?:amp;)?id=(\d+)", s.get(list_path)))
        new_ids = sorted(after_ids - before_ids, key=int)
        saved = None
        if len(new_ids) == 1:
            saved = parse.parse_tutor_conversation(
                s.get(f"assignatures/conversa_tutor.php?accio=llegir&id={new_ids[0]}"))
    except LoginError as e:
        return _err(str(e))
    checks = {"created": len(new_ids) == 1}
    if saved and saved.get("found"):
        norm = lambda v: re.sub(r"\s+", " ", v or "").strip()
        checks["title_matches"] = norm(saved["title"]) == norm(title)
        checks["text_matches"] = bool(saved["messages"]) and norm(saved["messages"][0]) == norm(text)
        checks["no_mojibake"] = not re.search(r"Ã.|Â.", (saved["title"] or "") + "".join(saved["messages"]))
        want = sorted(p["name"] for p in chosen)
        got = sorted(saved["participants"])
        checks["participants_match"] = all(any(w in g or g in w for g in got) for w in want) and len(got) == len(want)
        preview["saved"] = {"conversation_id": new_ids[0], **saved}
    verified = all(checks.values()) and len(checks) > 1
    preview.update({
        "applied": True,
        "verified": verified,
        "checks": checks,
        "notify_note": ("Notificar als participants was not ticked in the request. "
                        "Clickedu does not show it on the saved conversation, so this is "
                        "checked on what was sent, not on the result."),
        "note": None if verified else (
            "Saved, but some checks failed (see checks). Review it in Clickedu."
            if checks.get("created") else
            "Sent, but no new conversation appeared in the student's file. Check it in Clickedu."),
    })
    return _ok(preview)


def _justify_url(alu: str, d_from: str, d_to: str, all_sessions: bool = False) -> str:
    return (f"assignatures/assistencia.php?p=justificar_bloc&alum={alu}"
            f"&ini={d_from.replace('-', '')}&fi={d_to.replace('-', '')}"
            f"&r=a&v=assignatures_at&mst={1 if all_sessions else 0}")


@mcp.tool()
def justify_absences(
    alu_id: str,
    date_from: str,
    date_to: str = "",
    keys: list[str] | None = None,
    include_not_taken: bool = False,
    note: str = "",
    confirm: bool = False,
) -> str:
    """Justify ONE student's absences and lates in a date range, the way
    'Detall d'assistència > Justificar en bloc' does in the student file.
    One student per call; never loops over a class.

    Without confirm=True it lists what can be justified in the range and which
    items would be, and changes nothing. Each item has a key, date, time, subject
    and type: "absent" / "late" (unjustified), or with include_not_taken=True
    also "not_taken" (a session where the teacher did not take the register,
    shown by the page's eye icon). Call again with confirm=True only after the
    teacher approves.

    keys picks items from that list; omit it to justify every absent/late item
    (and not_taken ones if include_not_taken). Justifying a not_taken session
    records the student as absent-with-justification there; only do it when the
    teacher says the student was not in class. note is the optional annotation
    (e.g. "Visita mèdica"). The 'email me a copy' box is never ticked. Dates are
    YYYY-MM-DD; date_to defaults to date_from. After saving it re-reads the range
    and reports each item's new state."""
    from .session import _to_latin9

    alu = str(alu_id).strip()
    if not alu.isdigit():
        return _err("alu_id must be numeric.")
    d_to = date_to or date_from
    for d in (date_from, d_to):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or ""):
            return _err("date_from and date_to must be YYYY-MM-DD.")
    if d_to < date_from:
        return _err("date_to is before date_from.")
    s = _s()
    url = _justify_url(alu, date_from, d_to, all_sessions=include_not_taken)
    try:
        html = s.get(url)
    except LoginError as e:
        return _err(str(e))
    err = parse.page_error(html)
    if err:
        return _err(f"Clickedu said: {err}")
    page = parse.parse_justify_bloc(html)
    if not page.get("found"):
        return _err("The 'Justificar en bloc' page was not found for this student "
                    "(only the class tutor can justify in bulk).")
    allowed = {"absent", "late"} | ({"not_taken"} if include_not_taken else set())
    items = page["items"]
    candidates = [i for i in items if i["type"] in allowed]
    if keys:
        wanted = {str(k).strip() for k in keys}
        chosen = [i for i in candidates if i["key"] in wanted]
        unknown = sorted(wanted - {i["key"] for i in candidates})
        if unknown:
            return _err(f"keys not justifiable in this range: {unknown}. "
                        f"Justifiable: {[i['key'] for i in candidates]}")
    else:
        chosen = list(candidates)
    note = _to_latin9(parse.markdown_to_plain(note or ""))

    def label(i):
        return f'{i["date"]} {i["start"] or ""} {i["subject"]} ({i["type"]})'.replace("  ", " ")

    preview = {
        "action": "justify_absences",
        "student": {"alu_id": alu, "name": page.get("student")},
        "range": {"from": date_from, "to": d_to},
        "items": [{k: i[k] for k in ("key", "date", "start", "end", "subject", "type", "type_label")}
                  for i in candidates],
        "to_justify": [label(i) for i in chosen],
        "to_justify_keys": [i["key"] for i in chosen],
        "left_as_is": [i["key"] for i in candidates if i not in chosen],
        "note": note or None,
        "email_copy": False,
    }
    if any(i["type"] == "not_taken" for i in chosen):
        preview["warning"] = ("Some chosen sessions had no register taken; justifying them "
                              "records the student as justified-absent there.")
    if not candidates:
        preview["status"] = "empty"
        preview["message"] = "Nothing to justify in this range."
        return _ok(preview)
    if not confirm:
        preview["status"] = "preview"
        preview["message"] = "PREVIEW only. Nothing justified. Call again with confirm=true to apply."
        return _ok(preview)
    save = page["save"]
    if not (save.get("action") and save["hidden"].get("p") == "justificar_bloc_bd"
            and save["hidden"].get("alum") == alu):
        return _err("The save form does not look as expected; nothing was changed.")
    form = []
    for i in items:  # every row's hidden fields, exactly as the browser sends them
        n = i["index"]
        form += [(f"id_{n}", i["hidden"]["id"]), (f"id_sessio_{n}", i["hidden"]["id_sessio"]),
                 (f"abs_ret_id_{n}", i["hidden"]["abs_ret_id"])]
    form += [(i["checkbox"], "1") for i in chosen]
    form += list(save["hidden"].items())
    if save.get("note_field"):
        form.append((save["note_field"], note))
    if save.get("submit"):
        form.append(save["submit"])
    try:
        # full view of every session BEFORE saving, to prove later that rows the
        # teacher did not pick are untouched
        before_all = page if include_not_taken else parse.parse_justify_bloc(
            s.get(_justify_url(alu, date_from, d_to, True)))
        s.post(save["action"].lstrip("/"), data=form)
        after_all = parse.parse_justify_bloc(s.get(_justify_url(alu, date_from, d_to, True)))
    except LoginError as e:
        return _err(str(e))
    by_slot = {(i["date"], i["start"], i["subject"]): i for i in after_all.get("items", [])}
    results = []
    for i in chosen:
        now = by_slot.get((i["date"], i["start"], i["subject"]))
        now_label = now["type_label"] if now else None
        ok = now is not None and now["type"] == "justified"
        results.append({"item": label(i), "now": now_label, "ok": ok})
    # items the teacher did not pick must be exactly as before
    before_type = {(i["date"], i["start"], i["subject"]): i["type"]
                   for i in before_all.get("items", [])}
    untouched = all(
        by_slot.get(slot, {}).get("type") == t
        for slot, t in before_type.items()
        if not any((c["date"], c["start"], c["subject"]) == slot for c in chosen)
    )
    verified = all(r["ok"] for r in results) and untouched
    preview.update({
        "status": "applied",
        "applied": True,
        "verified": verified,
        "results": results,
        "others_unchanged": untouched,
        "message": None if verified else "Sent, but the re-read does not match. Check it in Clickedu.",
    })
    return _ok(preview)


@mcp.tool()
def send_message(
    recipient_id: str,
    subject: str,
    body: str,
    confirm: bool = False,
) -> str:
    """Send ONE message to ONE recipient. Single action only.

    Without confirm=True this returns a PREVIEW (resolved recipient, subject, body)
    and sends nothing. Call again with confirm=True only after the teacher approves.
    recipient_id is a directory id like 'u_1610' from list_message_recipients, or a
    plain email address.
    """
    rid = str(recipient_id).strip()
    subject = subject.strip()
    if not rid or not subject or not body.strip():
        return _err("recipient_id, subject and body are all required.")
    s = _s()
    try:
        html = s.get("comunicacio/missatge.php")
    except LoginError as e:
        return _err(str(e))
    compose = parse.parse_message_compose(html)
    resolved = next((r for r in compose["recipients"] if r["id"] == rid), None)
    is_email = "@" in rid and rid.startswith("u_") is False
    if resolved is None and not is_email:
        return _err(
            f"Recipient '{rid}' not found in directory. Use list_message_recipients, "
            "or pass a plain email address."
        )

    data = parse.collect_form_state(html, "missatge.php")
    if is_email:
        data["per_a_manual"] = rid
        data["valor_0"] = data.get("valor_0", "")
    else:
        data["valor_0"] = rid
    data["v_assumpte"] = subject
    data["v_cos"] = body
    data["email"] = "1"
    data.setdefault("num_arxius", "0")
    data["accio"] = "missatge"

    preview = {
        "action": "send_message",
        "to": resolved or {"id": rid, "name": rid, "group": "manual_email"},
        "subject": subject,
        "body_preview": body[:500],
        "endpoint": "comunicacio/missatge.php",
    }
    if not confirm:
        preview["note"] = "PREVIEW only. Nothing sent. Call again with confirm=true to send."
        return _ok(preview)

    try:
        resp = s.post("comunicacio/missatge.php", data=data)
    except LoginError as e:
        return _err(str(e))
    sent_ok = ("missatge" in resp.lower()) and ("error" not in resp[:2000].lower())
    preview.update(
        {
            "applied": True,
            "verified": sent_ok,
            "note": None if sent_ok else "POST sent; could not confirm delivery from response.",
        }
    )
    return _ok(preview)


@mcp.tool()
def list_message_recipients(query: str = "") -> str:
    """List message recipients from the compose directory (teachers, admin, contacts).
    Optional query filters by name substring. Use to find a recipient_id for
    send_message. Read-only."""
    try:
        html = _s().get("comunicacio/missatge.php")
    except LoginError as e:
        return _err(str(e))
    recips = parse.parse_message_compose(html)["recipients"]
    if query:
        ql = query.lower()
        recips = [r for r in recips if ql in r["name"].lower()]
    return _ok({"recipients": recips[:200], "count": len(recips)})


def main() -> None:
    import sys

    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "setup":
        from .config import setup

        raise SystemExit(setup())
    if cmd == "connect":
        from .connect import connect

        raise SystemExit(connect())
    if cmd in ("-h", "--help", "help"):
        print(
            "clickedu-mcp setup     enter your school, login and pass file, then connect your AI apps\n"
            "clickedu-mcp connect   add Clickedu to the AI apps on this computer again\n"
            "clickedu-mcp           run the MCP server (your AI app starts it by itself)"
        )
        raise SystemExit(0)
    if sys.stdin.isatty():
        print(
            "This is the Clickedu connector for your AI app; the app starts it by itself.\n"
            "To set it up or change your password, run:  clickedu-mcp setup",
            file=sys.stderr,
        )
        raise SystemExit(0)

    # If no credentials are configured yet, guide the user instead of crashing
    # cryptically when the MCP client launches us.
    if not os.environ.get("CLICKEDU_USERNAME"):
        from .config import config_env_path

        print(
            "clickedu-mcp is not configured yet.\n"
            "Run the one-time setup first:\n"
            "  clickedu-mcp setup\n"
            f"(it writes {config_env_path()})",
            file=sys.stderr,
        )
        raise SystemExit(2)

    # Local stdio server, launched by the MCP client (Codex, Claude Code, ...).
    mcp.run()


if __name__ == "__main__":
    main()
