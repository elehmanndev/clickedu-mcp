"""Register the server and its skills in the AI apps installed on this computer.

`clickedu-mcp connect` (also run at the end of `setup`) finds Claude Desktop,
Claude Code, Codex (ChatGPT desktop app and CLI), Antigravity and Gemini CLI,
adds a `clickedu` MCP server to each one's own config, and copies the
`clickedu-*` skills to the folders those apps read. Every JSON or TOML file it
changes is backed up first, and a file it cannot parse is left untouched.
"""
from __future__ import annotations

import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tomllib
import urllib.request
import zipfile
from pathlib import Path

REPO = "https://github.com/elehmanndev/clickedu-mcp"
SOURCE_ZIP = os.environ.get(
    "CLICKEDU_MCP_SOURCE", f"{REPO}/archive/refs/heads/main.zip"
)
NAME = "clickedu"
SKILL_PREFIX = "clickedu-"


# --- where things live -------------------------------------------------------

def _home() -> Path:
    return Path.home()


def _claude_desktop_dir() -> Path:
    system = platform.system()
    if system == "Darwin":
        return _home() / "Library" / "Application Support" / "Claude"
    if system == "Windows":
        return Path(os.environ.get("APPDATA", _home() / "AppData" / "Roaming")) / "Claude"
    return _home() / ".config" / "Claude"


def server_command() -> tuple[str, list[str]]:
    """The command an app should launch, as an absolute path.

    Desktop apps do not inherit the terminal's PATH, so a bare "clickedu-mcp"
    or "uvx" often fails there. Prefer the installed tool; if this run comes
    from a throwaway uvx cache, fall back to uvx with the source archive.
    """
    exe = shutil.which("clickedu-mcp")
    if exe and "archive-v0" not in Path(exe).parts:  # not a uvx throwaway env
        return str(Path(exe).absolute()), []
    uvx = shutil.which("uvx") or str(_home() / ".local" / "bin" / "uvx")
    return uvx, ["--from", SOURCE_ZIP, "clickedu-mcp"]


# --- small file helpers ------------------------------------------------------

def _backup(path: Path) -> None:
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + ".bak"))


def _set_json_server(path: Path, entry: dict) -> str:
    data: dict = {}
    if path.exists() and path.read_text(encoding="utf-8").strip():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return f"skipped, {path} is not valid JSON (left untouched)"
        if not isinstance(data, dict):
            return f"skipped, {path} has an unexpected shape (left untouched)"
    servers = data.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        return f"skipped, mcpServers in {path} has an unexpected shape"
    servers[NAME] = entry
    path.parent.mkdir(parents=True, exist_ok=True)
    _backup(path)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return f"ok ({path})"


def _toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)  # a JSON string is a valid TOML basic string


def _set_codex_server(path: Path, cmd: str, args: list[str]) -> str:
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    if text.strip():
        try:
            tomllib.loads(text)
        except tomllib.TOMLDecodeError:
            return f"skipped, {path} is not valid TOML (left untouched)"
    # Drop any previous [mcp_servers.clickedu] table and its sub-tables.
    out, skipping = [], False
    header = re.compile(r"^\s*\[\[?\s*([^\]]+?)\s*\]\]?\s*(#.*)?$")
    for line in text.splitlines():
        m = header.match(line)
        if m:
            key = m.group(1).replace('"', "").replace("'", "").replace(" ", "")
            skipping = key == f"mcp_servers.{NAME}" or key.startswith(f"mcp_servers.{NAME}.")
        if not skipping:
            out.append(line)
    body = "\n".join(out).rstrip()
    block = (
        f"[mcp_servers.{NAME}]\n"
        f"command = {_toml_str(cmd)}\n"
        f"args = [{', '.join(_toml_str(a) for a in args)}]\n"
        "startup_timeout_sec = 60\n"
        "tool_timeout_sec = 180\n"
    )
    new = (body + "\n\n" if body else "") + block
    tomllib.loads(new)  # never write a file Codex cannot read
    path.parent.mkdir(parents=True, exist_ok=True)
    _backup(path)
    path.write_text(new, encoding="utf-8")
    return f"ok ({path})"


def _claude_code(cmd: str, args: list[str]) -> str:
    claude = shutil.which("claude")
    if not claude:
        return "skipped, the claude command is not on PATH"
    subprocess.run([claude, "mcp", "remove", "--scope", "user", NAME],
                   capture_output=True, text=True)
    r = subprocess.run([claude, "mcp", "add", "--scope", "user", NAME, "--", cmd, *args],
                       capture_output=True, text=True)
    if r.returncode != 0:
        return f"failed: {(r.stderr or r.stdout).strip()[:200]}"
    return "ok (claude mcp add --scope user)"


# --- skills ------------------------------------------------------------------

def _download_skills() -> dict[str, dict[str, bytes]] | None:
    """{skill_name: {relative_path: bytes}} from the repo archive, or None."""
    local = Path(__file__).resolve().parents[2] / "skills"
    skills: dict[str, dict[str, bytes]] = {}
    if local.is_dir():  # running from a checkout
        for f in local.rglob("*"):
            if f.is_file():
                rel = f.relative_to(local).parts
                skills.setdefault(rel[0], {})["/".join(rel[1:])] = f.read_bytes()
        return skills
    try:
        with urllib.request.urlopen(SOURCE_ZIP, timeout=60) as resp:
            blob = resp.read()
    except OSError:
        return None
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for info in z.infolist():
            parts = info.filename.split("/")
            # <repo>-<ref>/skills/<skill>/<path...>
            if len(parts) >= 4 and parts[1] == "skills" and parts[2] and not info.is_dir():
                skills.setdefault(parts[2], {})["/".join(parts[3:])] = z.read(info)
    return skills


def _install_skills(dest: Path, skills: dict[str, dict[str, bytes]]) -> str:
    dest.mkdir(parents=True, exist_ok=True)
    for old in dest.glob(f"{SKILL_PREFIX}*"):
        if old.is_dir() and not old.is_symlink():
            shutil.rmtree(old)  # only our own prefix, refreshed from the source
    for name, files in skills.items():
        if not name.startswith(SKILL_PREFIX):
            continue
        for rel, data in files.items():
            target = dest / name / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    return f"{len(skills)} skills in {dest}"


def _desktop_app(mac_name: str, win_globs: list[str]) -> bool:
    """True if a desktop app is installed, even if it was never opened."""
    system = platform.system()
    if system == "Darwin":
        return any((d / f"{mac_name}.app").exists()
                   for d in (Path("/Applications"), _home() / "Applications"))
    if system == "Windows":
        local = Path(os.environ.get("LOCALAPPDATA", _home() / "AppData" / "Local"))
        return any(any(local.glob(g)) for g in win_globs)
    return False


# --- main --------------------------------------------------------------------

def connect(verbose: bool = True) -> int:
    home = _home()
    cmd, args = server_command()
    entry = {"command": cmd, "args": args}
    results: list[tuple[str, str]] = []
    skill_dirs: list[Path] = []

    cd = _claude_desktop_dir()
    if cd.is_dir():
        results.append(("Claude Desktop", _set_json_server(cd / "claude_desktop_config.json", entry)))

    if shutil.which("claude"):
        results.append(("Claude Code", _claude_code(cmd, args)))
        skill_dirs.append(home / ".claude" / "skills")

    if ((home / ".codex").is_dir() or shutil.which("codex")
            or _desktop_app("ChatGPT", ["Packages/OpenAI.ChatGPT*", "Programs/ChatGPT*"])):
        codex_home = Path(os.environ.get("CODEX_HOME", home / ".codex"))
        results.append(("Codex / ChatGPT", _set_codex_server(codex_home / "config.toml", cmd, args)))
        skill_dirs.append(home / ".agents" / "skills")

    if ((home / ".gemini" / "config").is_dir() or shutil.which("agy")
            or _desktop_app("Antigravity", ["Programs/Antigravity*"])):
        results.append(("Antigravity",
                        _set_json_server(home / ".gemini" / "config" / "mcp_config.json", entry)))
        skill_dirs.append(home / ".gemini" / "config" / "skills")

    if (home / ".gemini" / "settings.json").is_file() or shutil.which("gemini"):
        results.append(("Gemini CLI",
                        _set_json_server(home / ".gemini" / "settings.json", entry)))
        skill_dirs.append(home / ".agents" / "skills")

    if not results:
        if verbose:
            print("No AI app found on this computer (Claude, Codex/ChatGPT, Antigravity, Gemini).")
            print("Install one, then run this again:  clickedu-mcp connect")
            print("Or add this command to your app's MCP settings by hand:")
            print("  ", " ".join([cmd, *args]))
        return 1

    if skill_dirs:
        skills = _download_skills()
        for d in dict.fromkeys(skill_dirs):  # unique, in order
            results.append(("Skills", _install_skills(d, skills) if skills
                            else f"skipped, could not download them for {d}"))

    if verbose:
        for app, msg in results:
            print(f"  {app}: {msg}")
    return 0 if all(not m.startswith("failed") for _, m in results) else 1


if __name__ == "__main__":
    sys.exit(connect())
