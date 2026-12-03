#!/usr/bin/env python3
"""Copies the game's art and its worlds and tracks into the site.

Usage: python3 -I tools/export_game.py <path to the big-wheels game checkout>

Reads the worlds, their titles, the free worlds and every track's id and name from the game's core sources, and
writes src/data/worlds.json; converts the world posters, track pictures, truck and wheel pictures, pickup icons,
stickers and the title truck into img/. Rerun it for every release, then build.py. Needs ImageMagick (`magick`).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
CORE = Path("Packages/BigWheelsCore/Sources/BigWheelsCore")
TEXTURES = Path("BigWheels/Resources/Textures")
TITLE_TRUCK = Path("BigWheels/Assets.xcassets/TitleTruck.imageset/TitleTruck.png")


def convert(source: Path, target: Path, size: str, quality: int = 80) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["magick", str(source), "-resize", size, "-strip", "-quality", str(quality), str(target)],
                   check=True)


def worlds(game: Path) -> list:
    theme_source = (game / CORE / "Track/MapTheme.swift").read_text()
    order = re.search(r"enum MapTheme[^{]*\{\s*case ([a-z, ]+)\n", theme_source).group(1).split(", ")
    titles = dict(re.findall(r'case \.([a-z]+): "([^"]+)"', theme_source.split("var title")[1].split("}")[0]))
    purchase = (game / CORE / "Progress/WorldsPurchase.swift").read_text()
    free = re.findall(r"\.([a-z]+)", re.search(r"freeWorlds: Set<MapTheme> = \[([^\]]+)\]", purchase).group(1))
    catalogue = (game / CORE / "Levels/LevelCatalog.swift").read_text()
    levels = [(int(i), name, theme) for i, name, theme in
              re.findall(r'id: (\d+), name: "([^"]+)", theme: \.([a-z]+)', catalogue)]
    result = []
    for theme in order:
        tracks = sorted((i, name) for i, name, t in levels if t == theme)
        if tracks:
            result.append({"id": theme, "title": titles[theme], "free": theme in free,
                           "tracks": [{"id": i, "name": name} for i, name in tracks]})
    return result


def main(game: Path) -> None:
    textures = game / TEXTURES
    data = worlds(game)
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
    target = SITE / "src/data/worlds.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(data)} worlds, {sum(len(w['tracks']) for w in data)} tracks")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
