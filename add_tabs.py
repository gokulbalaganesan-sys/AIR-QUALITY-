"""Run once from the Airpulse folder: python add_tabs.py
Adds the floating tab bar to every file in pages/. Originals go to pages_backup/."""
import ast
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
backup = root / "pages_backup"
files = sorted((root / "pages").glob("*.py"))
if not files:
    raise SystemExit("No pages found. Put add_tabs.py next to APP.py.")

for page in files:
    text = page.read_bytes().decode("utf-8-sig")
    if "apply_theme(" in text:
        print("Already done:", page.name)
        continue
    body = ast.parse(text).body

    # Insert after set_page_config, or else after the opening imports.
    after = 0
    for node in body:
        is_docstring = isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
        if not (is_docstring or isinstance(node, (ast.Import, ast.ImportFrom))):
            break
        after = node.end_lineno
    for node in body:
        call = node.value if isinstance(node, ast.Expr) else None
        if isinstance(call, ast.Call) and getattr(call.func, "attr", "") == "set_page_config":
            after = node.end_lineno

    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines(keepends=True)
    if after and not lines[after - 1].endswith(("\n", "\r")):
        lines[after - 1] += newline
    added = ["", "from ui import apply_theme", "apply_theme(__file__)", ""]
    lines[after:after] = [line + newline for line in added]
    result = "".join(lines)
    ast.parse(result)  # stop before saving if the result is not valid Python

    backup.mkdir(exist_ok=True)
    shutil.copy2(page, backup / page.name)
    page.write_bytes(result.encode("utf-8"))
    print("Tab bar added:", page.name)
