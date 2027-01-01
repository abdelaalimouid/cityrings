"""Type a city, get a poster of how it grew, coloured by the year each part was first built up."""
import argparse, pathlib, re, sys

import numpy as np
from PIL import features

from . import places
from .files import write_csv, write_svg
from .growth import Growth, fitting_radius
from .poster import SIZES, STYLES, Scene, Sheet, can_draw, draw, own_style, save_film, use_font
from .streets import read_streets
from .tiles import DownloadError, km_per_degree, read_circle

WIDEST = 12  # km, the largest radius chosen without being asked
LARGEST = 40_000_000  # pixels in a picture, which takes about 1.5 GB of memory to draw
SAMPLES = 4160  # points along each side of the square in which growth is measured
NUMBER = r"[-+]?\d+(?:\.\d+)?"
ENDINGS = (".png", ".pdf", ".svg", ".gif", ".csv")


def size(text):
    if text in SIZES:
        return SIZES[text]
    sides = re.fullmatch(r"(\d+)[x×](\d+)", text.lower())
    if not sides or min(map(int, sides.groups())) < 600 or int(sides[1]) * int(sides[2]) > LARGEST:
        raise argparse.ArgumentTypeError(f"give {', '.join(SIZES)}, or a width and a height in pixels, as in 5400x7200: at least 600 each, and "
                                         f"{LARGEST // 1_000_000} million pixels together. An .svg file prints at any size")
    return int(sides[1]), int(sides[2])


def parse(argv):
    # "-33.9,18.4" would look like an option to argparse, so split pairs first.
    pair = re.compile(rf"({NUMBER})\s*,\s*({NUMBER})")
    argv = [part for arg in argv for part in (pair.fullmatch(arg).groups() if pair.fullmatch(arg) else [arg])]
    parser = argparse.ArgumentParser(prog="cityrings", description=__doc__, epilog=(
        "examples: cityrings Casablanca | cityrings Paris, Texas --radius 8 | cityrings Fes --since 1994 | "
        "cityrings 30.146 31.30 --title 'North Cairo' --style paper"))
    parser.add_argument("place", nargs="+", help="a city ('Fes' or 'Paris, Texas'), or a latitude and a longitude")
    parser.add_argument("-y", "--since", type=int, metavar="YEAR",
                        help="show what is newer than this year, such as the year you were born (1986 to 2010)")
    parser.add_argument("-m", "--mark", nargs=2, type=float, metavar=("LAT", "LON"), help="put a ring around a place, such as your home")
    parser.add_argument("-r", "--radius", type=float, metavar="KM",
                        help=f"kilometres from the centre to the side, 2 to 40 (default: fits the city, at most {WIDEST})")
    parser.add_argument("-s", "--style", choices=[*STYLES, "all"], metavar="STYLE",
                        help=", ".join(STYLES) + ", or all to get one file of each (default: ember)")
    parser.add_argument("-c", "--colors", "--colours", metavar="LIST",
                        help="your own colours: the background, then two or more for the years, as in '#101820,#3b5fb5,#e9f99a'")
    parser.add_argument("-z", "--size", type=size, default="poster",
                        help=", ".join(f"{name} ({w}x{h})" for name, (w, h) in SIZES.items())
                        + ", or any other width and height in pixels, as in 5400x7200 (default: poster)")
    parser.add_argument("-t", "--title", help="title on the poster (default: the city's name)")
    parser.add_argument("-l", "--line", help="the line below the title (default: country and position)")
    parser.add_argument("-f", "--font", metavar="FILE", help="a .ttf or .otf font for all words, such as one with Japanese letters")
    parser.add_argument("-a", "--animate", action="store_true", help="make a GIF in which the city grows year by year")
    parser.add_argument("-o", "--output", type=pathlib.Path, metavar="FILE",
                        help="file to write: .png, .pdf, .svg (in layers), .gif (animated) or .csv (yearly figures)")
    args = parser.parse_args(argv)
    if args.radius is not None and not 2 <= args.radius <= 40:
        parser.error("the radius must be between 2 and 40 km")
    if args.since is not None and not 1986 <= args.since <= 2010:
        parser.error("the year must be between 1986 and 2010, because the data runs from 1985 to 2015")
    if args.style and args.colors:
        parser.error("give a style or your own colours, not both")
    args.styles = STYLES if args.style == "all" else {args.style or "ember": STYLES[args.style or "ember"]}
    if args.colors:
        colors = re.split(r"[\s,]+", args.colors.strip())
        if len(colors) < 3 or not all(re.fullmatch(r"#?[0-9a-fA-F]{6}", c) for c in colors):
            parser.error("give at least three colours of six digits, such as '#101820,#3b5fb5,#e9f99a'")
        args.styles = {"own": own_style(*("#" + c.lstrip("#") for c in colors))}
    ending = args.output.suffix.lower() if args.output else ".gif" if args.animate else ".png"
    if ending not in ENDINGS:
        parser.error("the output file must end in " + ", ".join(ENDINGS[:-1]) + " or " + ENDINGS[-1])
    if args.animate and ending != ".gif":
        parser.error("an animation must be written to a .gif file")
    if args.font:
        try:
            use_font(args.font)
            can_draw("a")
        except OSError:
            parser.error(f"{args.font} is not a font that can be read")
    args.ending = ending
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
    place = places.centred(matches[0])
    return place.lat, place.lon, place


def check(words, ending):
    if not can_draw(words):
        raise places.NotFound(f'The font does not have every letter of "{words}". Give one that does with --font, such as a Noto Sans file from Google Fonts.')
    if ending != ".svg" and not features.check("raqm") and re.search("[\u0590-\u08ff\u0900-\u0dff]", words):
        raise places.NotFound(f'Joining the letters of "{words}" needs the Raqm library, which is missing here. Write an .svg file instead.')


def run(args):
    lat, lon, place = find(args.place, args.radius or WIDEST)
    print(f"{place or 'No city nearby'} ({lat:.2f}, {lon:.2f})")
    position = f"{abs(lat):.2f}° {'N' if lat >= 0 else 'S'}   {abs(lon):.2f}° {'E' if lon >= 0 else 'W'}"
    title = args.title or (place and (place.name if can_draw(place.name) else place.ascii_name)) or "Here"
    line = args.line or (f"{place.country}   {position}" if place and place.country not in ("", title) else position)
    for words in (title, line):
        check(words, args.ending)

    around = read_circle(lat, lon, WIDEST, 1000, cut=1)
    radius = args.radius or fitting_radius(around[0], WIDEST)
    years, inside = read_circle(lat, lon, radius, SAMPLES)
    growth = Growth(years, inside, region=Growth(*around), since=args.since)
    if not growth.total:
        raise places.NotFound("The data shows nothing built in this circle.")
    shape = args.size if args.ending != ".gif" else tuple(round(side * 600 / min(args.size)) for side in args.size)
    sheet = Sheet(shape)
    mark = None
    if args.mark:
        north, east = km_per_degree(args.mark[0])
        east, south = (args.mark[1] - lon) * east / radius, (lat - args.mark[0]) * north / radius
        if np.hypot(east, south) >= 1:
            raise places.NotFound("The marked place is too far from the centre. Give a larger --radius, or coordinates nearer to it.")
        year = int(years[int((south + 1) / 2 * SAMPLES), int((east + 1) / 2 * SAMPLES)])
        print("The marked place was " + ("not built up by 2015" if not year else "built up by 1985" if year == 1985 else f"first built up in {year}"))
        mark = sheet.centre[0] + 1200 * east, sheet.centre[1] + 1200 * south

    start = args.output or pathlib.Path(places.normalise(title).replace(" ", "-") or "poster")
    start.parent.mkdir(parents=True, exist_ok=True)
    named = args.output and len(args.styles) == 1
    paths = {look: start if named else start.with_name(f"{start.stem}-{look}{args.ending}") for look in args.styles}
    if args.ending == ".csv":
        paths = {"figures": start.with_suffix(".csv")}
        write_csv(paths["figures"], growth, radius)
    else:
        reach = [part * radius for part in sheet.reach()]
        streets = read_streets(lat, lon, *reach)
        around, _ = read_circle(lat, lon, max(reach), min(SAMPLES, round(max(reach) * 2 / 0.025)), cut=0.25)  # the words cover the lower edge
        scene = Scene(sheet, radius, streets, around)
        for look, path in paths.items():
            words = title, line, growth, radius, args.styles[look]
            if args.ending == ".gif":
                save_film(path, draw(scene, *words, mark=mark, animated=True))
            elif args.ending == ".svg":
                write_svg(path, scene, *words, mark=mark)
            else:
                draw(scene, *words, mark=mark).save(path, **(dict(dpi=(300, 300)) if args.ending == ".png" else dict(resolution=300)))

    print(f"Map {2 * radius:g} km across" + ("" if args.radius else " (change it with --radius)"))
    print(growth.headline(radius))
    for warning in growth.warnings(radius):
        print(f"Note: {warning}")
    for path in paths.values():
        print(f"Saved {path}")


def main(argv=None):
    try:
        run(parse(sys.argv[1:] if argv is None else argv))
    except (places.NotFound, DownloadError) as error:
        print(f"cityrings: {error}", file=sys.stderr)
        return 1
    return 0
