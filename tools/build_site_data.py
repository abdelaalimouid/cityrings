"""Prepare the city files for the website.

    python tools/build_site_data.py <folder> 300000        every city with at least so many people
    python tools/build_site_data.py <folder> "Ifrane"      one more place
    python tools/build_site_data.py <folder> --request     the place asked for in the variable REQUEST, which holds
                                                           the text of an issue made with .github/ISSUE_TEMPLATE/city.yml

Each city becomes a small grey picture of 8 * (years after 1984, or 0 if never built up) and a file
with its figures. The browser adds the streets itself. It can be stopped and started again: finished
cities are skipped.
"""
import collections, io, itertools, json, os, pathlib, sys, zipfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from cityrings import places
from cityrings.growth import Growth, fitting_radius
from cityrings.tiles import download, existing_tiles, fetch, km_per_degree, read_circle, tiles_for

WORKERS = 2  # each needs up to 1 GB of memory
SIZE, REACH, WIDEST, APART = 1200, 1.95, 12, 20  # REACH as in site/app.js; APART: km between two centres
CENTRES = {"Dubai": (25.17, 55.24), "Casablanca": (33.55, -7.58), "Singapore": (1.33, 103.82),  # better views
           "6th of October City": (29.95, 30.93), "Buenaventura": (3.88, -77.02)}  # the list of names has them far off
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


def choose(people):
    """Cities people ask for first, then capitals, then by size, none too close together."""
    with zipfile.ZipFile(io.BytesIO(fetch("https://download.geonames.org/export/dump/cities15000.zip"))) as z:
        rows = [line.split("\t") for line in z.read("cities15000.txt").decode("utf8").splitlines()]
    capitals = {row[8]: (row[1], float(row[4]), float(row[5])) for row in rows if row[7] == "PPLC"}
    def is_capital(place):  # by position too, because many small towns are called Washington
        name, lat, lon = capitals.get(place.code, ("", 0, 0))
        return place.name == name and places.distance_km(place.lat, place.lon, lat, lon) < 10
    everywhere = [place for place, _ in places._rows()]
    with ProcessPoolExecutor(WORKERS) as pool:
        first = list(pool.map(best_match, WANTED.split(";"), chunksize=4))
    chosen, squares = {}, collections.defaultdict(list)
    for place in first + [p for p in everywhere if is_capital(p)] + [p for p in everywhere if p.population >= people]:
        square = int(place.lat // 0.2), int(place.lon // 0.5)
        near = [p for i in range(-1, 2) for j in range(-3, 4) for p in squares[square[0] + i, square[1] + j]]
        if any(places.distance_km(place.lat, place.lon, p.lat, p.lon) < APART for p in near):
            continue
        squares[square].append(place)
        chosen[slug_of(place, chosen)] = centred(place)
    return chosen


def slug_of(place, taken):
    """The address of its page. Two cities with one name, such as San Jose, get their country or a number."""
    shown = places.normalise(place.name)
    slug = (shown if shown.isascii() else places.normalise(place.ascii_name)).replace(" ", "-")
    country = places.normalise(place.country).replace(" ", "-")
    names = itertools.chain([slug, f"{slug}-{country}"], (f"{slug}-{country}-{i}" for i in itertools.count(2)))
    return next(name for name in names if name not in taken)


def centred(place):
    lat, lon = CENTRES.get(place.name, (place.lat, place.lon))
    return place._replace(lat=lat, lon=lon)


def tiles_of(place):
    north, east = km_per_degree(place.lat)
    dy, dx = WIDEST * REACH / north, WIDEST * REACH * 1.01 / east
    return [t for t, _ in tiles_for(place.lon - dx, place.lat - dy, place.lon + dx, place.lat + dy) if t in existing_tiles()]


def save_map(lat, lon, radius, path):
    """Nothing is smoothed here, because the browser also counts with these years."""
    years, _ = read_circle(lat, lon, radius * REACH, SIZE, lambda *_: None)
    codes = np.where(years > 0, years.astype(int) - 1984, 0).astype("uint8")
    Image.fromarray(codes * 8).convert("RGB").save(path, lossless=True, quality=100, method=5)


def make(slug, place, folder):
    quiet = lambda *_: None
    around = read_circle(place.lat, place.lon, WIDEST, 1000, quiet)
    radius = fitting_radius(around[0], WIDEST)
    growth = Growth(*read_circle(place.lat, place.lon, radius, 4160, quiet), region=Growth(*around))
    if growth.built < 0.03:
        return f"skipped {slug}: almost nothing built up"
    save_map(place.lat, place.lon, radius, folder / f"{slug}.webp")
    (folder / f"{slug}.json").write_text(json.dumps(dict(
        slug=slug, list_name=place.ascii_name, name=place.name, country=place.country, lat=round(place.lat, 4), lon=round(place.lon, 4), radius=radius,
        population=place.population, old=growth.old_until, after=round(growth.after, 4), fault=growth.spike[0] if growth.spike else 0,
        note=growth.headline(radius), shares=[round(float(share), 4) for share in growth.shares]), ensure_ascii=False), encoding="utf8")
    return f"made {slug}"


def requested(text):
    """The answer to the first question of the form."""
    place = text.replace("\r", "").split("\n### ")[0].split("\n", 1)[-1].strip()
    if not any(letter.isalpha() for letter in place) or "\n" in place or len(place) > 80:
        sys.exit("This request does not name a city.")
    return place


if __name__ == "__main__":
    folder, wanted = pathlib.Path(sys.argv[1]), sys.argv[2]
    if wanted == "--request":
        wanted = requested(os.environ["REQUEST"])
    folder.mkdir(parents=True, exist_ok=True)
    made = {f.stem for f in folder.glob("*.json")}
    if wanted.isdigit():
        todo = {slug: place for slug, place in choose(int(wanted)).items() if slug not in made}
    else:
        place = best_match(wanted)
        todo = {slug_of(place, made): centred(place)}
    print(len(made), "cities are ready,", len(todo), "to make", flush=True)
    with ProcessPoolExecutor(WORKERS) as makers:
        jobs = []
        for slug, place in todo.items():
            for tile in tiles_of(place):  # one at a time: the server limits how fast we may ask
                download(tile, lambda *_: None)
            jobs.append(makers.submit(make, slug, place, folder))
        for job in jobs:
            print(job.result(), flush=True)
