#!/usr/bin/env python3
"""Render round2/paper.md into the existing paper.html template (same <head>/style, note, abstract box, refs, footer).
Usage: build_paper_html.py paper.md template.html out.html [--private private_template.html private_out.html]"""
import html, re, sys

def math(s):
    s = s.replace(r"\le", "≤").replace(r"\sim", "~").replace(r"\mathrm{Binomial}", "Binomial").replace(r"\min", "min")
    s = re.sub(r"(\d(?:\.\d+)?) \\times 10\^\{(-?\d+)\}", lambda m: f"{m.group(1)} × 10<sup>{m.group(2).replace('-', '−')}</sup>", s)
    s = re.sub(r"([A-Za-z])_\{(\d+)\}", r"<i>\1</i><sub>\2</sub>", s)
    s = re.sub(r"(?<![<>\w/])([A-Za-z])(?![\w>])", r"<i>\1</i>", s)
    return s

def inline(t):
    out, i = [], 0
    for m in re.finditer(r"`([^`]+)`|\\\((.+?)\\\)", t):
        out.append(rest(t[i:m.start()]))
        if m.group(1) is not None:
            c = m.group(1)
            if c == "S-1": out.append("<i>S</i>−1")
            elif re.fullmatch(r"\d+", c): out.append(c)
            else: out.append(f"<code>{html.escape(c, quote=False)}</code>")
        else:
            out.append(math(m.group(2)))
        i = m.end()
    out.append(rest(t[i:]))
    return "".join(out)

def rest(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![*\w])\*([^*]+)\*(?!\*)", r"<i>\1</i>", t)
    return t

def table(rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    head, body = cells[0], cells[2:]
    h = "<table>\n<thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead>\n<tbody>\n"
    h += "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>\n" for r in body)
    return h + "</tbody>\n</table>"

def render(md):
    lines = md.split("\n")
    title = lines[0][2:].strip()
    blocks, cur = [], []
    for l in lines[1:]:
        if l.strip() == "":
            if cur: blocks.append(cur); cur = []
        else: cur.append(l)
    if cur: blocks.append(cur)
    sub, date = blocks[0][0], blocks[1][0]
    snap = re.search(r"\((https?://[^)]+)\)", blocks[2][0]).group(1)
    body, section, in_abs = [], None, False
    for b in blocks[3:]:
        first = b[0]
        if first.startswith("## "):
            name = first[3:].strip()
            if in_abs: body.append("</div>\n"); in_abs = False
            if section == "References": body.append("</div>\n")
            section = name
            if name == "Abstract":
                body.append('<div class="abstract">\n<h2>Abstract</h2>'); in_abs = True
            else:
                body.append(f"<h2>{inline(name)}</h2>")
                if name == "References": body.append('<div class="refs">')
            rest_b = b[1:]
            if not rest_b: continue
            b = rest_b; first = b[0]
        if first.startswith("### "):
            body.append(f"<h3>{inline(first[4:].strip())}</h3>"); b = b[1:]
            if not b: continue
            first = b[0]
        if first.startswith("|"):
            body.append(table(b))
        elif first.startswith("> "):
            body.append(f"<blockquote>{inline(' '.join(x[2:] for x in b))}</blockquote>")
        elif first.startswith("- "):
            cls = ' class="clauses"' if section == "2. Methods" and "plain:" in first else ""
            body.append(f"<ul{cls}>\n" + "\n".join(f"<li>{inline(x[2:])}</li>" for x in b) + "\n</ul>")
        elif re.match(r"Table \d+\.", first) and len(b) == 1:
            body.append(f'<p class="muted">{inline(first)}</p>')
        else:
            body.append(f"<p>{inline(' '.join(b))}</p>")
    if in_abs: body.append("</div>")
    return title, sub, date, snap, "\n".join(body)

def note(snap, extra=""):
    disp = snap.split("://", 1)[1]
    return ('<div class="note">\n<p>The idea for this study comes from Hwang (2026), Institute for a Christian Machine Intelligence (ICMI) Working Paper No. 22, '
            '<a href="https://icmi-proceedings.com/ICMI-022-through-the-valley.html">As I Walk Through the Valley: Emotion as a Psalm Effect Driver</a> '
            '(<a href="https://icmi-proceedings.com/ICMI-022-through-the-valley.pdf">PDF</a>).</p>\n'
            f'<p class="links">Public snapshot: <a href="{snap}">{disp}</a>\n{extra}</p>\n</div>')

def build(md_path, tpl_path, out_path, private=False):
    title, sub, date, snap, body = render(open(md_path, encoding="utf-8").read())
    tpl = open(tpl_path, encoding="utf-8").read()
    head = tpl[: tpl.index('<div class="wrap">') + len('<div class="wrap">')]
    if not private:
        head = re.sub(r"<title>.*?</title>", f"<title>{html.escape(title)}</title>", head)
    footer = tpl[tpl.index("<footer>"):]
    back, extra, videos = "", "", ""
    if private:
        back = re.search(r'<a class="back"[^>]*>.*?</a>', tpl).group(0) + "\n"
        extra = re.search(r"\n( &middot; <a href=\"paper\.md\">.*?)\n</p>", tpl, re.S).group(1) + "\n"
        vs = tpl.index("<h2>Example videos")
        videos = "\n" + tpl[vs: tpl.index("<footer>")].rstrip() + "\n"
    out = (head + "\n" + back + f"\n<h1>{html.escape(title)}</h1>\n<p class=\"sub\">{inline(sub)}<br>{inline(date)}</p>\n\n"
           + note(snap, extra) + "\n\n" + body + "\n" + videos + "\n\n" + footer)
    open(out_path, "w", encoding="utf-8").write(out)

if __name__ == "__main__":
    a = sys.argv[1:]
    build(a[0], a[1], a[2])
    if len(a) >= 6 and a[3] == "--private":
        build(a[0], a[4], a[5], private=True)
