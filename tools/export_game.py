#!/usr/bin/env python3
"""Copies the game's art and its worlds and tracks into the site.

Usage: python3 -I tools/export_game.py [--data-only] <path to the big-wheels game checkout>

Reads the worlds, their localized titles, the free worlds, seasonal free-access windows and every track's id and
localized name from the game's core sources and BigWheels/Localizable.xcstrings, and writes src/data/worlds.json;
converts the world posters, track pictures, truck and wheel pictures, pickup icons, stickers and the title truck into
img/. Pass --data-only to refresh src/data/worlds.json without re-encoding img/. Rerun it for every release, then
build.py. Needs ImageMagick (`magick`) for image export.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
SRC = SITE / "src"
CORE = Path("Packages/BigWheelsCore/Sources/BigWheelsCore")
STRINGS = Path("BigWheels/Localizable.xcstrings")
TEXTURES = Path("BigWheels/Resources/Textures")
TITLE_TRUCK = Path("BigWheels/Assets.xcassets/TitleTruck.imageset/TitleTruck.png")


def convert(source: Path, target: Path, size: str, quality: int = 80) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["magick", str(source), "-resize", size, "-strip", "-quality", str(quality), str(target)],
                   check=True)


def translations(catalogue: dict, english: str, languages: list[str]) -> dict[str, str]:
    entry = catalogue["strings"][english].get("localizations", {})
    return {lang: english if lang == "en" else entry[lang]["stringUnit"]["value"] for lang in languages}


def seasonal_windows(game: Path) -> dict[str, dict[str, str]]:
    path = game / CORE / "Progress/SeasonalUnlock.swift"
    if not path.exists():
        return {}
    source = path.read_text()
    windows = {}
    pattern = re.compile(
        r"SeasonalUnlock\(\s*world:\s*\.([a-z]+),.*?startMonth:\s*(\d+),\s*startDay:\s*(\d+),"
        r"\s*endMonth:\s*(\d+),\s*endDay:\s*(\d+)",
        re.DOTALL,
    )
    for theme, sm, sd, em, ed in pattern.findall(source):
        windows[theme] = {"start": f"{int(sm):02d}-{int(sd):02d}", "end": f"{int(em):02d}-{int(ed):02d}"}
    return windows


def worlds(game: Path, languages: list[str]) -> list:
    theme_source = (game / CORE / "Track/MapTheme.swift").read_text()
    order = re.search(r"enum MapTheme[^{]*\{\s*case ([a-z, ]+)\n", theme_source).group(1).split(", ")
    titles = dict(re.findall(r'case \.([a-z]+): "([^"]+)"', theme_source.split("var title")[1].split("}")[0]))
    purchase = (game / CORE / "Progress/WorldsPurchase.swift").read_text()
    free = re.findall(r"\.([a-z]+)", re.search(r"freeWorlds: Set<MapTheme> = \[([^\]]+)\]", purchase).group(1))
    seasonal = seasonal_windows(game)
    catalogue = (game / CORE / "Levels/LevelCatalog.swift").read_text()
    levels = [(int(i), name, theme) for i, name, theme in
              re.findall(r'id: (\d+), name: "([^"]+)", theme: \.([a-z]+)', catalogue)]
    strings = json.loads((game / STRINGS).read_text())
    result = []
    for theme in order:
        tracks = sorted((i, name) for i, name, t in levels if t == theme)
        if tracks:
            entry = {
                "id": theme,
                "title": translations(strings, titles[theme], languages),
                "free": theme in free,
                "tracks": [{"id": i, "name": translations(strings, name, languages)} for i, name in tracks],
            }
            if theme in seasonal:
                entry["seasonal"] = seasonal[theme]
            result.append(entry)
    return result


def main(args: list[str]) -> None:
    data_only = "--data-only" in args
    paths = [arg for arg in args if not arg.startswith("--")]
    if len(paths) != 1:
        raise SystemExit("Usage: python3 -I tools/export_game.py [--data-only] <path to the big-wheels game checkout>")
    game = Path(paths[0]).resolve()
    languages = json.loads((SRC / "languages.json").read_text())
    data = worlds(game, languages)
    if not data_only:
        textures = game / TEXTURES
        for world in data:
            convert(textures / f"Poster_{world['id']}.jpg", SITE / "img/worlds" / f"{world['id']}.webp", "960x>", 74)
            for track in world["tracks"]:
                convert(textures / f"Thumb_level{track['id']}.png", SITE / "img/tracks" / f"{track['id']}.webp", "360x>")
        for kind, folder in (("Item_Truck_", "trucks"), ("Item_Wheel_", "wheels")):
            for path in sorted(textures.glob(f"{kind}*.png")):
                convert(path, SITE / "img" / folder / f"{path.stem.removeprefix(kind)}.webp", "384x>", 82)
        for path in sorted(textures.glob("Icon_Pickup_*.png")):
            convert(path, SITE / "img/pickups" / f"{path.stem.removeprefix('Icon_Pickup_')}.webp", "128x>", 85)
        for path in sorted(textures.glob("Sticker_*.png")):
            convert(path, SITE / "img/stickers" / f"{path.stem.removeprefix('Sticker_')}.webp", "128x>", 85)
        convert(game / TITLE_TRUCK, SITE / "img/title-truck.webp", "240x>", 85)
        convert(game / TITLE_TRUCK, SITE / "favicon.png", "64x64")
        subprocess.run(["magick", str(game / TITLE_TRUCK), "-resize", "150x150", "-background", "#5bb8f0", "-gravity",
                        "center", "-extent", "180x180", "-strip", str(SITE / "apple-touch-icon.png")], check=True)
    target = SRC / "data/worlds.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(data)} worlds, {sum(len(w['tracks']) for w in data)} tracks, {len(languages)} languages")


if __name__ == "__main__":
    main(sys.argv[1:])
