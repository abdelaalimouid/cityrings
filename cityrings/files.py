"""Files for other programs: a drawing in layers (SVG) and the yearly figures (CSV)."""
import base64, csv, math
from xml.sax.saxutils import escape

from . import poster
from .growth import FIRST, LAST


def _path(points, closed=False):
    points = [(round(x, 1), round(y, 1)) for x, y in points.tolist()]
    return "M" + "L".join(f"{x:g} {y:g}" for x, y in points) + ("z" if closed else "")


def write_svg(path, scene, title, subtitle, growth, radius_km, style, mark=None):
    """The poster as lines, with one layer for the water, one for the oldest streets and one for every five years after them."""
    sheet, old, table = scene.sheet, growth.old_until, poster.colours(style, growth.old_until)
    ends = [old] + [year for year in range(1990, LAST + 1, 5) if year > old]
    layers = [("streets-after-2015-or-rural", [0], style["rural"]), (f"streets-by-{old}", range(1, old - 1983), style["old"])]
    for before, end in zip(ends, ends[1:]):
        layers.append((f"streets-{before + 1}-{end}", range(before - 1983, end - 1983), "#%02x%02x%02x" % tuple(table[(before + 1 + end) // 2 - 1984])))
    font = base64.b64encode(poster.FONT.read_bytes()).decode()
    with open(path, "w", encoding="utf8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {sheet.width:g} {sheet.height:g}" width="{sheet.size[0] / 300 * 25.4:.1f}mm" '
                f'height="{sheet.size[1] / 300 * 25.4:.1f}mm">\n<title>{escape(title)}</title>\n<defs><style>@font-face{{font-family:Figtree;'
                f'font-weight:300 900;src:url(data:font/ttf;base64,{font})}}</style>\n'
                + ('<linearGradient id="fade">' if sheet.wide else '<linearGradient id="fade" x2="0" y2="1">')
                + "".join(f'<stop offset="{part:g}" stop-color="{style["page"]}" stop-opacity="{1 - solid if sheet.wide else solid:g}"/>'
                          for part, solid in ((0, 0), (0.3, 0.2), (0.7, 0.77), (1, 0.97))) + "</linearGradient></defs>\n"
                f'<rect id="page" width="100%" height="100%" fill="{style["page"]}"/>\n')
        for name, shapes in (("park", scene.parks), ("water", scene.water)):  # one path each, in which islands stay empty
            f.write(f'<path id="{name}" fill="{style[name]}" d="{"".join(_path(shape, True) for shape in shapes)}"/>\n')
        f.write(f'<g id="rivers" fill="none" stroke="{style["water"]}" stroke-width="9">\n' + "".join(f'<path d="{_path(r)}"/>\n' for r in scene.rivers) + "</g>\n")
        for name, codes, colour in layers:
            f.write(f'<g id="{name}" fill="none" stroke="{colour}" stroke-linecap="round" stroke-linejoin="round">\n')
            walls = "".join(_path(shape, True) for code, shape in scene.buildings if code in codes)
            if walls:
                f.write(f'<path fill="{colour}" stroke="none" opacity="0.72" d="{walls}"/>\n')
            for kind in range(5, -1, -1):
                lines = "".join(_path(points) for k, code, points in scene.streets if k == kind and code in codes)
                if lines:
                    f.write(f'<path stroke-width="{scene.widths[kind]:.1f}" d="{lines}"/>\n')
            f.write("</g>\n")
        start = 1990 + sheet.down
        fade = ('<rect width="1050" height="2400" fill="{0}"/><rect x="1050" width="1100" height="2400" fill="url(#fade)"/>' if sheet.wide else
                f'<rect y="{start:g}" width="2400" height="430" fill="url(#fade)"/><rect y="{start + 430:g}" width="2400" height="{sheet.height - start - 430:g}" fill="{{0}}" opacity="0.97"/>')
        f.write(f'<g id="space-for-words">{fade.format(style["page"])}</g>\n')
        if mark:
            f.write(f'<circle id="mark" cx="{mark[0]:.0f}" cy="{mark[1]:.0f}" r="30" fill="none" stroke="{style["ink"]}" stroke-width="12"/>\n')
        f.write('<g id="words" font-family="Figtree, sans-serif" shape-rendering="crispEdges" style="white-space:pre">\n')
        for kind, *item in sheet.words_and_boxes(style, growth, title, subtitle, radius_km):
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
