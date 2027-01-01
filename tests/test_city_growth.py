"""Offline tests: the tiles are small made-up ones, so nothing is downloaded."""
import numpy as np
import pytest
import rasterio

from PIL import Image

from city_growth import places, tiles, water
from city_growth.cli import main, parse
from city_growth.growth import Growth, fitting_radius
from city_growth.poster import STYLES, colours


def growth(by_1985, yearly, region=None):
    """A Growth from the built-up pixels of 1985 and of each later year."""
    counts = [by_1985, *yearly, *[0] * (30 - len(yearly))]
    years = np.repeat(np.arange(1985, 2016, dtype="uint16"), counts)
    return Growth(years, np.ones(years.shape, bool), region)


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Four tiles that meet at 0, 0. Each pixel's year says which tile's ground it lies on."""
    monkeypatch.setenv("CITY_GROWTH_CACHE", str(tmp_path))
    monkeypatch.setattr(tiles, "fetch", lambda url, say: pytest.fail(f"tried to download {url}"))
    monkeypatch.setattr(tiles, "existing_tiles", lambda: {"-2_-2", "-2_0", "0_-2", "0_0"})
    monkeypatch.setattr(water, "_square", lambda col, row, say: np.full((2000, 2000), col < 360))  # sea in the west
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
    assert g.headline() == "40% of the built-up area in this circle appeared after 1985."


def test_old_city_is_flagged():
    g = growth(9300, [23] * 30)
    assert g.headline().startswith("Only 7%") and "one colour" in " ".join(g.warnings(16))


def test_faulty_year_is_flagged():
    g = growth(3850, [3360, 540, 220] + [75] * 27)
    assert g.spike[0] == 1986 and "the early years are not reliable" in g.headline()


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
    assert g.old_until == 2001 and "after 2001. Earlier dates are missing." in g.headline()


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


def test_unknown_city_suggests_others():
    with pytest.raises(places.NotFound, match="Casablanca, Casablanca-Settat, Morocco"):
        places.search("Casablnca")


@pytest.mark.parametrize("argv", [["-33.9,18.4"], ["-33.9", "18.4"], ["-33.9, 18.4"]])
def test_coordinates_in_any_form(argv):
    assert parse(argv).place == ["-33.9", "18.4"]


def test_water_lies_on_the_same_points(world):
    sea = water.read_water(0, 0, 10, 400)
    assert sea[:, :200].all() and not sea[:, 200:].any()


def test_water_that_cannot_be_read_does_not_stop_the_poster(world, monkeypatch, capsys):
    def broken(*_):
        raise rasterio.errors.RasterioIOError("no network")
    monkeypatch.setattr(water, "_square", broken)
    assert main(["0", "0", "--radius", "5", "-o", str(world / "dry.png")]) == 0
    assert "sea and land look the same" in capsys.readouterr().out


@pytest.mark.parametrize("name", STYLES)
def test_later_years_only_get_lighter_or_darker(name):
    light = colours(STYLES[name])[1986:] @ [0.2126, 0.7152, 0.0722]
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
    assert film.size == (720, 960) and film.n_frames >= 5  # years without change share a frame


def test_mistakes_give_one_clear_line(capsys):
    assert main(["Nowhereville"]) == 1
    assert capsys.readouterr().err.startswith("city-growth: No city called 'Nowhereville'")
