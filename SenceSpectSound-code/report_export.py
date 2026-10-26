"""Markdown 보고서를 Notion 복사용 정적 HTML 문서로 내보냅니다."""

from html import escape
import re


STYLE = """
body{font-family:-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo',sans-serif;
margin:32px auto;padding:0 24px;max-width:1600px;color:#172033;line-height:1.7}
h1,h2,h3{line-height:1.4}h2{margin-top:40px}a{color:#2458a6}
table{border-collapse:collapse;width:100%;margin:18px 0;font-size:14px}
th,td{border:1px solid #d5dce5;padding:12px;vertical-align:top;overflow-wrap:anywhere}
th{background:#eef2f7;text-align:left}tbody tr:nth-child(even){background:#f9fafb}
pre{background:#f3f5f7;padding:16px;overflow:auto;white-space:pre}
code{font-family:ui-monospace,Menlo,monospace;font-size:13px}
@media print{body{max-width:none;margin:0}thead{display:table-header-group}
tr{break-inside:avoid}pre{white-space:pre-wrap}}
"""


def normalize_table_breaks(markdown):
    """코드 원문을 보존하면서 Markdown 표 안의 줄바꿈 태그를 공백으로 바꿉니다."""
    result = []
    fence = None
    for line in markdown.splitlines(keepends=True):
        marker = re.match(r"^\s*(`{3,}|~{3,})", line)
        if marker:
            current = marker.group(1)[0]
            fence = None if fence == current else (current if fence is None else fence)
        if fence is None and line.lstrip().startswith("|"):
            line = re.sub(r"<br\s*/?>", " ", line, flags=re.IGNORECASE)
        result.append(line)
    return "".join(result)


def write_html_report(markdown, destination, title):
    """표는 줄바꿈 태그 없이 표시하고 원문 HTML은 실행되지 않도록 이스케이프합니다."""
    from markdown_it import MarkdownIt

    markdown = normalize_table_breaks(markdown)
    renderer = MarkdownIt("commonmark", {"html": True}).enable("table")

    def inline_html(tokens, index, options, env):
        value = tokens[index].content
        return escape(value)

    def block_html(tokens, index, options, env):
        return "<pre>" + escape(tokens[index].content) + "</pre>\n"

    renderer.renderer.rules["html_inline"] = inline_html
    renderer.renderer.rules["html_block"] = block_html
    document = (
        '<!doctype html>\n<html lang="ko"><head><meta charset="utf-8">'
        f"<title>{escape(title)}</title><style>{STYLE}</style></head><body>"
        + renderer.render(markdown)
        + "</body></html>\n"
    )
    destination.write_text(document, encoding="utf-8")
    print(f"Notion 복사용 HTML 저장: {destination}", flush=True)
