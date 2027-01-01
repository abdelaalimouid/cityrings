"""Get the years for a circle on the ground out of World Settlement Footprint Evolution.

The data is cut into tiles 2 degrees wide, named by their south-west corner. All tiles sit on
one worldwide pixel grid (30 m at the equator), so tiles are joined by copying whole pixels.
"""
import functools, gzip, http.client, math, os, pathlib, ssl, time, urllib.error, urllib.request

import certifi
import numpy as np
import rasterio

URL = "https://download.geoservice.dlr.de/WSF_EVO/files/"
WEBSITE = "https://abdelaalimouid.github.io/cityrings/"
PIXEL = 0.00026949458523585647  # degrees
WAITS = (1, 2, 4, 8, 15)  # seconds between tries, for networks that drop out for a moment


class DownloadError(Exception):
    pass


class ServerDown(DownloadError):
    """The server with the years does not answer. One wait is enough for a poster, so this is remembered."""
    now = None


@functools.cache
def existing_tiles():
    with gzip.open(pathlib.Path(__file__).parent / "data" / "tiles.txt.gz", "rt") as f:
        return frozenset(f.read().split())


def cache_dir():
    default = pathlib.Path(os.environ.get("XDG_CACHE_HOME") or pathlib.Path.home() / ".cache") / "cityrings"
    return pathlib.Path(os.environ.get("CITYRINGS_CACHE") or default)

AGENT = "cityrings (+https://github.com/abdelaalimouid/cityrings)"  # OpenFreeMap asks every tool to name itself


def fetch(url, say=print):
    """Download a file, trying again when the network drops out."""
    # certifi, because the system list of some computers lacks the DLR server's certificate.
    context = ssl.create_default_context(cafile=certifi.where())
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    for wait in (*WAITS, None):
        try:
            with urllib.request.urlopen(request, timeout=60, context=context) as reply:
                body = reply.read()
                if len(body) != int(reply.headers.get("Content-Length") or len(body)):
                    raise OSError("the download was cut short")
                return body
        except (OSError, http.client.HTTPException) as error:  # OSError covers URLError and timeouts
            code = getattr(error, "code", None)
            too_fast = code == 429
            if wait is None or (code and code < 500 and not too_fast):
                raise DownloadError(f"Could not download {url}: {error}") from error
            if too_fast:  # the server asks for a pause: take the one it names, or a long one
                asked = error.headers.get("Retry-After") or ""
                wait = min(int(asked), 120) if asked.isdigit() else 10 * wait
            say(f"  {error}; trying again in {wait} s")
            time.sleep(wait)


def download(tile, say=print):
    """Return the path of a tile, downloading it the first time only."""
    path = cache_dir() / f"WSFevolution_v1_{tile}.tif"
    if not path.exists():
        say(f"Downloading data tile {tile} ...")
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(f".{os.getpid()}.part")
        try:
            partial.write_bytes(fetch(URL + path.name, say))
        except DownloadError as error:
            if getattr(error.__cause__, "code", None) is None or error.__cause__.code >= 500:
                raise ServerDown("The server of the German Aerospace Center, which holds the years, does not answer. Try again later.\n"
                                 f"The website does not need it and has the larger cities: {WEBSITE}\n({error})") from error
            raise
        partial.replace(path)
    return path


def km_per_degree(lat):
    """Length of one degree of latitude and of longitude on the WGS84 ellipsoid."""
    a = np.radians(lat)
    return (111.13295 - 0.55982 * np.cos(2 * a) + 0.00117 * np.cos(4 * a),
            111.41288 * np.cos(a) - 0.09350 * np.cos(3 * a) + 0.00012 * np.cos(5 * a))


def tiles_for(west, south, east, north):
    """Tiles that touch a box, as (name, whole turns to add to its longitude)."""
    for x in range(math.floor(west / 2) * 2, math.floor(east / 2) * 2 + 1, 2):
        for y in range(math.floor(south / 2) * 2, math.floor(north / 2) * 2 + 1, 2):
            wrapped = (x + 180) % 360 - 180
            yield f"{wrapped}_{y}", (x - wrapped) // 360


def sample_points(lat, lon, radius_km, size):
    """An even grid over a square on the ground: latitude of each row, steps from -1 (left) to 1
    (right), and for each row how many degrees of longitude one step is."""
    step = (np.arange(size) + 0.5) / size * 2 - 1
    lats = lat - step * radius_km / km_per_degree(lat)[0]
    return lats, step, radius_km / km_per_degree(lats)[1]


def read_circle(lat, lon, radius_km, size, say=print, cut=0):
    """Sample a circle on an even grid of size x size points.

    Returns the year at each point (0 = not built, 1985 = by 1985) and a mask of the circle. The years come from the
    ready maps of the website when the server is down. Cut is the part of the radius that such a map may lack.
    """
    if not ServerDown.now:
        try:
            return _read_tiles(lat, lon, radius_km, size, say)
        except ServerDown as error:
            ServerDown.now = error
            say("The server with the years does not answer. Looking for a ready map on the website, which is slightly coarser ...")
    from . import ready
    try:
        found = ready.read_circle(lat, lon, radius_km, size, say, cut)
    except DownloadError:
        found = None
    if not found:
        raise ServerDown.now
    return found


def _read_tiles(lat, lon, radius_km, size, say):
    lats, step, half_width = sample_points(lat, lon, radius_km, size)
    west, east = lon - half_width.max(), lon + half_width.max()

    col0, row0 = math.floor(west / PIXEL), math.floor(-lats[0] / PIXEL)
    shape = math.floor(-lats[-1] / PIXEL) - row0 + 1, math.floor(east / PIXEL) - col0 + 1
    ground = np.zeros(shape, "uint16")
    wanted = [(t, turns) for t, turns in tiles_for(west, lats[-1], east, lats[0]) if t in existing_tiles()]
    for name, turns in wanted:  # one at a time: the server limits how fast we may ask
        with rasterio.open(download(name, say)) as tile:
            left = round((tile.transform.c + 360 * turns) / PIXEL) - col0
            top = round(-tile.transform.f / PIXEL) - row0
            r0, r1 = max(top, 0), min(top + tile.height, shape[0])
            c0, c1 = max(left, 0), min(left + tile.width, shape[1])
            if r0 < r1 and c0 < c1:
                # Neighbouring tiles overlap by 0.02 degrees and hold the same values there.
                ground[r0:r1, c0:c1] = tile.read(1, window=((r0 - top, r1 - top), (c0 - left, c1 - left)))

    rows = np.floor(-lats / PIXEL).astype("int32") - row0
    years = np.empty((size, size), "uint16")
    for i, row in enumerate(rows):
        years[i] = ground[row, np.floor((lon + step * half_width[i]) / PIXEL).astype("int32") - col0]
    return years, step[None, :] ** 2 + step[:, None] ** 2 <= 1
