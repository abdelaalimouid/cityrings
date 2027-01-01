"""Files for other programs: a drawing in layers (SVG) and the yearly figures (CSV)."""
import base64, csv, math
from xml.sax.saxutils import escape

import numpy as np
from rasterio.features import shapes

from .growth import FIRST, LAST
from .poster import FONT, SIZES, Sheet, colours


def _outline(polygon, step):
    """A polygon of grid lines as a short SVG path."""
    path = ""
    for ring in polygon["coordinates"]:
        points = [(round(x * step), round(y * step)) for x, y in ring]
        path += "M{} {}".format(*points[0])
        for (x0, y0), (x1, y1) in zip(points, points[1:-1]):
            path += f"h{x1 - x0}" if y0 == y1 else f"v{y1 - y0}"
        path += "z"
    return path


def write_svg(path, years, water, inside, title, subtitle, growth, radius_km, style, size=SIZES["poster"], mark=None):
    """The poster with one layer for the water, one for the oldest part and one for every five years after it."""
    sheet, old = Sheet(size), growth.old_until
    every = len(years) // 1040  # two units to a square, about as fine as the data at the usual radius
    years, water, inside = (a[every // 2::every, every // 2::every] for a in (years, water, inside))
    step = 2080 / len(years)
    ends = [old] + [year for year in range(1990, LAST + 1, 5) if year > old]
    layer = np.where(years > 0, 2 + np.searchsorted(ends, years), np.where(water, 1, 0)).astype("int16")
    paths = {}
    for polygon, value in shapes(layer, mask=inside & (layer > 0), connectivity=4):
        paths.setdefault(int(value), []).append(_outline(polygon, step))
    table = colours(style, old)
    names = {1: ("water", style["water"]), 2: (f"built-by-{old}", style["old"])}
    for i, (before, end) in enumerate(zip(ends, ends[1:])):
        names[i + 3] = f"built-{before + 1}-{end}", "#%02x%02x%02x" % tuple(table[(before + 1 + end) // 2])

    width, height = (side / sheet.unit for side in size)
    font = base64.b64encode(FONT.read_bytes()).decode()
    with open(path, "w", encoding="utf8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" width="{size[0] / 300 * 25.4:.1f}mm" '
                f'height="{size[1] / 300 * 25.4:.1f}mm">\n<title>{escape(title)}</title>\n'
                f"<style>@font-face{{font-family:Figtree;font-weight:300 900;src:url(data:font/ttf;base64,{font})}}</style>\n"
                f'<rect id="page" width="100%" height="100%" fill="{style["page"]}"/>\n'
                f'<g id="map" transform="translate({sheet.disc[0]:g} {sheet.disc[1]:g})" fill-rule="evenodd" shape-rendering="crispEdges">\n'
                f'<circle id="land" cx="1040" cy="1040" r="1040" fill="{style["disc"]}"/>\n')
        for value in sorted(paths):
            name, colour = names[value]
            f.write(f'<path id="{name}" fill="{colour}" d="{"".join(paths[value])}"/>\n')
        if mark:
            f.write('<circle id="mark" cx="{:.0f}" cy="{:.0f}" r="28" fill="none" stroke="{}" stroke-width="11" shape-rendering="auto"/>\n'.format(
                *(1040 * (v + 1) for v in mark), style["ink"]))
        f.write('</g>\n<g id="words" font-family="Figtree, sans-serif" shape-rendering="crispEdges" style="white-space:pre">\n')
        for kind, *item in sheet.words_and_boxes(style, growth, title, subtitle, radius_km, water.any()):
            if kind == "box":
                x0, y0, x1, y1, colour = item
                f.write(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="{colour}"/>\n')
            else:
                x, y, words, points, weight, colour, anchor = item
                place = {"l": "start", "m": "middle", "r": "end"}[anchor[0]]
                f.write(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{points:.1f}" font-weight="{weight}" fill="{colour}" '
                        f'text-anchor="{place}">{escape(words)}</text>\n')
        f.write("</g>\n</svg>\n")


def write_csv(path, growth, radius_km):
    """Built-up area for each year, in square kilometres."""
    area = growth.built * math.pi * radius_km ** 2
    with open(path, "w", newline="", encoding="utf8") as f:
        rows = csv.writer(f)
        rows.writerow(["year", "new_km2", "total_km2", "share_of_2015_percent"])
        for i in range(growth.known_from - FIRST, LAST - FIRST + 1):
            total = growth.shares[:i + 1].sum()
            new = "" if i == growth.known_from - FIRST else f"{area * growth.shares[i]:.3f}"
            rows.writerow([FIRST + i, new, f"{area * total:.3f}", f"{100 * total:.2f}"])
