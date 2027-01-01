"""Draw the poster, as a picture, an animation or a drawing in layers."""
import functools, pathlib

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

FONT = pathlib.Path(__file__).parent / "data" / "Figtree.ttf"
SIZES = {"poster": (2400, 3200), "a3": (3508, 4961), "phone": (1440, 3120), "desktop": (3840, 2160)}
SAMPLES = 4160  # the map is sampled at about twice its printed size, then reduced

LAND, WATER = 0, 1  # pixel values below 1985

# "old" is everything built up by 1985. The ramp runs from 1986 to 2015 and only ever gets
# lighter or darker, so the order of the years survives in black and white.
STYLES = {
    "night": dict(page="#0e1113", disc="#1b2023", water="#0d2c3d", old="#5b6167", ink="#f3efe6", quiet="#98a0a3",
                  ramp=["#7d2a1c", "#c4472a", "#ee8a3c", "#ffd27a", "#fff3cf"]),
    "paper": dict(page="#f3ede0", disc="#e9e1d0", water="#bfd3d6", old="#c3b08d", ink="#2a2320", quiet="#6d5f51",
                  ramp=["#d79a4b", "#c8642f", "#9c3526", "#5f1f2b", "#2a1526"]),
    "blueprint": dict(page="#0b1f3a", disc="#12294a", water="#060f1d", old="#47648c", ink="#eaf2ff", quiet="#8fa8cc",
                      ramp=["#2f7fb8", "#45a5cf", "#7cc9dd", "#bce6e8", "#f6fffb"]),
    "wood": dict(page="#efe2cd", disc="#e6d4b8", water="#b9c9c9", old="#cda673", ink="#3a2314", quiet="#74563b",
                 ramp=["#b57f45", "#97602f", "#754322", "#522a17", "#2b140c"]),
    "aurora": dict(page="#0c0f1a", disc="#151a29", water="#0a2f4d", old="#525a73", ink="#eef3f7", quiet="#8e98ad",
                   ramp=["#4b2a86", "#3b5fb5", "#1f9ca3", "#5fd08a", "#e9f99a"]),
}


@functools.cache
def font(size, weight):
    face = ImageFont.truetype(str(FONT), size)
    face.set_variation_by_axes([weight])
    return face


def can_draw(text):
    """Whether the font has every letter. A missing one comes out as the same empty box."""
    box = bytes(font(40, 700).getmask("\U0010ffff"))
    return all(c.isspace() or bytes(font(40, 700).getmask(c)) != box for c in text)


def own_style(page, *ramp):
    """A style from a background and two or more colours for the years, oldest first."""
    rgb = [np.array(ImageColor.getrgb(c)[:3]) for c in (page, *ramp)]
    mix = lambda other, part: "#%02x%02x%02x" % tuple(np.round(rgb[0] + (np.array(ImageColor.getrgb(other)) - rgb[0]) * part).astype(int))
    ink = "#f5f5f5" if rgb[0] @ [0.299, 0.587, 0.114] < 128 else "#161616"
    return dict(page=mix(page, 0), disc=mix(ink, 0.07), water=mix("#2b7fb0", 0.3), old=mix(ink, 0.35), ink=ink,
                quiet=mix(ink, 0.65), ramp=["#%02x%02x%02x" % tuple(c) for c in rgb[1:]])


def colours(style, old_until=1985):
    """Colour for each pixel value, from 0 to 2015. The ramp is spread over the years after old_until."""
    rgb = lambda text: [int(text[i:i + 2], 16) for i in (1, 3, 5)]
    table = np.zeros((2016, 3))
    table[LAND], table[WATER], table[WATER + 1:] = rgb(style["disc"]), rgb(style["water"]), rgb(style["old"])
    stops = np.array([rgb(c) for c in style["ramp"]])
    for channel in range(3):
        table[old_until + 1:, channel] = np.interp(np.linspace(0, 1, 2015 - old_until), np.linspace(0, 1, len(stops)), stops[:, channel])
    return table.astype("uint8")


class Sheet:
    """Where things go. All positions are in units: 2400 of them fit in the shorter side."""

    def __init__(self, size):
        self.size, self.unit = size, min(size) / 2400
        width, height = (side / self.unit for side in size)
        if width > height:  # the words stand beside the disc
            self.disc, self.left, self.down, self.span = (160, 160), 2440, -1575, width - 2600
        else:  # below it, and both in the middle of a taller sheet
            self.down = (height - 3200) / 2
            self.disc, self.left, self.span = (160, 160 + self.down), 160, 2080

    def words_and_boxes(self, style, growth, title, subtitle, radius_km, water, until=2015, stamp=False):
        """Everything but the map: ("text", x, y, words, size, weight, colour, anchor) and ("box", x0, y0, x1, y1, colour)."""
        left, span, y = self.left, self.span, lambda value: value + self.down
        ink, quiet, old = style["ink"], style["quiet"], growth.old_until

        def text(x, height, words, size, weight, colour, anchor="ls"):
            widest = span if anchor == "ls" else 1e9
            size = min(size, size * widest / font(100, weight).getlength(words) * 100 / size)
            return "text", x, y(height), words, size, weight, colour, anchor

        yield text(left - 4, 2555, title, 218, 700, ink)
        yield text(left, 2684, subtitle, 55, 450, quiet)

        # The legend: a block for everything older, then a skyline with one building for each year.
        block, start = span * 0.144, left + span * 0.154
        cell = (left + span - start) / 30
        table, tallest = colours(style, old), max(growth.shares[old - 1984:].max(), 1e-9)
        yield "box", left, y(2790), left + block, y(2846), style["old"]
        for i, year in enumerate(range(1986, 2016)):
            shown = old < year <= until
            top = 2790 - 84 * growth.shares[year - 1985] / tallest if shown else 2790
            yield "box", start + i * cell, y(top), start + (i + 1) * cell, y(2846), "#%02x%02x%02x" % tuple(table[year]) if shown else style["disc"]
        yield text(left, 2913, f"by {old}", 47, 450, ink)
        for year, x, anchor in ((1986, start, "ls"), (1995, start + 9.5 * cell, "ms"), (2005, start + 19.5 * cell, "ms"), (2015, left + span, "rs")):
            if year > old or year > 1986:
                yield text(x, 2913, str(year), 47, 450, quiet if year <= old else ink, anchor)

        yield text(left, 3028, growth.headline(), 55, 450, ink)
        credit = [f"Circle {2 * radius_km:g} km across. Data: World Settlement Footprint Evolution, DLR, CC BY 4.0."]
        credit += ["Water: EC JRC/Google."] if water else []
        lines = [" ".join(credit)] if span > 2000 else credit
        for i, line in enumerate(lines):
            yield text(left, 3106 + 54 * i, line, 37, 450, quiet)
        if stamp:
            yield text(160, 255 + self.disc[1] - 160 - self.down, str(until), 130, 700, ink)


def ground(years, water, until=2015):
    """What lay under each point in a year: the year it was built up, or else water or land."""
    return np.where((years > 0) & (years <= until), years, np.uint16(WATER) * water)


def draw(years, water, inside, title, subtitle, growth, radius_km, style, size=SIZES["poster"], mark=None, until=2015, stamp=False):
    """The poster as a picture. mark is a place on the disc, from (-1, -1) at the top left to (1, 1)."""
    sheet = Sheet(size)
    unit, disc = sheet.unit, round(2080 * sheet.unit)
    picture = Image.new("RGB", size, style["page"])
    pixels = colours(style, growth.old_until)[ground(years, water, until)]
    pixels[~inside] = ImageColor.getrgb(style["page"])
    corner = tuple(round(v * unit) for v in sheet.disc)
    picture.paste(Image.fromarray(pixels).resize((disc, disc), Image.LANCZOS), corner)
    pen = ImageDraw.Draw(picture)
    for kind, *item in sheet.words_and_boxes(style, growth, title, subtitle, radius_km, water.any(), until, stamp):
        if kind == "box":
            x0, y0, x1, y1, colour = item
            pen.rectangle([round(x0 * unit), round(y0 * unit), round(x1 * unit) - 1, round(y1 * unit) - 1], fill=colour)
        else:
            x, y, words, points, weight, colour, anchor = item
            pen.text((x * unit, y * unit), words, colour, font(max(1, round(points * unit)), weight), anchor=anchor)
    if mark:
        x, y = (corner[i] + (mark[i] + 1) / 2 * disc for i in (0, 1))
        for radius, width, colour in ((38, 20, style["page"]), (34, 11, style["ink"])):
            pen.ellipse([x - radius * unit, y - radius * unit, x + radius * unit, y + radius * unit], outline=colour, width=max(1, round(width * unit)))
    return picture


def animate(path, years, water, inside, *words, size=SIZES["poster"], **more):
    """Save a GIF in which the city grows year by year. Takes the same as draw, after the path."""
    growth, scale = words[2], 720 / min(size)
    small = tuple(round(side * scale) for side in size)
    frames = [draw(years[::2, ::2], water[::2, ::2], inside[::2, ::2], *words, size=small, until=year, stamp=True, **more)
              for year in range(growth.old_until, 2016)]
    palette = frames[-1].quantize(192)
    frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=[1000] + [130] * (len(frames) - 2) + [3000], loop=0)
