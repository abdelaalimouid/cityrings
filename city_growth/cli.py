"""Type a city, get a poster of how it grew, coloured by the year each part was built."""
import argparse, pathlib, re, sys

import numpy as np

from . import places
from .growth import Growth, fitting_radius
from .poster import SAMPLES, STYLES, animate, can_draw, draw
from .tiles import DownloadError, read_circle
from .water import read_water

WIDEST = 16  # km, the largest radius chosen without being asked
NUMBER = r"[-+]?\d+(?:\.\d+)?"


def parse(argv):
    # "-33.9,18.4" would look like an option to argparse, so split pairs first.
    pair = re.compile(rf"({NUMBER})\s*,\s*({NUMBER})")
    argv = [part for arg in argv for part in (pair.fullmatch(arg).groups() if pair.fullmatch(arg) else [arg])]
    parser = argparse.ArgumentParser(prog="city-growth", description=__doc__, epilog=(
        "examples: city-growth Casablanca | city-growth Paris, Texas --radius 8 | "
        "city-growth 30.146 31.30 --title 'North Cairo' --style paper"))
    parser.add_argument("place", nargs="+", help="a city ('Fes' or 'Paris, Texas'), or a latitude and a longitude")
    parser.add_argument("-r", "--radius", type=float, metavar="KM",
                        help=f"radius of the circle, 2 to 60 (default: fits the city, at most {WIDEST})")
    parser.add_argument("-s", "--style", choices=STYLES, default="night", help="colours (default: night)")
    parser.add_argument("-t", "--title", help="title on the poster (default: the city's name)")
    parser.add_argument("-a", "--animate", action="store_true", help="make a GIF in which the city grows year by year")
    parser.add_argument("-o", "--output", type=pathlib.Path, metavar="FILE", help="file to write, .png or .gif (default: <city>-<style>.png)")
    args = parser.parse_args(argv)
    if args.radius is not None and not 2 <= args.radius <= 60:
        parser.error("the radius must be between 2 and 60 km")
    if args.output and args.output.suffix.lower() not in (".png", ".gif"):
        parser.error("the output file must end in .png or .gif")
    args.animate |= bool(args.output and args.output.suffix.lower() == ".gif")
    if args.animate and args.output and args.output.suffix.lower() != ".gif":
        parser.error("an animation must be written to a .gif file")
    return args


def find(words, radius_km):
    """Turn what was typed into (latitude, longitude, place or None)."""
    if len(words) == 2 and all(re.fullmatch(NUMBER, w) for w in words):
        lat, lon = map(float, words)
        if abs(lat) > 85 or abs(lon) > 180:
            raise places.NotFound("Give the latitude first (-85 to 85), then the longitude (-180 to 180).")
        return lat, lon, places.largest_within(lat, lon, radius_km)
    matches = places.search(" ".join(words))
    if len(matches) > 1:
        print("Other places with this name: " + " / ".join(map(str, matches[1:4])))
    return matches[0].lat, matches[0].lon, matches[0]


def run(args):
    lat, lon, place = find(args.place, args.radius or WIDEST)
    print(f"{place or 'No city nearby'} ({lat:.2f}, {lon:.2f})")
    position = f"{abs(lat):.2f}° {'N' if lat >= 0 else 'S'}   {abs(lon):.2f}° {'E' if lon >= 0 else 'W'}"
    title = args.title or (place and (place.name if can_draw(place.name) else place.ascii_name)) or "Here"
    subtitle = f"{place.country}   {position}" if place and place.country != title else position

    around = read_circle(lat, lon, WIDEST, 1000)
    radius = args.radius or fitting_radius(around[0], WIDEST)
    years, inside = read_circle(lat, lon, radius, SAMPLES)
    growth = Growth(years, inside, region=Growth(*around))
    if not growth.total:
        raise places.NotFound("The data shows nothing built in this circle.")
    path = args.output or pathlib.Path(places.normalise(title).replace(" ", "-") + f"-{args.style}" + (".gif" if args.animate else ".png"))
    path.parent.mkdir(parents=True, exist_ok=True)
    water = read_water(lat, lon, radius, SAMPLES)
    if water is None:
        print("Note: The water map could not be read, so sea and land look the same. Run it again later to add water.")
        water = np.zeros_like(inside)
    poster = draw(years, water, inside, title, subtitle, growth, radius, args.style)
    if args.animate:
        animate(poster, years, water, inside, growth, args.style, path)
    else:
        poster.save(path)

    print(f"Circle {2 * radius:g} km across" + ("" if args.radius else " (change it with --radius)"))
    print(growth.headline())
    for warning in growth.warnings(radius):
        print(f"Note: {warning}")
    print(f"Saved {path}")


def main(argv=None):
    try:
        run(parse(sys.argv[1:] if argv is None else argv))
    except (places.NotFound, DownloadError) as error:
        print(f"city-growth: {error}", file=sys.stderr)
        return 1
    return 0
