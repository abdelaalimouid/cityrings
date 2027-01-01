# city-growth

Type a city, get a poster of how it grew, coloured by the year each part was built.

![Posters of Chengdu, Casablanca, Dubai, Marrakech, Bengaluru and Tangier](docs/preview.jpg)

```
city-growth Casablanca
```

More posters are in [docs/examples](docs/examples).

## Install

You need Python 3.10 or newer. From this folder:

```
pip install .
```

## Use

```
city-growth Fes                                    a city
city-growth Paris, Texas --style paper             a city with a common name, on light paper
city-growth 25.17 55.24                            a latitude and a longitude
city-growth 30.146 31.30 --title "North Cairo" --radius 16
```

| Option | Meaning |
|---|---|
| `--radius KM` | Radius of the circle, 2 to 60. Left out, it fits the city, 16 at most. |
| `--style` | `night` (default) or `paper` |
| `--title TEXT` | Title on the poster |
| `--output FILE` | PNG file to write |

Posters are 2400 x 3200 pixels. The first poster of a region downloads 1 to 4 data tiles of a few MB each.
They are kept in `~/.cache/city-growth`. Set `CITY_GROWTH_CACHE` to keep them elsewhere.

If the city sits badly in the circle, give coordinates to move the centre.

## What the data can and cannot show

The years come from satellite images taken from 1985 to 2015, in pixels about 30 m wide. The tool warns you about
three weak points, and the poster stays honest about them:

- **Old cities look flat.** Everything built by 1985 has one colour. Only 6% of Paris is later.
- **Some places have a gap.** Nothing in Kinshasa is dated 1986 to 2001. The legend then says "by 2001", not "by 1985".
- **Some places have a faulty year.** 34% of Singapore is dated 1986 alone. The poster says the early years are not reliable.

The percentage is the share of the built-up area inside the circle, so it changes with the radius and the centre.

## Credits

- Years: [World Settlement Footprint Evolution](https://download.geoservice.dlr.de/WSF_EVO/), German Aerospace Center
  (DLR), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Recoloured and cropped here. Keep the credit line on the poster.
- City names: [GeoNames](https://www.geonames.org), CC BY 4.0
- Font: [Figtree](https://github.com/erikdkennedy/figtree), SIL Open Font License
