"""Draw the poster: every street, and close up every building, coloured by the year its area was first built up."""
import functools, pathlib

import numpy as np
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont

from .streets import BUILDING, PARK, WATER, WATERWAY, WIDTHS

FONT = pathlib.Path(__file__).parent / "data" / "Figtree.ttf"
SIZES = {"poster": (2400, 3200), "a3": (3508, 4961), "square": (2400, 2400), "phone": (1440, 3120), "desktop": (3840, 2160)}

# "rural" is for streets where nothing was built up by 2015, and "old" for what was there by 1985.
# The ramp runs over the years after that and only ever gets lighter or darker, so their order
# survives in black and white.
STYLES = {
    "ember": dict(page="#090c16", water="#13213c", park="#0f1e1b", rural="#26304a", old="#7f95b8", ink="#f6f1e7", quiet="#a3adc2",
                  ramp=["#b0235f", "#e8453c", "#ff8a3d", "#ffc759", "#fff3c4"]),
    "paper": dict(page="#f6f1e7", water="#c9dde3", park="#e0e5cb", rural="#d9d0c0", old="#9aa3a8", ink="#2a1a2e", quiet="#6f6268",
                  ramp=["#f2a541", "#e4572e", "#b3243f", "#6a1b4d", "#2b1036"]),
    "noir": dict(page="#000000", water="#16181b", park="#0c0d0e", rural="#26282b", old="#5f646b", ink="#ffffff", quiet="#a0a4aa",
                 ramp=["#7b8087", "#a3a7ad", "#c8cbcf", "#e6e8ea", "#ffffff"]),
    "blueprint": dict(page="#0a2344", water="#061730", park="#0e2f55", rural="#1c3d66", old="#5f86b5", ink="#f2f8ff", quiet="#a5c0e0",
                      ramp=["#4fa3d9", "#74c0e3", "#9fd9ea", "#cdeef2", "#ffffff"]),
    "aurora": dict(page="#070b18", water="#0c2238", park="#0b2023", rural="#212b45", old="#6d6f9c", ink="#effaf4", quiet="#9fb0bd",
                   ramp=["#7a3fd1", "#3f7be0", "#1fb5b0", "#6fe08c", "#f0ffa6"]),
    "terracotta": dict(page="#f4e3d3", water="#b9d0cf", park="#dfdcba", rural="#dcc6b2", old="#a89a8e", ink="#4a1f12", quiet="#7f5c4c",
                       ramp=["#e59a5c", "#cf6a3a", "#a94326", "#7a2a1c", "#431510"]),
    "forest": dict(page="#0c1a15", water="#12303a", park="#122c20", rural="#21362d", old="#6f8f80", ink="#f3f6e8", quiet="#a2b8aa",
                   ramp=["#2f8f5b", "#63b04f", "#a8c94a", "#e3dc6a", "#fff8cf"]),
    "candy": dict(page="#fff5f8", water="#cfe4f7", park="#e3f0dd", rural="#ecd9e1", old="#a9a7bd", ink="#33134a", quiet="#75608a",
                  ramp=["#ff9ab5", "#f0568f", "#b938a6", "#6c2f9f", "#2b1a6b"]),
}


def use_font(path):
    """Write with another font from now on."""
    global FONT
    FONT = pathlib.Path(path)
    font.cache_clear()


@functools.cache
def font(size, weight):
    face = ImageFont.truetype(str(FONT), size)
    try:
        face.set_variation_by_axes([weight])
    except OSError:  # a font with a single weight
        pass
    return face


def can_draw(text):
    """Whether the font has every letter. A missing one comes out as the same empty box."""
    box = bytes(font(40, 700).getmask("\U0010ffff"))
    return all(c.isspace() or bytes(font(40, 700).getmask(c)) != box for c in text)


def own_style(page, *ramp):
    """A style from a background and two or more colours for the years, oldest first."""
    rgb = [np.array(ImageColor.getrgb(c)[:3]) for c in (page, *ramp)]
    mix = lambda other, part: "#%02x%02x%02x" % tuple(np.round(rgb[0] + (np.array(ImageColor.getrgb(other)) - rgb[0]) * part).astype(int))
    ink = "#f5f5f5" if is_dark(page) else "#161616"
    return dict(page=mix(page, 0), water=mix("#2b7fb0", 0.3), park=mix("#3f9a55", 0.14), rural=mix(ink, 0.16), old=mix(ink, 0.45), ink=ink,
                quiet=mix(ink, 0.68), ramp=["#%02x%02x%02x" % tuple(c) for c in rgb[1:]])


def is_dark(colour):
    return np.array(ImageColor.getrgb(colour)) @ [0.299, 0.587, 0.114] < 128


def colours(style, old_until=1985):
    """Colour for each of 0 (not built up by 2015), 1 (1985) to 31 (2015)."""
    table = np.array([ImageColor.getrgb(style["rural"])] + [ImageColor.getrgb(style["old"])] * 31, float)
    stops, new = np.array([ImageColor.getrgb(c) for c in style["ramp"]], float), 2015 - old_until
    for channel in range(3):
        table[32 - new:, channel] = np.interp(np.linspace(0, 1, new), np.linspace(0, 1, len(stops)), stops[:, channel])
    return table.astype("uint8")


class Sheet:
    """Where things go. All positions are in units: 2400 of them fit in the width, or in the height of a wide sheet."""

    def __init__(self, size):
        self.size, self.wide = size, size[0] > 1.2 * size[1]
        self.unit = size[1 if self.wide else 0] / 2400
        self.width, self.height = (side / self.unit for side in size)
        if self.wide:  # the words stand on the left
            self.centre, self.span, self.down = ((self.width + 1300) / 2, 1200), 1420, -930
        else:  # the words stand at the foot, higher up on a phone to stay clear of its buttons
            spare = self.height - 3200
            self.centre, self.span, self.down = (1200, 1270 + spare / 2), 2080, spare * (0.75 if spare > 1000 else 1)

    def reach(self):
        """How far the map goes left, up, right and down from its centre, as a part of its radius."""
        x, y = self.centre
        return x / 1200, y / 1200, (self.width - x) / 1200, (self.height - y) / 1200

    def veil(self, size):
        """How much of the page colour lies over the map, so that the words can be read: 0 to 255."""
        ease = lambda t: (lambda t: t * t * (3 - 2 * t))(np.clip(t, 0, 1))
        if self.wide:
            part = ease((2150 - np.linspace(0, self.width, size[0])) / 1100)[None, :]
        else:
            part = ease((np.linspace(0, self.height, size[1]) - 1990 - self.down) / 430)[:, None]
        return Image.fromarray((part * 0.97 * 255).astype("uint8")).resize(size)

    def words_and_boxes(self, style, growth, title, subtitle, radius_km, until=2015):
        """The words and the skyline: ("text", x, y, words, size, weight, colour, anchor) and ("box", x0, y0, x1, y1, colour)."""
        left, span, y = 160, self.span, lambda value: value + self.down
        ink, quiet, old = style["ink"], style["quiet"], growth.old_until

        def text(x, height, words, size, weight, colour, anchor="ls"):
            widest = span if anchor == "ls" else 1e9
            size = min(size, widest / font(100, weight).getlength(words) * 100)
            return "text", x, y(height), words, size, weight, colour, anchor

        yield text(left - 6, 2540, title, 250, 800, ink)
        yield text(left, 2664, subtitle, 58, 500, quiet)

        # A skyline with one building for each year, after a block for everything older.
        block, start = span * 0.11, left + span * 0.12
        cell = (left + span - start) / 30
        table, tallest = colours(style, old), max(growth.shares[old - 1984:].max(), 1e-9)
        yield "box", left, y(2866), left + block, y(2900), style["old"]
        for i, year in enumerate(range(1986, 2016)):
            shown = old < year <= until
            top = 2866 - 130 * growth.shares[year - 1985] / tallest if shown else 2866
            yield "box", start + i * cell, y(top), start + (i + 1) * cell, y(2900), "#%02x%02x%02x" % tuple(table[year - 1984]) if shown else style["rural"]
        yield text(left, 2962, f"by {old}", 46, 500, quiet)
        for year, x, anchor in ((1986, start, "ls"), (1995, start + 9.5 * cell, "ms"), (2005, start + 19.5 * cell, "ms"), (2015, left + span, "rs")):
            if year > old:
                yield text(x, 2962, str(year), 46, 500, quiet, anchor)

        yield text(left, 3050, growth.headline(radius_km), 56, 600, ink)
        credit = ["Streets: © OpenMapTiles © OpenStreetMap contributors.", "Years: WSF Evolution, DLR, CC BY 4.0."]
        for i, line in enumerate([" ".join(credit)] if span > 2000 else credit):
            yield text(left, 3118 + 48 * i, line, 34, 450, quiet)


def area(points):
    """Of a closed shape. Holes, such as islands, have a negative one."""
    x, y = points[:, 0], points[:, 1]
    return (x[:-1] @ y[1:] - x[1:] @ y[:-1]) / 2


class Scene:
    """Everything that is drawn, ready in units: water, parks, buildings, and streets cut where their year changes."""

    def __init__(self, sheet, radius_km, streets, years):
        """years is a square grid of years around the centre that reaches as far as the sheet does."""
        self.sheet, scale = sheet, 1200 / radius_km
        span = max(sheet.reach()) * radius_km  # km from the centre to the edge of the grid
        code = np.where(years > 0, years.astype(int) - 1984, 0).astype("uint8")
        # Single pixels differ from their neighbours, so a street takes the most common year around it.
        near = self._calm(code, 5)
        wide = np.repeat(np.repeat(self._calm(code[::2, ::2], 7), 2, 0), 2, 1)[:len(code), :len(code)]
        self.ground, self.span = near, span * scale
        self.water, self.rivers, self.parks, self.buildings, self.streets = [], [], [], [], []
        line_scale = (12 / radius_km) ** 0.5
        self.widths = [width * line_scale for width in WIDTHS]
        for kind, lines in streets:
            for line in lines:
                points = line * scale + sheet.centre
                if (points.max(0) < 0).any() or points[:, 0].min() > sheet.width or points[:, 1].min() > sheet.height:
                    continue
                if kind in (WATER, WATERWAY, PARK):
                    {WATER: self.water, WATERWAY: self.rivers, PARK: self.parks}[kind].append(points)
                    continue
                if kind == BUILDING:
                    if area(points) > 0:
                        across, down = (((line.min(0) + line.max(0)) / 2 / span + 1) / 2 * len(near)).astype(int).clip(0, len(near) - 1)
                        self.buildings.append((int(near[down, across]), points))
                    continue
                grid = near if kind > 2 else wide  # main roads get one colour for longer
                middle = (((line[1:] + line[:-1]) / 2 / span + 1) / 2 * len(grid)).astype(int).clip(0, len(grid) - 1)
                code = grid[middle[:, 1], middle[:, 0]]
                cuts = np.flatnonzero(np.diff(code)) + 1
                for start, end in zip([0, *cuts], [*cuts, len(code)]):
                    self.streets.append((kind, int(code[start]), points[start:end + 1]))
        self.streets.sort(key=lambda street: -street[0])  # main roads last, on top
        for shapes in (self.water, self.parks):
            shapes.sort(key=lambda points: -abs(area(points)))  # an island comes after its sea, and its lake after that

    @staticmethod
    def _calm(code, size):
        mode = Image.fromarray(code).filter(ImageFilter.ModeFilter(size))
        calm = np.asarray(mode)
        return np.where(calm > 0, calm, np.asarray(mode.filter(ImageFilter.MaxFilter(size))))


def _finish(canvas, sheet, style, size, veil):
    """Reduce to the printed size, let the streets glow on a dark page, and clear the space for the words."""
    picture = canvas.resize(size, Image.LANCZOS)
    if is_dark(style["page"]):
        glow = picture.filter(ImageFilter.GaussianBlur(14 * sheet.unit)).point(lambda v: v * 0.55)
        picture = ImageChops.screen(picture, glow)
    return Image.composite(Image.new("RGB", size, style["page"]), picture, veil)


def _write(picture, sheet, items):
    pen, unit = ImageDraw.Draw(picture), sheet.unit
    for kind, *item in items:
        if kind == "box":
            x0, y0, x1, y1, colour = item
            pen.rectangle([round(x0 * unit), round(y0 * unit), round(x1 * unit) - 1, round(y1 * unit) - 1], fill=colour)
        else:
            x, y, words, points, weight, colour, anchor = item
            pen.text((x * unit, y * unit), words, colour, font(max(1, round(points * unit)), weight), anchor=anchor)


def draw(scene, title, subtitle, growth, radius_km, style, mark=None, animated=False, land=43):
    """The poster as a picture, or as a list of pictures, one for each year.

    mark is a place on the map, in units. land is how strongly built-up land is tinted, 0 to 255.
    Streets are drawn at twice the size and reduced.
    """
    sheet, size = scene.sheet, scene.sheet.size
    unit, big = sheet.unit * 2, tuple(side * 2 for side in size)
    table = [tuple(c) for c in colours(style, growth.old_until).tolist()]
    place = lambda points: [tuple(p) for p in (points * unit).tolist()]

    canvas = Image.new("RGB", big, style["page"])
    pen = ImageDraw.Draw(canvas)
    for shapes, colour in ((scene.parks, style["park"]), (scene.water, style["water"])):
        mask = Image.new("L", big)
        cut = ImageDraw.Draw(mask)
        for shape in shapes:
            cut.polygon(place(shape), fill=255 if area(shape) > 0 else 0)
        canvas.paste(colour, (0, 0, *big), mask)
    dry = ImageChops.invert(mask)
    for line in scene.rivers:
        pen.line(place(line), fill=style["water"], width=max(1, round(9 * unit)))

    def stroke(pen, street, code):
        kind, _, points = street
        width = max(1, round(scene.widths[kind] * unit))
        pen.line(place(points), fill=table[code], width=width, joint="curve" if width > 4 else None)

    def tint(canvas, codes):
        """Built-up land, faintly in the colour of its year."""
        half = round(scene.span * unit)
        x, y = (round(c * unit) for c in sheet.centre)
        cells, ground = len(scene.ground), Image.fromarray(scene.ground)
        left, right = ((edge - x + half) / (2 * half) * cells for edge in (0, big[0]))
        strength = np.zeros(32, "uint8")
        strength[list(codes)] = land
        paint = np.array(table, "uint8")
        for top in range(0, big[1], 256):  # in strips, because whole copies of a large picture fill the memory
            bottom = min(top + 256, big[1])
            box = left, (top - y + half) / (2 * half) * cells, right, (bottom - y + half) / (2 * half) * cells
            code = np.asarray(ground.resize((big[0], bottom - top), Image.NEAREST, box=box))
            shore = dry.crop((0, top, big[0], bottom))  # the squares of the satellite data reach into the water
            canvas.paste(Image.fromarray(paint[code]), (0, top), ImageChops.multiply(Image.fromarray(strength[code]), shore))

    walls = [tuple(c) for c in (np.array(table) * 0.72 + np.array(ImageColor.getrgb(style["page"])) * 0.28).astype(int).tolist()]

    def build(pen, codes):
        """Buildings, a little closer to the page than the streets, so that both can be told apart."""
        for code, shape in scene.buildings:
            if code in codes:
                pen.polygon(place(shape), fill=walls[code])

    veil = sheet.veil(size)
    words = lambda until: sheet.words_and_boxes(style, growth, title, subtitle, radius_km, until)

    def ring(picture):
        if mark:
            pen, (x, y) = ImageDraw.Draw(picture), (v * sheet.unit for v in mark)
            for radius, width, colour in ((40, 22, style["page"]), (36, 12, style["ink"])):
                r = radius * sheet.unit
                pen.ellipse([x - r, y - r, x + r, y + r], outline=colour, width=max(1, round(width * sheet.unit)))

    if not animated:
        tint(canvas, range(1, 32))
        build(pen, range(32))
        for street in scene.streets:
            stroke(pen, street, street[1])
        picture = _finish(canvas, sheet, style, size, veil)
        _write(picture, sheet, words(2015))
        ring(picture)
        return picture

    frames, old = [], growth.old_until - 1984
    build(pen, [0])
    for street in scene.streets:  # streets that are still to come are faint
        stroke(pen, street, 0)
    for code in range(old, 32):
        now = range(1, old + 1) if code == old else [code]
        tint(canvas, now)
        build(pen, now)
        for street in scene.streets:
            if street[1] in now:
                stroke(pen, street, street[1])
        picture = _finish(canvas, sheet, style, size, veil)
        _write(picture, sheet, words(code + 1984))
        edge = 160 * sheet.unit
        ImageDraw.Draw(picture).text((edge, edge), str(code + 1984), style["ink"], font(round(170 * sheet.unit), 800), anchor="lt",
                                     stroke_width=round(14 * sheet.unit), stroke_fill=style["page"])
        ring(picture)
        frames.append(picture)
    return frames


def save_film(path, frames):
    palette = frames[-1].quantize(200)
    frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=[1000] + [130] * (len(frames) - 2) + [3000], loop=0)
