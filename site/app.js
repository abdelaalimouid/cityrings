// Draws a city from one small grey image, in which each pixel holds 4 * (years after 1984 + 32 if water).
const $ = id => document.getElementById(id);
const page = document.documentElement;
const root = new URL(page.dataset.root, location.href).href;
const STYLES = JSON.parse($("styles").textContent);
const LAST = 2015, SIZE = 960;
const canvas = $("map"), input = $("city"), list = $("matches"), slider = $("until");

const first = JSON.parse($("first").textContent);
let city = first;
let cities = [city], pixels = null, shown = LAST, timer = 0, look = "night", loading = 0;
const listed = fetch(root + "cities.json").then(r => r.json()).then(all => (cities = all), () => cities);

// Colours

const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));

function yearColours(style) {
  const stops = style.ramp.map(rgb);
  return Array.from({ length: 30 }, (_, i) => {
    const at = i / 29 * (stops.length - 1), k = Math.min(Math.floor(at), stops.length - 2);
    return stops[k].map((c, j) => Math.floor(c + (stops[k + 1][j] - c) * (at - k)));
  });
}

function setLook(name) {
  look = STYLES[name] ? name : "night";
  const style = STYLES[look], [r, g, b] = rgb(style.page);
  for (const part of ["page", "disc", "water", "old", "ink", "quiet"]) page.style.setProperty("--" + part, style[part]);
  page.style.setProperty("--mark", style.ramp[2]);
  page.style.setProperty("--scheme", r + g + b < 384 ? "dark" : "light");
  for (const option of $("looks").querySelectorAll("input")) option.checked = option.value === look;
  show(shown);
}

// The map

async function readMap(slug) {
  const answer = await fetch(`${root}maps/${slug}.png`);
  if (!answer.ok) throw new Error("no map");
  const image = await createImageBitmap(await answer.blob(), { colorSpaceConversion: "none" });
  const scratch = new OffscreenCanvas(SIZE, SIZE).getContext("2d", { willReadFrequently: true });
  scratch.drawImage(image, 0, 0);
  const data = scratch.getImageData(0, 0, SIZE, SIZE).data, values = new Uint8Array(SIZE * SIZE);
  for (let i = 0; i < values.length; i++) values[i] = Math.round(data[4 * i] / 4);
  return values;
}

function paintMap(target, year) {
  const style = STYLES[look], ramp = yearColours(style);
  const pack = ([r, g, b]) => (255 << 24 | b << 16 | g << 8 | r) >>> 0;
  const table = Uint32Array.from({ length: 64 }, (_, value) => {
    const built = value % 32 && value % 32 + 1984;
    if (!built || built > year) return pack(rgb(value >= 32 ? style.water : style.disc));
    return pack(built > 1985 ? ramp[built - 1986] : rgb(style.old));
  });
  const image = new ImageData(SIZE, SIZE), out = new Uint32Array(image.data.buffer);
  for (let i = 0; i < out.length; i++) out[i] = table[pixels[i]];
  target.putImageData(image, 0, 0);
}

function show(year) {
  shown = Math.min(LAST, Math.max(city.old, year));
  slider.value = shown;
  slider.setAttribute("aria-valuetext", shown === city.old ? `by ${shown}` : String(shown));
  $("year").textContent = shown;
  const empty = STYLES[look].disc;
  const cells = yearColours(STYLES[look]).map((c, i) => i + 1986 > city.old && i + 1986 <= shown ? `rgb(${c})` : empty);
  $("ramp").style.background = `linear-gradient(90deg, ${cells.map((c, i) => `${c} ${i / .3}% ${(i + 1) / .3}%`)})`;
  if (pixels) paintMap(canvas.getContext("2d"), shown);
}

// Playing

function stop() {
  clearTimeout(timer);
  timer = 0;
  $("play").textContent = "Play";
}

function play() {
  stop();
  $("play").textContent = "Pause";
  if (shown >= LAST) show(city.old);
  const step = () => {
    if (shown >= LAST) return stop();
    show(shown + 1);
    timer = setTimeout(step, 130);
  };
  timer = setTimeout(step, shown === city.old ? 700 : 0);
}

const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

// Changing city

function describe(changed) {
  input.value = city.name;
  fitName();
  if (changed) $("heading").textContent = `How ${city.name} grew from 1985 to 2015`;
  if (changed) document.title = `How ${city.name} grew, 1985 to 2015: animated map and poster`;
  const side = (value, plus, minus) => `${Math.abs(value).toFixed(2)}° ${value < 0 ? minus : plus}`;
  $("where").textContent = `${city.country === city.name ? "" : city.country + ", "}${side(city.lat, "N", "S")}, ${side(city.lon, "E", "W")}`;
  $("note").textContent = city.note;
  $("old").textContent = `by ${city.old}`;
  $("start").classList.toggle("gone", city.old > 1985);
  canvas.setAttribute("aria-label", `Map of ${city.name}, coloured by the year each part was first built up. ${city.note}`);
}

function fitName() {
  input.style.fontSize = "";
  let size = parseFloat(getComputedStyle(input).fontSize);
  while (input.scrollWidth > input.clientWidth && size > 24) input.style.fontSize = (size -= 2) + "px";
}

async function open(next, keepAddress) {
  const turn = ++loading;
  stop();
  close();
  $("status").textContent = "";
  let values;
  try {
    values = await readMap(next.slug);
  } catch {
    if (turn === loading) $("status").textContent = `The map of ${next.name} did not load. Check your connection and choose it again.`;
    input.value = city.name;
    return;
  }
  if (turn !== loading) return; // another city was chosen meanwhile
  [city, pixels] = [next, values];
  describe(next.slug !== first.slug);
  if (!keepAddress) history.pushState(null, "", address());
  show(calm ? LAST : city.old);
  if (!calm) play();
}

const address = () => `${root}${city.slug}/${look === "night" ? "" : "?style=" + look}`;

addEventListener("popstate", async () => {
  await listed;
  const slug = location.href.slice(root.length).split(/[/?#]/)[0];
  const next = cities.find(c => c.slug === slug) || first;
  if (next.slug !== city.slug) open(next, true);
});

// Searching

const plain = text => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
let options = [], active = -1;

function close() {
  list.hidden = true;
  input.setAttribute("aria-expanded", "false");
  input.removeAttribute("aria-activedescendant");
}

function mark(index) {
  active = index;
  [...list.children].forEach((item, i) => item.role === "option" && item.setAttribute("aria-selected", i === index));
  if (index >= 0) {
    input.setAttribute("aria-activedescendant", list.children[index].id);
    list.children[index].scrollIntoView({ block: "nearest" });
  }
}

function suggest() {
  const wanted = plain(input.value);
  const rank = c => {
    const names = [plain(c.name), ...(c.also || [])];
    if (names.includes(wanted)) return 0;
    if (names[0].startsWith(wanted)) return 1;
    if (names.some(n => n.startsWith(wanted))) return 2;
    if (plain(c.country).startsWith(wanted)) return 3;
    return names[0].includes(" " + wanted) ? 4 : 9;
  };
  options = wanted ? cities.map(c => [rank(c), c]).filter(([r]) => r < 9)
    .sort(([a, x], [b, y]) => a - b || y.population - x.population).slice(0, 8).map(([, c]) => c) : [];
  list.replaceChildren(...options.map((c, i) => {
    const item = document.createElement("li"), country = document.createElement("span");
    item.id = `match${i}`;
    item.role = "option";
    country.textContent = c.country;
    item.append(c.name, country);
    item.addEventListener("pointerdown", event => { event.preventDefault(); choose(c); });
    return item;
  }));
  if (wanted && !options.length) {
    const item = document.createElement("li"), link = document.createElement("a");
    item.className = "none";
    link.href = "#anywhere";
    link.textContent = "Make it with the command-line tool";
    link.addEventListener("pointerdown", event => event.preventDefault());
    link.addEventListener("click", () => { input.value = city.name; fitName(); close(); });
    item.append(`“${input.value.trim()}” is not on this site. `, link, ".");
    list.append(item);
  }
  list.hidden = !wanted;
  input.setAttribute("aria-expanded", String(!list.hidden));
  mark(options.length ? 0 : -1);
}

function choose(next) {
  input.blur();
  open(next);
}

input.addEventListener("focus", () => input.select());
input.addEventListener("input", () => { fitName(); suggest(); });
input.addEventListener("blur", () => { input.value = city.name; fitName(); setTimeout(close, 150); });
input.addEventListener("keydown", event => {
  if (event.key === "Escape") return input.blur();
  if (list.hidden || !options.length) return;
  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    mark((active + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length);
  } else if (event.key === "Enter") choose(options[active]);
});

// Saving: the same layout as city_growth/poster.py, on a sheet of 2400 x 3200

function drawPoster(pen, scale, year, map) {
  const style = STYLES[look], text = (words, x, y, size, weight, colour, align = "left") => {
    pen.font = `${weight} ${size}px Figtree, system-ui, sans-serif`;
    pen.fillStyle = colour;
    pen.textAlign = align;
    pen.fillText(words, x, y);
  };
  pen.setTransform(scale, 0, 0, scale, 0, 0);
  pen.fillStyle = style.page;
  pen.fillRect(0, 0, 2400, 3200);
  pen.save();
  pen.beginPath();
  pen.arc(1200, 1200, 1040, 0, 7);
  pen.clip();
  pen.imageSmoothingQuality = "high";
  pen.drawImage(map, 160, 160, 2080, 2080);
  pen.restore();

  let size = 218;
  pen.font = `700 ${size}px Figtree, system-ui, sans-serif`;
  size = Math.min(size, size * 2080 / pen.measureText(city.name).width);
  text(city.name, 156, 2555, size, 700, style.ink);
  text($("where").textContent, 160, 2684, 55, 450, style.quiet);
  pen.fillStyle = style.old;
  pen.fillRect(160, 2790, 300, 56);
  const cell = 1760 / 30;
  yearColours(style).forEach((c, i) => {
    pen.fillStyle = i + 1986 > city.old && i + 1986 <= year ? `rgb(${c})` : style.disc;
    pen.fillRect(480 + i * cell, 2790, cell + .5, 56);
  });
  text(`by ${city.old}`, 160, 2913, 47, 450, style.ink);
  for (const [label, x, align] of [[1986, 480, "left"], [1995, 480 + 9.5 * cell, "center"], [2005, 480 + 19.5 * cell, "center"], [2015, 2240, "right"]])
    text(label, x, 2913, 47, 450, label <= city.old ? style.quiet : style.ink, align);
  text(city.note, 160, 3028, 55, 450, style.ink);
  text(`Circle ${2 * city.radius} km across. Data: World Settlement Footprint Evolution, DLR, CC BY 4.0.${city.water ? " Water: EC JRC/Google." : ""}`,
    160, 3106, 37, 450, style.quiet);
}

function save(blob, ending) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = `${city.slug}-${look}.${ending}`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  $("status").textContent = `Saved ${link.download}`;
}

function sheet(scale) {
  const paper = document.createElement("canvas"), map = document.createElement("canvas");
  [paper.width, paper.height, map.width, map.height] = [2400 * scale, 3200 * scale, SIZE, SIZE];
  return [paper, paper.getContext("2d"), map];
}

$("poster").addEventListener("click", async () => {
  if (!pixels) return;
  await document.fonts.ready;
  const [paper, pen, map] = sheet(1);
  paintMap(map.getContext("2d"), LAST);
  drawPoster(pen, 1, LAST, map);
  paper.toBlob(blob => save(blob, "png"), "image/png");
});

$("video").addEventListener("click", async () => {
  const kind = ["video/mp4;codecs=avc1.640028", "video/mp4", "video/webm;codecs=vp9", "video/webm"]
    .find(type => window.MediaRecorder?.isTypeSupported(type));
  if (!kind) return void ($("status").textContent = "This browser cannot record video. The command-line tool makes animated GIFs.");
  if (!pixels) return;
  await document.fonts.ready;
  stop();
  const controls = document.querySelectorAll("button, #looks input, #city, #until");
  controls.forEach(c => (c.disabled = true));
  const scale = .45, [paper, pen, map] = sheet(scale), start = city.old;
  const frame = year => {
    if (year !== frame.year) paintMap(map.getContext("2d"), year);
    frame.year = year;
    drawPoster(pen, scale, year, map);
    pen.fillStyle = STYLES[look].ink;
    pen.font = "700 130px Figtree, system-ui, sans-serif";
    pen.textAlign = "left";
    pen.fillText(year, 160, 255);
  };
  frame(start);
  const recorder = new MediaRecorder(paper.captureStream(30), { mimeType: kind, videoBitsPerSecond: 12e6 }), parts = [];
  recorder.ondataavailable = event => parts.push(event.data);
  const finished = new Promise(done => (recorder.onstop = done));
  recorder.start();
  const began = performance.now(), length = 1000 + 130 * (LAST - start) + 2500;
  await new Promise(done => {
    const clock = setInterval(() => {
      const passed = performance.now() - began;
      frame(Math.min(LAST, Math.max(start, start + Math.floor((passed - 1000) / 130) + 1)));
      $("status").textContent = `Recording, ${Math.max(0, Math.ceil((length - passed) / 1000))} seconds left`;
      if (passed >= length) done(clearInterval(clock));
    }, 1000 / 30);
  });
  recorder.stop();
  await finished;
  controls.forEach(c => (c.disabled = false));
  save(new Blob(parts, { type: kind }), kind.includes("mp4") ? "mp4" : "webm");
});

$("share").addEventListener("click", async () => {
  const link = { title: document.title, text: `${city.name}: ${city.note}`, url: address() };
  try {
    if (navigator.share && matchMedia("(pointer: coarse)").matches) return await navigator.share(link);
    await navigator.clipboard.writeText(link.url);
    $("status").textContent = "Link copied";
  } catch (error) {
    if (error.name !== "AbortError") $("status").textContent = `Copy this link: ${link.url}`;
  }
});

// Start

for (const [name, style] of Object.entries(STYLES)) {
  const option = document.createElement("input");
  Object.assign(option, { type: "radio", name: "look", value: name, title: name[0].toUpperCase() + name.slice(1) });
  option.setAttribute("aria-label", option.title);
  option.style.setProperty("--sample", `radial-gradient(${style.old} 30%, ${style.ramp[1]} 31% 52%, ${style.ramp[3]} 53%)`);
  option.addEventListener("change", () => { setLook(name); history.replaceState(null, "", address()); });
  $("looks").append(option);
}
slider.addEventListener("input", () => { stop(); show(Number(slider.value)); });
$("play").addEventListener("click", () => (timer ? stop() : play()));
addEventListener("resize", fitName);
document.fonts.ready.then(fitName);
setLook(new URLSearchParams(location.search).get("style"));
describe();
open(city, true);
