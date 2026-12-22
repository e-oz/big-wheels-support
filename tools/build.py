#!/usr/bin/env python3
"""Builds the static site from src/ into the repository root.

Usage: python3 -I tools/build.py

English pages go to the root (index.html is the App Store support URL, privacy.html the privacy policy URL); every
other language goes to its own folder, and the language switcher appears once there are two. Each page is
src/pages/<code>/<page>.html, a body fragment; the words around it (navigation, titles, footer) are
src/i18n/<code>.json; the worlds and tracks are src/data/worlds.json (tools/export_game.py). Fragments may hold these
placeholders, which every language keeps as they are:

  [[pickup NAME]]                 a pickup icon from img/pickups, inline
  [[pickup-tile NAME | CAPTION]]  a pickup icon with a caption under it
  [[truck NAME | CAPTION]]        a truck picture from img/trucks with a caption
  [[wheel NAME | CAPTION]]        a wheel picture from img/wheels with a caption
  [[sticker NAME | CAPTION]]      a sticker from img/stickers with a caption
  [[swatch #RRGGBB | CAPTION]]    a round colour swatch with a caption (paints and rim colours)
  [[coin]] [[star]]               the game's coin and star, inline
  [[worlds]]                      every world's poster, name, track count and whether it is free
  [[tracks WORLD]]                one world's tracks with their pictures and names
"""
import html
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
SRC = SITE / "src"
PAGES = ["index", "driving", "racing", "worlds", "garage", "unlock", "help", "privacy"]
ICONS = {"index": "home", "driving": "wheel", "racing": "flag", "worlds": "worlds", "garage": "truck",
         "unlock": "unlock", "help": "settings", "privacy": "lock-icon"}
# The game's App Store page.
APP_STORE = "https://apps.apple.com/app/id6825857828"
SITE_URL = "https://e-oz.github.io/big-wheels-support/"

SVG = {
    "home": '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 11.5 12 4l9 7.5V20a1 1 0 0 1-1 '
            '1h-5v-6h-6v6H4a1 1 0 0 1-1-1z" fill="currentColor"/></svg>',
    "wheel": '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" '
             'stroke="currentColor" stroke-width="2.4"/><circle cx="12" cy="12" r="2.4" fill="currentColor"/>'
             '<path d="M12 9.6V3.5M9.9 13.2 4.6 16.3M14.1 13.2l5.3 3.1" stroke="currentColor" stroke-width="2.4"/>'
             '</svg>',
    "flag": '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 21V3.5" stroke="currentColor" '
            'stroke-width="2"/><path d="M6 4h14v10H6z" fill="#fff" stroke="currentColor" stroke-width="1.4"/>'
            '<path d="M6 4h3.5v2.5H6zM13 4h3.5v2.5H13zM9.5 6.5H13V9H9.5zM16.5 6.5H20V9h-3.5zM6 9h3.5v2.5H6zM13 '
            '9h3.5v2.5H13zM9.5 11.5H13V14H9.5zM16.5 11.5H20V14h-3.5z" fill="currentColor"/></svg>',
    "worlds": '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><rect x="2.5" y="5" width="13" height="15" '
              'rx="2.5" fill="#e8742b"/><rect x="8.5" y="3" width="13" height="15" rx="2.5" fill="#ffc21a" '
              'stroke="#fff" stroke-width="1.5"/></svg>',
    "truck": '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 13.5V10l3-1 2-3.5h6l2.5 3.5H20a1 '
             '1 0 0 1 1 1v3.5z" fill="currentColor"/><circle cx="7" cy="17" r="3.6" fill="currentColor" '
             'stroke="#fff" stroke-width="1.2"/><circle cx="17" cy="17" r="3.6" fill="currentColor" stroke="#fff" '
             'stroke-width="1.2"/></svg>',
    "unlock": '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><rect x="4.5" y="10" width="15" height="11" '
              'rx="2.5" fill="currentColor"/><path d="M8 10V7.5a4 4 0 0 1 7.7-1.5" fill="none" stroke="currentColor" '
              'stroke-width="2.2"/></svg>',
    "settings": '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M10.3 2.5h3.4l.5 2.6 1.9.8 '
                '2.2-1.5 2.4 2.4-1.5 2.2.8 1.9 2.6.5v3.4l-2.6.5-.8 1.9 1.5 2.2-2.4 2.4-2.2-1.5-1.9.8-.5 2.6h-3.4l-.5'
                '-2.6-1.9-.8-2.2 1.5-2.4-2.4 1.5-2.2-.8-1.9-2.6-.5v-3.4l2.6-.5.8-1.9-1.5-2.2 2.4-2.4 2.2 1.5 1.9-.8z'
                'M12 8.6a3.4 3.4 0 1 0 0 6.8 3.4 3.4 0 0 0 0-6.8z" fill="currentColor" fill-rule="evenodd"/></svg>',
    "lock-icon": '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><rect x="4.5" y="10" width="15" '
                 'height="11" rx="2.5" fill="currentColor"/><path d="M8 10V7.5a4 4 0 0 1 8 0V10" fill="none" '
                 'stroke="currentColor" stroke-width="2.2"/></svg>',
    "coin": '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="#f5b70a" '
            'stroke="#b67a00" stroke-width="1.5"/><circle cx="12" cy="12" r="6.5" fill="none" stroke="#fff3bf" '
            'stroke-width="1.6"/></svg>',
    "star": '<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.2l2.9 6.2 6.8.8-5 4.6 1.3 6.7'
            '-6-3.4-6 3.4 1.3-6.7-5-4.6 6.8-.8z" fill="#ffc21a" stroke="#c77c00" stroke-width="1.3" '
            'stroke-linejoin="round"/></svg>',
}


def figure(folder: str, argument: str, prefix: str, kind: str) -> str:
    picture, _, caption = argument.partition("|")
    return (f'<figure class="{kind}"><img src="{prefix}img/{folder}/{picture.strip()}.webp" alt="" loading="lazy">'
            f'<figcaption>{caption.strip()}</figcaption></figure>')


def world_cards(worlds: list, code: str, words: dict, prefix: str) -> str:
    cards = []
    for world in worlds:
        title = world["title"][code] if isinstance(world["title"], dict) else world["title"]
        tag = words["free_world"] if world["free"] else words["locked_world"]
        seasonal = (f'<span class="tag seasonal">{html.escape(words["seasonal_free"])}</span>'
                    if world.get("seasonal") and not world["free"] else "")
        cards.append(f'<li class="world"><a href="#{world["id"]}"><img class="poster" src="{prefix}img/worlds/'
                     f'{world["id"]}.webp" alt="" loading="lazy" width="960" height="540"><span class="name">'
                     f'{html.escape(title)}</span><span class="tag{" free" if world["free"] else ""}">{tag}'
                     f' · {words["tracks_count"].format(n=len(world["tracks"]))}</span>{seasonal}</a></li>')
    return '<ul class="worlds">' + "".join(cards) + "</ul>"


def track_tiles(worlds: list, code: str, theme: str, prefix: str) -> str:
    world = next(w for w in worlds if w["id"] == theme)
    tiles = "".join(
        f'<li><img src="{prefix}img/tracks/{track["id"]}.webp" alt="" loading="lazy" width="360" '
        f'height="270"><span>{html.escape(track["name"][code] if isinstance(track["name"], dict) else track["name"])}</span></li>'
        for track in world["tracks"])
    return f'<ol class="tracks">{tiles}</ol>'


def expand(fragment: str, code: str, words: dict, worlds: list, prefix: str) -> str:
    def replace(match: re.Match) -> str:
        name, _, argument = match.group(1).strip().partition(" ")
        argument = argument.strip()
        if name == "pickup":
            return f'<img class="inline" src="{prefix}img/pickups/{argument}.webp" alt="" width="28" height="28">'
        if name == "pickup-tile":
            return figure("pickups", argument, prefix, "tile")
        if name == "truck":
            return figure("trucks", argument, prefix, "item")
        if name == "wheel":
            return figure("wheels", argument, prefix, "item")
        if name == "sticker":
            return figure("stickers", argument, prefix, "tile")
        if name == "swatch":
            colour, _, caption = argument.partition("|")
            return (f'<figure class="swatch"><span style="background:{colour.strip()}"></span>'
                    f'<figcaption>{caption.strip()}</figcaption></figure>')
        if name in ("coin", "star"):
            return SVG[name]
        if name == "worlds":
            return world_cards(worlds, code, words, prefix)
        if name == "tracks":
            return track_tiles(worlds, code, argument, prefix)
        raise ValueError(f"unknown placeholder {match.group(0)!r} in {code}")

    return re.sub(r"\[\[(.+?)\]\]", replace, fragment).replace('src="img/', f'src="{prefix}img/')


def contents(body: str, words: dict) -> str:
    """Checks that every h2 has an id and returns the page's own table of contents."""
    entries = []
    for attributes, title in re.findall(r"<h2([^>]*)>(.*?)</h2>", body):
        found = re.search(r'id="([^"]+)"', attributes)
        if not found:
            raise ValueError(f"h2 without id: {title}")
        entries.append((found.group(1), re.sub(r"<[^>]+>", "", title)))
    if len(entries) < 3:
        return ""
    links = "".join(f'<li><a href="#{key}">{title}</a></li>' for key, title in entries)
    return f'<nav class="toc" aria-label="{words["on_this_page"]}"><p>{words["on_this_page"]}</p><ol>{links}</ol></nav>'


def lead_and_contents(body: str, toc: str) -> str:
    """Puts the page's table of contents after its lead paragraph."""
    if body.startswith('<p class="lead">'):
        end = body.index("</p>") + len("</p>")
        return body[:end] + "\n" + toc + body[end:]
    return toc + body


def page_path(code: str, page: str, languages: dict) -> str:
    folder = "" if code == "en" else languages[code]["folder"] + "/"
    return folder + ("index.html" if page == "index" else f"{page}.html")


def link(code: str, page: str, languages: dict, prefix: str) -> str:
    path = page_path(code, page, languages)
    return prefix + (path[: -len("index.html")] or "./" if path.endswith("index.html") else path)


def render(code: str, page: str, languages: dict, worlds: list) -> str:
    words = languages[code]
    prefix = "" if code == "en" else "../"
    body = expand((SRC / "pages" / code / f"{page}.html").read_text(), code, words, worlds, prefix)
    toc = contents(body, words)
    meta = words["pages"][page]
    title = meta["title"] if page == "index" else f'{meta["title"]} · {words["site_name"]}'

    nav = "".join(
        f'<li><a href="{link(code, name, languages, prefix)}"'
        f'{" aria-current=\"page\"" if name == page else ""}>{SVG[ICONS[name]]}'
        f'<span>{words["pages"][name]["nav"]}</span></a></li>' for name in PAGES)

    switcher = ""
    alternates = ""
    suggestion = ""
    if len(languages) > 1:
        items = "".join(
            f'<li><a href="{link(other, page, languages, prefix)}" hreflang="{languages[other]["html_lang"]}" '
            f'lang="{languages[other]["html_lang"]}"{" aria-current=\"true\"" if other == code else ""}>'
            f'{languages[other]["name"]}</a></li>' for other in languages)
        switcher = (f'<details class="lang"><summary aria-label="{words["language"]}"><svg viewBox="0 0 24 24" '
                    'aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" '
                    'stroke-width="1.8"/><path d="M3 12h18M12 3c2.6 2.5 3.8 5.5 3.8 9s-1.2 6.5-3.8 9c-2.6-2.5-3.8'
                    '-5.5-3.8-9S9.4 5.5 12 3z" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>'
                    f'<span>{words["name"]}</span></summary><ul>{items}</ul></details>')
        alternates = "".join(
            f'<link rel="alternate" hreflang="{languages[other]["html_lang"]}" '
            f'href="{SITE_URL}{page_path(other, page, languages).removesuffix("index.html")}">' for other in languages)
        alternates += (f'<link rel="alternate" hreflang="x-default" '
                       f'href="{SITE_URL}{page_path("en", page, languages).removesuffix("index.html")}">')
        if code == "en":
            offers = {languages[other]["html_lang"]: [link(other, page, languages, ""), languages[other]["read_here"]]
                      for other in languages if other != "en"}
            suggestion = ('<p id="suggest" class="suggest" hidden></p><script>(function(){var o='
                          + json.dumps(offers, ensure_ascii=False)
                          + ';var l=(navigator.languages||[navigator.language||""]);for(var i=0;i<l.length;i++){'
                            'var t=l[i];if(/^en\\b/i.test(t))return;var k=Object.keys(o).find(function(c){'
                            'return t.toLowerCase()===c.toLowerCase()})||Object.keys(o).find(function(c){'
                            'return t.split("-")[0].toLowerCase()===c.split("-")[0].toLowerCase()});if(k){'
                            'var p=document.getElementById("suggest"),a=document.createElement("a");a.href=o[k][0];'
                            'a.lang=k;a.textContent=o[k][1];p.appendChild(a);p.hidden=false;return}}})();</script>')

    position = PAGES.index(page)
    steps = []
    if position > 0:
        before = PAGES[position - 1]
        steps.append(f'<a class="prev" href="{link(code, before, languages, prefix)}"><span>{words["previous"]}</span>'
                     f'{words["pages"][before]["nav"]}</a>')
    if position < len(PAGES) - 1:
        after = PAGES[position + 1]
        steps.append(f'<a class="next" href="{link(code, after, languages, prefix)}"><span>{words["next"]}</span>'
                     f'{words["pages"][after]["nav"]}</a>')
    store = f'<p><a class="store" href="{APP_STORE}">{words["download"]}</a></p>' if APP_STORE else ""

    return f"""<!doctype html>
<html lang="{words["html_lang"]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{html.escape(meta["description"])}">
<meta name="color-scheme" content="light dark">
<link rel="canonical" href="{SITE_URL}{page_path(code, page, languages).removesuffix("index.html")}">
{alternates}
<link rel="icon" href="{prefix}favicon.png">
<link rel="apple-touch-icon" href="{prefix}apple-touch-icon.png">
<link rel="stylesheet" href="{prefix}style.css">
</head>
<body>
<a class="skip" href="#main">{words["skip"]}</a>
<header class="top">
<a class="brand" href="{link(code, "index", languages, prefix)}"><img src="{prefix}img/title-truck.webp" alt="" width="46" height="46"><span>Big Wheels</span></a>
{switcher}
</header>
<div class="layout">
<nav class="pages" aria-label="{words["menu"]}"><ul>{nav}</ul></nav>
<main id="main">
{suggestion}
<h1>{meta["title"]}</h1>
{lead_and_contents(body, toc)}
<nav class="steps" aria-label="{words["menu"]}">{"".join(steps)}</nav>
</main>
</div>
<footer>
{store}
<p>{words["footer"]}</p>
<p><a href="{link(code, "help", languages, prefix)}#contact">{words["contact"]}</a> · <a href="{link(code, "privacy", languages, prefix)}">{words["pages"]["privacy"]["nav"]}</a></p>
<p>© 2026 Evgeniy Tuboltsev</p>
</footer>
<script>(function(){{var c=document.querySelector('.pages [aria-current="page"]');if(c&&window.matchMedia("(max-width: 899px)").matches){{var n=c.closest("ul");n.scrollLeft=c.offsetLeft-(n.clientWidth-c.clientWidth)/2}}}})();</script>
</body>
</html>
"""


def main() -> None:
    order = json.loads((SRC / "languages.json").read_text())
    languages = {}
    for code in order:
        path = SRC / "i18n" / f"{code}.json"
        if path.exists() and all((SRC / "pages" / code / f"{page}.html").exists() for page in PAGES):
            languages[code] = json.loads(path.read_text())
    worlds = json.loads((SRC / "data" / "worlds.json").read_text())
    written = 0
    for code in languages:
        for page in PAGES:
            target = SITE / page_path(code, page, languages)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render(code, page, languages, worlds))
            written += 1
    missing = [code for code in order if code not in languages]
    print(f"{written} pages in {len(languages)} languages: {', '.join(languages)}"
          + (f"; not built (incomplete): {', '.join(missing)}" if missing else ""))


if __name__ == "__main__":
    main()
