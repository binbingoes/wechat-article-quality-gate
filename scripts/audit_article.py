#!/usr/bin/env python3
"""Deterministic preflight checks for WeChat article Markdown or HTML."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path


BLOCK_PATTERNS = {
    "source_residue": re.compile(r"(?:飞书|内部|会议|文档)原文\s*[：:]", re.I),
    "editor_todo": re.compile(r"\b(?:TODO|FIXME|TBD)\b|待确认|待补充|待替换|占位(?:图|符|内容)?|此处插入", re.I),
    "unknown_day": re.compile(r"第\s*[xｘXＸ]{1,3}\s*(?:/\s*\d+\s*)?天"),
    "platform_id": re.compile(r"\bappmsgid\b|草稿\s*ID|message[_ -]?id", re.I),
    "secret": re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"),
}


def strip_markup(text: str) -> str:
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"!\[[^]]*]\([^)]*\)", "", text)
    text = re.sub(r"\[([^]]+)]\([^)]*\)", r"\1", text)
    text = re.sub(r"[*_`>#~-]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def line_number(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def add_issue(issues: list[dict], issue_id: str, severity: str, message: str, evidence: str = "", line: int | None = None) -> None:
    item = {"id": issue_id, "severity": severity, "message": message}
    if evidence:
        item["evidence"] = evidence[:160]
    if line is not None:
        item["line"] = line
    issues.append(item)


def split_markdown_paragraphs(text: str) -> list[tuple[int, str]]:
    result: list[tuple[int, str]] = []
    start = 0
    for match in re.finditer(r"\n\s*\n", text):
        block = text[start:match.start()]
        clean = strip_markup(block)
        if clean and not block.lstrip().startswith(("#", "```", "|")):
            result.append((line_number(text, start), clean))
        start = match.end()
    block = text[start:]
    clean = strip_markup(block)
    if clean and not block.lstrip().startswith(("#", "```", "|")):
        result.append((line_number(text, start), clean))
    return result


def extract_raw_urls(line: str) -> list[str]:
    reduced = re.sub(r"\[[^]]*]\(https?://[^)]+\)", "", line)
    reduced = re.sub(r"href=[\"']https?://[^\"']+[\"']", "", reduced, flags=re.I)
    return re.findall(r"https?://[^\s<>)]+", reduced)


def audit(text: str, source_name: str) -> dict:
    issues: list[dict] = []
    is_html = source_name.lower().endswith((".html", ".htm")) or "<html" in text[:500].lower()

    for issue_id, pattern in BLOCK_PATTERNS.items():
        for match in pattern.finditer(text):
            add_issue(
                issues,
                issue_id,
                "blocker",
                "发现不应进入发布稿的内部编辑、占位、平台标识或密钥痕迹。",
                match.group(0),
                line_number(text, match.start()),
            )

    headings = re.findall(r"(?m)^#{1,6}\s+(.+?)\s*$", text) if not is_html else re.findall(r"<h[1-6][^>]*>(.*?)</h[1-6]>", text, re.I | re.S)
    h1s = re.findall(r"(?m)^#\s+(.+?)\s*$", text) if not is_html else re.findall(r"<h1[^>]*>(.*?)</h1>", text, re.I | re.S)
    clean_h1s = [strip_markup(x) for x in h1s]
    if len(clean_h1s) > 1:
        add_issue(issues, "multiple_h1", "blocker", "正文出现多个一级标题，微信首屏层级会混乱。", " / ".join(clean_h1s[:3]))

    if clean_h1s:
        first_title = clean_h1s[0]
        after_title = text.splitlines()[1:12]
        repeats = [i + 2 for i, line in enumerate(after_title) if strip_markup(line) == first_title]
        if repeats:
            add_issue(issues, "duplicate_title", "blocker", "标题在正文首屏重复出现。", first_title, repeats[0])

    paragraphs = split_markdown_paragraphs(text) if not is_html else [
        (line_number(text, m.start()), strip_markup(m.group(1)))
        for m in re.finditer(r"<p\b[^>]*>(.*?)</p>", text, re.I | re.S)
        if strip_markup(m.group(1))
    ]
    long_paragraphs = [(line, p) for line, p in paragraphs if len(p) > 150]
    for line, paragraph in long_paragraphs[:8]:
        add_issue(issues, "long_paragraph", "warning", "段落超过 150 字，建议按一个意思一段拆开。", paragraph, line)
    if len(long_paragraphs) > 8:
        add_issue(issues, "many_long_paragraphs", "warning", f"共有 {len(long_paragraphs)} 个超长段落，手机端会显得密集。")

    for number, line in enumerate(text.splitlines(), 1):
        urls = extract_raw_urls(line)
        if urls:
            add_issue(issues, "raw_url", "warning", "发现裸链接；发布稿优先改成可点击文字、视频卡片或按钮。", urls[0], number)

    bold_fragments = re.findall(r"\*\*(.+?)\*\*|<strong[^>]*>(.*?)</strong>", text, re.I | re.S)
    bold_chars = sum(len(strip_markup(a or b)) for a, b in bold_fragments)
    body_chars = len(strip_markup(text))
    if body_chars and bold_chars / body_chars > 0.18:
        add_issue(issues, "too_much_bold", "warning", "加粗文字超过正文的 18%，会削弱重点层级。")

    color_values = re.findall(r"(?:^|;)\s*color\s*:\s*([^;\"']+)", text, re.I)
    normalized_colors = Counter(x.strip().lower() for x in color_values)
    if len(normalized_colors) > 4:
        add_issue(issues, "too_many_colors", "warning", f"检测到 {len(normalized_colors)} 种文字颜色，建议压缩为正文色加 1–2 个强调色。")

    font_sizes = Counter(x.strip().lower() for x in re.findall(r"font-size\s*:\s*([^;\"']+)", text, re.I))
    if len(font_sizes) > 5:
        add_issue(issues, "too_many_font_sizes", "warning", f"检测到 {len(font_sizes)} 种字号，建议统一标题和正文层级。")

    if re.search(r"<table\b|^\|.+\|\s*$", text, re.I | re.M):
        add_issue(issues, "table_mobile_preview", "warning", "检测到表格；必须确认手机端不横向溢出，能改列表时优先改列表。")

    number_inventory = []
    for match in re.finditer(r"(?<![A-Za-z])\d+(?:\.\d+)?(?:\s*[—–~-]\s*\d+(?:\.\d+)?)?\s*(?:%|％|倍|人|天|个月|年|元|万|亿|px)?", strip_markup(text)):
        token = match.group(0).strip()
        if token and token not in number_inventory:
            number_inventory.append(token)

    blockers = [x for x in issues if x["severity"] == "blocker"]
    warnings = [x for x in issues if x["severity"] == "warning"]
    paragraph_lengths = [len(p) for _, p in paragraphs]
    result = {
        "status": "BLOCK" if blockers else "STATIC_PASS",
        "source": source_name,
        "blockers": blockers,
        "warnings": warnings,
        "metrics": {
            "body_characters": body_chars,
            "paragraphs": len(paragraphs),
            "long_paragraphs_over_150": len(long_paragraphs),
            "max_paragraph_length": max(paragraph_lengths, default=0),
            "headings": len(headings),
            "images": len(re.findall(r"!\[[^]]*]\([^)]*\)|<img\b", text, re.I)),
            "links": len(re.findall(r"\[[^]]+]\([^)]+\)|<a\b", text, re.I)),
            "distinct_text_colors": len(normalized_colors),
            "distinct_font_sizes": len(font_sizes),
        },
        "number_inventory": number_inventory[:80],
        "manual_checks_required": [
            "逐项核对数字、名称、日期、目标与现状",
            "在微信手机预览中检查样式和媒体卡片",
            "确认最终稿与平台保存版本一致",
        ],
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("article", help="Markdown/HTML path, or - for stdin")
    parser.add_argument("--json", action="store_true", help="Print structured JSON")
    args = parser.parse_args()

    if args.article == "-":
        text = sys.stdin.read()
        source_name = "stdin.md"
    else:
        path = Path(args.article).expanduser().resolve()
        text = path.read_text(encoding="utf-8")
        source_name = str(path)

    result = audit(text, source_name)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{result['status']} — {source_name}")
        for issue in result["blockers"] + result["warnings"]:
            where = f" line {issue['line']}" if "line" in issue else ""
            print(f"[{issue['severity'].upper()}] {issue['id']}{where}: {issue['message']}")
        print(json.dumps(result["metrics"], ensure_ascii=False))

    return 2 if result["blockers"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
