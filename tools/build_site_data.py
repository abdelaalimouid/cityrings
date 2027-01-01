"""Prepare the city files for the website: python tools/build_site_data.py <folder> [number of cities]

Each city becomes a small grey PNG. A pixel holds 4 * (years after 1984, or 0 if never built up,
plus 32 where there is water), so a browser can draw any year in any style without a server.
It can be stopped and started again: finished cities are skipped.
"""
import collections, io, json, pathlib, sys, zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from city_growth import places
from city_growth.growth import Growth, fitting_radius
from city_growth.tiles import download, existing_tiles, fetch, km_per_degree, read_circle, tiles_for
from city_growth.water import read_water

SIZE, WIDEST, PER_COUNTRY = 960, 16, 14
CENTRES = {"Dubai": (25.17, 55.24), "Casablanca": (33.55, -7.58), "Singapore": (1.33, 103.82)}  # better views
WANTED = """Casablanca;Rabat;Marrakech;Fes;Tangier;Agadir;Meknes;Oujda;Tetouan, Morocco;Kenitra;Nador;Chengdu;Dubai;Hanoi;
Las Vegas;Bengaluru;Shenzhen;Austin;Phoenix;Atlanta;Houston;Dallas;Denver;Seattle;San Francisco;Los Angeles;San Diego;
San Jose, California;Portland, Oregon;Chicago;Boston;New York;Miami;Orlando;Charlotte;Nashville;Raleigh;Salt Lake City;
Toronto;Vancouver;Calgary;Montreal;London;Manchester;Birmingham, England;Edinburgh;Dublin;Paris;Lyon;Marseille;Toulouse;
Berlin;Munich;Hamburg;Frankfurt am Main;Amsterdam;Rotterdam;Brussels;Zurich;Geneva;Vienna;Prague;Warsaw;Krakow;Budapest;
Madrid;Barcelona;Valencia, Spain;Seville;Malaga;Lisbon;Porto;Rome;Milan;Naples;Athens;Stockholm;Copenhagen;Oslo;Helsinki;
Istanbul;Ankara;Cairo;Alexandria;Lagos;Abuja;Accra;Nairobi;Addis Ababa;Kigali;Cape Town;Johannesburg;Sydney;Melbourne;
Brisbane;Perth;Auckland;Tokyo;Osaka;Seoul;Busan;Beijing;Shanghai;Guangzhou;Hong Kong;Taipei;Singapore;Kuala Lumpur;
Bangkok;Ho Chi Minh City;Jakarta;Manila;Delhi;Mumbai;Hyderabad, India;Chennai;Pune;Kolkata;Karachi;Lahore;Dhaka;Riyadh;
Doha;Abu Dhabi;Kuwait City;Tehran;Baku;Tbilisi;Tashkent;Mexico City;Guadalajara;Monterrey;Bogota;Medellin;Lima;Santiago;
Buenos Aires;Sao Paulo;Rio de Janeiro;Brasilia;Curitiba"""


def best_match(name):
    return places.search(name.strip())[0]


def choose(limit):
    """Cities people ask for first, then capitals and the largest of each country, none too close together."""
    with zipfile.ZipFile(io.BytesIO(fetch("https://download.geonames.org/export/dump/cities15000.zip"))) as z:
        rows = [line.split("\t") for line in z.read("cities15000.txt").decode("utf8").splitlines()]
    capitals = {(row[1], row[8]) for row in rows if row[7] == "PPLC"}
    everywhere = [place for place, _ in places._rows()]
    with ProcessPoolExecutor(6) as pool:
        first = list(pool.map(best_match, WANTED.split(";"), chunksize=4))
    order = first + [p for p in everywhere if (p.name, p.code) in capitals and p.population > 150_000] + everywhere
    chosen, count = {}, collections.Counter()
    for place in order:
        shown = places.normalise(place.name)
        slug = (shown if shown.isascii() else places.normalise(place.ascii_name)).replace(" ", "-")
        wanted = len(chosen) < len(first)
        if not wanted and count[place.code] >= PER_COUNTRY:
            continue
        if any(places.distance_km(place.lat, place.lon, p.lat, p.lon) < 20 for p in chosen.values()):
            continue
        if slug in chosen:  # two cities with one name, such as San Jose
            slug += "-" + places.normalise(place.country).replace(" ", "-")
        centre = CENTRES.get(place.name, (place.lat, place.lon))
        chosen[slug] = place._replace(lat=centre[0], lon=centre[1])
        count[place.code] += 1
        if len(chosen) >= limit:
            break
    return chosen


def tiles_of(place):
    north, east = km_per_degree(place.lat)
    dy, dx = WIDEST / north, WIDEST * 1.01 / east
    return [t for t, _ in tiles_for(place.lon - dx, place.lat - dy, place.lon + dx, place.lat + dy) if t in existing_tiles()]


def make(slug, place, folder):
    quiet = lambda *_: None
    around = read_circle(place.lat, place.lon, WIDEST, 1000, quiet)
    radius = fitting_radius(around[0], WIDEST)
    years, inside = read_circle(place.lat, place.lon, radius, SIZE, quiet)
    water = read_water(place.lat, place.lon, radius, SIZE, quiet)
    growth = Growth(*read_circle(place.lat, place.lon, radius, 4160, quiet), region=Growth(*around))
    if water is None or growth.built < 0.03:
        return f"skipped {slug}: " + ("no water map" if water is None else "almost nothing built up")
    values = np.where(years > 0, years.astype(int) - 1984, 0) + 32 * water
    values[~inside] = 0
    Image.fromarray((values * 4).astype("uint8")).save(folder / f"{slug}.png", optimize=True)
    (folder / f"{slug}.json").write_text(json.dumps(dict(
        slug=slug, list_name=place.ascii_name, name=place.name, country=place.country, lat=round(place.lat, 4), lon=round(place.lon, 4), radius=radius,
        population=place.population, old=growth.old_until, after=round(growth.after, 4), fault=growth.spike[0] if growth.spike else 0,
        note=growth.headline(), water=bool(water.any()), shares=[round(float(share), 4) for share in growth.shares]), ensure_ascii=False), encoding="utf8")
    return f"made {slug}"


if __name__ == "__main__":
    folder = pathlib.Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    chosen = choose(int(sys.argv[2]) if len(sys.argv) > 2 else 300)
    todo = {slug: p for slug, p in chosen.items() if not (folder / f"{slug}.json").exists()}
    print(len(chosen), "cities,", len(todo), "to make", flush=True)
    with ThreadPoolExecutor(3) as water, ProcessPoolExecutor(4) as makers:
        wet = {slug: water.submit(read_water, p.lat, p.lon, WIDEST, 50, lambda *_: None) for slug, p in todo.items()}
        jobs = []
        for slug, place in todo.items():
            for tile in tiles_of(place):  # one at a time: the server limits how fast we may ask
                download(tile, lambda *_: None)
            wet[slug].result()
            jobs.append(makers.submit(make, slug, place, folder))
        for job in jobs:
            print(job.result(), flush=True)
