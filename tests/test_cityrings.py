"""Offline tests: the tiles are small made-up ones, so nothing is downloaded."""
import csv, io, json
from xml.etree import ElementTree

import numpy as np
import pytest
import rasterio

from PIL import Image, ImageColor

from cityrings import cli, places, streets, tiles
from cityrings.cli import main, parse
from cityrings.growth import Growth, fitting_radius
from cityrings.poster import SIZES, STYLES, Scene, Sheet, colours, font, own_style


def growth(by_1985, yearly, region=None):
    """A Growth from the built-up pixels of 1985 and of each later year."""
    counts = [by_1985, *yearly, *[0] * (30 - len(yearly))]
    years = np.repeat(np.arange(1985, 2016, dtype="uint16"), counts)
    return Growth(years, np.ones(years.shape, bool), region)


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Four tiles that meet at 0, 0. Each pixel's year says which tile's ground it lies on."""
    monkeypatch.setenv("CITYRINGS_CACHE", str(tmp_path))
    monkeypatch.setattr(tiles, "fetch", lambda url, say: pytest.fail(f"tried to download {url}"))
    monkeypatch.setattr(tiles, "existing_tiles", lambda: {"-2_-2", "-2_0", "0_-2", "0_0"})
    lines = [np.array([[-4.0, y], [4.0, y]]) for y in (-3.0, 0.0, 3.0)]
    monkeypatch.setattr(cli, "read_streets", lambda *_: [(1, lines), (streets.WATER, [np.array([[-4, -4], [-2, -4], [-2, -2.0], [-4, -4]])])])
    edge = 38  # the real tiles reach this many pixels over their border
    for name in tiles.existing_tiles():
        west, south = (int(part) for part in name.split("_"))
        left = round(west / tiles.PIXEL) - edge
        top = round(-(south + 2) / tiles.PIXEL) - edge
        size = round(2 / tiles.PIXEL) + 2 * edge
        cols, rows = np.arange(left, left + size), np.arange(top, top + size)
        ground = np.where(rows[:, None] < 0, 1990, 2000) + np.where(cols >= 0, 5, 0)  # north 1990, south 2000, east +5
        with rasterio.open(tmp_path / f"WSFevolution_v1_{name}.tif", "w", driver="GTiff", width=size, height=size,
                           count=1, dtype="int32", crs="EPSG:4326", compress="lzw",
                           transform=rasterio.Affine(tiles.PIXEL, 0, left * tiles.PIXEL, 0, -tiles.PIXEL, -top * tiles.PIXEL)) as f:
            f.write(ground.astype("int32"), 1)
    return tmp_path


def test_circle_across_four_tiles_has_no_seam(world):
    years, inside = tiles.read_circle(0, 0, 10, 400)
    half = 200
    assert (years[:half, :half] == 1990).all() and (years[:half, half:] == 1995).all()
    assert (years[half:, :half] == 2000).all() and (years[half:, half:] == 2005).all()
    assert inside.mean() == pytest.approx(np.pi / 4, abs=0.001)


def test_missing_tile_is_empty_ground(world, monkeypatch):
    monkeypatch.setattr(tiles, "existing_tiles", lambda: {"0_0"})
    years, _ = tiles.read_circle(0, 0, 10, 400)
    assert (years[:200, 200:] == 1995).all()
    assert years[230:].max() == 0 and years[:, :170].max() == 0  # past the 0.01 degree overlap


def test_tiles_wrap_around_the_date_line():
    assert set(tiles.tiles_for(179.9, -17.1, 180.1, -16.9)) == {("178_-18", 0), ("-180_-18", 1)}


def test_length_of_a_degree():
    north, east = tiles.km_per_degree(45.0)
    assert north == pytest.approx(111.132, abs=0.01) and east == pytest.approx(78.847, abs=0.01)


def test_ordinary_city():
    g = growth(600, [13, 14] * 15)
    assert g.old_until == 1985 and g.spike is None and not list(g.warnings(16))
    assert g.headline(16) == "40% of the built-up area within 16 km appeared after 1985."


def test_old_city_is_flagged():
    g = growth(9300, [23] * 30)
    assert g.headline(16).startswith("Only 7%") and "one colour" in " ".join(g.warnings(16))


def test_hardly_any_growth_is_not_called_zero():
    assert growth(9970, [1] * 30).headline(16).startswith("Less than 1% of the built-up area")


def test_faulty_year_is_flagged():
    g = growth(3850, [3360, 540, 220] + [75] * 27)
    assert g.spike[0] == 1986 and "the early years are not reliable" in g.headline(16)


def test_building_boom_is_not_a_fault():
    g = growth(80, [30] * 20 + [1030, 940, 730, 1390, 2290, 1050, 510, 140, 40, 70])
    assert g.spike is None and g.old_until == 1985


def test_one_big_project_in_a_small_town_is_not_a_fault():
    around = growth(6000, [130] * 30)
    yearly = [13] * 30
    yearly[20] = 200
    assert growth(600, yearly).spike and growth(600, yearly, region=around).spike is None


def test_gap_in_the_record_moves_the_first_date():
    g = growth(9380, [0] * 16 + [44] * 14)
    assert g.old_until == 2001 and "after 2001. Earlier dates are missing." in g.headline(16)


def test_new_town_is_not_a_gap():
    assert growth(1, [0] * 15 + [100] * 15).old_until == 1985


def test_radius_fits_the_city():
    step = (np.arange(800) + 0.5) / 400 - 1
    town = (np.hypot(step[None, :], step[:, None]) * 16 < 4) * 2000
    assert fitting_radius(town, 16) == 8  # a town of 4 km radius fills a quarter of this circle
    assert fitting_radius(np.full((800, 800), 2000), 16) == 16


@pytest.mark.parametrize("typed, country", [
    ("casablanca", "Morocco"), ("Fès", "Morocco"), ("الدار البيضاء", "Morocco"), ("Paris", "France"),
    ("Paris, Texas", "United States"), ("Madras", "India"), ("Saint-Louis, SN", "Senegal")])
def test_city_names(typed, country):
    assert places.search(typed)[0].country == country


def test_the_command_has_the_same_centres_as_the_website():
    assert cli.find(["Casablanca"], 12)[:2] == cli.find(["Dar", "el", "Beida"], 12)[:2] == (33.55, -7.58)
    assert cli.find(["Casablanca,", "Chile"], 12)[0] < 0


def test_a_place_without_a_country_reads_well():
    place = places.Place("Town", "Town", "North", "", "XX", 1.0, 2.0, 9000)
    assert str(place) == "Town, North" and str(place._replace(region="")) == "Town"



def test_unknown_city_suggests_others():
    with pytest.raises(places.NotFound, match="Casablanca, Casablanca-Settat, Morocco"):
        places.search("Casablnca")


@pytest.mark.parametrize("argv", [["-33.9,18.4"], ["-33.9", "18.4"], ["-33.9, 18.4"]])
def test_coordinates_in_any_form(argv):
    assert parse(argv).place == ["-33.9", "18.4"]


def test_reading_a_street_tile():
    """A hand-made tile: one primary street from (0, 0) to (2048, 1024), then to (2048, 4096), and one square lake."""
    number = lambda v: bytes([v]) if v < 128 else bytes([v & 127 | 128]) + number(v >> 7)
    field = lambda n, data: number(n << 3 | 2) + number(len(data)) + data
    zigzag = lambda v: number(v * 2 if v >= 0 else -v * 2 - 1)
    street = number(9) + zigzag(0) + zigzag(0) + number(2 << 3 | 2) + b"".join(map(zigzag, (2048, 1024, 0, 3072)))
    lake = number(9) + zigzag(1024) + zigzag(1024) + number(3 << 3 | 2) + b"".join(map(zigzag, (1024, 0, 0, 1024, -1024, 0))) + number(15)
    roads = field(1, b"transportation") + field(2, field(2, b"\0\0") + field(4, street)) + field(3, b"class") + field(4, field(1, b"primary"))
    water = field(1, b"water") + field(2, field(4, lake))
    found = streets.read_tile(field(3, roads) + field(3, water))
    assert [kind for kind, _ in found] == [1, streets.WATER]
    assert found[0][1][0].tolist() == [[0, 0], [0.5, 0.25], [0.5, 1]]
    assert found[1][1][0].tolist() == [[0.25, 0.25], [0.5, 0.25], [0.5, 0.5], [0.25, 0.5], [0.25, 0.25]]


def test_streets_are_cut_where_the_year_changes():
    years = np.full((200, 200), 1990, "uint16")
    years[:, 100:] = 2010
    line = np.column_stack((np.linspace(-0.95, 0.95, 39), np.zeros(39)))
    scene = Scene(Sheet(SIZES["poster"]), 1, [(4, [line])], years)
    assert [(code + 1984, len(points)) for _, code, points in scene.streets] in ([(1990, 20), (2010, 20)], [(1990, 21), (2010, 19)])
    assert scene.streets[0][2][-1].tolist() == scene.streets[1][2][0].tolist()  # no gap at the cut


@pytest.mark.parametrize("name", STYLES)
def test_later_years_only_get_lighter_or_darker(name):
    light = colours(STYLES[name])[2:] @ [0.2126, 0.7152, 0.0722]
    steps = np.diff(light)
    assert (steps > 0).all() or (steps < 0).all()


def test_poster_from_start_to_end(world, capsys):
    out = world / "posters" / "gulf.png"
    assert main(["0", "0", "--title", "Null Island", "--radius", "5", "-o", str(out)]) == 0
    assert Image.open(out).size == (2400, 3200) and "25% is dated 1990 alone" in capsys.readouterr().out


def test_animation_has_one_frame_for_each_date(world):
    out = world / "gulf.gif"
    assert main(["0", "0", "--radius", "5", "-o", str(out)]) == 0
    film = Image.open(out)
    assert film.size == (600, 800) and film.n_frames >= 5  # years without change share a frame


def test_mistakes_give_one_clear_line(capsys):
    assert main(["Nowhereville"]) == 1
    assert capsys.readouterr().err.startswith("cityrings: No city called 'Nowhereville'")


def test_year_chosen_by_the_reader(world, capsys):
    """In the made-up world a quarter is dated 1990: gone from the figure once that year counts as old."""
    assert main(["0", "0", "--radius", "5", "--since", "1990", "-o", str(world / "since.png")]) == 0
    assert "is newer than 1990" in capsys.readouterr().out


def test_since_moves_the_line_between_old_and_new():
    years = np.repeat(np.array([1985, 1992, 2004], "uint16"), [50, 30, 20]).reshape(10, 10)
    growth = Growth(years, np.ones((10, 10), bool), since=1994)
    assert growth.old_until == 1994 and growth.after == pytest.approx(0.2)
    assert growth.headline(9) == "20% of the built-up area within 9 km is newer than 1994."


def test_marked_place(world, capsys):
    place = ["0", "0", "--radius", "5", "-o", str(world / "mark.png")]
    assert main(place + ["--mark", "0.01", "0.01"]) == 0
    assert "The marked place was" in capsys.readouterr().out
    assert main(place + ["--mark", "1", "1"]) == 1
    assert "too far from the centre" in capsys.readouterr().err


@pytest.mark.parametrize("name", SIZES)
def test_every_size_keeps_the_words_on_the_sheet(name):
    growth = Growth(np.full((10, 10), 1999, "uint16"), np.ones((10, 10), bool))
    sheet = Sheet(SIZES[name])
    width, height = (side / sheet.unit for side in SIZES[name])
    for kind, *item in sheet.words_and_boxes(STYLES["ember"], growth, "A very long name for a small city " * 2, "x", 12):
        if kind == "text" and item[-1] == "ls":
            x, y, words, size, weight = item[:5]
            assert 100 < x and x + font(100, weight).getlength(words) * size / 100 < width - 100 and 0 < y < height - 20


def test_own_colours_keep_the_words_readable():
    for page in ("#000000", "#101820", "#777777", "#ffe08a", "#ffffff"):
        style = own_style(page, "#3b5fb5", "#e9f99a")
        light = [np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) @ [0.2126, 0.7152, 0.0722]
                 for c in (np.array(ImageColor.getrgb(style[k])) / 255 for k in ("page", "ink"))]
        assert (max(light) + 0.05) / (min(light) + 0.05) > 4  # large text needs 3


def test_svg_has_a_layer_for_each_period(world):
    out = world / "layers.svg"
    assert main(["0", "0", "--radius", "5", "--title", "A & <B>", "-o", str(out)]) == 0
    layers = {e.get("id"): e for e in ElementTree.parse(out).getroot().iter() if e.get("id")}
    assert {"water", "streets-by-1985", "streets-1986-1990", "streets-2011-2015", "words"} <= set(layers)
    drawn = [path.get("d") for name, layer in layers.items() if name.startswith("streets-") for path in layer]
    assert len(drawn) >= 1 and sum(d.count("M") for d in drawn) >= 3  # every street is there


def test_csv_adds_up(world):
    out = world / "years.csv"
    assert main(["0", "0", "--radius", "5", "-o", str(out)]) == 0
    rows = list(csv.DictReader(out.open()))
    assert [int(row["year"]) for row in rows] == list(range(1985, 2016)) and rows[-1]["share_of_2015_percent"] == "100.00"
    assert float(rows[0]["total_km2"]) + sum(float(r["new_km2"]) for r in rows[1:]) == pytest.approx(float(rows[-1]["total_km2"]), abs=0.02)


@pytest.mark.parametrize("options", [["--since", "1985"], ["--since", "2015"], ["--colors", "red,blue"], ["--colors", "#000000,#ffffff"],
                                     ["--style", "wood", "--colors", "#000000,#111111,#222222"], ["--size", "a9"], ["-o", "x.bmp"]])
def test_wrong_options_are_refused(options):
    with pytest.raises(SystemExit):
        parse(["Fes", *options])


@pytest.mark.parametrize("cause, helps", [(OSError("no answer"), True), (tiles.urllib.error.HTTPError("", 503, "busy", {}, None), True),
                                          (tiles.urllib.error.HTTPError("", 404, "not found", {}, None), False)])
def test_when_the_data_server_is_down_the_website_is_named(tmp_path, monkeypatch, cause, helps):
    def fail(url, say):
        raise tiles.DownloadError("Could not download it") from cause

    monkeypatch.setenv("CITYRINGS_CACHE", str(tmp_path))
    monkeypatch.setattr(tiles, "fetch", fail)
    with pytest.raises(tiles.DownloadError) as error:
        tiles.download("0_0", lambda *_: None)
    assert (tiles.WEBSITE in str(error.value)) == helps and not list(tmp_path.iterdir())


def test_ready_maps_replace_the_server_when_it_is_down(monkeypatch, tmp_path):
    from cityrings import ready

    grid = np.zeros((1200, 1200), "uint8")
    grid[:, :600], grid[:600, 600:] = 1, 21  # west: by 1985, north-east: 2005, south-east: nothing
    picture = io.BytesIO()
    Image.fromarray(grid * 8).convert("RGB").save(picture, "WEBP", lossless=True)
    asked = []

    def website(url, say):
        asked.append(url)
        if url.startswith(tiles.URL):
            raise tiles.DownloadError("no") from OSError("no answer")
        return picture.getvalue() if url.endswith(".webp") else json.dumps([dict(slug="town", lat=34.0, lon=-6.8, radius=10)]).encode()

    monkeypatch.setenv("CITYRINGS_CACHE", str(tmp_path))
    monkeypatch.setattr(tiles.ServerDown, "now", None)
    for module in (tiles, ready):
        monkeypatch.setattr(module, "fetch", website)
    ready.cities.cache_clear(), ready.years_of.cache_clear()
    quiet = lambda *_: None
    years, inside = tiles.read_circle(34.0, -6.8, 10, 400, quiet)
    assert [years[100, 100], years[300, 100], years[100, 300], years[300, 300]] == [1985, 1985, 2005, 0]
    north, east = tiles.km_per_degree(34.0)
    moved, _ = tiles.read_circle(34.0, -6.8 + 2 / east, 5, 400, quiet)
    assert (moved[100] == 1985).mean() == pytest.approx(0.3, abs=0.01)  # the border is now 2 km west of the middle
    assert sum(url.startswith(tiles.URL) for url in asked) == 1  # the wait for the server happens only once
    with pytest.raises(tiles.ServerDown):
        tiles.read_circle(34.0, -6.8, 30, 400, quiet)  # larger than the ready map
    assert tiles.read_circle(34.0, -6.8, 30, 400, quiet, cut=1)[0].any()
    with pytest.raises(tiles.ServerDown):
        tiles.read_circle(10.0, 10.0, 5, 400, quiet)  # no city there
