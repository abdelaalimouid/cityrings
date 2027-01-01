# city-growth

**How much of your city is newer than you?** Type a city, pick the year you were born, and watch it grow from satellite
data. Save it as an animation, a poster, or a drawing in layers.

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

## What people make with it

| | |
|---|---|
| **A personal gift.** Everything from before a birth, a wedding or a move turns grey, and a ring marks the home | `city-growth Tangier --since 1995 --mark 35.7595 -5.834 --title "Our Tangier"` |
| **A short film of a city** for a talk, a lesson or a post | `city-growth Hanoi --animate` |
| **A wall print**, as a PDF at A3 | `city-growth Chengdu --size a3 -o chengdu.pdf` |
| **A wallpaper** for a phone or a desktop | `city-growth Istanbul --size phone --style blueprint` |
| **Laser cutting, screen printing, plotting.** An SVG with one layer for each five years | `city-growth Fes -o fes.svg` |
| **Lessons and reports.** Built-up area in km² for every year, as a table | `city-growth Nairobi -o nairobi.csv` |

![Dubai as a desktop wallpaper, with a skyline of bars: the taller the bar, the more was built that year](docs/desktop.jpg)

## Use

```
city-growth Fes                                    a poster
city-growth Paris, Texas --style wood              a city with a common name, in another style
city-growth 25.17 55.24                            a latitude and a longitude
city-growth Agadir --colors "#f7f7f2,#8ecae6,#023047"
```

| Option | Meaning |
|---|---|
| `--since YEAR` | Show what is newer than this year, 1986 to 2010 |
| `--mark LAT LON` | Put a ring around a place, and say when it was first built up |
| `--style` | `night` (default), `paper`, `blueprint`, `wood` or `aurora` |
| `--colors LIST` | Your own colours: the background, then two or more for the years, oldest first |
| `--size` | `poster` 2400 x 3200 (default), `a3` 3508 x 4961, `phone` 1440 x 3120 or `desktop` 3840 x 2160 |
| `--title TEXT` | Title on the poster |
| `--radius KM` | Radius of the circle, 2 to 60. Left out, it fits the city, 16 at most |
| `--animate` | Make a GIF |
| `--output FILE` | `.png`, `.pdf`, `.svg`, `.gif` or `.csv` file to write |

The bars above the years are a skyline of the city's growth: the taller the bar, the more was first built up that year.

The first poster of a region downloads 1 to 4 data files of a few MB each and keeps them in `~/.cache/city-growth`.
Set `CITY_GROWTH_CACHE` to keep them elsewhere. If the city sits badly in the circle, give coordinates to move the
centre. More pictures are in [docs/examples](docs/examples).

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
