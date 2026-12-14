"""Per-user config: where credentials live and the one-time interactive setup.

A teacher runs `clickedu-mcp setup` once. It writes everything to
``~/.clickedu-mcp/`` so the MCP server (launched later with no terminal) can read
it. Environment variables still take precedence over this file.
"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

from dotenv import load_dotenv


def config_dir() -> Path:
    override = os.environ.get("CLICKEDU_CONFIG_DIR", "").strip()
    return Path(override).expanduser() if override else Path.home() / ".clickedu-mcp"


def config_env_path() -> Path:
    return config_dir() / "config.env"


def load_env() -> None:
    """Load credentials. Precedence: real env vars > ~/.clickedu-mcp/config.env > ./.env."""
    # load_dotenv never overrides an already-set variable, so load the
    # highest-precedence file first.
    load_dotenv(config_env_path())
    load_dotenv()  # ./.env for local development


# --- interactive setup -------------------------------------------------------

MESSAGES = {
    "ca": {
        "title": "Configuració de Clickedu per al teu assistent d'IA",
        "stored": "Tot es desa només en aquest ordinador, a",
        "url": "Adreça del Clickedu de l'escola (per exemple, escola.clickedu.eu)",
        "user": "Usuari de Clickedu",
        "pw": "Contrasenya de Clickedu (no es veu mentre l'escrius)",
        "pw_keep": "Contrasenya de Clickedu (Intro per mantenir l'actual)",
        "passfile_help": "Ara cal l'arxiu de pas: el fitxer que puges a Clickedu com a segon pas\n"
                         "per entrar. Arrossega'l a aquesta finestra i prem Intro.",
        "passfile": "Arxiu de pas",
        "not_found": "No trobo cap fitxer a",
        "required": "Cal l'adreça, l'usuari i la contrasenya.",
        "saved": "Desat a",
        "testing": "Comprovant que pots entrar a Clickedu...",
        "login_fail": "No s'ha pogut entrar:",
        "login_retry": "Revisa les dades i torna a executar: clickedu-mcp setup",
        "login_ok": "Entrada correcta.",
        "connecting": "Connectant Clickedu a les aplicacions d'IA d'aquest ordinador:",
        "done": "Fet. Tanca del tot l'aplicació d'IA i torna-la a obrir, i escriu-li això:",
        "prompt": "Comprova que tens connectat Clickedu: digues-me quines classes tinc avui "
                  "i explica'm en poques línies què et puc demanar. Recorda que qualsevol "
                  "canvi a Clickedu me l'has d'ensenyar abans i no el pots fer sense que "
                  "jo t'ho confirmi.",
    },
    "es": {
        "title": "Configuración de Clickedu para tu asistente de IA",
        "stored": "Todo se guarda solo en este ordenador, en",
        "url": "Dirección del Clickedu del centro (por ejemplo, colegio.clickedu.eu)",
        "user": "Usuario de Clickedu",
        "pw": "Contraseña de Clickedu (no se ve mientras la escribes)",
        "pw_keep": "Contraseña de Clickedu (Intro para mantener la actual)",
        "passfile_help": "Ahora hace falta el archivo de paso: el fichero que subes a Clickedu como\n"
                         "segundo paso para entrar. Arrástralo a esta ventana y pulsa Intro.",
        "passfile": "Archivo de paso",
        "not_found": "No encuentro ningún fichero en",
        "required": "Hacen falta la dirección, el usuario y la contraseña.",
        "saved": "Guardado en",
        "testing": "Comprobando que puedes entrar en Clickedu...",
        "login_fail": "No se ha podido entrar:",
        "login_retry": "Revisa los datos y vuelve a ejecutar: clickedu-mcp setup",
        "login_ok": "Entrada correcta.",
        "connecting": "Conectando Clickedu a las aplicaciones de IA de este ordenador:",
        "done": "Hecho. Cierra del todo la aplicación de IA, vuelve a abrirla y escríbele esto:",
        "prompt": "Comprueba que tienes conectado Clickedu: dime qué clases tengo hoy y "
                  "explícame en pocas líneas qué te puedo pedir. Recuerda que cualquier "
                  "cambio en Clickedu me lo tienes que enseñar antes y no puedes hacerlo "
                  "sin que yo te lo confirme.",
    },
    "en": {
        "title": "Clickedu setup for your AI assistant",
        "stored": "Everything is stored only on this computer, under",
        "url": "Your school's Clickedu address (for example, school.clickedu.eu)",
        "user": "Clickedu username",
        "pw": "Clickedu password (hidden while you type)",
        "pw_keep": "Clickedu password (Enter keeps the current one)",
        "passfile_help": "Now the pass file: the file you upload to Clickedu as the second login\n"
                         "step. Drag it into this window and press Enter.",
        "passfile": "Pass file",
        "not_found": "No file found at",
        "required": "The address, username and password are all required.",
        "saved": "Saved to",
        "testing": "Testing your Clickedu login...",
        "login_fail": "Login failed:",
        "login_retry": "Check your details and run again: clickedu-mcp setup",
        "login_ok": "Login OK.",
        "connecting": "Connecting Clickedu to the AI apps on this computer:",
        "done": "Done. Quit your AI app completely, open it again and send it this:",
        "prompt": "Check that Clickedu is connected: tell me which classes I have today and "
                  "explain in a few lines what I can ask you. Remember that you must show me "
                  "any change to Clickedu first and never make it until I confirm it.",
    },
}


def _pick_language() -> str:
    lang = os.environ.get("CLICKEDU_LANG", "").strip().lower()[:2]
    if lang in MESSAGES:
        return lang
    import locale

    guess = (os.environ.get("LC_ALL") or os.environ.get("LANG")
             or (locale.getlocale()[0] or "")).lower()
    default = "ca" if guess.startswith(("ca", "catalan")) else (
        "es" if guess.startswith(("es", "spanish")) else "ca")
    choice = input(f"Idioma / Language: 1) Català  2) Castellano  3) English "
                   f"[{ {'ca': 1, 'es': 2, 'en': 3}[default] }]: ").strip()
    return {"1": "ca", "2": "es", "3": "en"}.get(choice, default)


def _prompt(label: str, default: str = "", secret: bool = False) -> str:
    import getpass

    suffix = f" [{default}]" if default and not secret else ""
    if secret:
        val = getpass.getpass(f"{label}: ").strip()
    else:
        val = input(f"{label}{suffix}: ").strip()
    return val or default


def normalize_url(raw: str) -> str:
    """'escola', 'escola.clickedu.eu' or a full URL -> https://escola.clickedu.eu"""
    url = raw.strip().strip("'\"").rstrip("/")
    if not url:
        return ""
    if "://" not in url:
        url = "https://" + url
    scheme, rest = url.split("://", 1)
    host = rest.split("/", 1)[0]
    if "." not in host:  # just the school name
        host += ".clickedu.eu"
    return f"{scheme}://{host}"


def clean_path(raw: str) -> Path:
    """A path typed, pasted or dragged into a terminal (quotes, backslash escapes, file://)."""
    p = raw.strip()
    if len(p) >= 2 and p[0] == p[-1] and p[0] in "'\"":
        p = p[1:-1]
    if p.startswith("& "):  # PowerShell drag and drop: & 'C:\path'
        p = p[2:].strip().strip("'\"")
    if p.startswith("file://"):
        from urllib.parse import unquote, urlparse

        p = unquote(urlparse(p).path)
        if re.match(r"^/[A-Za-z]:", p):
            p = p[1:]
    if os.name != "nt":
        p = re.sub(r"\\(.)", r"\1", p)  # macOS/Linux escape spaces as "\ "
    return Path(p).expanduser()


def setup() -> int:
    """Interactive first-run setup. Returns a process exit code."""
    lang = _pick_language()
    t = MESSAGES[lang]
    print(f"\n{t['title']}\n" + "-" * len(t["title"]))
    print(t["stored"], config_dir(), "\n")

    load_env()  # prefill from any existing config
    had_pw = bool(os.environ.get("CLICKEDU_PASSWORD"))

    base = normalize_url(_prompt(t["url"], os.environ.get("CLICKEDU_BASE_URL", "")))
    user = _prompt(t["user"], os.environ.get("CLICKEDU_USERNAME", ""))
    pw = _prompt(t["pw_keep"] if had_pw else t["pw"], secret=True)
    if not pw and had_pw:
        pw = os.environ["CLICKEDU_PASSWORD"]
    if not (base and user and pw):
        print(" ", t["required"])
        return 1

    current = os.environ.get("CLICKEDU_PASSFILE", "")
    print("\n" + t["passfile_help"])
    src = clean_path(_prompt(t["passfile"], current))
    if not src.is_file():
        print(f"  {t['not_found']} {src}")
        return 1

    cfg = config_dir()
    cfg.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(cfg, 0o700)
    except OSError:
        pass

    # Copy the pass file in so it is self-contained and survives the original moving.
    passfile_dst = cfg / "passfile"
    if src.resolve() != passfile_dst.resolve():
        shutil.copyfile(src, passfile_dst)
    os.chmod(passfile_dst, 0o600)

    env_path = config_env_path()
    lines = [
        f"CLICKEDU_BASE_URL={base}",
        f"CLICKEDU_USERNAME={user}",
        f"CLICKEDU_PASSWORD={pw}",
        f"CLICKEDU_PASSFILE={passfile_dst}",
        f"CLICKEDU_COOKIE_PATH={cfg / 'cookies.jar'}",
    ]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(env_path, 0o600)
    print(f"\n{t['saved']} {env_path}")

    # Verify login so the teacher knows it works before opening the AI app.
    print(t["testing"])
    for k in ("CLICKEDU_BASE_URL", "CLICKEDU_USERNAME", "CLICKEDU_PASSWORD",
              "CLICKEDU_PASSFILE", "CLICKEDU_COOKIE_PATH"):
        os.environ.pop(k, None)
    (cfg / "cookies.jar").unlink(missing_ok=True)  # a new login must not reuse the old one
    load_env()
    try:
        from .session import ClickeduSession

        ClickeduSession().login()
    except Exception as e:  # noqa: BLE001 - surface any login failure plainly
        print(f"  {t['login_fail']} {e}")
        print(f"  {t['login_retry']}")
        return 1
    print(f"  {t['login_ok']}\n")

    print(t["connecting"])
    from .connect import connect

    connect()
    print(f"\n{t['done']}\n\n  {t['prompt']}\n")
    return 0
