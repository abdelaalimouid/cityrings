<p align="center"><a href="https://abdelaalimouid.github.io/cityrings/"><img src="docs/banner.jpg" alt="Cityrings: a street map of Chengdu, blue in the old centre and turning red, orange and yellow towards the newest streets"></a></p>

<h1 align="center">Cityrings: map posters that show how your city grew</h1>

<p align="center">
  A free map poster generator, in the browser and on the command line.<br>
  Every street is coloured by the year its area was first built up. Any place on Earth, free, no account, no API key.
</p>

<p align="center">
  <a href="https://abdelaalimouid.github.io/cityrings/"><b>Make yours in the browser</b></a> &nbsp;|&nbsp;
  <a href="#quick-start">Command line</a> &nbsp;|&nbsp;
  <a href="#gallery">Gallery</a> &nbsp;|&nbsp;
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

<p align="center">
  <a href="https://github.com/abdelaalimouid/cityrings/actions/workflows/test.yml"><img alt="Tests" src="https://github.com/abdelaalimouid/cityrings/actions/workflows/test.yml/badge.svg"></a>
  <img alt="Python 3.10 or newer" src="https://img.shields.io/badge/python-3.10%2B-4d6a96">
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/license-MIT-ef4f3c"></a>
</p>

## Why this map

A street map of your city looks the same for everybody who lives there. This one has a question in it: **how much of
your city is newer than you?**

Type a city and the year you were born. Streets that were already there turn grey. Everything that came later glows.
You see the suburb that was fields when you were at school, the coast that did not exist, the road you moved to.

<p align="center"><img src="docs/growth.gif" width="420" alt="Chengdu growing street by street from 1985 to 2015"></p>

- **It tells a story.** A poster, an animation or a video of 30 years of growth, measured from satellite images.
- **It is personal.** Your year, your words, your colours, a ring around your home.
- **It goes down to the house.** Zoom in and each building has its own colour.
- **It is honest.** When the satellite data has a gap or a fault, the poster says so.

## Gallery

<table>
  <tr>
    <td><img src="docs/examples/dubai.jpg" alt="Palm Jumeirah and Dubai Marina, style paper"></td>
    <td><img src="docs/examples/las-vegas.jpg" alt="Las Vegas, style blueprint"></td>
    <td><img src="docs/examples/casablanca.jpg" alt="Casablanca after 1994, style terracotta"></td>
    <td><img src="docs/examples/shenzhen.jpg" alt="Shenzhen, style aurora"></td>
  </tr>
  <tr>
    <td><img src="docs/examples/istanbul.jpg" alt="Istanbul, style candy"></td>
    <td><img src="docs/examples/seville.jpg" alt="Seville with a ring where a couple met, style forest"></td>
    <td><img src="docs/examples/paris.jpg" alt="The centre of Paris with every building, style noir"></td>
    <td><img src="docs/examples/cairo.jpg" alt="Cairo in the user's own colours"></td>
  </tr>
</table>

<details>
<summary>The commands behind these eight posters</summary>

```
cityrings 25.1230,55.1542 --radius 3.5 --title Dubai --style paper
cityrings Las Vegas --style blueprint
cityrings Casablanca --since 1994 --style terracotta
cityrings Shenzhen --style aurora
cityrings Istanbul --style candy
cityrings Seville --radius 5 --line "Where we met" --mark 37.3772,-5.9869 --style forest
cityrings 48.8606,2.3376 --radius 2.5 --title Paris --style noir
cityrings Cairo --colors "#1b1030,#6a4c93,#ff6b6b,#ffe66d"
```
</details>

All eight styles, with `cityrings Marrakech --style all`:

![Marrakech in the styles ember, paper, noir, blueprint, aurora, terracotta, forest and candy](docs/styles.jpg)

## Quick start

**In the browser.** [Open the website](https://abdelaalimouid.github.io/cityrings/), type a city, drag and zoom, and
save. It works on a phone too.

**On your computer**, with [uv](https://docs.astral.sh/uv/getting-started/installation/):

```
uvx --from git+https://github.com/abdelaalimouid/cityrings cityrings "Mexico City"
```

To keep the command, with Python 3.10 or newer:

```
pip install git+https://github.com/abdelaalimouid/cityrings
cityrings "Mexico City"
```

The first poster of a region takes longer, because it downloads a few small data files and keeps them.
If the server with the years is down, the command uses the ready maps of the website, which cover 1,674 cities and are slightly coarser.

## What people make with it

| | |
|---|---|
| **A gift.** The city as it was when they were born, met or moved in | `cityrings Tangier --since 1995 --mark 35.7595,-5.834 --title "Our Tangier"` |
| **A wall print** at A3, or at any size you need | `cityrings Chengdu --size a3 -o chengdu.pdf` |
| **A wallpaper** for a phone or a computer | `cityrings Istanbul --size phone --style aurora` |
| **A short film** for a talk, a lesson or a post | `cityrings Hanoi --animate` |
| **A neighbourhood**, house by house | `cityrings 48.8575,2.3590 --radius 2 --title "Le Marais"` |
| **Laser cutting, screen printing, plotting.** An SVG with one layer for each five years | `cityrings Fes -o fes.svg` |
| **Lessons and reports.** Built-up area in km² for every year | `cityrings Nairobi -o nairobi.csv` |

## Options

| Option | Meaning |
|---|---|
| `--since YEAR` | Show what is newer than this year, 1986 to 2010 |
| `--mark LAT,LON` | Put a ring around a place, and say when it was first built up |
| `--radius KM` | From the centre to the side, 2 to 40. Left out, it fits the city. At 5 or less, buildings appear |
| `--style NAME` | `ember`, `paper`, `noir`, `blueprint`, `aurora`, `terracotta`, `forest`, `candy`, or `all` |
| `--colors LIST` | Your own colours: the background, then two or more for the years, oldest first |
| `--size SIZE` | `poster`, `a3`, `square`, `phone`, `desktop`, or pixels such as `5400x7200` |
| `--title TEXT`, `--line TEXT` | Your own words |
| `--font FILE` | Another font, such as [Noto](https://fonts.google.com/noto) for Japanese, Arabic or Hindi letters |
| `--animate` | Make a GIF |
| `--output FILE` | `.png`, `.pdf`, `.svg`, `.gif` or `.csv` |

Places can be a name (`Paris, Texas` if it is a common one) or a latitude and a longitude.

## Is it the right tool for you?

Choose Cityrings if you want to see **when** a place was built. If you want a classic street map, two good projects do
that: [maptoposter](https://github.com/originalankur/maptoposter), a Python script with many themes, and
[Terraink](https://github.com/yousifamanuel/terraink), a web editor with many layouts, markers and GPX routes.

## What the years can and cannot tell you

They come from satellite images of 1985 to 2015, in squares about 30 m wide.

- **The year belongs to the land, not to the house.** A tower on the site of an old factory has the factory's year, and a
  street has the year of the area around it.
- **Old cities are mostly one colour.** Everything built by 1985 looks the same. Only 2% of central Paris is later.
- **Some places have a gap or a fault.** Nothing in Kinshasa is dated 1986 to 2001, and 34% of Singapore is dated 1986
  alone. The tool notices this and says it on the poster.
- **The streets are today's**, and the years end in 2015. What was built since then has the colour of empty land.

The percentage is a share of the built-up area on the map, so it changes when you move or zoom.

## Your city is missing on the website?

The command works everywhere. For the website, [ask for your town](https://github.com/abdelaalimouid/cityrings/issues/new?template=city.yml):
once the request is accepted, its page appears by itself.

## Contributing

Posters, styles, bug reports and code are all welcome. [CONTRIBUTING.md](CONTRIBUTING.md) shows how to add
a style in one line and what each file does. If you use the maps in research, see [CITATION.cff](CITATION.cff).

## Credits

- Years: [World Settlement Footprint Evolution](https://download.geoservice.dlr.de/WSF_EVO/), German Aerospace Center
  (DLR), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), recoloured and cropped here
- Streets, buildings, water and parks: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors,
  © [OpenMapTiles](https://openmaptiles.org/), served by [OpenFreeMap](https://openfreemap.org/)
- City names: [GeoNames](https://www.geonames.org), CC BY 4.0
- Font: [Figtree](https://github.com/erikdkennedy/figtree), SIL Open Font License

**Your posters are yours to use, sell and print. Keep the credit line on them**, because the map data requires it.
The code is under the [MIT License](LICENSE).
