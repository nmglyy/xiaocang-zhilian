#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Convert django-ninja ModelSchema `class Config:` (model=/model_fields/model_exclude)
to `class Meta:` (model=/fields/exclude).

Only rewrites Config blocks that reference a Django model. Pure Pydantic Config
(populate_by_name / orm_mode / etc.) is left untouched.
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CONFIG_RE = re.compile(
    r"^([ \t]*)class Config:\n"
    r"((?:(?:\1[ \t]+.*|\s*)\n)*)",
    re.M,
)

MODEL_MARKERS = re.compile(
    r"\b(?:model|model_fields|model_exclude|model_fields_optional)\s*="
)


def transform_block(indent: str, body: str) -> str | None:
    if not MODEL_MARKERS.search(body):
        return None

    lines = body.splitlines(keepends=True)
    out: list[str] = []
    for line in lines:
        # Rename attributes; leave everything else (comments/blank) as-is.
        line = re.sub(r"\bmodel_fields_optional\b", "fields_optional", line)
        line = re.sub(r"\bmodel_exclude\b", "exclude", line)
        # model_fields → fields (but not model_fields_optional already rewritten)
        line = re.sub(r"\bmodel_fields\b", "fields", line)
        out.append(line)

    return f"{indent}class Meta:\n{''.join(out)}"


def transform_text(text: str) -> tuple[str, int]:
    count = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal count
        indent, body = match.group(1), match.group(2)
        new_block = transform_block(indent, body)
        if new_block is None:
            return match.group(0)
        count += 1
        return new_block

    return CONFIG_RE.sub(repl, text), count


def iter_py_files(root: Path):
    for path in root.rglob("*.py"):
        if any(part in {"venv", ".venv", "__pycache__", "migrations"} for part in path.parts):
            continue
        if path.name == "codemod_ninja_meta.py":
            continue
        yield path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()

    total = 0
    touched: list[tuple[str, int]] = []
    for path in iter_py_files(args.root):
        original = path.read_text(encoding="utf-8")
        updated, n = transform_text(original)
        if n == 0:
            continue
        total += n
        touched.append((str(path.relative_to(args.root)), n))
        if not args.dry_run:
            path.write_text(updated, encoding="utf-8", newline="\n")

    print(f"{'DRY-RUN ' if args.dry_run else ''}rewrote {total} Config→Meta in {len(touched)} files")
    for rel, n in sorted(touched, key=lambda x: (-x[1], x[0])):
        print(f"  {n:3d}  {rel}")


if __name__ == "__main__":
    main()
