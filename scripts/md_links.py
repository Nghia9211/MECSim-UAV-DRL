"""Markdown link tooling: audit relative links, or move tracked .md files and rewrite links.

  python scripts/md_links.py check                     # audit active docs; fail on any issue
  python scripts/md_links.py check --scope history     # report archived snapshot issues
  python scripts/md_links.py check --scope all         # audit every tracked Markdown file
  python scripts/md_links.py move DEST FILE [FILE...]  # git mv FILEs into DEST and fix links everywhere

Links inside fenced code blocks and http(s)/mailto links are ignored. Rewriting keeps the
same target path; links that were already broken stay broken (and are reported).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"(!?\[[^\]]*\]\()([^)\s]+)(\))")
FENCE = re.compile(r"```[\s\S]*?```")
HISTORY_PREFIXES = ("docs/history/", "docs/upstream/")
HISTORY_FILES = {"docs/CLEANUP_20261030.md"}


def tracked_markdown():
    # Include prospective tracked files so a new document cannot evade the
    # pre-commit audit merely because it has not been staged yet.
    out = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
        cwd=ROOT,
        text=True,
    )
    return [ROOT / p for p in out.splitlines() if (ROOT / p).exists()]


def external(target):
    return re.match(r"^(https?:|mailto:|#)", target) is not None


def split(target):
    path, sep, anchor = target.partition("#")
    return path, sep + anchor


def is_history(relative):
    relative = relative.as_posix() if isinstance(relative, Path) else relative.replace("\\", "/")
    return relative in HISTORY_FILES or relative.startswith(HISTORY_PREFIXES)


def link_issues(scope="active"):
    if scope not in {"active", "history", "all"}:
        raise ValueError(f"Unknown scope: {scope}")
    result = []
    for md in tracked_markdown():
        relative = md.relative_to(ROOT).as_posix()
        historical = is_history(relative)
        if scope == "active" and historical:
            continue
        if scope == "history" and not historical:
            continue
        text = FENCE.sub("", md.read_text(encoding="utf-8"))
        for m in LINK.finditer(text):
            target = m.group(2)
            if external(target):
                continue
            path, _ = split(target)
            if not path:
                continue
            resolved = (md.parent / path).resolve()
            outside = not resolved.is_relative_to(ROOT.resolve())
            if outside:
                kind = "outside-root"
            elif not resolved.exists():
                kind = "broken"
            else:
                continue
            result.append({"file": relative, "target": target, "kind": kind})
    return result


def rewrite(text, old_dir, new_dir, moved):
    """Rewrite links of a file that lived in old_dir and now lives in new_dir."""
    parts = re.split(r"(```[\s\S]*?```)", text)
    for i in range(0, len(parts), 2):  # even indices are outside code fences
        def fix(m):
            target = m.group(2)
            if external(target):
                return m.group(0)
            path, anchor = split(target)
            if not path:
                return m.group(0)
            absolute = Path(os.path.normpath(old_dir / path))
            if old_dir == new_dir and absolute not in moved:
                return m.group(0)  # neither this file nor the target moved: keep the text as is
            absolute = moved.get(absolute, absolute)
            new = os.path.relpath(absolute, new_dir).replace(os.sep, "/")
            return m.group(1) + new + anchor + m.group(3)
        parts[i] = LINK.sub(fix, parts[i])
    return "".join(parts)


def move(dest, files):
    dest = (ROOT / dest).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    moved = {}
    for f in files:
        src = (ROOT / f).resolve()
        moved[src] = dest / src.name
    for src, dst in moved.items():
        if dst.exists():
            raise SystemExit(f"Destination exists: {dst}")
    for md in tracked_markdown():
        md = md.resolve()
        with open(md, encoding="utf-8", newline="") as f:  # keep original line endings
            text = f.read()
        new_location = moved.get(md, md)
        new_text = rewrite(text, md.parent, new_location.parent, moved)
        if new_text != text:
            with open(md, "w", encoding="utf-8", newline="") as f:
                f.write(new_text)
    for src, dst in moved.items():
        subprocess.check_call(["git", "mv", str(src), str(dst)], cwd=ROOT)


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "check":
        scope = "active"
        if len(sys.argv) == 4 and sys.argv[2] == "--scope":
            scope = sys.argv[3]
        elif len(sys.argv) != 2:
            raise SystemExit("Usage: python scripts/md_links.py check [--scope active|history|all]")
        issues = link_issues(scope)
        print(json.dumps({"scope": scope, "count": len(issues), "issues": issues}, indent=1))
        raise SystemExit(1 if issues else 0)
    elif len(sys.argv) >= 4 and sys.argv[1] == "move":
        move(sys.argv[2], sys.argv[3:])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
