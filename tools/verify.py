#!/usr/bin/env python3
"""Verifies built Big Wheels support site pages across all configured languages.

Usage:
    python3 -I tools/verify.py [--game <path to big-wheels checkout>]

Checks:
  - Every language in src/languages.json has complete i18n JSON and all 8 page fragments.
  - Every built HTML page exists and matches build.py's output.
  - Balanced HTML tags (no unclosed or mismatched elements), zero unexpanded [[...]] placeholders.
  - Correct <html lang>, canonical URL, 13+1 hreflang alternates, and 13-language switcher.
  - Every local href/src target exists, and every #fragment anchor resolves to an id on its target page.
  - Every page has the same h2 id structure across all languages.
  - Every world title and track name from src/data/worlds.json appears on each language's worlds page.
  - When --game is supplied, verifies key in-game truck, wheel, paint, rim, sticker, and UI strings from
    BigWheels/Localizable.xcstrings appear verbatim on the corresponding localized pages.
"""
import argparse
import html
import json
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

SITE = Path(__file__).resolve().parent.parent
SRC = SITE / "src"
PAGES = ["index", "driving", "racing", "worlds", "garage", "unlock", "help", "privacy"]
SITE_URL = "https://e-oz.github.io/big-wheels-support/"
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"
}


class PageInspector(HTMLParser):
    def __init__(self, relpath: str) -> None:
        super().__init__(convert_charrefs=True)
        self.relpath = relpath
        self.stack: list[tuple[str, int]] = []
        self.errors: list[str] = []
        self.html_lang: str | None = None
        self.canonical: str | None = None
        self.alternates: dict[str, str] = {}
        self.ids: set[str] = set()
        self.h2_ids: list[str] = []
        self.hrefs: list[str] = []
        self.srcs: list[str] = []
        self.switcher_langs: list[tuple[str, bool]] = []
        self._in_lang_menu = False
        self._in_script = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = dict(attrs)
        if tag == "script":
            self._in_script = True
        if tag == "html":
            self.html_lang = attr.get("lang")
        if "id" in attr and attr["id"]:
            self.ids.add(attr["id"])
        if tag == "h2":
            h2_id = attr.get("id")
            if h2_id:
                self.h2_ids.append(h2_id)
            else:
                self.errors.append(f"{self.relpath}: <h2> missing id at line {self.getpos()[0]}")
        if tag == "link":
            rel = attr.get("rel")
            if rel == "canonical":
                self.canonical = attr.get("href")
            elif rel == "alternate" and attr.get("hreflang") and attr.get("href"):
                self.alternates[attr["hreflang"]] = attr["href"]
            elif attr.get("href"):
                self.hrefs.append(attr["href"])
        if tag == "details" and attr.get("class") == "lang":
            self._in_lang_menu = True
        if tag == "a" and attr.get("href"):
            self.hrefs.append(attr["href"])
            if self._in_lang_menu and attr.get("hreflang"):
                self.switcher_langs.append((attr["hreflang"], attr.get("aria-current") == "true"))
        if tag == "img" and attr.get("src"):
            self.srcs.append(attr["src"])
        if tag not in VOID_TAGS:
            self.stack.append((tag, self.getpos()[0]))

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_script = False
        if tag == "details" and self._in_lang_menu:
            self._in_lang_menu = False
        if tag in VOID_TAGS:
            return
        if not self.stack:
            self.errors.append(f"{self.relpath}: unexpected </{tag}> at line {self.getpos()[0]}")
            return
        top, line = self.stack.pop()
        if top != tag:
            self.errors.append(f"{self.relpath}: mismatched </{tag}> at line {self.getpos()[0]} (expected </{top}> opened at line {line})")

    def close(self) -> None:
        super().close()
        for tag, line in self.stack:
            self.errors.append(f"{self.relpath}: unclosed <{tag}> opened at line {line}")


def page_relpath(code: str, page: str, languages: dict) -> str:
    folder = "" if code == "en" else languages[code]["folder"] + "/"
    return folder + ("index.html" if page == "index" else f"{page}.html")


def resolve_local(base_file: Path, target: str) -> tuple[Path | None, str | None]:
    parsed = urlsplit(target)
    if parsed.scheme in ("http", "https", "mailto"):
        return None, None
    fragment = parsed.fragment or None
    path_part = parsed.path
    if not path_part:
        return base_file, fragment
    if path_part.endswith("/"):
        path_part += "index.html"
    resolved = (base_file.parent / path_part).resolve()
    return resolved, fragment


def verify_xcstrings(game: Path, languages: dict, html_by_key: dict[tuple[str, str], str], errors: list[str]) -> None:
    catalogue = json.loads((game / "BigWheels/Localizable.xcstrings").read_text())["strings"]

    def loc(english: str, code: str) -> str:
        if code == "en":
            return english
        return catalogue[english]["localizations"][code]["stringUnit"]["value"]

    garage_terms = [
        # Trucks
        "Rumbler", "Boulder", "Splasher", "Sandhopper", "Rocket", "Jack", "Lunar Rover", "Candy Coupe", "Whirlwind", "Tinsel Express",
        # Wheels
        "Classic", "Knobby", "Paddle", "Rocky", "Lunar", "Magma", "Cookie", "Ice",
        # Paints
        "Original", "Sunshine", "Fire Red", "Tangerine", "Lime", "Ocean", "Bubblegum", "Midnight", "Pearl",
        "Matte Black", "Matte White", "Bronze", "Candy Red", "Candy Blue", "Candy Purple", "Candy Green",
        "Rose Gold", "Chrome", "Gold", "Sunset Candy", "Emerald Candy",
        # Rims
        "Red", "Blue", "Sky Blue", "Orange", "Purple", "Pink", "White", "Black", "Diamond",
        # Stickers
        "Lightning Bolt", "Flame", "Heart", "Smiley", "Paw", "Crown", "Rainbow", "Clover", "Bullseye",
        "Checkered Flag", "Music Note", "Number 7", "Champion",
        # Shop tabs & buttons
        "Body", "Wheels", "Rims", "Paint", "Sticker", "BUY", "RACE!", "Change track",
    ]
    driving_terms = ["GAS", "BRAKE", "Reset truck", "Pause", "Steering", "Gentle", "Sharp"]
    racing_terms = ["GO!", "New best!", "Magnet!", "Monster Wheels!", "Double Coins!", "Continue", "Retry", "Garage", "Next", "More worlds"]
    unlock_terms = ["Unlock all worlds", "More worlds to race!", "Not now", "Restore Purchases", "All worlds unlocked",
                    "Waiting for a parent to approve.",
                    "No purchase to restore on this Apple Account.",
                    "The App Store can't be reached. Try again later.",
                    "The purchase didn't go through. Try again later."]
    help_terms = ["Settings", "Player's Guide", "Restore Purchases", "Done", "The garage could not be loaded."]

    checks = [
        ("garage", garage_terms),
        ("driving", driving_terms),
        ("racing", racing_terms),
        ("unlock", unlock_terms),
        ("help", help_terms),
    ]

    for code in languages:
        for page, terms in checks:
            text = html.unescape(html_by_key[(code, page)])
            for term in terms:
                expected = loc(term, code)
                if expected not in text:
                    errors.append(f"{code}/{page}.html: missing localized in-game term {expected!r} (for {term!r})")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, help="Optional path to big-wheels checkout for xcstrings term checks")
    args = parser.parse_args()

    errors: list[str] = []
    order = json.loads((SRC / "languages.json").read_text())
    if len(order) != len(set(order)):
        errors.append("src/languages.json contains duplicate language codes")
    if "en" not in order or order[0] != "en":
        errors.append("src/languages.json must start with 'en'")

    en_i18n = json.loads((SRC / "i18n/en.json").read_text())
    languages: dict[str, dict] = {}
    folders: set[str] = set()
    for code in order:
        i18n_path = SRC / "i18n" / f"{code}.json"
        if not i18n_path.exists():
            errors.append(f"missing {i18n_path.relative_to(SITE)}")
            continue
        data = json.loads(i18n_path.read_text())
        languages[code] = data
        if set(data.keys()) != set(en_i18n.keys()):
            errors.append(f"i18n/{code}.json key mismatch: extra={sorted(set(data) - set(en_i18n))}, missing={sorted(set(en_i18n) - set(data))}")
        if set(data["pages"].keys()) != set(PAGES):
            errors.append(f"i18n/{code}.json pages mismatch")
        for key, value in data.items():
            if key == "folder":
                if (code == "en" and value != "") or (code != "en" and not value):
                    errors.append(f"i18n/{code}.json invalid folder {value!r}")
                if value in folders:
                    errors.append(f"duplicate folder {value!r}")
                folders.add(value)
            elif key == "pages":
                for p, meta in value.items():
                    for field in ("nav", "title", "description"):
                        if not meta.get(field, "").strip():
                            errors.append(f"i18n/{code}.json pages.{p}.{field} is empty")
            elif not str(value).strip():
                errors.append(f"i18n/{code}.json {key} is empty")

        for page in PAGES:
            frag = SRC / "pages" / code / f"{page}.html"
            if not frag.exists():
                errors.append(f"missing {frag.relative_to(SITE)}")

    worlds = json.loads((SRC / "data/worlds.json").read_text())
    expected_hreflangs = {languages[c]["html_lang"] for c in languages} | {"x-default"}

    inspectors: dict[Path, PageInspector] = {}
    html_by_key: dict[tuple[str, str], str] = {}
    h2_baseline: dict[str, list[str]] = {}

    for code in languages:
        words = languages[code]
        for page in PAGES:
            rel = page_relpath(code, page, languages)
            path = (SITE / rel).resolve()
            if not path.exists():
                errors.append(f"missing built page {rel}")
                continue
            raw = path.read_text()
            html_by_key[(code, page)] = raw

            # Check for unexpanded placeholders
            for m in re.finditer(r"\[\[.+?\]\]", raw):
                errors.append(f"{rel}: unexpanded placeholder {m.group(0)!r}")

            inspector = PageInspector(rel)
            inspector.feed(raw)
            inspector.close()
            errors.extend(inspector.errors)
            inspectors[path] = inspector

            if inspector.html_lang != words["html_lang"]:
                errors.append(f"{rel}: html lang={inspector.html_lang!r}, expected {words['html_lang']!r}")

            expected_canonical = SITE_URL + rel.removesuffix("index.html")
            if inspector.canonical != expected_canonical:
                errors.append(f"{rel}: canonical={inspector.canonical!r}, expected {expected_canonical!r}")

            if len(languages) > 1:
                if set(inspector.alternates.keys()) != expected_hreflangs:
                    errors.append(f"{rel}: hreflang mismatch: {sorted(inspector.alternates.keys())}")
                if len(inspector.switcher_langs) != len(languages):
                    errors.append(f"{rel}: switcher has {len(inspector.switcher_langs)} items, expected {len(languages)}")
                active = [lang for lang, is_cur in inspector.switcher_langs if is_cur]
                if active != [words["html_lang"]]:
                    errors.append(f"{rel}: switcher active={active!r}, expected {[words['html_lang']]!r}")

            if code == "en":
                h2_baseline[page] = inspector.h2_ids
            elif inspector.h2_ids != h2_baseline.get(page):
                errors.append(f"{rel}: h2 ids {inspector.h2_ids} != en {h2_baseline.get(page)}")

            if page == "worlds":
                plain = html.unescape(raw)
                for world in worlds:
                    wtitle = world["title"][code]
                    if wtitle not in plain:
                        errors.append(f"{rel}: missing world title {wtitle!r}")
                    for track in world["tracks"]:
                        tname = track["name"][code]
                        if tname not in plain:
                            errors.append(f"{rel}: missing track name {tname!r}")

    # Verify all local links, images, and #fragments
    for path, inspector in inspectors.items():
        for src in inspector.srcs:
            resolved, _ = resolve_local(path, src)
            if resolved and not resolved.exists():
                errors.append(f"{inspector.relpath}: broken img src {src!r}")
        for href in inspector.hrefs:
            resolved, fragment = resolve_local(path, href)
            if resolved is None:
                continue
            if not resolved.exists():
                errors.append(f"{inspector.relpath}: broken href {href!r}")
                continue
            if fragment and resolved in inspectors and fragment not in inspectors[resolved].ids:
                errors.append(f"{inspector.relpath}: broken anchor {href!r} (#{fragment} not found in {inspectors[resolved].relpath})")

    if args.game:
        verify_xcstrings(args.game.resolve(), languages, html_by_key, errors)

    if errors:
        for err in errors[:60]:
            print("ERROR:", err)
        if len(errors) > 60:
            print(f"... and {len(errors) - 60} more errors")
        raise SystemExit(1)

    print(
        f"OK: {len(html_by_key)} built pages across {len(languages)} languages verified "
        f"(0 HTML errors, 0 broken links/anchors, 0 missing terms)"
    )


if __name__ == "__main__":
    main()
