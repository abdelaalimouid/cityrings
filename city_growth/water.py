"""Seas, lakes and rivers, from the Global Surface Water maps (30 m, EC JRC/Google).

Only the part that is needed is read from the server, in squares half a degree wide that are kept.
"""
import math, os

import numpy as np
import rasterio
from PIL import Image

from .tiles import WAITS, cache_dir, sample_points

URL = "/vsicurl/https://storage.googleapis.com/global-surface-water/downloads2021/occurrence/occurrence_{}_{}v1_4_2021.tif"
CELL = 2000  # pixels along the side of a square
PIXEL = 0.00025  # degrees
OFTEN = 30  # water in at least this % of the satellite images since 1984


def _square(col, row, say):
    """One square as a mask. col and row count squares east of 180 W and south of 80 N."""
    path = cache_dir() / f"water_{col}_{row}.png"
    if not path.exists():
        west, north = col // 20 * 10 - 180, 80 - row // 20 * 10
        url = URL.format(f"{abs(west)}{'W' if west < 0 else 'E'}", f"{abs(north)}{'S' if north < 0 else 'N'}")
        say("Reading water ...")
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=len(WAITS), GDAL_HTTP_RETRY_DELAY=1):
            with rasterio.open(url) as tile:
                top, left = row % 20 * CELL, col % 20 * CELL
                percent = tile.read(1, window=((top, top + CELL), (left, left + CELL)))
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(f".{os.getpid()}.part")
        Image.fromarray((percent >= OFTEN) & (percent <= 100)).save(partial, "PNG")
        partial.replace(path)
    return np.asarray(Image.open(path), bool)


def read_water(lat, lon, radius_km, size, say=print):
    """True where there is water, on the same points as tiles.read_circle. None if it cannot be read."""
    lats, step, half_width = sample_points(lat, lon, radius_km, size)
    water = np.zeros((size, size), bool)
    rows = np.floor((80 - lats) / PIXEL).astype(int)
    west, east = lon - half_width.max(), lon + half_width.max()
    squares = {}
    try:
        for row in range(rows[0] // CELL, rows[-1] // CELL + 1):
            if not 0 <= row < 260:  # the maps run from 80 N to 50 S
                continue
            for col in range(math.floor((west + 180) * 2), math.floor((east + 180) * 2) + 1):
                squares[row, col] = _square(col % 720, row, say)
    except rasterio.errors.RasterioIOError:
        return None
    for i, row in enumerate(rows):
        cols = np.floor((lon + step * half_width[i] + 180) / PIXEL).astype(int)
        for col in np.unique(cols // CELL):
            if (row // CELL, col) in squares:
                here = cols // CELL == col
                water[i, here] = squares[row // CELL, col][row % CELL, cols[here] % CELL]
    return water
