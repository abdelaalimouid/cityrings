"""Find a place by name or by coordinates, offline, in a list of 70,000 cities from GeoNames."""
import difflib, lzma, math, pathlib, unicodedata
from typing import NamedTuple

DATA = pathlib.Path(__file__).parent / "data"
CENTRES = {("Dubai", "AE"): (25.17, 55.24), ("Casablanca", "MA"): (33.55, -7.58), ("Singapore", "SG"): (1.33, 103.82),  # better views
           ("6th of October City", "EG"): (29.95, 30.93), ("Buenaventura", "CO"): (3.88, -77.02)}  # the list of names has them far off


class Place(NamedTuple):
    name: str
    ascii_name: str
    region: str
    country: str
    code: str
    lat: float
    lon: float
    population: int

    def __str__(self):
        return ", ".join(part for part in (self.name, self.region, self.country) if part)


class NotFound(Exception):
    pass


def normalise(text):
    """'Fès' -> 'fes', 'Saint-Denis' -> 'saint denis'."""
    text = unicodedata.normalize("NFKD", text.casefold())
    return " ".join("".join(c if c.isalnum() else " " for c in text if not unicodedata.combining(c)).split())


def _rows():
    with lzma.open(DATA / "cities.tsv.xz", "rt", encoding="utf8") as f:
        for line in f:
            *fields, lat, lon, population, others = line.rstrip("\n").split("\t")
            yield Place(*fields, float(lat), float(lon), int(population)), others


def centred(place):
    """The place with a better centre for its map, if there is one. Its ascii_name stays the same in every spelling."""
    lat, lon = CENTRES.get((place.ascii_name, place.code), (place.lat, place.lon))
    return place._replace(lat=lat, lon=lon)


def search(query):
    """Every place that matches 'city' or 'city, region or country', most likely first."""
    city, *area = (normalise(part) for part in query.split(","))
    found, names = [], {}
    for place, others in _rows():
        own = {normalise(place.name), normalise(place.ascii_name)}
        names.setdefault(normalise(place.ascii_name), place)
        spelling = place.name if city in own else next((o for o in others.split("|") if normalise(o) == city), None)
        if spelling is None:
            continue
        if any(a not in (normalise(place.region), normalise(place.country), normalise(place.code)) for a in area):
            continue
        # An old or foreign name counts less, so "Medina" is not every city with a medina,
        # but "Madras" is still Chennai and not the small town in Oregon.
        found.append((place.population * (1 if city in own else 0.1), place._replace(name=spelling)))
    if not found:
        close = [str(names[n]) for n in difflib.get_close_matches(city, names, 3, 0.75)]
        raise NotFound(f"No city called '{query}' in the list." + (f" Did you mean {' / '.join(close)}?" if close else ""))
    return [place for _, place in sorted(found, key=lambda item: -item[0])]


def distance_km(lat1, lon1, lat2, lon2):
    a, b = math.radians(lat1), math.radians(lat2)
    h = math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def largest_within(lat, lon, km):
    """The biggest city within km of a point, or None. The file is sorted by population."""
    return next((p for p, _ in _rows() if abs(p.lat - lat) < 2 and distance_km(lat, lon, p.lat, p.lon) <= km), None)
