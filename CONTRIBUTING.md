# Help to make Cityrings better

Every kind of help counts: a picture of your city, a bug report, a new style, a better sentence.

## Show your poster

Post it in [Discussions](https://github.com/abdelaalimouid/cityrings/discussions). Good ones go into the README, with your name.

## Add a city to the website

[Ask for it](https://github.com/abdelaalimouid/cityrings/issues/new?template=city.yml). Once the request is accepted,
a script measures the city and puts its page online by itself.

## Add a style

A style is one entry in `STYLES` in [cityrings/poster.py](cityrings/poster.py). The website uses the same list.

```python
"ember": dict(page="#090c16", water="#13213c", park="#0f1e1b", rural="#26304a", old="#7f95b8",
              ink="#f6f1e7", quiet="#a3adc2", ramp=["#b0235f", "#e8453c", "#ff8a3d", "#ffc759", "#fff3c4"])
```

`ramp` runs from 1986 to 2015. It must only get lighter, or only darker, so that the order of the years survives in
black and white. A test checks this, and that the words can be read. Try your colours first with
`cityrings Fes --colors "page,oldest,...,newest"`.

## Change the code

```
git clone https://github.com/abdelaalimouid/cityrings
cd cityrings
uv run cityrings Fes
uv run pytest            # needs no network
uv run ruff check        # finds unused and risky code
```

| File | What it does |
|---|---|
| `cityrings/places.py` | Finds a city by name, in any script |
| `cityrings/tiles.py` | Downloads the satellite data and samples it |
| `cityrings/streets.py` | Downloads and reads street tiles |
| `cityrings/growth.py` | Measures the growth, and notices when the data cannot be trusted |
| `cityrings/poster.py` | Styles, sizes, layout and drawing |
| `cityrings/files.py` | SVG and CSV files |
| `cityrings/cli.py` | The command |
| `site/` | The website. `streets.js` and `poster.js` follow the Python files of the same name |
| `tools/` | Scripts that build the website and the pictures in the README |

To see the website on your computer:

```
uv run tools/build_site_data.py site-data "Fes"
uv run tools/build_site_data.py site-data "Chengdu"      # the start page needs it
uv run tools/build_site.py site-data site-built
python3 -m http.server --directory site-built
```

## Versions

A version has three numbers, such as 1.4.2:

- The last one goes up for fixes: 1.4.3
- The middle one goes up for new features: 1.5.0
- The first one goes up when a command that worked before no longer works the same way: 2.0.0

To release a version, change the number in `pyproject.toml` and `CITATION.cff` and name the changes in `CHANGELOG.md`.
Then publish a release on GitHub with the tag `v1.5.0`. That tests the package and puts it on PyPI.

## Large changes

Before a large change, open an issue, so that nobody works for nothing. Both data services are free and run by small
teams: download one satellite tile at a time and at most four street tiles, and never copy whole regions.
