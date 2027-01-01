"""The years from the ready maps of the website, for when the server of the German Aerospace Center is down.

A ready map is a square of 1200 x 1200 cells around a city, 1.95 times as wide as its circle. The cells hold the
original years, but measure up to 39 m instead of 30 m.
"""
import functools, io, json

import numpy as np
from PIL import Image

from .places import distance_km
from .tiles import WEBSITE, fetch, km_per_degree, sample_points

REACH = 1.95  # of a map, in radii: as in tools/build_site_data.py


@functools.cache
def cities(say):
    return json.loads(fetch(WEBSITE + "cities.json", say))


@functools.cache
def years_of(slug, say):
    codes = np.asarray(Image.open(io.BytesIO(fetch(f"{WEBSITE}maps/{slug}.webp", say))).convert("L")) // 8
    return np.where(codes > 0, codes.astype("uint16") + 1984, 0)


def read_circle(lat, lon, radius_km, size, say=print, cut=0):
    """As in tiles.py, or None if no ready map holds the circle. Cut is the part of the radius that it may lack."""
    near = [(distance_km(lat, lon, c["lat"], c["lon"]), c) for c in cities(say) if abs(c["lat"] - lat) < 0.3]
    near = [(away, c) for away, c in near if away + (1 - cut) * radius_km <= REACH * c["radius"] * 1.001]
    if not near:
        return None
    city = min(near, key=lambda pair: pair[0])[1]
    grid, reach = years_of(city["slug"], say), REACH * city["radius"]
    lats, step, _ = sample_points(lat, lon, radius_km, size)
    south = (city["lat"] - lats) * km_per_degree(city["lat"])[0]
    shift = (lon - city["lon"]) * km_per_degree(lats)[1]
    rows = np.floor((south / reach + 1) / 2 * len(grid)).astype(int)
    years = np.zeros((size, size), "uint16")
    for i, row in enumerate(rows):
        columns = np.floor(((shift[i] + step * radius_km) / reach + 1) / 2 * len(grid)).astype(int)
        held = (columns >= 0) & (columns < len(grid))
        if 0 <= row < len(grid):
            years[i, held] = grid[row, columns[held]]
    return years, step[None, :] ** 2 + step[:, None] ** 2 <= 1
