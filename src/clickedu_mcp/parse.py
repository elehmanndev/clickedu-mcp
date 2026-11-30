"""HTML -> clean dicts for each Clickedu page. All input is already decoded text."""
from __future__ import annotations

import re
from bs4 import BeautifulSoup

DAY_STARTS = [140, 280, 420, 560, 700]


def _soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "lxml")


def _clean(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def _num(style: str, key: str) -> float:
    m = re.search(rf"{key}:\s*([\d.]+)", style or "")
    return float(m.group(1)) if m else 0.0


# --- schedule --------------------------------------------------------------
def parse_schedule(html: str) -> dict:
    soup = _soup(html)
    days = []
    for d in soup.select("#horari_titols .titol_dia, .titol_dia"):
        txt = _clean(d.get_text())
        m = re.match(r"(.+?)\s*\((\d{2}/\d{2}/\d{4})\)", txt)
        days.append(
            {"name": m.group(1) if m else txt, "date": m.group(2) if m else None}
        )
        if len(days) == 5:
            break
    zone = soup.find(id="horari_zona")
    blocks = []
    for b in zone.select(".bloc_colocable") if zone else []:
        style = b.get("style", "")
        left = _num(style, "left")
        di = min(range(len(DAY_STARTS)), key=lambda i: abs(left - DAY_STARTS[i]))

        def field(cls, strip_label=None):
            el = b.select_one("." + cls)
            if not el:
                return None
            t = _clean(el.get_text(" "))
            if strip_label:
                t = re.sub(rf"^{strip_label}\s*:?\s*", "", t)
            return t

        link_el = b.select_one(".bc_vincle a[href]")
        hrs = field("bc_hores") or ""
        hm = re.search(r"(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})", hrs)
        blocks.append(
            {
                "day": days[di]["name"] if di < len(days) else None,
                "date": days[di]["date"] if di < len(days) else None,
                "start": hm.group(1) if hm else None,
                "end": hm.group(2) if hm else None,
                "subject": field("bc_assig"),
                "group": field("bc_classesgrups", "Grups i/o classes"),
                "teachers": field("bc_profes", "Professors"),
                "room": field("bc_aula", "Aula"),
                "date_range": field("bc_dates"),
                "session_link": link_el.get("href") if link_el else None,
                "_top": _num(style, "top"),
            }
        )
    blocks.sort(key=lambda x: (x["date"] or "", x["_top"]))
    for b in blocks:
        b.pop("_top", None)
    return {"days": days, "sessions": blocks, "count": len(blocks)}


# --- subjects + rosters ----------------------------------------------------
def parse_subjects(html: str) -> dict:
    soup = _soup(html)
    subjects, tools = [], []
    for p in soup.select(".panel"):
        head = p.select_one(".panel-heading")
        name = _clean(head.get_text(" ")) if head else ""
        if not name:
            continue
        roster = p.select_one('a[href*="Classes/Students"]')
        rid = None
        if roster:
            m = re.search(r"id=(\d+)", roster.get("href", ""))
            rid = m.group(1) if m else None
        links = [
            {"label": _clean(a.get_text()), "href": a.get("href")}
            for a in p.select("a[href]")
            if _clean(a.get_text())
        ]
        subj = None
        ev = p.select_one('a[href*="EvaluateTermly&id="], a[href*="Subject&do=Index&id="]')
        if ev:
            m = re.search(r"[?&]id=(\d+)", ev.get("href", ""))
            subj = m.group(1) if m else None
        entry = {"name": name, "class_id": rid, "subject_id": subj, "links": links[:6]}
        # Subject cards name a course + group (e.g. "... Primer d'ESO-A"); tool
        # cards are single words like "avaluacions". Heuristic: a subject card
        # has a group token (A-D suffix) or a roster link.
        if rid or re.search(r"d'ESO|Batx|Primer|Segon|Tercer|Quart|-[A-D]\b", name):
            subjects.append(entry)
        else:
            tools.append({"name": name, "links": links[:4]})
    return {"subjects": subjects, "tools": tools}


def parse_roster(html: str) -> dict:
    soup = _soup(html)
    students = []
    seen = set()
    for a in soup.select('a[href*="fitxa_alumne"]'):
        m = re.search(r"alum=(\d+)", a.get("href", ""))
        if not m:
            continue
        alu = m.group(1)
        row = a.find_parent("tr")
        name = ""
        if row:
            for td in row.find_all("td"):
                t = _clean(td.get_text(" "))
                if t and not t.isdigit() and "," in t:
                    name = t
                    break
        if alu not in seen:
            seen.add(alu)
            students.append({"alu_id": alu, "name": name})
    return {"students": students, "count": len(students)}


# --- session detail --------------------------------------------------------
def parse_session(html: str) -> dict:
    soup = _soup(html)
    title = _clean(soup.title.get_text()) if soup.title else None
    # content / valoracio textarea + fields
    content = {}
    for ta in soup.find_all("textarea"):
        nm = ta.get("name")
        if nm and nm != "selector_idioma":
            content[nm] = _clean(ta.get_text())
    # attendance link for this session
    att = re.search(r'(assistencia/index\.php\?[^"\']+)', html)
    headings = [_clean(h.get_text()) for h in soup.select("h1,h2,h3")][:6]
    return {
        "title": title,
        "headings": [h for h in headings if h],
        "content_fields": content,
        "attendance_link": att.group(1) if att else None,
    }


# --- attendance (read current state from assistencia page) -----------------
def parse_tutor_conversation_form(html: str) -> dict:
    """The 'Nova conversa' form of the tutor conversations (conversa_tutor.php).

    Returns the participant checkboxes (the student and each linked parent, with
    their label and role), the notify checkbox name, the hidden fields, and the
    form action. Field names are read from the page, never assumed."""
    soup = _soup(html)
    form = soup.find("form", attrs={"name": "frm_conv"})
    if form is None:
        return {"found": False}
    participants, notify = [], None
    for cb in form.find_all("input", attrs={"type": "checkbox"}):
        name = cb.get("name") or ""
        label_el = soup.find("label", attrs={"for": cb.get("id")}) if cb.get("id") else None
        label = _clean(label_el.get_text(" ")) if label_el else ""
        if "notific" in name.lower() or "notific" in label.lower():
            notify = name
            continue
        m = re.match(r"(.*?)\s*\(([^)]*)\)\s*$", label)
        participants.append({
            "field": name,
            "name": m.group(1) if m else label,
            "role": (m.group(2) if m else "").replace("/a", "").strip(),
            "is_student": name == "check_alumne",
        })
    hidden = {i.get("name"): i.get("value", "") for i in form.find_all("input", attrs={"type": "hidden"})
              if i.get("name")}
    tutor = None
    for td in form.find_all("td"):
        if _clean(td.get_text()).startswith("Tutor"):
            nxt = td.find_next_sibling("td")
            tutor = _clean(nxt.get_text(" ")) if nxt else None
            break
    return {
        "found": True,
        "action": form.get("action"),
        "tutor": tutor,
        "participants": participants,
        "notify_field": notify,
        "hidden": hidden,
        "title_field": "v_titol" if form.find("input", attrs={"name": "v_titol"}) else None,
        "text_field": "t_text" if form.find("textarea", attrs={"name": "t_text"}) else None,
        "submit": {"name": "Guardar", "value": "Guardar"}
        if form.find("input", attrs={"name": "Guardar"}) else None,
    }


def markdown_to_plain(md: str) -> str:
    """Turn Markdown (e.g. a Granola meeting summary) into readable plain text
    for a Clickedu textarea, which shows characters literally: headings keep
    their text on their own line, ** / __ / * / _ / ` / ~~ emphasis markers are
    removed, links keep 'text (url)', list items keep a '- ' or 'n. ' marker
    (nesting kept with two spaces), paragraphs and line breaks are preserved,
    and runs of blank lines collapse to one."""
    text = (md or "").replace("\r\n", "\n").replace("\r", "\n")
    out = []
    for raw in text.split("\n"):
        line = raw.rstrip()
        if re.fullmatch(r"\s*([-*_])(\s*\1){2,}\s*", line):  # horizontal rule
            out.append("")
            continue
        line = re.sub(r"^\s{0,3}#{1,6}\s+", "", line)  # heading marker
        line = re.sub(r"\s+#+\s*$", "", line)  # closing heading hashes
        line = re.sub(r"^(\s*)>\s?", r"\1", line)  # blockquote
        m = re.match(r"^(\s*)[-*+]\s+(?:\[[ xX]\]\s+)?(.*)$", line)  # bullet / task
        if m:
            line = "  " * (len(m.group(1).expandtabs(2)) // 2) + "- " + m.group(2)
        else:
            m = re.match(r"^(\s*)(\d+)[.)]\s+(.*)$", line)  # numbered
            if m:
                line = "  " * (len(m.group(1).expandtabs(2)) // 2) + f"{m.group(2)}. {m.group(3)}"
        line = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r"\1 (\2)", line)  # image
        line = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", line)  # link
        line = re.sub(r"`+([^`]*)`+", r"\1", line)  # code
        line = re.sub(r"(\*\*|__)(.+?)\1", r"\2", line)  # bold
        line = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", line)  # italic *
        line = re.sub(r"(?<![\w_])_(?!\s)(.+?)(?<!\s)_(?![\w_])", r"\1", line)  # italic _
        line = re.sub(r"~~(.+?)~~", r"\1", line)  # strikethrough
        line = line.replace("**", "").replace("__", "")  # leftover unmatched
        out.append(line)
    plain = "\n".join(out)
    plain = re.sub(r"\n{3,}", "\n\n", plain)
    return plain.strip()


def parse_tutor_conversation(html: str) -> dict:
    """One saved tutor conversation (conversa_tutor.php?accio=llegir&id=...):
    tutor, participants, title, date and the messages with their text (line
    breaks kept). The page does not show whether participants were notified."""
    soup = _soup(html)
    form = soup.find("form", attrs={"name": "frm_conv"})
    if form is None:
        return {"found": False}
    fields: dict[str, str] = {}
    participants: list[str] = []
    for tr in form.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) < 2:
            continue
        key = _clean(tds[0].get_text(" ")).split(":")[0].lower()
        if key.startswith("participants"):
            participants = [_clean(x.get_text(" ")) for x in tds[1].find_all("div") if _clean(x.get_text())]
        elif key in ("tutor/a", "titol", "títol", "data i hora", "classe"):
            fields[key] = _clean(tds[1].get_text(" "))
    messages = []
    for body in form.find_all("div", class_="PerSobre"):
        for br in body.find_all("br"):
            br.replace_with("\n")
        text = "\n".join(line.strip() for line in body.get_text().split("\n")).strip()
        if text:
            messages.append(text)
    return {
        "found": True,
        "tutor": fields.get("tutor/a"),
        "title": fields.get("titol") or fields.get("títol"),
        "date": fields.get("data i hora"),
        "class": fields.get("classe"),
        "participants": [re.sub(r"\s*\(\)\s*$", "", p) for p in participants],
        "messages": messages,
    }


def parse_tutor_conversations(html: str) -> dict:
    """The 'Converses del tutor' list in the student file (p=comunicacio)."""
    soup = _soup(html)
    convs = []
    for h in soup.find_all(["h2", "h3", "h4", "strong", "legend", "div"]):
        if _clean(h.get_text()).startswith("Converses del tutor") and len(h.get_text()) < 80:
            box = h.find_parent(["div", "fieldset"]) or h
            for a in box.find_all("a", href=re.compile(r"conversa_tutor\.php\?.*accio=(?!crear)")):
                row = a.find_parent("tr")
                convs.append({
                    "title": _clean(a.get_text()) or None,
                    "href": a.get("href"),
                    "row": _clean(row.get_text(" "))[:200] if row else None,
                })
            break
    empty = "No hi ha cap conversa" in soup.get_text()
    return {"conversations": convs, "count": len(convs), "none_message": empty}


def check_session_form(html: str, data: dict) -> str | None:
    """Make sure the replayed session form is the real, complete attendance form
    before writing it back. Checks structure, not state: a session where every
    student is present has no checked attendance radio, and that is valid.

    Returns None if it is safe to replay, or a reason to refuse."""
    soup = _soup(html)
    form = soup.find("form", attrs={"name": "frm_assistencia"})
    if form is None:
        return "the attendance form (frm_assistencia) is not on the page"
    radio_students = {
        (el.get("name") or "").split("_")[-1]
        for el in form.find_all("input", attrs={"type": "radio"})
        if (el.get("name") or "").startswith("rbtn_ar_")
    }
    if not radio_students:
        return "the attendance form has no student rows"
    if data.get("action") != "guardar_assistencies":
        return "the form's hidden action is not guardar_assistencies"
    # every student row's always-sent fields must be in the replay
    missing = [a for a in radio_students if f"hid_del_noid_{a}" not in data
               and not any(k.startswith("hid_del_") and k.endswith(f"_{a}") for k in data)]
    if missing:
        return f"the replay is missing {len(missing)} student rows"
    return None


_ABS_RET = {"1": "absent", "2": "late"}


def parse_justify_bloc(html: str) -> dict:
    """The 'Justificar en bloc' page of one student (assignatures/assistencia.php
    ?p=justificar_bloc&alum=..&ini=YYYYMMDD&fi=YYYYMMDD&mst=0|1). With mst=0 it
    lists the unjustified absences and lates; with mst=1 ("mostrar totes les
    sessions") also every other session of the range, including those where the
    register was not taken (type "not_taken") and present ones. Each item has a
    key (the record id, or the session key for sessions without a record), date,
    time, subject, type and the hidden fields the browser sends for its row.

    The save form's markup is not well nested (it opens inside a table row), so
    BeautifulSoup closes it early; the fields a browser sends are read from the
    raw HTML between the form tag and its </form>."""
    soup = _soup(html)
    name_el = soup.find("input", attrs={"name": "v_nom_alumne"})
    student = name_el.get("value") if name_el else None
    form = soup.find("form", attrs={"name": "frm_act_justificacio_bloc"})
    if form is None:
        return {"found": False, "student": student, "items": []}
    items = []
    table = form.find("table")
    for tr in (table.find_all("tr") if table else [])[1:]:
        tds = tr.find_all("td")
        chk = tr.find("input", attrs={"type": "checkbox", "name": re.compile(r"^chk_")})
        # Every row with a checkbox counts, even short ones: a "Present" row has
        # no annotation cell. Skipping it shifts the row indexes the server
        # expects, and the save then applies only to the first rows.
        if not chk or len(tds) < 5:
            continue
        rec = tr.find("input", attrs={"name": re.compile(r"^id_\d+$")})
        sess = tr.find("input", attrs={"name": re.compile(r"^id_sessio_\d+$")})
        kind = tr.find("input", attrs={"name": re.compile(r"^abs_ret_id_\d+$")})
        idx = rec.get("name").split("_")[1] if rec else None
        label = _clean(tds[4].get_text(" "))
        rec_id = rec.get("value") if rec else ""
        kind_v = kind.get("value") if kind else ""
        low = label.lower()
        if "justificad" in low or "justificat" in low:
            # already justified: the hidden abs_ret_id still says absent/late
            typ = "justified"
        elif kind_v in _ABS_RET:
            typ = _ABS_RET[kind_v]
        elif "passat llista" in low:
            typ = "not_taken"  # the teacher did not take the register
        elif low.startswith("present"):
            typ = "present"
        else:
            typ = label
        dm = re.search(r"(\d{2})/(\d{2})/(\d{4})", tds[1].get_text())
        hm = re.findall(r"(\d{1,2})[.:](\d{2})", tds[2].get_text())
        items.append({
            "record_id": rec_id if rec_id and rec_id != "0" else None,
            "key": rec_id if rec_id and rec_id != "0" else (sess.get("value") if sess else None),
            "index": idx,
            "session_id": sess.get("value") if sess else None,
            "date": f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}" if dm else _clean(tds[1].get_text()),
            "start": f"{hm[0][0].zfill(2)}:{hm[0][1]}" if hm else None,
            "end": f"{hm[1][0].zfill(2)}:{hm[1][1]}" if len(hm) > 1 else None,
            "subject": _clean(tds[3].get_text(" ")),
            "type": typ,
            "type_label": label,
            "annotation": (_clean(tds[5].get_text(" ")) or None) if len(tds) > 5 else None,
            "checkbox": chk.get("name"),
            "hidden": {"id": rec_id or "", "id_sessio": sess.get("value") if sess else "",
                       "abs_ret_id": kind_v or ""},
        })
    # raw save-form fields (see docstring)
    m = re.search(r'<form[^>]*name="frm_act_justificacio_bloc"[^>]*>(.*?)</form>', html, re.S)
    raw = m.group(1) if m else ""
    action_m = re.search(r'<form[^>]*name="frm_act_justificacio_bloc"[^>]*action="([^"]*)"', html) or \
        re.search(r'<form[^>]*action="([^"]*)"[^>]*name="frm_act_justificacio_bloc"', html)
    fixed = {}
    for nm in ("v_nom_alumne", "r", "mst", "p", "alum"):
        fm = re.search(rf'<input[^>]*name="{nm}"[^>]*value="([^"]*)"', raw)
        if fm:
            fixed[nm] = _html_unescape(fm.group(1))
    return {
        "found": True,
        "student": student,
        "items": items,
        "save": {
            "action": action_m.group(1) if action_m else None,
            "hidden": fixed,
            "note_field": "v_anotacio" if 'name="v_anotacio"' in raw else None,
            "email_copy_field": "ind_email" if 'name="ind_email"' in raw else None,
            "submit": ("Guardar", "Justificar seleccionats") if 'name="Guardar"' in raw else None,
        },
    }


def _html_unescape(v: str) -> str:
    import html as _h
    return _h.unescape(v)


HOMEWORK = {"1": "fets", "2": "no fets", "3": "no demanats"}


def parse_session_views(html: str) -> dict:
    """The per-student views of a session page besides attendance: the menu of
    views (Deures, Observacions, Treball, Comportament...) with their ids, and
    for each student the current homework value, homework note, and the value of
    every param_<view>_<alu> field (free text for Observacions, a select or radio
    for the others). Also the name and state of each student's email checkbox.

    View ids come from the page menu, never hardcoded: they can differ per school."""
    soup = _soup(html)
    views = {}
    for li in soup.find_all("li", attrs={"name": "vista"}):
        vid = li.get("id")
        if vid and vid not in ("0",):
            views[vid] = _clean(li.get_text(" "))
    # options for select/radio views, so a teacher's words can map to a value
    view_options: dict[str, list] = {}
    students: dict[str, dict] = {}

    def st(alu):
        return students.setdefault(alu, {"alu_id": alu, "name": "", "views": {}})

    for vid in views:
        box = soup.find(id=f"vista_param_{vid}")
        if box is None:
            continue
        for el in box.find_all(["input", "select", "textarea"]):
            name = el.get("name") or ""
            if vid == "deures":
                m = re.fullmatch(r"deures_(\d+)(_obs)?", name)
                if not m:
                    continue
                s = st(m.group(1))
                if m.group(2):
                    s["homework_note"] = el.get_text()
                elif el.has_attr("checked"):
                    s["homework"] = HOMEWORK.get(el.get("value"), el.get("value"))
                s.setdefault("homework", None)
                continue
            m = re.fullmatch(rf"param_{re.escape(vid)}_(\d+)", name)
            if not m:
                continue
            s = st(m.group(1))
            if el.name == "textarea":
                s["views"][vid] = el.get_text()
                view_options.setdefault(vid, "text")
            elif el.name == "select":
                opt = el.select_one("option[selected]")
                s["views"][vid] = _clean(opt.get_text()) if opt and opt.get("value") else None
                if vid not in view_options:
                    view_options[vid] = [
                        {"value": o.get("value"), "label": _clean(o.get_text())}
                        for o in el.find_all("option") if o.get("value")
                    ]
            elif el.get("type") == "radio":
                if el.has_attr("checked"):
                    s["views"][vid] = el.get("value")
                s["views"].setdefault(vid, None)
                opts = view_options.setdefault(vid, [])
                if isinstance(opts, list) and not any(o["value"] == el.get("value") for o in opts):
                    opts.append({"value": el.get("value"), "label": el.get("value")})
    # names and email checkboxes from the main attendance view
    main = soup.find(id="vista_param_0")
    if main:
        for cb in main.find_all("input", attrs={"name": re.compile(r"^cbtn_mail_")}):
            alu = cb.get("name").split("_")[-1]
            s = st(alu)
            s["email_field"] = cb.get("name")
            s["email_checked"] = cb.has_attr("checked")
            row = cb.find_parent("tr")
            if row and not s["name"]:
                for td in row.find_all("td"):
                    t = _clean(td.get_text(" "))
                    if "," in t and not t[:1].isdigit():
                        s["name"] = t
                        break
    return {
        "views": [{"id": k, "name": v,
                   "kind": ("text" if view_options.get(k) == "text"
                            else "homework" if k == "deures" else "choice"),
                   "options": (view_options.get(k) if isinstance(view_options.get(k), list)
                               else [{"value": v2, "label": l} for v2, l in HOMEWORK.items()]
                               if k == "deures" else None)}
                  for k, v in views.items()],
        "students": sorted(students.values(), key=lambda x: x["name"]),
    }


def parse_attendance_state(html: str) -> dict:
    """Parse the per-student attendance controls into a reviewable list.

    Each student has a radio group ``rbtn_ar_<rec>_<alu>`` with value 1 = absent,
    value 2 = late (retard); neither checked = present.
    """
    soup = _soup(html)
    groups: dict[str, list] = {}
    for inp in soup.select('input[name^="rbtn_ar_"]'):
        groups.setdefault(inp.get("name", ""), []).append(inp)

    status_map = {"1": "absent", "2": "late"}
    state = []
    for name, radios in groups.items():
        key = name[len("rbtn_ar_"):]  # <rec>_<alu>
        alu = key.split("_")[-1]
        checked = next((r for r in radios if r.has_attr("checked")), None)
        status = status_map.get(checked.get("value"), "present") if checked else "present"
        # Student name: the row holding this control, first cell with a comma.
        row = radios[0].find_parent("tr")
        nm = ""
        if row:
            for td in row.find_all("td"):
                t = _clean(td.get_text(" "))
                if "," in t and not t[0].isdigit():
                    nm = t
                    break
        reason_el = soup.select_one(f'select[name="cbtn_motiu_{key}"]')
        reason = None
        if reason_el:
            opt = reason_el.select_one("option[selected]")
            reason = _clean(opt.get_text()) if opt and opt.get("value") else None
        just = soup.select_one(f'input[name="cbtn_just_{key}"]')
        state.append(
            {
                "alu_id": alu,
                "name": nm,
                "key": key,
                "status": status,
                "absent": status == "absent",
                "reason": reason,
                "justified": bool(just and just.has_attr("checked")),
            }
        )
    state.sort(key=lambda x: x["name"])
    return {"students": state, "count": len(state)}


def collect_form_state(html: str, form_action_contains: str = "", form_name: str = "") -> dict:
    """Collect every current form field value, to replay a form safely.

    Prefer form_name: some Clickedu forms have an empty action (the attendance
    form posts to its own URL), and matching on action then picks the wrong form,
    such as the language selector, which would drop every other student's state.
    Returns {} when the form is not found; callers must treat that as an error."""
    soup = _soup(html)
    form = None
    if form_name:
        form = soup.find("form", attrs={"name": form_name})
    else:
        for f in soup.find_all("form"):
            if form_action_contains and form_action_contains in (f.get("action") or ""):
                form = f
                break
    if form is None:
        return {}
    # Reproduce what a browser submits: disabled controls are not sent, and a
    # select with no option marked selected sends its first option.
    data: dict[str, str] = {}
    for inp in form.find_all("input"):
        nm = inp.get("name")
        if not nm or inp.has_attr("disabled"):
            continue
        typ = (inp.get("type") or "text").lower()
        if typ in ("checkbox", "radio"):
            if inp.has_attr("checked"):
                data[nm] = inp.get("value", "on")
        elif typ not in ("submit", "button", "file", "image", "reset"):
            data[nm] = inp.get("value", "")
    for sel in form.find_all("select"):
        nm = sel.get("name")
        if not nm or sel.has_attr("disabled"):
            continue
        opt = sel.select_one("option[selected]") or sel.find("option")
        if opt is None:
            continue
        val = opt.get("value")
        data[nm] = val if val is not None else opt.get_text()
    for ta in form.find_all("textarea"):
        nm = ta.get("name")
        if nm and not ta.has_attr("disabled"):
            data[nm] = ta.get_text()
    return data


# --- generic list pages (calendar, inbox, chat, documents, files) ----------
def page_error(html: str) -> str | None:
    """Return Clickedu's own error message if the page is an error screen rather
    than real content (e.g. 'Dades incorrectes' shown in a bootbox alert)."""
    m = re.search(r"bootbox\.alert\(\{[^}]*?message\s*:\s*'([^']*)'", html, re.S)
    if m:
        msg = _clean(re.sub(r"<[^>]+>", " ", m.group(1)))
        return msg or "Clickedu returned an alert with no message"
    low = html[:5000].lower()
    for marker in ("no teniu permís", "no tiene permiso", "acceso denegado", "accés denegat"):
        if marker in low:
            return marker
    return None


_ACC_COLS = ("A", "AJ", "R", "RJ")


def _count(cell: str) -> int:
    cell = cell.strip()
    return int(cell) if cell.isdigit() else 0  # Clickedu prints "-" for zero


def parse_monthly_accumulated(html: str) -> dict:
    """'Resum mensual acumulat' for a class: per student, per month A / AJ / R / RJ
    and number of sessions, plus totals. R (unjustified late) and RJ (justified
    late) are kept separate on purpose. Every student on the class list is
    included, also those with no incidents."""
    soup = _soup(html)
    months_avail, months_sel = [], []
    sel = soup.find("select", attrs={"name": "mesos[]"})
    if sel:
        for o in sel.find_all("option"):
            item = {"value": o.get("value"), "label": _clean(o.get_text())}
            months_avail.append(item)
            if o.has_attr("selected"):
                months_sel.append(item)
    table = None
    for t in soup.find_all("table"):
        if "Alumne" in t.get_text()[:200]:
            table = t
            break
    if table is None:
        return {"months": months_sel, "available_months": months_avail, "students": []}
    rows = table.find_all("tr")
    # Header row 0: Alumne/a | <month> ... | Totals per alumne | Percentatges
    head = [_clean(c.get_text(" ")) for c in rows[0].find_all(["th", "td"])]
    month_labels = [h for h in head[1:] if not h.lower().startswith(("totals", "percent"))]
    students = []
    class_total = None
    for r in rows[2:]:
        cells = [_clean(c.get_text(" ")) for c in r.find_all(["th", "td"])]
        if len(cells) < 2 or not cells[0]:
            continue
        name, vals = cells[0], cells[1:]
        per_month, i = {}, 0
        for label in month_labels:
            chunk = vals[i:i + 5]
            i += 5
            if len(chunk) < 5:
                break
            per_month[label] = {**{k: _count(v) for k, v in zip(_ACC_COLS, chunk[:4])},
                                "sessions": _count(chunk[4])}
        tot = vals[i:i + 5]
        pct = vals[i + 5:i + 9]
        totals = ({**{k: _count(v) for k, v in zip(_ACC_COLS, tot[:4])},
                   "sessions": _count(tot[4]) if len(tot) > 4 else 0} if tot else {})
        row = {
            "name": name,
            "months": per_month,
            "totals": totals,
            "percentages": dict(zip(_ACC_COLS, pct)),
        }
        if name.lower() in ("total", "totals"):
            class_total = row
            continue
        students.append(row)
    return {
        "months": months_sel,
        "available_months": months_avail,
        "legend": {"A": "unjustified absences", "AJ": "justified absences",
                   "R": "unjustified lates", "RJ": "justified lates"},
        "students": students,
        "count": len(students),
        "class_total": class_total,
    }


_DAILY_KIND = {
    "assistència": "attendance",
    "deures": "homework",
    "treball": "work",
    "comportament": "behaviour",
    "comportament a lectura": "reading_behaviour",
    "llegeix?": "reading",
    "observacions": "observation",
}


def parse_student_daily(html: str) -> dict:
    """Day-by-day log of one student (the 'Dia a dia' details of the student
    file): one entry per recorded item with date, time, subject, kind
    (attendance / homework / work / behaviour / observation ...) and result.
    Attendance results distinguish 'absència', 'absència justificada', 'retard'
    and 'retard justificat'."""
    soup = _soup(html)
    period = None
    for el in soup.find_all(["h3", "h4", "strong", "b"]):
        t = _clean(el.get_text(" "))
        if t.lower().startswith("detalls"):
            period = t
            break
    table = soup.find("table")
    entries = []
    if table:
        for r in table.find_all("tr")[1:]:
            c = [_clean(x.get_text(" ")) for x in r.find_all("td")]
            if len(c) < 5:
                continue
            date, hour, subject, param, result = c[:5]
            obs = c[5] if len(c) > 5 and c[5] != "-" else None
            d = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", date)
            hm = re.findall(r"\d{1,2}:\d{2}", hour)
            entries.append({
                "date": f"{d.group(3)}-{d.group(2)}-{d.group(1)}" if d else date,
                "start": hm[0] if hm else None,
                "end": hm[1] if len(hm) > 1 else None,
                "subject": subject,
                "kind": _DAILY_KIND.get(param.lower(), param),
                "item": param,
                "result": result,
                "note": obs,
            })
    entries.sort(key=lambda e: (e["date"], e["start"] or ""))
    summary: dict[str, int] = {}
    for e in entries:
        if e["kind"] in ("attendance", "homework"):
            key = f'{e["kind"]}: {e["result"]}'
            summary[key] = summary.get(key, 0) + 1
    return {"period": period, "entries": entries, "count": len(entries), "summary": summary}


def parse_evaluation_structure(html: str) -> dict:
    """Structure of the 'Avaluar' page of one subject and term: the sections
    (level 0, with their weight in the final grade) and the activities inside
    them (level 1, with their weight inside the section), the students, and the
    available terms. Grades come separately as JSON (see parse_evaluation_grades)."""
    import html as _html

    soup = _soup(html)
    heads = [_clean(x.get_text(" ")) for x in soup.find_all(["h1", "h2", "h3", "h4"])]
    heads = [h for h in heads if h]
    # weights: input name percent_<parent>_<item>_<n>
    weights: dict[str, tuple[str, str]] = {}
    for inp in soup.select("input.InputPercent"):
        m = re.match(r"percent_(\d+)_(\d+)_\d+", inp.get("name", ""))
        if m:
            weights[m.group(2)] = (m.group(1), inp.get("value") or "")
    items = []
    for th in soup.select("th[attr-item]"):
        iid = th.get("attr-item")
        cls = " ".join(th.get("class") or [])
        level = 1 if "nivell-1" in cls else 0
        pop = BeautifulSoup(_html.unescape(th.get("data-content", "")), "lxml").get_text(" ", strip=True)
        a = th.find("a", class_="header-name")
        parent, w = weights.get(iid, (None, ""))
        items.append({
            "item_id": iid,
            "code": _clean(a.get_text()) if a else None,
            "name": _clean(pop) or None,
            "level": "section" if level == 0 else "activity",
            "parent_id": parent if level == 1 else None,
            "weight_percent": float(w) if re.fullmatch(r"\d+(\.\d+)?", w or "") else None,
            "has_children": th.get("attr-children") == "1",
        })
    students = {}
    for inp in soup.select("input[attr-student]"):
        sid = inp.get("attr-student")
        if sid and sid not in students:
            row = inp.find_parent("tr")
            name = ""
            if row:
                first = row.find(["th", "td"])
                name = re.sub(r"^\d+\s*\.\s*", "", _clean(first.get_text(" "))) if first else ""
            students[sid] = name
    terms = sorted(set(re.findall(r"trm=(\d+)(?![\dp])", html)))
    return {
        "subject": heads[0] if heads else None,
        "course": heads[1] if len(heads) > 1 else None,
        "term": heads[2] if len(heads) > 2 else None,
        "term_ids": terms,
        "items": items,
        "students": [{"alu_id": k, "name": v} for k, v in students.items()],
    }


def parse_class_behaviour(html: str) -> dict:
    """'Comportament' reports of a class group (incidències and mèrits). Each
    report panel is returned with its title and, when Clickedu shows a table,
    its rows as header->value dicts. Panels with no data are listed as empty.

    Note: only validated on a class with no incidents recorded; the row layout of
    a filled report is read generically from its table headers."""
    soup = _soup(html)
    dfrom = soup.find("input", attrs={"name": "dataIni"})
    dto = soup.find("input", attrs={"name": "dataFi"})
    reports = []
    for p in soup.select(".panel"):
        head = p.select_one(".panel-heading")
        body = p.select_one(".panel-body")
        if not head or not body:
            continue
        title = _clean(head.get_text(" "))
        if title.startswith("Paràmetres"):
            continue
        rows = []
        table = body.find("table")
        if table:
            trs = table.find_all("tr")
            headers = [_clean(c.get_text(" ")) for c in trs[0].find_all(["th", "td"])] if trs else []
            for tr in trs[1:]:
                cells = [_clean(c.get_text(" ")) for c in tr.find_all(["th", "td"])]
                if any(cells):
                    rows.append(dict(zip(headers, cells)) if headers else {"cells": cells})
        reports.append({"report": title, "rows": rows,
                        "has_data": bool(rows) or "No hi ha dades" not in body.get_text()})
    return {
        "date_from": dfrom.get("value") if dfrom else None,
        "date_to": dto.get("value") if dto else None,
        "reports": reports,
        "incidents": [r for r in reports if r["has_data"]],
    }


def _ymd(raw: str | None) -> str | None:
    if raw and re.fullmatch(r"\d{8}", raw):
        return f"{raw[:4]}-{raw[4:6]}-{raw[6:]}"
    return None


def parse_calendar(html: str) -> dict:
    """Events of the calendar view. Each event link carries its date in the href
    (date=YYYYMMDD); the time sits in the <i> just before it and the full title,
    place and owner are in the overlib tooltip."""
    soup = _soup(html)
    events = []
    for a in soup.select("a.event"):
        if "dayModLink" in (a.get("class") or []):
            continue  # "Nou esdeveniment" button, not an event
        href = a.get("href", "")
        m_date = re.search(r"[?&]date=(\d{8})", href)
        m_id = re.search(r"[?&]id=(\d+)", href)
        time = None
        prev = a.find_previous_sibling("i")
        if prev:
            time = _clean(prev.get_text())
        tip = a.get("onmouseover", "")
        m_cap = re.search(r"CAPTION,\s*'([^']*)'", tip)
        m_owner = re.search(r"Propietari:\s*([^&<]+)", tip)
        events.append(
            {
                "date": _ymd(m_date.group(1) if m_date else None),
                "time": time,
                "title": _clean(a.get_text()),
                "full_title": _clean(m_cap.group(1)) if m_cap else None,
                "owner": _clean(m_owner.group(1)) if m_owner else None,
                "event_id": m_id.group(1) if m_id else None,
            }
        )
    events.sort(key=lambda e: (e["date"] or "", e["time"] or ""))
    return {"events": events, "count": len(events)}


def parse_messages(html: str) -> dict:
    """The Communication module is a send/broadcast hub, not a received-mail inbox.
    Return the available sections and any message rows that are present."""
    soup = _soup(html)
    msgs = []
    for row in soup.select("table tr"):
        cells = [_clean(td.get_text(" ")) for td in row.find_all("td")]
        cells = [c for c in cells if c]
        link = row.select_one('a[href*="missatge"], a[href*="Message"], a[href*="conversa"]')
        if len(cells) >= 2:
            msgs.append({"cells": cells[:6], "link": link.get("href") if link else None})
    sections = []
    for a in soup.select("a[href]"):
        t = _clean(a.get_text())
        if t and any(k in t.lower() for k in ("tramesa", "correu", "històric", "directori", "missatge")):
            sections.append({"label": t[:60], "href": a.get("href")})
    out = {"messages": msgs[:100], "count": len(msgs), "sections": sections[:12]}
    if not msgs:
        out["note"] = (
            "Communication is a broadcast/mass-email hub; received personal messages "
            "live in the chat module (get_chat_contacts)."
        )
    return out


_CHAT_HINT_IDS = {
    "new-conversation-hint", "loading-conversations", "empty-archive-hint",
    "loading-contacts", "reload-contacts", "add-members-hint",
    "reload-group-contacts", "loading-details",
}


def parse_chat_contacts(html: str) -> dict:
    soup = _soup(html)
    contacts = []
    for item in soup.select(".list-group-item"):
        if (item.get("data-id") or item.get("id")) in _CHAT_HINT_IDS:
            continue
        name = _clean(item.get_text(" "))
        cls = " ".join(item.get("class", []))
        if name and "hidden" not in cls:
            contacts.append({"name": name[:80], "data_id": item.get("data-id")})
    out = {"contacts": contacts[:100], "count": len(contacts)}
    if not contacts:
        out["note"] = (
            "Chat conversations/contacts load from the Messaging JSON API and this "
            "account currently shows none. Use list_message_recipients to send a new "
            "message to anyone in your directory."
        )
    return out


def parse_documents(html: str) -> dict:
    soup = _soup(html)
    docs = []
    for a in soup.select('a[href]'):
        href = a.get("href", "")
        txt = _clean(a.get_text())
        if txt and any(k in href.lower() for k in ("doc", "file", "arxiu", "download", "baixar")):
            docs.append({"name": txt[:120], "href": href})
    out = {"documents": docs[:100], "count": len(docs)}
    if not docs:
        out["note"] = "No recent documents in the registry for this account."
    return out


def parse_files(html: str) -> dict:
    soup = _soup(html)
    items = []
    for el in soup.select(".llegenda_element, .tab-arxius a, a[href*='files']"):
        t = _clean(el.get_text(" "))
        href = el.get("href") if el.name == "a" else None
        if t:
            items.append({"name": t[:120], "href": href})
    return {"items": items[:100], "count": len(items)}


def parse_message_compose(html: str) -> dict:
    """Extract recipient directory + token from the compose page for send_message."""
    soup = _soup(html)
    recipients = []
    for sel in soup.select('select[name^="select_0_"]'):
        group = sel.get("name")
        for o in sel.find_all("option"):
            val = o.get("value")
            if val and val.startswith("u_"):
                recipients.append(
                    {"id": val, "name": _clean(o.get_text()), "group": group}
                )
    token_el = soup.select_one('input[name="token"]')
    return {
        "recipients": recipients,
        "token": token_el.get("value", "") if token_el else "",
    }


def parse_items_page(html: str) -> dict:
    """The 'Ítems avaluatius' management page of one subject and term
    (go/Index.php?ctr=Subject/Items&do=Index&id=<subject>&trm=<term>): the weight
    input of every item (with the attributes the page's savePercentage() posts),
    the items Clickedu lets the teacher delete (the 'Eliminar' checkboxes), and the
    sum of the top-level weights the page shows."""
    soup = _soup(html)
    weights = {}
    total = None
    for inp in soup.select("input.InputPercent"):
        name = inp.get("name") or ""
        if name == "percent_parent_0_0_0":
            v = inp.get("value") or ""
            total = float(v) if re.fullmatch(r"\d+(\.\d+)?", v) else None
            continue
        if inp.has_attr("disabled") or name.startswith("percent_parent_"):
            continue
        item = inp.get("attr-item")
        if item and item not in weights:
            v = inp.get("value") or ""
            weights[item] = {
                "item_id": item,
                "parent_id": inp.get("attr-pare"),
                "item_type": inp.get("attr-type") or "",
                "parent_type": inp.get("attr-pare-type") or "",
                "level": inp.get("level"),
                "weight_percent": float(v) if re.fullmatch(r"\d+(\.\d+)?", v) else None,
            }
    deletable = {}
    for cb in soup.select("input.CheckEliminar"):
        m = re.fullmatch(r"criteri_avaluacio\[(\d+)\]", cb.get("name") or "")
        if m:
            deletable[m.group(1)] = cb.get("tipus") or "item"
    terms = sorted(set(re.findall(r"trm=(\d+)", html)))
    return {"weights": weights, "deletable": deletable, "top_level_total": total,
            "term_ids": terms}


def page_alert(html: str) -> str | None:
    """The message of a Clickedu bootbox alert, success or failure
    ('Guardat correctament', 'Eliminat correctament', 'Dades incorrectes')."""
    m = re.search(r"bootbox\.alert\(\{[^}]*?message\s*:\s*'([^']*)'", html, re.S)
    return _clean(re.sub(r"<[^>]+>", " ", m.group(1))) if m else None


# --- tutor class pages ('La meva classe') ------------------------------------
def unexpected_error_page(html: str) -> str | None:
    """Clickedu's full-page error screens ('Vaja! Ha ocorregut un error
    inesperat', 'Llamp de rellamp! Alguna cosa ha anat malament'), which come
    back with a normal status instead of real content."""
    soup = _soup(html)
    msg = soup.select_one(".TitleMsg")
    if msg and soup.select_one(".TextMsg"):
        return _clean(msg.get_text(" ")) or "Clickedu showed an error page"
    return None


def _cell_count(td) -> dict:
    """A cell of the indicators table holds a small table of label -> count."""
    out = {}
    for tr in td.find_all("tr"):
        tds = tr.find_all("td")
        if len(tds) >= 2:
            raw = _clean(tds[1].get_text(" "))
            m = re.match(r"(\d+)(?:\s*\(([\d.]+)%\))?", raw)
            out[_clean(tds[0].get_text(" "))] = (
                {"count": int(m.group(1)), **({"percent": float(m.group(2))} if m.group(2) else {})}
                if m else raw
            )
    return out


def parse_class_indicators(html: str) -> dict:
    """'Indicadors generals de la classe': counts of every classroom control
    parameter (behaviour, work, reading...), homework done / not done and
    absences / lates of the whole group, grouped by section."""
    soup = _soup(html)
    terms = []
    sel = soup.find("select", attrs={"name": "aval"})
    if sel:
        for o in sel.find_all("option"):
            terms.append({"term_id": o.get("value") or "", "name": _clean(o.get_text(" ")),
                          "selected": o.has_attr("selected")})
    table = None
    for t in soup.find_all("table"):
        th = t.find("th")
        if th and _clean(th.get_text()) == "Paràmetres":
            table = t
            break
    if table is None:
        raise ValueError("indicators table not found")
    period = _clean(table.find_all("th")[1].get_text(" ")) if len(table.find_all("th")) > 1 else ""
    sections, current = [], None
    for tr in table.find("tbody").find_all("tr", recursive=False):
        tds = tr.find_all("td", recursive=False)
        if len(tds) == 1 and "table-body-separator" in (tds[0].get("class") or []):
            current = {"section": _clean(tds[0].get_text(" ")), "indicators": []}
            sections.append(current)
            continue
        if len(tds) != 2:
            continue
        if current is None:
            current = {"section": "", "indicators": []}
            sections.append(current)
        values = _cell_count(tds[1])
        current["indicators"].append({"name": _clean(tds[0].get_text(" ")), "values": values})
    return {"period": period, "terms": terms, "sections": sections,
            "items": [i for s in sections for i in s["indicators"] if i["values"]]}


def _section_after(soup, title: str):
    for h in soup.select("h4.page-subtitle"):
        if _clean(h.get_text(" ")).startswith(title):
            return h
    return None


def _table_rows(table) -> list[dict]:
    trs = table.find_all("tr")
    headers = [_clean(c.get_text(" ")) for c in trs[0].find_all(["th", "td"])] if trs else []
    rows = []
    for tr in trs[1:]:
        cells = [_clean(c.get_text(" ")) for c in tr.find_all(["th", "td"])]
        if any(cells):
            rows.append(dict(zip(headers, cells)))
    return rows


def parse_class_personal_data(html: str) -> dict:
    """'Dades personals' of a tutor's class: attention-to-diversity measures
    (PI and the like), medications, authorisations and arranged parent
    interviews. Each section is a list; a section Clickedu shows as 'No hi ha
    ...' comes back empty."""
    soup = _soup(html)
    out = {}
    for key, title in (("diversity_measures", "Mesures d'atenció a la diversitat"),
                       ("medications", "Medicacions"),
                       ("authorisations", "Autoritzacions"),
                       ("interviews", "Entrevistes")):
        h = _section_after(soup, title)
        rows: list[dict] = []
        if h is not None:
            for sib in h.find_all_next():
                if sib.name == "h4" and "page-subtitle" in (sib.get("class") or []):
                    break
                if sib.name == "table":
                    rows = [r for r in _table_rows(sib)
                            if not next(iter(r.values()), "").startswith("Totals")]
                    break
        out[key] = rows
    out["sections_found"] = [k for k, t in (("diversity_measures", "Mesures"), ("medications", "Medicacions"),
                                            ("authorisations", "Autoritzacions"), ("interviews", "Entrevistes"))
                             if _section_after(soup, t) is not None]
    if not out["sections_found"]:
        raise ValueError("no known section found on the page")
    out["items"] = out["diversity_measures"] + out["medications"] + out["authorisations"] + out["interviews"]
    return out


def parse_class_notes(html: str) -> dict:
    """'Anotacions' of a tutor's class: the general notes teachers leave for the
    group (title, date, teacher, subject, session, text) and the notes about
    single students."""
    soup = _soup(html)
    notes = []
    for well in soup.select("div.well"):
        title_el = well.select_one(".pull-left")
        body = well.find("div", id=re.compile(r"^Note\d+$"))
        if not title_el or body is None:
            continue
        meta, text = {}, []
        for d in body.find_all("div", recursive=False):
            t = _clean(d.get_text(" "))
            m = re.match(r"(Data|Professor|Matèria|Sessió):\s*(.*)", t)
            if m:
                meta[m.group(1)] = m.group(2)
            elif t:
                text.append(t)
        if not text:
            rest = body.get_text("\n")
            for k in ("Data", "Professor", "Matèria", "Sessió"):
                rest = re.sub(rf"{k}:[^\n]*", "", rest)
            text = [_clean(rest)] if _clean(rest) else []
        notes.append({
            "note_id": body["id"][4:],
            "title": _clean(title_el.get_text(" ")),
            "date": meta.get("Data"), "teacher": meta.get("Professor"),
            "subject": meta.get("Matèria"), "session": meta.get("Sessió"),
            "text": " ".join(text),
        })
    student_head = _section_after(soup, "Anotacions a alumnes")
    if _section_after(soup, "Anotacions generals") is None and student_head is None:
        raise ValueError("notes sections not found")
    return {"entries": notes}


def parse_grid_items(html: str) -> dict:
    """'Notes dels ítems avaluatius' results of a tutor's class: per student,
    per subject and term, every evaluation item with its grade. Top-level items
    (sections, or items with no section) carry is_section. Subjects with no
    items in that term are left out."""
    soup = _soup(html)
    subjects = {}
    sel = soup.find("select", attrs={"name": "assignatures[]"})
    if sel:
        subjects = {o.get("value"): _clean(o.get_text(" ")) for o in sel.find_all("option")}
    terms = {}
    tsel = soup.find("select", attrs={"name": "avaluacions[]"})
    if tsel:
        terms = {o.get("value"): _clean(o.get_text(" ")) for o in tsel.find_all("option")}
    students = []
    for anchor in soup.find_all("a", id=re.compile(r"^student_\d+$")):
        alu = anchor["id"].split("_")[1]
        panel = anchor.find_next("div", class_="panel")
        name_el = panel.select_one(".panel-heading .Gran") if panel else None
        rec = {"alu_id": alu, "name": _clean(name_el.get_text(" ")) if name_el else "", "subjects": []}
        for pane in soup.find_all("div", id=re.compile(rf"^eval_\d+_\d+_{alu}$")):
            _, sid, trm, _ = pane["id"].split("_")
            items = []
            table = pane.find("table")
            if table:
                for tr in table.find("tbody").find_all("tr"):
                    tds = tr.find_all("td")
                    if len(tds) < 2:
                        continue
                    grade = _clean(tds[1].get_text(" "))
                    item = {"item_id": (tr.get("id") or "").replace("item_", ""),
                            "name": _clean(tds[0].get_text(" ")), "grade": grade or None}
                    if "negreta" in (tds[0].get("class") or []):
                        item["is_section"] = True
                    items.append(item)
            if not items:  # subject without items in that term, or the student is not in it
                continue
            rec["subjects"].append({
                "subject_id": sid, "subject": subjects.get(sid, ""),
                "term_id": trm, "term": terms.get(trm, ""),
                "items": items,
            })
        students.append(rec)
    return {"students": students}


def grid_items_options(html: str) -> dict:
    """The selectable students, terms and subjects of the grade-grid search form."""
    soup = _soup(html)
    def opts(name):
        s = soup.find("select", attrs={"name": name})
        return [{"id": o.get("value"), "name": _clean(o.get_text(" "))} for o in s.find_all("option")] if s else []
    return {"students": opts("alumnes[]"), "terms": opts("avaluacions[]"), "subjects": opts("assignatures[]")}


def parse_evaluation_phrases(html: str) -> dict:
    """'Frases d'avaluació': the teacher's own phrases for evaluation remarks
    (order, use and text). The page's 'Obtenir frases de' selector copies a
    colleague's phrases the moment one is picked, so it is not exposed."""
    soup = _soup(html)
    phrases = []
    header_row = None
    for t in soup.find_all("table"):
        ths = [_clean(th.get_text(" ")) for th in t.find_all("th")]
        if "Frase" in ths:
            header_row = ths
            for tr in t.find_all("tr")[1:]:
                cells = [_clean(c.get_text(" ")) for c in tr.find_all("td")]
                if any(cells):
                    row = dict(zip(ths, cells))
                    phrases.append({"order": row.get("Ordre"), "use": row.get("Ús"),
                                    "phrase": row.get("Frase")})
            break
    if header_row is None and "frases_avaluacio.php" not in html:
        raise ValueError("phrases page not recognised")
    return {"phrases": phrases, "items": phrases}


def term_summary_form(html: str) -> dict:
    """The 'Avaluacions' page of a class with all subjects (avaluacions.php?c=<class>&t=tot):
    the hidden fields of frm_avaluacions, the subject checkbox names per term, and
    the term ids and names (prèvia, 1a, 2a, 3a, final)."""
    soup = _soup(html)
    form = soup.find("form", attrs={"name": "frm_avaluacions"})
    if not form:
        return {"hidden": [], "checkboxes": [], "terms": []}
    hidden = [(i["name"], i.get("value", "")) for i in form.find_all("input", type="hidden") if i.get("name")]
    boxes = [i["name"] for i in form.find_all("input", type="checkbox")
             if (i.get("name") or "").startswith("cgap_av_")]
    terms = []
    for i in form.find_all("input", attrs={"name": re.compile(r"^id_avaluacio_\d+$")}):
        terms.append({"id": i.get("value", "")})
    head = None
    for t in soup.find_all("table"):
        tr = t.find("tr")
        cells = [_clean(c.get_text(" ")) for c in tr.find_all(["td", "th"])] if tr else []
        if cells and cells[0] == "Matèria":
            head = cells
    names = [c for c in (head or [])[1:] if not c.startswith("Prèvia") and not c.startswith("Avaluació final")]
    for t, name in zip(terms, names):
        t["name"] = name
    return {"hidden": hidden, "checkboxes": boxes, "terms": terms}


def parse_term_summary(html: str) -> dict:
    """'Resum de l'avaluació' of a class (resum_avaluacio.php): every student's
    final grade in every subject for one term, with Clickedu's own counts.

    Each subject cell is a pair: the numeric grade (TDNumeric) and its literal
    (TDLiteral: AE, AN, AS, NA, CO...). 'nc' means the student does not take the
    subject. A failed final grade is flagged by Clickedu with the fonsRosa
    background, which is read as failed=True. The bottom rows are the group's
    per-subject totals (failed, not graded, average, % insufficient)."""
    soup = _soup(html)
    table = soup.find("table", id="TaulaResumAvaluacio")
    if not table:
        return {"subjects": [], "students": [], "subject_totals": {}}
    rows = table.find_all("tr")
    header = [_clean(th.get_text(" ")) for th in rows[0].find_all("th")]
    try:
        first, last = 2, header.index("Tot.")
    except ValueError:
        return {"subjects": [], "students": [], "subject_totals": {}}
    codes = header[first:last]
    stat_keys = header[last:]
    legend = {}
    leg = soup.find(string=re.compile(r"^\s*Llegenda\s*$"))
    if leg:
        parts = [p for p in (_clean(x) for x in leg.find_parent("div").parent.stripped_strings) if p and p != "*"]
        for a, b in zip(parts, parts[1:]):
            if a.endswith(":") and a[:-1] in codes:
                legend[a[:-1]] = b
    subjects = [{"code": c, "name": legend.get(c, "")} for c in codes]
    students, totals = [], {}
    for tr in rows[1:]:
        tds = tr.find_all("td")
        link = tr.find("a", id=re.compile(r"^TDAlumne_\d+$"))
        nums = tr.select("td.TDNumeric")
        if link:
            grades = {}
            for code, cell in zip(codes, nums):
                val = _clean(cell.get_text(" "))
                if val == "nc":
                    continue
                lit = cell.find_next_sibling("td")
                literal = _clean(lit.get_text(" ")) if lit and "TDLiteral" in (lit.get("class") or []) else ""
                g = {"grade": val or None, "literal": literal or None}
                if "fonsRosa" in (cell.get("class") or []):
                    g["failed"] = True
                grades[code] = g
            rest = [_clean(c.get_text(" ")) for c in tds
                    if not {"TDNumeric", "TDLiteral"} & set(c.get("class") or [])][2:]
            students.append({
                "alu_id": link["id"].split("_")[1],
                "name": _clean(link.get_text(" ")),
                "grades": grades,
                "totals": dict(zip(stat_keys, rest[-len(stat_keys):])) if rest else {},
            })
        elif len(tds) > 2:
            label = _clean(tds[1].get_text(" "))
            vals = [_clean(c.get_text(" ")) for c in tds[2:2 + len(codes)]]
            if label:
                totals[label] = dict(zip(codes, vals))
    return {"subjects": subjects, "students": students, "subject_totals": totals,
            "stat_columns": {"Tot.": "total matèries", "N.Ap.": "aprovades", "N.Su.": "suspeses",
                             "N.NA.": "no avaluades / sense nota", "Mit": "mitjana",
                             "P. Ins.": "percentatge d'insuficients"}}
