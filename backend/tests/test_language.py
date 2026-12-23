"""Language compliance test verifying absence of banned accusatory terminology."""

import ast
from pathlib import Path
import re
import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent.parent

BANNED_WORDS = {
    "fake",
    "forged",
    "forgery",
    "fraud",
    "fraudulent",
    "tampered",
    "doctored",
    "fabricated",
    "guilty",
    "unspoofable",
    "proves",
    "verdict",
}


def get_string_literals_from_file(file_path: Path) -> list[tuple[int, str]]:
    """Extract string literals from Python AST."""
    with open(file_path, "r", encoding="utf-8") as f:
        source = f.read()

    tree = ast.parse(source, filename=str(file_path))
    literals = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            literals.append((node.lineno, node.value))
    return literals


def test_no_banned_words_in_checks_and_reports():
    """Verify checks, report code, and frontend contain no banned words in user-facing string literals."""
    scan_dirs = [
        ROOT_DIR / "src" / "shadowproof" / "api",
        ROOT_DIR / "src" / "shadowproof" / "checks",
        ROOT_DIR / "src" / "shadowproof" / "cli",
        ROOT_DIR / "src" / "shadowproof" / "core",
        ROOT_DIR / "src" / "shadowproof" / "crypto",
        ROOT_DIR / "src" / "shadowproof" / "mcp",
        ROOT_DIR / "src" / "shadowproof" / "observers",
        ROOT_DIR / "src" / "shadowproof" / "report",
        ROOT_DIR / "src" / "shadowproof" / "storage",
        ROOT_DIR / "backend" / "app" / "checks",
        ROOT_DIR / "backend" / "app" / "report",
    ]

    violations = []

    for d in scan_dirs:
        if not d.exists():
            continue
        for py_file in d.rglob("*.py"):
            literals = get_string_literals_from_file(py_file)
            for line_no, text in literals:
                words = set(re.findall(r"\b[a-zA-Z]+\b", text.lower()))
                intersect = words.intersection(BANNED_WORDS)
                if intersect:
                    violations.append(
                        f"{py_file.name}:{line_no} contains banned word(s): {', '.join(intersect)} in '{text}'"
                    )

    # Scan frontend/src
    fe_dir = ROOT_DIR / "frontend" / "src"
    if fe_dir.exists():
        for fe_file in list(fe_dir.rglob("*.ts")) + list(fe_dir.rglob("*.tsx")):
            with open(fe_file, "r", encoding="utf-8") as f:
                for line_no, line in enumerate(f, start=1):
                    # Check text inside quotes or JSX
                    words = set(re.findall(r"\b[a-zA-Z]+\b", line.lower()))
                    intersect = words.intersection(BANNED_WORDS)
                    if intersect:
                        violations.append(
                            f"{fe_file.name}:{line_no} contains banned word(s): {', '.join(intersect)} in '{line.strip()}'"
                        )

    if violations:
        pytest.fail("Banned language violations found:\n" + "\n".join(violations))
