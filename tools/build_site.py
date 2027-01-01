"""Build the website: python tools/build_site.py <folder made by build_site_data.py> <output folder>

Every city gets a page of its own with its name, figures and preview picture already in the HTML,
so search engines and link previews can read it without running the script. Previews that exist are
kept: delete the folder "previews" after a change to their design.
"""
import collections, html, json, pathlib, shutil, string, sys, types
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from cityrings import places
from cityrings.poster import FONT, SIZES, STYLES, Scene, Sheet, colours, draw, font
from cityrings.streets import read_streets

SITE = "https://abdelaalimouid.github.io/cityrings/"
REPOSITORY = "https://github.com/abdelaalimouid/cityrings"
HOME = "chengdu"
WORKERS = 2  # each needs up to 1 GB of memory
FEATURED = {"chengdu", "dubai", "casablanca", "las-vegas", "istanbul", "singapore", "paris", "new-york", "london", "bengaluru", "shanghai", "marrakech"}
REACH = 1.95  # of the maps, in radii: as in build_site_data.py


def commas(*parts):
    return ", ".join(part for part in dict.fromkeys(parts) if part)


def add_other_names(cities):
    """Other spellings people may type, such as Marrakech or 東京, and the region of cities that share their name."""
    known = collections.defaultdict(list)
    for place, others in places._rows():
        known[place.ascii_name].append((place, others))
    for city in cities:
        here = [(place, others) for name in (city.pop("list_name"), city["country"]) for place, others in known.get(name, [])
                if abs(place.lat - city["lat"]) < 0.3 and abs(place.lon - city["lon"]) < 0.3]
        names = [name for place, others in here for name in (place.name, place.ascii_name, *others.split("|"))]
        city["also"] = sorted({places.normalise(n): n for n in names if n}.values())
        city["area"] = city["country"]
        if here and sum((c["name"], c["country"]) == (city["name"], city["country"]) for c in cities) > 1:
            city["area"] = commas(here[0][0].region, city["country"])


class Card(Sheet):
    """A poster in the shape of a link preview, with fewer and larger words."""

    def words_and_boxes(self, style, growth, title, subtitle, radius_km, until=2015):
        left, span, table, start = 190, 2100, colours(style, growth.old_until), 190 + 250
        size = min(440, span / font(100, 800).getlength(title) * 100)
        yield "text", left - 10, 1180, title, size, 800, style["ink"], "ls"
        yield "text", left, 1350, subtitle, 118, 500, style["quiet"], "ls"
        yield "box", left, 1690, left + 230, 1760, style["old"]
        for i in range(30):
            share = growth.shares[i + 1] / max(growth.shares[growth.old_until - 1984:].max(), 1e-9) if i + 1986 > growth.old_until else 0
            yield "box", start + i * 62, 1690 - 190 * share, start + (i + 1) * 62, 1760, "#%02x%02x%02x" % tuple(table[i + 2])
        for i, line in enumerate(self.credits):
            yield "text", left, 2230 - 78 * i, line, 60, 450, style["quiet"], "ls"


def preview(city, source, target):
    """The 1200 x 630 picture shown when somebody shares a link.

    Only a few cities get their streets here: fetching them for every city would be a bulk download,
    which OpenFreeMap does not allow. The others show the built-up land by year.
    """
    style, sheet = STYLES["ember"], Card((1200, 630))
    growth = types.SimpleNamespace(old_until=city["old"], shares=np.array(city["shares"]))
    codes = np.asarray(Image.open(source).convert("L")) // 8  # one layer: the file has three
    edge = round(len(codes) * (max(sheet.reach()) / REACH - 1) / 2)
    years = np.pad(np.where(codes > 0, codes.astype("uint16") + 1984, 0), edge)
    reach = [min(part, 1.65) * city["radius"] for part in sheet.reach()]  # the words hide what is further left
    streets = read_streets(city["lat"], city["lon"], *reach) if city["slug"] in FEATURED else []
    sheet.credits = ["Years: WSF Evolution, DLR, CC BY 4.0"] + ["© OpenMapTiles © OpenStreetMap contributors"] * bool(streets)
    scene = Scene(sheet, city["radius"], streets, years)
    draw(scene, city["name"], "1985 to 2015, year by year", growth, city["radius"], style, land=43 if streets else 215).save(
        target, quality=84, optimize=True, progressive=True)


def side(value, plus, minus):
    return f"{abs(value):.2f}° {minus if value < 0 else plus}"


def row(city, rank, root):
    return (f'      <li value="{rank}"><a href="{root}{city["slug"]}/">{html.escape(city["name"])} '
            f'<span>{html.escape(city["area"])}</span></a> {city["after"]:.0%}</li>')


def main(data, out):
    data, out = pathlib.Path(data), pathlib.Path(out)
    cities = sorted((json.loads(f.read_text(encoding="utf8")) for f in data.glob("*.json")), key=lambda c: -c["population"])
    add_other_names(cities)
    fair = sorted((c for c in cities if not c["fault"] and c["old"] == 1985), key=lambda c: -c["after"])
    rank = {c["slug"]: i for i, c in enumerate(fair, 1)}

    (out / "maps").mkdir(parents=True, exist_ok=True)
    (out / "previews").mkdir(exist_ok=True)
    for name in ("app.js", "poster.js", "streets.js", "style.css", "icon.svg", "google606af38d34ab6d4d.html"):
        shutil.copy(ROOT / "site" / name, out)
    shutil.copy(FONT, out)
    shutil.copy(FONT.with_name("Figtree-OFL.txt"), out)
    (out / ".nojekyll").touch()
    light = [{k: c[k] for k in ("slug", "name", "country", "area", "also", "lat", "lon", "radius", "population")}
             | (dict(rank=rank[c["slug"]], share=f"{c['after']:.0%}") if c["slug"] in rank else {}) for c in cities]
    (out / "cities.json").write_text(json.dumps(light, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    with ProcessPoolExecutor(WORKERS) as pool:
        jobs = []
        for city in cities:
            source, target = data / f"{city['slug']}.webp", out / "previews" / f"{city['slug']}.jpg"
            if data.resolve() != (out / "maps").resolve():
                shutil.copy(source, out / "maps")
                shutil.copy(source.with_suffix(".json"), out / "maps")
            if not target.exists():
                jobs.append(pool.submit(preview, city, source, target))
        for job in jobs:
            job.result()

    template = string.Template((ROOT / "site" / "index.html").read_text(encoding="utf8"))
    shared = dict(styles=json.dumps(STYLES), sizes=json.dumps(SIZES), repository=REPOSITORY, count=f"{len(cities):,}")

    def write(path, city, root, **more):
        safe = {k: html.escape(str(v)) for k, v in dict(
            name=city["name"], note=city["note"], old=city["old"],
            where=commas(city["country"] * (city["country"] != city["name"]), side(city["lat"], "N", "S"), side(city["lon"], "E", "W")),
            alt=f"Street map of {city['name']}, coloured by the year each area was first built up. {city['note']}",
            image=f"{SITE}previews/{city['slug']}.jpg", **{k: more.pop(k) for k in ("title", "description", "heading", "url")}).items()}
        embedded = json.dumps(city, ensure_ascii=False).replace("<", "\\u003c")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(template.substitute(shared, root=root, city=embedded, **safe, **more), encoding="utf8")

    left_out = len(cities) - len(fair)
    home = next(c for c in cities if c["slug"] == HOME)
    write(out / "index.html", home, "./", url=SITE,
          title="Cityrings: free city map posters that show how your city grew",
          heading="How much of your city is newer than you?",
          description=f"Every street in your city, coloured by the year its area was first built up. {len(cities)} cities, free map posters, wallpapers and videos to save.",
          ranking_title="Which cities grew the most", ranking_start=1,
          ranking_text=f"The share of today's built-up area, within a few kilometres of the centre, that was first built up after 1985. "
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
              title=f"{name} map poster: how the city grew from 1985 to 2015", heading=f"How {name} grew from 1985 to 2015",
              description=f"Watch {commas(name, city['country'])} grow street by street. {city['note']} Save it as a free map poster, wallpaper or video.",
              ranking_title=f"How {html.escape(name)} compares", ranking_start=first, ranking_text=text,
              ranking="\n".join(row(c, rank[c["slug"]], "../") for c in near), ranking_after='<p><a href="../#ranking">See all cities</a></p>')
    (out / "404.html").write_text(
        f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        f'<title>This city is not here</title><link rel="stylesheet" href="{SITE}style.css"><body><main class="ranking"><h2>This city is not here</h2>'
        f'<p>The address may be spelled another way. <a href="{SITE}">Search all {len(cities)} cities</a>.</p></main></body></html>\n', encoding="utf8")
    pages = [SITE] + [f"{SITE}{c['slug']}/" for c in cities]
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"<url><loc>{p}</loc></url>\n" for p in pages) + "</urlset>\n")
    print(len(cities), "cities,", len(fair), "ranked")


if __name__ == "__main__":
    main(*sys.argv[1:3])
