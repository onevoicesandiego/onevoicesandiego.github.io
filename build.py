"""Build docs/index.html from content.md (words) + template.html (design).

Run: python3 build.py
"""
import re
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).parent
MD_EXT = ["extra", "sane_lists"]


def md(text):
    return markdown.markdown(text, extensions=MD_EXT)


def split_sections(text):
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    sections = {}
    for chunk in re.split(r"^# ", text, flags=re.M)[1:]:
        name, _, body = chunk.partition("\n")
        sections[name.strip().lower()] = body.strip()
    return sections


LINK_ONLY_P = re.compile(r"<p>((?:\s*<a [^>]*>.*?</a>\s*)+)</p>", re.S)


def buttonize(html):
    def repl(m):
        links = re.findall(r"<a [^>]*>.*?</a>", m.group(1), re.S)
        out = []
        for i, a in enumerate(links):
            cls = "btn" if i == 0 else "btn outline"
            out.append(a.replace("<a ", f'<a class="{cls}" ', 1))
        return '<div class="btn-row">' + " ".join(out) + "</div>"

    return LINK_ONLY_P.sub(repl, html)


def render_section(name, body):
    # Split off ### cards
    parts = re.split(r"^(?=### )", body, flags=re.M)
    intro, cards = parts[0], parts[1:]

    html = md(intro)
    # First italic-only paragraph -> eyebrow label
    html = re.sub(r"^\s*<p><em>(.*?)</em></p>", r'<span class="eyebrow">\1</span>', html, count=1)
    if cards:
        card_html = "".join(f'<div class="card">{md(c)}</div>' for c in cards)
        html += f'<div class="grid">{card_html}</div>'
    html = buttonize(html)
    if name == "hero":
        html = re.sub(r"<h2>(.*?)</h2>", r"<h1>\1</h1>", html, count=1)
    return html


def main():
    sections = split_sections((ROOT / "content.md").read_text())
    page = (ROOT / "template.html").read_text()
    needed = re.findall(r"\{\{(\w+)\}\}", page)
    missing = [n for n in needed if n not in sections]
    if missing:
        sys.exit(f"content.md is missing these sections: {', '.join('# ' + m.title() for m in missing)}")
    for name in needed:
        page = page.replace("{{" + name + "}}", render_section(name, sections[name]))
    (ROOT / "docs" / "index.html").write_text(page)
    print("Built docs/index.html")


if __name__ == "__main__":
    main()
