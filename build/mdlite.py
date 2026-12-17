"""A tiny Markdown-to-HTML converter for the guide: headings, paragraphs, lists, tables, bold, code, links,
fenced code, and raw HTML blocks (lines starting with "<", used for the diagram). Everything else is escaped."""
import html
import re

STYLE = """
:root { --bg:#0b0d10; --panel:#121519; --panel2:#181c21; --line:#22272e; --text:#e7eaee; --dim:#8b94a0; --accent:#5b9cf8; }
body { margin:0; background:var(--bg); color:var(--text); font:15px/1.65 "Segoe UI Variable Text","Segoe UI",Inter,system-ui,sans-serif; }
main { max-width:820px; margin:0 auto; padding:32px 28px 80px; }
h1,h2,h3 { font-family:"Segoe UI Variable Display","Segoe UI",Inter,system-ui,sans-serif; line-height:1.25; }
h1 { font-size:30px; margin:0 0 12px; } h2 { font-size:21px; margin:36px 0 10px; padding-top:18px; border-top:1px solid var(--line); }
h3 { font-size:16px; margin:22px 0 6px; }
a { color:var(--accent); } code { background:var(--panel2); padding:1px 5px; border-radius:4px; font:13px "Cascadia Mono",Consolas,ui-monospace,monospace; }
pre { background:var(--panel2); border:1px solid var(--line); border-radius:8px; padding:12px; overflow:auto; }
pre code { background:none; padding:0; }
table { border-collapse:collapse; width:100%; margin:10px 0; } td,th { border:1px solid var(--line); padding:7px 10px; text-align:left; vertical-align:top; }
th { background:var(--panel); } blockquote { margin:10px 0; padding:8px 14px; border-left:3px solid var(--accent); background:var(--panel); color:var(--dim); }
svg { max-width:100%; height:auto; display:block; margin:16px 0; }
"""


def _safe_url(u):
    """http(s), mailto and relative links only; anything else (javascript:, data:...) becomes '#'."""
    u = u.strip()
    if re.match(r"(?i)^(https?://|mailto:)", u):
        return u
    return "#" if ":" in u.split("/", 1)[0] else u


def inline(text):
    out = html.escape(text, quote=False)
    out = re.sub(r"`([^`]+)`", lambda m: "<code>%s</code>" % m.group(1), out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", out)
    out = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                 lambda m: '<a href="%s" target="_blank" rel="noopener">%s</a>' % (
                     html.escape(_safe_url(html.unescape(m.group(2)))), m.group(1)), out)
    return out


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def to_html(md, title):
    lines = md.replace("\r\n", "\n").split("\n")
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            out.append("<pre><code>%s</code></pre>" % html.escape("\n".join(code), quote=False))
            i += 1
            continue
        if s.startswith("<") and not s.startswith("<script"):
            block = []
            while i < len(lines) and lines[i].strip():
                block.append(lines[i])
                i += 1
            out.append("\n".join(block))
            continue
        m = re.match(r"^(#{1,3})\s+(.*)$", s)
        if m:
            n = len(m.group(1))
            out.append("<h%d>%s</h%d>" % (n, inline(m.group(2)), n))
            i += 1
            continue
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{3,}", lines[i + 1]):
            head = _cells(s)
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(_cells(lines[i]))
                i += 1
            out.append("<table><tr>%s</tr>%s</table>" % (
                "".join("<th>%s</th>" % inline(c) for c in head),
                "".join("<tr>%s</tr>" % "".join("<td>%s</td>" % inline(c) for c in r) for r in rows)))
            continue
        if re.match(r"^[-*]\s+", s) or re.match(r"^\d+\.\s+", s):
            ordered = bool(re.match(r"^\d+\.\s+", s))
            pat = r"^\d+\.\s+(.*)$" if ordered else r"^[-*]\s+(.*)$"
            items = []
            while i < len(lines) and re.match(pat, lines[i].strip()):
                items.append(re.match(pat, lines[i].strip()).group(1))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append("<%s>%s</%s>" % (tag, "".join("<li>%s</li>" % inline(x) for x in items), tag))
            continue
        if s.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote.append(lines[i].strip()[1:].strip())
                i += 1
            out.append("<blockquote>%s</blockquote>" % inline(" ".join(quote)))
            continue
        para = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,3}\s|[-*]\s|\d+\.\s|\||```|<|>)", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        if not para:  # a line that looked like a block start but wasn't one
            para.append(s)
            i += 1
        out.append("<p>%s</p>" % inline(" ".join(para)))
    return ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width, initial-scale=1"><title>%s</title><link rel="icon" href="data:,">'
            "<style>%s</style></head><body><main>\n%s\n</main></body></html>\n" % (html.escape(title), STYLE,
                                                                                  "\n".join(out)))
