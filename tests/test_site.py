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
