# city-growth

**Type a city and watch it grow, year by year, from satellite data.** Save it as an animation or a poster.

![Chengdu, Dubai and Hanoi growing from 1985 to 2015](docs/growth.gif)

Each colour is the year in which satellites first saw a place as built up. It works for any place on Earth, needs no
account or API key, and finds 70,000 cities by name.

**[Try it in your browser](https://abdelaalimouid.github.io/city-growth/)**, or make print-size posters on your computer:

```
uvx --from git+https://github.com/abdelaalimouid/city-growth city-growth Casablanca
```

![The five styles: night, paper, aurora, blueprint and wood](docs/styles.jpg)

## Install

The line above needs only [uv](https://docs.astral.sh/uv/getting-started/installation/). To keep the command, with
Python 3.10 or newer:

```
pip install git+https://github.com/abdelaalimouid/city-growth
```

## Use

```
city-growth Fes                                    a poster
city-growth Hanoi --animate                        a GIF that grows year by year
city-growth Paris, Texas --style wood              a city with a common name, in another style
city-growth 25.17 55.24                            a latitude and a longitude
city-growth 30.146 31.30 --title "North Cairo" --radius 16
```

| Option | Meaning |
|---|---|
| `--style` | `night` (default), `paper`, `blueprint`, `wood` or `aurora` |
| `--animate` | Make a GIF of 720 x 960 pixels instead of a poster |
| `--radius KM` | Radius of the circle, 2 to 60. Left out, it fits the city, 16 at most |
| `--title TEXT` | Title on the poster |
| `--output FILE` | `.png` or `.gif` file to write |

Posters are 2400 x 3200 pixels, which prints well at 20 x 27 cm. The first poster of a region downloads 1 to 4 data
files of a few MB each and keeps them in `~/.cache/city-growth`. Set `CITY_GROWTH_CACHE` to keep them elsewhere.

If the city sits badly in the circle, give coordinates to move the centre. More pictures are in
[docs/examples](docs/examples).

## What the data can and cannot show

The years come from satellite images taken from 1985 to 2015, in pixels about 30 m wide. The tool warns you about the
weak points, and the poster stays honest about them:

- **Old cities look flat.** Everything built by 1985 has one colour. Only 6% of Paris is later.
- **Rebuilt areas keep their first colour.** The year is when land was first built up, not the age of the building there now.
- **Some places have a gap.** Nothing in Kinshasa is dated 1986 to 2001. The legend then says "by 2001", not "by 1985".
- **Some places have a faulty year.** 34% of Singapore is dated 1986 alone. The poster says the early years are not reliable.
- **It ends in 2015.**

The percentage is the share of the built-up area inside the circle, so it changes with the radius and the centre.

## Work on it

```
uv run pytest -n auto                                       run the tests, which need no network
uv run tools/build_site_data.py site-data 320               prepare the cities for the website
uv run tools/build_site.py site-data site-built             build the website
```

To ask for a city on the website, [open an issue](https://github.com/abdelaalimouid/city-growth/issues/new?template=city.yml).

## Credits

- Years: [World Settlement Footprint Evolution](https://download.geoservice.dlr.de/WSF_EVO/), German Aerospace Center
  (DLR), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Recoloured and cropped here. Keep the credit line on the poster.
- Water: [Global Surface Water](https://global-surface-water.appspot.com/), EC JRC/Google
- City names: [GeoNames](https://www.geonames.org), CC BY 4.0
- Font: [Figtree](https://github.com/erikdkennedy/figtree), SIL Open Font License

The code is under the [MIT License](LICENSE).
