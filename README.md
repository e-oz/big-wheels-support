# Big Wheels guide and support site

The App Store's support URL (`index.html`) and privacy policy URL (`privacy.html`) for Big Wheels, served by GitHub
Pages from `main`. A static site in the languages the game ships (English only so far); no cookies, analytics or
scripts beyond one tiny inline one that scrolls the page row to the current page.

- `src/pages/<language>/<page>.html`: each page's text, an HTML fragment with placeholders (`tools/build.py` lists them).
- `src/i18n/<language>.json` and `src/languages.json`: navigation, page titles and footer; the language order.
  A language is built once all its pages exist; the language switcher appears with the second language.
- `src/data/worlds.json` and `img/`: written by `tools/export_game.py` from the game's sources and art.
- Built pages: English in the root, other languages in their own folders. Never edit them by hand.

Rebuild after any change, and for every game release (export first when worlds, tracks or art changed):

    python3 -I tools/export_game.py <path to the big-wheels game checkout>
    python3 -I tools/build.py

The rules for every game's site: `docs/support-sites.md` in the games workspace.
