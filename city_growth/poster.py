"""Draw the poster."""
import functools, pathlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = pathlib.Path(__file__).parent / "data" / "Figtree.ttf"
WIDTH, HEIGHT, MARGIN = 2400, 3200, 160
DISC = WIDTH - 2 * MARGIN
SAMPLES = DISC * 2  # the map is sampled at twice its printed size, then reduced

# "old" is everything built by 1985. The ramp runs from 1986 to 2015 and only ever gets
# lighter (night) or darker (paper), so the order of the years survives in black and white.
STYLES = {
    "night": dict(page="#0e1113", disc="#171c1f", old="#565c62", ink="#f3efe6", quiet="#98a0a3",
                  ramp=["#7d2a1c", "#c4472a", "#ee8a3c", "#ffd27a", "#fff3cf"]),
    "paper": dict(page="#f3ede0", disc="#e9e1d0", old="#c3b08d", ink="#2a2320", quiet="#77695a",
                  ramp=["#d79a4b", "#c8642f", "#9c3526", "#5f1f2b", "#2a1526"]),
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
    table[0], table[1:1986] = rgb(style["disc"]), rgb(style["old"])
    stops = np.array([rgb(c) for c in style["ramp"]])
    for channel in range(3):
        table[1986:, channel] = np.interp(np.linspace(0, 1, 30), np.linspace(0, 1, len(stops)), stops[:, channel])
    return table.astype("uint8")


def draw(years, inside, title, subtitle, growth, radius_km, style_name):
    style = STYLES[style_name]
    table = colours(style)
    ink, quiet = style["ink"], style["quiet"]

    pixels = table[years]
    pixels[~inside] = Image.new("RGB", (1, 1), style["page"]).getpixel((0, 0))
    poster = Image.new("RGB", (WIDTH, HEIGHT), style["page"])
    poster.paste(Image.fromarray(pixels).resize((DISC, DISC), Image.LANCZOS), (MARGIN, MARGIN))
    pen = ImageDraw.Draw(poster)

    size = 218
    while pen.textlength(title, font(size, 700)) > DISC and size > 60:
        size -= 2
    pen.text((MARGIN - 4, 2555), title, ink, font(size, 700), anchor="ls")
    pen.text((MARGIN, 2684), subtitle, quiet, font(55, 450), anchor="ls")

    # Legend: one block for everything older than the record, then one cell per year.
    top, bottom, start = 2790, 2846, MARGIN + 320
    cell = (DISC - 320) / 30
    pen.rectangle((MARGIN, top, MARGIN + 300, bottom), fill=style["old"])
    for i, year in enumerate(range(1986, 2016)):
        blank = year <= growth.old_until
        pen.rectangle((start + i * cell, top, start + (i + 1) * cell, bottom),
                      fill=style["disc"] if blank else tuple(table[year].tolist()))
    label = font(47, 450)
    pen.text((MARGIN, 2913), f"by {growth.old_until}", ink, label, anchor="ls")
    for year, x, anchor in ((1986, start, "ls"), (1995, start + 9.5 * cell, "ms"),
                            (2005, start + 19.5 * cell, "ms"), (2015, start + DISC - 320, "rs")):
        pen.text((x, 2913), str(year), quiet if year <= growth.old_until else ink, label, anchor=anchor)

    pen.text((MARGIN, 3028), growth.headline(), ink, font(55, 450), anchor="ls")
    credit = f"Circle {2 * radius_km:g} km across. Data: World Settlement Footprint Evolution, DLR, CC BY 4.0."
    pen.text((MARGIN, 3106), credit, quiet, font(37, 450), anchor="ls")
    return poster
