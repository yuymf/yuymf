#!/usr/bin/env python3
"""Portable offline eval for yuymf/yuymf (stdlib only, no absolute paths).

Derived from the phase-1 eval_harness.py. All fixtures live under tests/fixtures/,
all paths derive from this file's location, no files are written, no CI is
triggered and no external services are contacted.

SCORE counts rules that pass on their target (phase-1 semantics, 3/8 on main).
GATE counts cases whose result matches the expected outcome; historical
fixtures are expected to FAIL so they act as negative regression tests.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures"
WORKFLOW = ROOT / ".github" / "workflows" / "snake.yml"
GENERATOR = ROOT / "scripts" / "generate_cover.py"


class WorkflowFacts:
    """Tiny reader for the fields this repo's 26-line workflow actually uses."""

    def __init__(self, path: Path):
        self.lines = path.read_text().splitlines()

    def contents_permission(self) -> str | None:
        m = re.search(r"^\s+contents:\s*(\S+)", "\n".join(self.lines), re.M)
        return m.group(1) if m else None

    def cron(self) -> str:
        text = "\n".join(self.lines)
        m = re.search(r'^\s*- cron:\s*"([^"]+)"\s*$', text, re.M)
        if m:
            return m.group(1)
        m = re.search(r"^\s*- cron:\s*(\S.*)$", text, re.M)
        return m.group(1).strip() if m else ""

    def outputs(self) -> list[str]:
        return [l.strip().split("?")[0].replace("dist/", "")
                for l in self.lines if re.match(r"^\s+dist/\S+\.svg", l)]

    def triggers(self) -> list[str]:
        out, inside = [], False
        for line in self.lines:
            if re.match(r"^on:\s*$", line):
                inside = True
                continue
            if inside:
                if re.match(r"^\S", line):
                    break
                if line.strip() and not line.strip().startswith("#"):
                    out.append(line.strip().rstrip(":"))
        return out

    def uses(self) -> list[str]:
        return re.findall(r"^\s*- uses:\s*(\S+)", "\n".join(self.lines), re.M)


def workflow_permissions(path: Path) -> tuple[bool, str]:
    v = WorkflowFacts(path).contents_permission()
    return v == "write", f"contents={v!r} (historical d7de0c1 failure)"


def typing_svg_encoded(path: Path) -> tuple[bool, str]:
    urls = re.findall(r'https?://readme-typing-svg[^"\s<>]+', path.read_text())
    if not urls:
        return True, "no typing-svg URL (not applicable)"
    bad = [u for u in urls if "'" in u or "|" in u or "👋" in u]
    return not bad, f"{len(urls)} URL(s), {len(bad)} unencoded (historical aedef77 failure)"


def font_portability() -> tuple[bool, str]:
    help_run = subprocess.run([sys.executable, str(GENERATOR), "--help"],
                              cwd=str(ROOT), capture_output=True, text=True)
    if "--font-dir" not in help_run.stdout:
        return False, "generator has no --font-dir entry point (phase-1 font failure)"
    missing_dir = FIX / "nonexistent-font-dir"
    bad_run = subprocess.run([sys.executable, str(GENERATOR), "--font-dir", str(missing_dir)],
                             cwd=str(ROOT), capture_output=True, text=True)
    text = bad_run.stdout + bad_run.stderr
    ok = (bad_run.returncode != 0 and "sans fonts not found" in text
          and "OSError: cannot open resource" not in text)
    return ok, (f"--font-dir present, missing-dir exit={bad_run.returncode}, "
                f"explicit error={'sans fonts not found' in text}, "
                f"no silent substitution={'substituting other fonts changes' in text}")


def cron_ok() -> tuple[bool, str]:
    c = WorkflowFacts(WORKFLOW).cron()
    return len(c.split()) == 5, f"cron={c!r} fields={len(c.split())}"


def snake_output_contract() -> tuple[bool, str]:
    outs = WorkflowFacts(WORKFLOW).outputs()
    tree = {t["path"] for t in json.loads((FIX / "output_tree.json").read_text())["tree"]}
    refs = set(re.findall(r"/output/([a-z0-9-]+\.svg)", (ROOT / "README.md").read_text()))
    return set(outs) == tree == refs, (
        f"outputs={sorted(outs)}, output branch snapshot={sorted(tree)}, README={sorted(refs)}"
    )


# (name, callable, expected rule result)
CASES = [
    ("instructions/workflow_permissions", lambda: workflow_permissions(WORKFLOW), True),
    ("instructions/workflow_permissions_prefix_fixture",
     lambda: workflow_permissions(FIX / "snake_prefix.yml"), False),
    ("instructions/typing_svg_prefix_fixture",
     lambda: typing_svg_encoded(FIX / "README_prefix.md"), False),
    ("instructions/local_plan_still_unencoded",
     lambda: typing_svg_encoded(FIX / "agent_plan_snippet.md"), False),
    ("instructions/local_spec_still_unencoded",
     lambda: typing_svg_encoded(FIX / "agent_spec_snippet.md"), False),
    ("tool/cover_font_portability", font_portability, True),
    ("config/cron", cron_ok, True),
    ("config/snake_output_contract", snake_output_contract, True),
]


def main() -> int:
    results = []
    for name, fn, expected in CASES:
        try:
            ok, msg = fn()
        except Exception as e:
            ok, msg = False, f"harness error: {type(e).__name__}: {e}"
        results.append({"case": name, "pass": ok, "expected": expected,
                        "matches_expectation": ok == expected, "detail": msg})
        print(f"{'PASS' if ok else 'FAIL'} {name}: {msg}")
    print(f"SCORE {sum(r['pass'] for r in results)}/{len(results)}")
    print(f"GATE {sum(r['matches_expectation'] for r in results)}/{len(results)}")
    if "--json" in sys.argv:
        print(json.dumps(results, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
