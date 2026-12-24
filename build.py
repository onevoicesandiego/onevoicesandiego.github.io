"""Build docs/index.html from content.md (words) + template.html (design).

Run: python3 build.py
"""
import datetime
import json
import re
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).parent
MD_EXT = ["extra", "sane_lists"]
SITE = "https://onevoicesandiego.org"

# Facts for search engines and AI tools (structured data). Keep in step with content.md.
CHOIR = {
    "name": "One Voice San Diego",
    "alternateName": ["One Voice Choir", "One Voice"],
    "description": "An all-levels community choir in San Diego singing simple, beautiful spiritual and world songs, many written by local community members. No reading music needed.",
    "email": "onevoicesandiego@gmail.com",
    "sameAs": [
        "https://instagram.com/onevoice_sd",
        "https://www.facebook.com/profile.php?id=61557108866551",
    ],
}
FUMC = {
    "@type": "Place",
    "name": "First United Methodist Church of San Diego",
    "address": {"@type": "PostalAddress", "streetAddress": "2111 Camino Del Rio S",
                "addressLocality": "San Diego", "addressRegion": "CA", "postalCode": "92108", "addressCountry": "US"},
}
BALBOA = {
    "@type": "Place",
    "name": "Balboa Park Recital Hall",
    "address": {"@type": "PostalAddress", "streetAddress": "2130 Pan American Rd East",
                "addressLocality": "San Diego", "addressRegion": "CA", "postalCode": "92101", "addressCountry": "US"},
}
EVENTS = [
    {   # Ticketed. Add "offers" (price + link) once tickets are set. Never mark it free.
        "@type": "MusicEvent",
        "name": "One Voice Big Sing Season Finale",
        "description": "A Big Sing concert: the audience sings along with the One Voice community choir and live band.",
        "startDate": "2027-05-02T18:00:00-07:00",
        "endDate": "2027-05-02T19:30:00-07:00",
        "doorTime": "17:45:00",
        "location": BALBOA,
        "image": SITE + "/images/big-sing.jpg",
        "url": SITE + "/#concert",
    },
    {
        "@type": "Event",
        "name": "One Voice Choir: Free Open First Rehearsal",
        "description": "Free and open to everyone. Come try out One Voice, an all-levels community choir. No reading music needed.",
        "startDate": "2027-01-13T18:30:00-08:00",
        "endDate": "2027-01-13T20:45:00-08:00",
        "isAccessibleForFree": True,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD", "availability": "https://schema.org/InStock",
                   "url": SITE + "/#rehearsals"},
        "location": FUMC,
        "image": SITE + "/images/hero.jpg",
        "url": SITE + "/#rehearsals",
    },
]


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


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def add_h3_ids(html):
    def repl(m):
        name = re.sub(r"<[^>]+>", "", m.group(1)).split(",")[0]
        return f'<h3 id="{slugify(name)}">{m.group(1)}</h3>'
    return re.sub(r"<h3>(.*?)</h3>", repl, html)


def people_from(body):
    """Each '### Name, Role' card in the Facilitators section becomes a Person."""
    people = []
    for card in re.split(r"^(?=### )", body, flags=re.M)[1:]:
        title = card.splitlines()[0][4:].strip()
        if "," not in title:
            continue
        name, role = [t.strip() for t in title.split(",", 1)]
        text = re.sub(r"!\[.*?\]\(.*?\)|\[(.*?)\]\(.*?\)", r"\1", "\n".join(card.splitlines()[1:])).strip()
        img = re.search(r"!\[.*?\]\((images/[^)]+)\)", card)
        links = [u for u in re.findall(r"\]\((https?://[^)]+)\)", card) if not re.search(r"\.(jpg|png)$", u)]
        p = {"@type": "Person", "name": name, "jobTitle": role,
             "description": text.split("\n\n")[0], "url": f"{SITE}/#{slugify(name)}"}
        if img:
            p["image"] = f"{SITE}/{img.group(1)}"
        if links:
            p["sameAs"] = links
        people.append(p)
    return people


def structured_data(sections):
    people = people_from(sections.get("facilitators", ""))
    org = {"@type": "MusicGroup", "@id": SITE + "/#choir", "url": SITE + "/",
           "logo": SITE + "/images/logo.jpg", "image": SITE + "/images/hero.jpg",
           "genre": ["Choral", "Spiritual", "World music"],
           "location": {"@type": "Place", "name": "San Diego, CA"},
           "member": [{"@type": "OrganizationRole", "member": p, "roleName": p["jobTitle"]} for p in people],
           **CHOIR}
    events = []
    for e in EVENTS:
        e = dict(e, organizer={"@id": SITE + "/#choir"}, performer=[{"@id": SITE + "/#choir"}] + people,
                 eventStatus="https://schema.org/EventScheduled",
                 eventAttendanceMode="https://schema.org/OfflineEventAttendanceMode")
        events.append(e)
    graph = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": CHOIR["name"], "publisher": {"@id": SITE + "/#choir"}},
        org, *events]}
    return '<script type="application/ld+json">\n' + json.dumps(graph, indent=1, ensure_ascii=False) + "\n</script>"


def write_extras(raw_md):
    today = datetime.date.today().isoformat()
    docs = ROOT / "docs"
    (docs / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    (docs / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{SITE}/</loc><lastmod>{today}</lastmod></url>\n"
        f"  <url><loc>{SITE}/llms.txt</loc><lastmod>{today}</lastmod></url>\n</urlset>\n")
    body = re.sub(r"<!--.*?-->", "", raw_md, flags=re.S)
    body = re.sub(r"!\[.*?\]\(.*?\)\n?", "", body)
    body = re.sub(r"\]\(#", f"]({SITE}/#", body)
    body = body.replace("<br>", "")
    (docs / "llms.txt").write_text(
        f"# One Voice San Diego\n\n> {CHOIR['description']} Website: {SITE}\n"
        f"> Contact: {CHOIR['email']} · Instagram @onevoice_sd\n\n"
        + re.sub(r"^# (\w+)", r"## \1", re.sub(r"^## ", "### ", re.sub(r"^### ", "#### ", body, flags=re.M), flags=re.M), flags=re.M).strip() + "\n")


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
    html = add_h3_ids(html)
    if name == "hero":
        html = re.sub(r"<h2>(.*?)</h2>", r"<h1>\1</h1>", html, count=1)
    return html


def main():
    raw = (ROOT / "content.md").read_text()
    sections = split_sections(raw)
    page = (ROOT / "template.html").read_text()
    needed = [n for n in re.findall(r"\{\{(\w+)\}\}", page) if n != "structured_data"]
    missing = [n for n in needed if n not in sections]
    if missing:
        sys.exit(f"content.md is missing these sections: {', '.join('# ' + m.title() for m in missing)}")
    for name in needed:
        page = page.replace("{{" + name + "}}", render_section(name, sections[name]))
    page = page.replace("{{structured_data}}", structured_data(sections))
    (ROOT / "docs" / "index.html").write_text(page)
    write_extras(raw)
    print("Built docs/index.html")


if __name__ == "__main__":
    main()
