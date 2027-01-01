"""Streets, railways, water, parks and buildings as lines and shapes, from OpenStreetMap through the OpenFreeMap tiles."""
import gzip, json, math, os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .tiles import cache_dir, fetch, km_per_degree

SOURCE = "https://tiles.openfreemap.org/planet"
ZOOM = 13  # the first zoom level that holds every residential street
CLOSE = 5  # km: maps narrower than twice this use one level more, which has every building
WIDE = 32  # km: wider maps use one level less, which keeps every download far below the limits of the service (3000 files, 50 MB)
CLASSES = {"motorway": 0, "trunk": 0, "primary": 1, "secondary": 2, "tertiary": 3, "minor": 4, "busway": 4, "rail": 5, "transit": 5}
WATER, WATERWAY, PARK, BUILDING = 6, 7, 8, 9
ONLY = {WATERWAY: ("river", "canal"), PARK: ("grass", "wood")}
WIDTHS = (11, 8, 6, 4, 2.1, 1.5)  # of the lines on a poster 24 km across, for classes 0 to 5


def _varint(data, at):
    value = shift = 0
    while True:
        byte = data[at]
        at += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, at
        shift += 7


def _fields(data):
    """The fields of a protocol buffer message: (number, value), where value is a number or bytes."""
    at, end = 0, len(data)
    while at < end:
        key, at = _varint(data, at)
        kind = key & 7
        if kind == 0:
            value, at = _varint(data, at)
        else:
            size, at = _varint(data, at) if kind == 2 else ({1: 8, 5: 4}[kind], at)
            value, at = data[at:at + size], at + size
        yield key >> 3, value


def _numbers(data):
    at, out = 0, []
    while at < len(data):
        value, at = _varint(data, at)
        out.append(value)
    return out


def _lines(geometry):
    """Vector tile drawing commands as lists of points."""
    at = x = y = 0
    lines = []
    while at < len(geometry):
        command, count = geometry[at] & 7, geometry[at] >> 3
        at += 1
        if command == 7:
            lines[-1].append(lines[-1][0])
            continue
        for _ in range(count):
            dx, dy = geometry[at], geometry[at + 1]
            x, y, at = x + ((dx >> 1) ^ -(dx & 1)), y + ((dy >> 1) ^ -(dy & 1)), at + 2
            if command == 1:
                lines.append([])
            lines[-1].append((x, y))
    return lines


def read_tile(data, buildings=False):
    """[(class, [points in tile units from 0 to 1, ...])] for what the poster draws."""
    found = []
    for number, layer in _fields(data):
        if number != 3:
            continue
        name, features, keys, values, extent = "", [], [], [], 4096
        for n, value in _fields(layer):
            if n == 1:
                name = value.decode()
            elif n == 2:
                features.append(value)
            elif n == 3:
                keys.append(value.decode())
            elif n == 4:
                values.append(next(((v.decode() if k == 1 else v) for k, v in _fields(value)), None))
            elif n == 5:
                extent = value
        if name not in ("transportation", "water", "waterway", "landcover") and not (buildings and name == "building"):
            continue
        for feature in features:
            parts = dict(_fields(feature))
            tags = _numbers(parts.get(2, b""))
            about = {keys[k]: values[v] for k, v in zip(tags[::2], tags[1::2])}
            kind = {"water": WATER, "waterway": WATERWAY, "landcover": PARK, "building": BUILDING}.get(name, CLASSES.get(about.get("class")))
            if kind is None or about.get("brunnel") == "tunnel" or about.get("class") not in ONLY.get(kind, (about.get("class"),)):
                continue
            lines = _lines(_numbers(parts[4]))
            found.append((kind, [np.array(line, float) / extent for line in lines if len(line) > 1]))
    return found


def read_streets(lat, lon, left, top, right, bottom, say=print):
    """Everything in a rectangle, measured in km from a centre: [(class, [points, ...])], with points in km east and south."""
    north, east = km_per_degree(lat)
    sides = left + right, top + bottom
    zoom = ZOOM + 1 if min(sides) <= 2 * CLOSE else ZOOM if max(sides) <= 2 * WIDE else ZOOM - 1
    count = 2 ** zoom
    column = lambda lon: (lon + 180) / 360 * count
    row = lambda lat: (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * count
    columns = range(math.floor(column(lon - left / east)), math.floor(column(lon + right / east)) + 1)
    rows = range(math.floor(row(lat + top / north)), math.floor(row(lat - bottom / north)) + 1)
    folder = cache_dir() / "streets"
    folder.mkdir(parents=True, exist_ok=True)
    wanted = [(x, y) for y in rows for x in columns]
    missing = [(x, y) for x, y in wanted if not (folder / f"{zoom}-{x % count}-{y}.pbf").exists()]
    if missing:
        say(f"Downloading streets, {len(missing)} small files ...")
        url = json.loads(fetch(SOURCE, say))["tiles"][0]

        def get(tile):
            x, y = tile
            data = fetch(url.format(z=zoom, x=x % count, y=y), say)
            path = folder / f"{zoom}-{x % count}-{y}.pbf"
            partial = path.with_suffix(f".{os.getpid()}.part")
            partial.write_bytes(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)
            partial.replace(path)

        with ThreadPoolExecutor(4) as pool:  # the service allows four at a time
            list(pool.map(get, missing))
    drawing = []
    for x, y in wanted:
        for kind, lines in read_tile((folder / f"{zoom}-{x % count}-{y}.pbf").read_bytes(), zoom > ZOOM):
            placed = []
            for line in lines:
                lats = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (line[:, 1] + y) / count))))
                placed.append(np.column_stack((((line[:, 0] + x) / count * 360 - 180 - lon) * east, (lat - lats) * north)))
            drawing.append((kind, placed))
    return drawing
