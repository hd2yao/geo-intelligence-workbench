#!/usr/bin/env python3
"""Compare a locked GEO outline with a draft; this does not assess prose quality."""

import argparse
import json
import re
from pathlib import Path


def structure(text):
    headings, tables, path = [], [], []
    lines = text.splitlines()
    fence = None
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        marker = re.match(r"^(`{3,}|~{3,})", line)
        if marker:
            token = marker.group(1)
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence):
                fence = None
            i += 1
            continue
        if fence:
            i += 1
            continue
        heading = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if heading:
            level, title = len(heading.group(1)), heading.group(2)
            headings.append([level, title])
            path = [h for h in path if h[0] < level] + [[level, title]]
        if line.startswith("|") and i + 1 < len(lines):
            separator = cells(lines[i + 1])
            if separator and all(re.fullmatch(r":?-{3,}:?", c) for c in separator):
                header = cells(line)
                rows = []
                i += 2
                while i < len(lines) and lines[i].strip().startswith("|"):
                    row = cells(lines[i])
                    if len(row) != len(header):
                        raise ValueError(f"表格第{i + 1}行列数不一致")
                    rows.append(row[0])
                    i += 1
                if len(separator) != len(header):
                    raise ValueError("表头与分隔行列数不一致")
                tables.append({"path": list(path), "columns": header, "row_keys": rows})
                continue
        i += 1
    return {"headings": headings, "tables": tables}


def cells(line):
    line = line.strip()
    if not (line.startswith("|") and line.endswith("|")):
        return []
    return [c.strip() for c in re.split(r"(?<!\\)\|", line[1:-1])]


def compare(outline, article):
    expected, actual = structure(outline), structure(article)
    errors = []
    if not expected["headings"]:
        errors.append("提纲没有可核对的标题")
    for key, label in [("headings", "标题层级、文字或顺序"), ("tables", "表格位置、表头或首列维度")]:
        if expected[key] != actual[key]:
            errors.append(label + "与锁定提纲不同")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outline", type=Path, required=True)
    parser.add_argument("--article", type=Path, required=True)
    args = parser.parse_args()
    try:
        errors = compare(args.outline.read_text(), args.article.read_text())
    except (OSError, ValueError) as exc:
        errors = [str(exc)]
    print(json.dumps({"passed": not errors, "errors": errors, "scope": "structure_only"}, ensure_ascii=False))
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
