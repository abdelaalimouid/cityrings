"""Rebuild the two lookup files in cityrings/data. Only needed to refresh them.

cities.tsv.xz  places with 5,000 people or more, from GeoNames (CC BY 4.0)
tiles.txt.gz   the data tiles that exist on the DLR server, as "<lon>_<lat>"
"""
import gzip, io, lzma, pathlib, re, sys, zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from cityrings.places import normalise
from cityrings.tiles import URL, fetch

GEONAMES = "https://download.geonames.org/export/dump/"
COUNTRIES = {"IL": "", "PS": "Palestine"}
OLD_NAMES = {("Jerusalem", "IL"): "Al-Quds", ("Tel Aviv", "IL"): "Jaffa"}
DATA = pathlib.Path(__file__).resolve().parent.parent / "cityrings" / "data"


def table(raw):
    return [line.split("\t") for line in raw.decode("utf8").splitlines() if line and line[0] != "#"]


def write(name, packed):
    (DATA / name).write_bytes(packed)
    print(name, f"{len(packed) / 1e6:.2f} MB")


def cities():
    country = {row[0]: row[4] for row in table(fetch(GEONAMES + "countryInfo.txt"))}
    region = {row[0]: row[1] for row in table(fetch(GEONAMES + "admin1CodesASCII.txt"))}
    with zipfile.ZipFile(io.BytesIO(fetch(GEONAMES + "cities5000.zip"))) as z:
        rows = table(z.read("cities5000.txt"))
    for row in sorted(rows, key=lambda row: -int(row[14])):
        name, ascii_name, other, lat, lon, code, population = (row[i] for i in (1, 2, 3, 4, 5, 8, 14))
        seen, others = {normalise(name), normalise(ascii_name)}, []
        for spelling in other.split(",") if int(population) >= 15000 else []:
            is_airport_code = re.fullmatch("[A-Z]{3}", spelling)
            if normalise(spelling) not in seen | {""} and not is_airport_code:
                seen.add(normalise(spelling))
                others.append(spelling)
        area = OLD_NAMES.get((ascii_name, code)) or COUNTRIES.get(code, country.get(code, ""))
        yield "\t".join([name, ascii_name, region.get(f"{code}.{row[10]}", ""), area, code,
                         f"{float(lat):.4f}", f"{float(lon):.4f}", population, "|".join(others)])


if __name__ == "__main__":
    write("cities.tsv.xz", lzma.compress("\n".join(cities()).encode("utf8")))
    listing = fetch(URL).decode("utf8")
    tiles = sorted(set(re.findall(r"WSFevolution_v1_(-?\d+_-?\d+)\.tif", listing)))
    write("tiles.txt.gz", gzip.compress("\n".join(tiles).encode(), mtime=0))
