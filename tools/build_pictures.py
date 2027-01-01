"""Make the pictures in docs/: python tools/build_pictures.py [banner | social | growth | styles | examples]"""
import pathlib, sys, tempfile, types

import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from cityrings.cli import main as cityrings
from cityrings.poster import STYLES, Scene, Sheet, draw, font
from cityrings.streets import read_streets
from cityrings.tiles import read_circle

DOCS = ROOT / "docs"
CHENGDU = 30.667, 104.067
EXAMPLES = {  # the README shows these commands under the pictures
    "dubai": ["25.1230,55.1542", "--radius", "3.5", "--title", "Dubai", "--style", "paper"],
    "las-vegas": ["Las Vegas", "--style", "blueprint"],
    "casablanca": ["Casablanca", "--since", "1994", "--style", "terracotta"],
    "shenzhen": ["Shenzhen", "--style", "aurora"],
    "istanbul": ["Istanbul", "--style", "candy"],
    "seville": ["Seville", "--radius", "5", "--line", "Where we met", "--mark", "37.3772,-5.9869", "--style", "forest"],
    "paris": ["48.8606,2.3376", "--radius", "2.5", "--title", "Paris", "--style", "noir"],
    "cairo": ["Cairo", "--colors", "#1b1030,#6a4c93,#ff6b6b,#ffe66d"],
}


def logo(size):
    """The same drawing as docs/logo.svg."""
    unit = size * 4 / 64
    mark = Image.new("RGBA", (size * 4, size * 4))
    pen = ImageDraw.Draw(mark)
    disc = lambda x, y, r, colour: pen.ellipse([(x - r) * unit, (y - r) * unit, (x + r) * unit, (y + r) * unit], fill=colour)
    clear = (0, 0, 0, 0)
    disc(32, 32, 31, "#ffb938")
    disc(28.5, 29, 21, clear)
    disc(28.5, 29, 18, "#ef4f3c")
    disc(26, 27, 12.5, clear)
    for x, y in ((2, 12), (46, -4), (68, 41), (34, 69)):
        pen.line([26 * unit, 27 * unit, x * unit, y * unit], fill=clear, width=round(3 * unit))
    disc(26, 27, 9.5, "#8ea6cc")  # lighter than in the file, for a dark page
    return mark.resize((size, size), Image.LANCZOS)


class Banner(Sheet):
    """Only the map, further to the right and darker on the left. The words are written over it."""

    def __init__(self, size):
        super().__init__(size)
        self.centre = self.width * 0.68, 1200

    def veil(self, size):
        part = np.clip((3500 - np.linspace(0, self.width, size[0])) / 1700, 0, 1)
        return Image.fromarray((part * part * (3 - 2 * part) * 247).astype("uint8")[None, :]).resize(size)

    def words_and_boxes(self, *_, **__):
        return []


def banner(path, size):
    sheet, radius = Banner(size), 9
    reach = [part * radius for part in sheet.reach()]
    years, _ = read_circle(*CHENGDU, max(reach), round(max(reach) * 2 / 0.025))
    scene = Scene(sheet, radius, read_streets(*CHENGDU, *reach), years)
    growth = types.SimpleNamespace(old_until=1985, shares=np.zeros(31))
    picture = draw(scene, "", "", growth, radius, STYLES["ember"])
    pen, unit, style = ImageDraw.Draw(picture), size[1] / 640, STYLES["ember"]
    write = lambda y, words, points, weight, colour: pen.text((72 * unit, y * unit), words, style[colour], font(round(points * unit), weight), anchor="ls")
    mark = logo(round(112 * unit))
    picture.paste(mark, (round(72 * unit), round(118 * unit)), mark)
    write(372, "Cityrings", 138, 800, "ink")
    write(440, "Every street, coloured by the year", 38, 500, "ink")
    write(488, "its area was first built up", 38, 500, "ink")
    for i, words in enumerate(("© OpenMapTiles © OpenStreetMap contributors", "Years: WSF Evolution, DLR, CC BY 4.0")):
        write(574 + 24 * i, words, 17, 450, "quiet")
    picture.save(path, quality=88, optimize=True, progressive=True)


def growth():
    cityrings(["Chengdu", "--animate", "--output", str(DOCS / "growth.gif")])


def styles():
    with tempfile.TemporaryDirectory() as folder:
        cityrings(["Marrakech", "--style", "all", "--output", str(pathlib.Path(folder) / "m.png")])
        sheet = Image.new("RGB", (4 * 420 - 20, 2 * 553 - 20), "white")
        for i, name in enumerate(STYLES):
            picture = Image.open(pathlib.Path(folder) / f"m-{name}.png").convert("RGB").resize((400, 533), Image.LANCZOS)
            sheet.paste(picture, (i % 4 * 420, i // 4 * 553))
        sheet.save(DOCS / "styles.jpg", quality=86, optimize=True, progressive=True)


def examples():
    (DOCS / "examples").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        for name, words in EXAMPLES.items():
            path = pathlib.Path(folder) / f"{name}.png"
            if cityrings([*words, "--output", str(path)]):
                sys.exit(f"{name} failed")
            Image.open(path).convert("RGB").resize((750, 1000), Image.LANCZOS).save(DOCS / "examples" / f"{name}.jpg", quality=86, optimize=True, progressive=True)


if __name__ == "__main__":
    wanted = sys.argv[1:] or ["banner", "social", "growth", "styles", "examples"]
    make = dict(banner=lambda: banner(DOCS / "banner.jpg", (2560, 1000)), social=lambda: banner(DOCS / "social.jpg", (1280, 640)), growth=growth, styles=styles, examples=examples)
    for name in wanted:
        make[name]()
