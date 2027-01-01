"""Draw the poster."""
import functools, pathlib

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

FONT = pathlib.Path(__file__).parent / "data" / "Figtree.ttf"
WIDTH, HEIGHT, MARGIN = 2400, 3200, 160
DISC = WIDTH - 2 * MARGIN
SAMPLES = DISC * 2  # the map is sampled at twice its printed size, then reduced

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


def colours(style):
    """Colour for each pixel value, from 0 to 2015."""
    rgb = lambda text: [int(text[i:i + 2], 16) for i in (1, 3, 5)]
    table = np.zeros((2016, 3))
    table[LAND], table[WATER], table[WATER + 1:1986] = rgb(style["disc"]), rgb(style["water"]), rgb(style["old"])
    stops = np.array([rgb(c) for c in style["ramp"]])
    for channel in range(3):
        table[1986:, channel] = np.interp(np.linspace(0, 1, 30), np.linspace(0, 1, len(stops)), stops[:, channel])
    return table.astype("uint8")


def _ground(years, water, until=2015):
    """What lay under each point in a year: the year it was built up, or else water or land."""
    return np.where((years > 0) & (years <= until), years, np.uint16(WATER) * water)


def _map(ground, inside, style, size):
    pixels = colours(style)[ground]
    pixels[~inside] = ImageColor.getrgb(style["page"])
    return Image.fromarray(pixels).resize((size, size), Image.LANCZOS)


def _legend(pen, style, growth, until=2015, scale=1.0):
    """One block for everything older than the record, then one cell for each year."""
    table, start, cell = colours(style), MARGIN + 320, (DISC - 320) / 30
    box = lambda x0, x1: [v * scale for v in (x0, 2790, x1, 2846)]
    pen.rectangle(box(MARGIN, MARGIN + 300), fill=style["old"])
    for i, year in enumerate(range(1986, 2016)):
        shown = growth.old_until < year <= until
        pen.rectangle(box(start + i * cell, start + (i + 1) * cell), fill=tuple(table[year].tolist()) if shown else style["disc"])


def draw(years, water, inside, title, subtitle, growth, radius_km, style_name):
    style = STYLES[style_name]
    ink, quiet = style["ink"], style["quiet"]
    poster = Image.new("RGB", (WIDTH, HEIGHT), style["page"])
    poster.paste(_map(_ground(years, water), inside, style, DISC), (MARGIN, MARGIN))
    pen = ImageDraw.Draw(poster)

    size = 218
    while pen.textlength(title, font(size, 700)) > DISC and size > 60:
        size -= 2
    pen.text((MARGIN - 4, 2555), title, ink, font(size, 700), anchor="ls")
    pen.text((MARGIN, 2684), subtitle, quiet, font(55, 450), anchor="ls")

    _legend(pen, style, growth)
    label, start, cell = font(47, 450), MARGIN + 320, (DISC - 320) / 30
    pen.text((MARGIN, 2913), f"by {growth.old_until}", ink, label, anchor="ls")
    for year, x, anchor in ((1986, start, "ls"), (1995, start + 9.5 * cell, "ms"),
                            (2005, start + 19.5 * cell, "ms"), (2015, start + DISC - 320, "rs")):
        pen.text((x, 2913), str(year), quiet if year <= growth.old_until else ink, label, anchor=anchor)

    pen.text((MARGIN, 3028), growth.headline(), ink, font(55, 450), anchor="ls")
    credit = f"Circle {2 * radius_km:g} km across. Data: World Settlement Footprint Evolution, DLR, CC BY 4.0."
    credit += " Water: EC JRC/Google." if water.any() else ""
    pen.text((MARGIN, 3106), credit, quiet, font(37, 450), anchor="ls")
    return poster


def animate(poster, years, water, inside, growth, style_name, path, width=720):
    """Save the poster as a GIF in which the city grows year by year."""
    style, scale = STYLES[style_name], width / WIDTH
    years, water, inside = years[::2, ::2], water[::2, ::2], inside[::2, ::2]
    still = poster.resize((width, round(HEIGHT * scale)), Image.LANCZOS)
    palette = still.quantize(192)
    frames = []
    for year in range(growth.old_until, 2016):
        frame = still.copy()
        frame.paste(_map(_ground(years, water, year), inside, style, round(DISC * scale)), (round(MARGIN * scale),) * 2)
        pen = ImageDraw.Draw(frame)
        _legend(pen, style, growth, year, scale)
        pen.text((MARGIN * scale, MARGIN * scale), str(year), style["ink"], font(round(130 * scale), 700), anchor="lt")
        frames.append(frame.quantize(palette=palette, dither=Image.Dither.NONE))
    times = [1000] + [130] * (len(frames) - 2) + [3000]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=times, loop=0)
