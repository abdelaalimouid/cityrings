import json, pathlib, re, sys

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "tools"))
import build_site


def city(slug, name, after, **more):
    return dict(dict(slug=slug, list_name=name, name=name, country="Testland", lat=30.67, lon=104.07, radius=10, population=5, old=1985,
                     after=after, fault=0, note="A note.", shares=[1 - after, after] + [0] * 29), **more)


def test_every_city_gets_a_page_that_reads_without_scripts(tmp_path, monkeypatch):
    monkeypatch.setattr(build_site, "FEATURED", ())  # no downloads
    data, out = tmp_path / "data", tmp_path / "out"
    data.mkdir()
    cities = [city("chengdu", "Chengdu", 0.8), city("odd", 'A "B" <C>', 0.3), city("faulty", "Faulty", 0.9, fault=1986)]
    for c in cities:
        (data / f"{c['slug']}.json").write_text(json.dumps(c), encoding="utf8")
        Image.fromarray(np.full((1200, 1200), 8 * 3, "uint8")).convert("RGB").save(data / f"{c['slug']}.webp", lossless=True)
    build_site.main(data, out)

    home = (out / "index.html").read_text(encoding="utf8")
    assert home.index('href="./chengdu/"') < home.index('href="./odd/"')  # most growth first
    assert 'href="./faulty/"' not in home and "left out (1)" in home
    odd = (out / "odd" / "index.html").read_text(encoding="utf8")
    assert "<C>" not in odd and "&lt;C&gt;" in odd and "number 2 of 2" in odd
    assert "not in this list" in (out / "faulty" / "index.html").read_text(encoding="utf8")
    listed = {c["slug"]: c for c in json.loads((out / "cities.json").read_text(encoding="utf8"))}
    assert (listed["chengdu"]["rank"], listed["chengdu"]["share"]) == (1, "80%") and "rank" not in listed["faulty"]
    for c in cities:
        page = (out / c["slug"] / "index.html").read_text(encoding="utf8")
        assert not re.search(r"\$\{?\w", page) and "A note." in page
        assert json.loads(re.search(r'id="first">(.*?)</script>', page)[1])["slug"] == c["slug"]
        assert Image.open(out / "previews" / f"{c['slug']}.jpg").size == (1200, 630)
    assert "Search all 3 cities" in (out / "404.html").read_text(encoding="utf8")
    assert (out / "sitemap.xml").read_text().count("<loc>") == 4


def test_a_request_is_read_as_a_name_and_nothing_else():
    import build_site_data

    form = "### City and country\r\n\r\n{}\r\n\r\n### Anything else?\r\n\r\n_No response_"
    assert build_site_data.requested(form.format("Ifrane, Morocco")) == "Ifrane, Morocco"
    for text in ("", "$(date)\r\nsecond line", "1234", "a" * 200):
        with pytest.raises(SystemExit):
            build_site_data.requested(form.format(text))


def test_cities_with_one_name_show_their_region():
    cities = [city("suzhou", "Suzhou", 0.8, country="China", lat=31.3041, lon=120.5954), city("suzhou-china", "Suzhou", 0.5, country="China", lat=33.6361, lon=116.9789),
              city("chengdu", "Chengdu", 0.8, country="China")]
    build_site.add_other_names(cities)
    assert [c["area"] for c in cities] == ["Jiangsu, China", "Anhui, China", "China"]


def test_the_words_next_to_a_name_can_be_searched_too(monkeypatch):
    places = [(build_site.places.Place(name, name, "", "", "XX", 1.0, 2.0, 9000), other) for name, other in (("New Town", "Nova"), ("Old Port", "Vieux Port"))]
    monkeypatch.setattr(build_site.places, "_rows", lambda: places)
    cities = [city("new-town", "New Town", 0.3, country="Old Port", lat=1, lon=2), city("plain", "Plain", 0.3, country="", lat=9, lon=9)]
    build_site.add_other_names(cities)
    assert cities[0]["also"] == ["New Town", "Nova", "Old Port", "Vieux Port"] and [c["area"] for c in cities] == ["Old Port", ""]
    assert build_site.commas("Plain", "") == "Plain" and build_site.commas("Singapore", "Singapore") == "Singapore"


def test_maps_keep_every_single_place(tmp_path, monkeypatch):
    import build_site_data

    years = np.zeros((1200, 1200), "uint16")
    years[100, 100], years[500:600, 500:600], years[550, 550] = 2003, 1985, 2015  # lone cells, which smoothing would remove
    monkeypatch.setattr(build_site_data, "read_circle", lambda *_: (years, years > 0))
    build_site_data.save_map(30, 104, 10, tmp_path / "a.webp")
    codes = np.asarray(Image.open(tmp_path / "a.webp").convert("L")) // 8
    assert (np.where(codes > 0, codes.astype(int) + 1984, 0) == years).all()
