"""Build the website: python tools/build_site.py <folder made by build_site_data.py> <output folder>

Every city gets a page of its own with its name, figures and preview picture already in the HTML,
so search engines and link previews can read it without running the script.
"""
import collections, html, json, pathlib, shutil, string, sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from city_growth import places
from city_growth.poster import FONT, SIZES, STYLES, colours, font

SITE = "https://abdelaalimouid.github.io/city-growth/"
REPOSITORY = "https://github.com/abdelaalimouid/city-growth"
HOME = "chengdu"


def add_other_names(cities):
    """Other spellings people may type, such as Marrakech or 東京."""
    known = collections.defaultdict(list)
    for place, others in places._rows():
        known[place.ascii_name].append((place, others))
    for city in cities:
        names = [name for place, others in known[city.pop("list_name")]
                 if abs(place.lat - city["lat"]) < 0.3 and abs(place.lon - city["lon"]) < 0.3
                 for name in (place.name, place.ascii_name, *others.split("|"))]
        city["also"] = sorted({places.normalise(n): n for n in names if n}.values())


def preview(city, source, target):
    """The 1200 x 630 picture shown when somebody shares a link."""
    style = STYLES["night"]
    values = np.asarray(Image.open(source)).astype(int) // 4
    table = colours(style)
    years = np.where(values % 32 > 0, values % 32 + 1984, values // 32)
    sheet = Image.new("RGB", (1200, 630), style["page"])
    mask = Image.new("L", (2280, 2280))
    ImageDraw.Draw(mask).ellipse((0, 0, 2279, 2279), fill=255)
    sheet.paste(Image.fromarray(table[years]).resize((570, 570), Image.LANCZOS), (30, 30), mask.resize((570, 570), Image.LANCZOS))
    pen, size = ImageDraw.Draw(sheet), 92
    while pen.textlength(city["name"], font(size, 700)) > 520 and size > 30:
        size -= 2
    pen.text((640, 290), city["name"], style["ink"], font(size, 700), anchor="ls")
    pen.text((642, 340), "1985 to 2015, year by year", style["quiet"], font(32, 450), anchor="ls")
    pen.rectangle((642, 380, 712, 398), fill=style["old"])
    for i in range(30):
        pen.rectangle((718 + i * 14.4, 380, 718 + (i + 1) * 14.4, 398), fill=tuple(table[1986 + i].tolist()))
    pen.text((642, 590), "Data: WSF Evolution, DLR, CC BY 4.0", style["quiet"], font(20, 450), anchor="ls")
    sheet.save(target, quality=82, optimize=True, progressive=True)


def side(value, plus, minus):
    return f"{abs(value):.2f}° {minus if value < 0 else plus}"


def row(city, rank, root):
    return (f'      <li value="{rank}"><a href="{root}{city["slug"]}/">{html.escape(city["name"])} '
            f'<span>{html.escape(city["country"])}</span></a> {city["after"]:.0%}</li>')


def main(data, out):
    data, out = pathlib.Path(data), pathlib.Path(out)
    cities = sorted((json.loads(f.read_text(encoding="utf8")) for f in data.glob("*.json")), key=lambda c: -c["population"])
    add_other_names(cities)
    fair = sorted((c for c in cities if not c["fault"] and c["old"] == 1985), key=lambda c: -c["after"])
    rank = {c["slug"]: i for i, c in enumerate(fair, 1)}

    (out / "maps").mkdir(parents=True, exist_ok=True)
    (out / "previews").mkdir(exist_ok=True)
    for name in ("app.js", "style.css", "icon.svg"):
        shutil.copy(ROOT / "site" / name, out)
    shutil.copy(FONT, out)
    shutil.copy(FONT.with_name("Figtree-OFL.txt"), out)
    (out / ".nojekyll").touch()
    (out / "cities.json").write_text(json.dumps(cities, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    with ProcessPoolExecutor(6) as pool:
        jobs = []
        for city in cities:
            shutil.copy(data / f"{city['slug']}.png", out / "maps")
            jobs.append(pool.submit(preview, city, data / f"{city['slug']}.png", out / "previews" / f"{city['slug']}.jpg"))
        for job in jobs:
            job.result()

    template = string.Template((ROOT / "site" / "index.html").read_text(encoding="utf8"))
    style = STYLES["night"]
    shared = dict(
        vars="; ".join(f"--{k}:{style[k]}" for k in ("page", "disc", "water", "old", "ink", "quiet")) + f"; --mark:{style['ramp'][2]}; --scheme:dark",
        styles=json.dumps(STYLES), sizes=json.dumps(SIZES), repository=REPOSITORY, count=len(cities))

    def write(path, city, root, **more):
        safe = {k: html.escape(str(v)) for k, v in dict(
            name=city["name"], note=city["note"], old=city["old"], example=city["name"],
            where=f"{'' if city['country'] == city['name'] else city['country'] + ', '}{side(city['lat'], 'N', 'S')}, {side(city['lon'], 'E', 'W')}",
            alt=f"Map of {city['name']}, coloured by the year each part was first built up. {city['note']}",
            image=f"{SITE}previews/{city['slug']}.jpg", **{k: more.pop(k) for k in ("title", "description", "heading", "url")}).items()}
        embedded = json.dumps(city, ensure_ascii=False).replace("<", "\\u003c")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(template.substitute(shared, root=root, city=embedded, **safe, **more), encoding="utf8")

    left_out = len(cities) - len(fair)
    home = next(c for c in cities if c["slug"] == HOME)
    write(out / "index.html", home, "./", url=SITE,
          title="How much of your city is newer than you? City growth maps, 1985 to 2015",
          heading="How much of your city is newer than you?",
          description=f"Type a city and the year you were born, and watch it grow from satellite data. {len(cities)} cities, free posters and videos to save.",
          ranking_title="Which cities grew the most", ranking_start=1,
          ranking_text=f"The share of today's built-up area, inside the circle on each map, that was first built up after 1985. "
                       f"Cities whose early satellite images are missing or faulty are left out ({left_out}).",
          ranking="\n".join(row(c, rank[c["slug"]], "./") for c in fair), ranking_after="")
    for city in cities:
        name, place = city["name"], rank.get(city["slug"])
        if place:
            first = max(1, min(place - 5, len(fair) - 11))
            near = fair[first - 1:first + 11]
            text = f"{html.escape(name)} is number {place} of {len(fair)} cities by the share of its built-up area that was first built up after 1985."
        else:
            first, near = 1, fair[:12]
            text = f"{html.escape(name)} is not in this list, because its early satellite images are missing or faulty. These cities grew the most."
        write(out / city["slug"] / "index.html", city, "../", url=f"{SITE}{city['slug']}/",
              title=f"How {name} grew, 1985 to 2015: animated map and poster", heading=f"How {name} grew from 1985 to 2015",
              description=f"Watch {name}, {city['country']} spread year by year on an animated satellite map. {city['note']} Save it as a poster or video.",
              ranking_title=f"How {html.escape(name)} compares", ranking_start=first, ranking_text=text,
              ranking="\n".join(row(c, rank[c["slug"]], "../") for c in near), ranking_after='<p><a href="../#ranking">See all cities</a></p>')
    (out / "404.html").write_text(
        f'<!doctype html><html lang="en" style="{shared["vars"]}"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        f'<title>This city is not here</title><link rel="stylesheet" href="{SITE}style.css"><body><main class="ranking"><h2>This city is not here</h2>'
        f'<p>The address may be spelled another way. <a href="{SITE}">Search all {len(cities)} cities</a>.</p></main></body></html>\n', encoding="utf8")
    pages = [SITE] + [f"{SITE}{c['slug']}/" for c in cities]
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"<url><loc>{p}</loc></url>\n" for p in pages) + "</urlset>\n")
    print(len(cities), "cities,", len(fair), "ranked")


if __name__ == "__main__":
    main(*sys.argv[1:3])
