// Draws a city from one small grey image, in which each pixel holds 4 * (years after 1984 + 32 if water).
const $ = id => document.getElementById(id);
const page = document.documentElement;
const root = new URL(page.dataset.root, location.href).href;
const STYLES = JSON.parse($("styles").textContent);
const LAST = 2015, SIZE = 960;
const plain = text => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
const canvas = $("map"), input = $("city"), list = $("matches"), slider = $("until");

const first = JSON.parse($("first").textContent);
const SIZES = JSON.parse($("sizes").textContent);
const opening = [$("heading").textContent, document.title], hint = $("spot").textContent;
let city = first;
let cities = [city], pixels = null, shown = LAST, timer = 0, loading = 0;
let look = "night", since = 1985, mark = null; // mark: a place on the disc, from -1 to 1 each way
const listed = fetch(root + "cities.json").then(r => r.json()).then(all => {
  for (const c of all) c.keys = [c.name, ...c.also].map(plain);
  cities = all;
}, () => {});

// Colours. These follow city_growth/poster.py.

const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
const hex = c => "#" + c.map(v => Math.round(v).toString(16).padStart(2, "0")).join("");
const from = () => Math.max(city.old, since); // everything up to this year counts as old

function yearColours(style) { // one for each year after from()
  const stops = style.ramp.map(rgb), count = LAST - from();
  return Array.from({ length: count }, (_, i) => {
    const at = i / (count - 1) * (stops.length - 1), k = Math.min(Math.floor(at), stops.length - 2);
    return stops[k].map((c, j) => Math.floor(c + (stops[k + 1][j] - c) * (at - k)));
  });
}

function ownStyle(page, ...ramp) {
  const base = rgb(page), mix = (other, part) => hex(base.map((c, i) => c + (rgb(other)[i] - c) * part));
  const ink = base[0] * .299 + base[1] * .587 + base[2] * .114 < 128 ? "#f5f5f5" : "#161616";
  return { page, disc: mix(ink, .07), water: mix("#2b7fb0", .3), old: mix(ink, .35), ink, quiet: mix(ink, .65), ramp };
}

const pickers = [...$("own").querySelectorAll("input")];

function setLook(name) {
  STYLES.own = ownStyle(...pickers.map(p => p.value));
  look = Object.hasOwn(STYLES, name) ? name : "night";
  const style = STYLES[look], [r, g, b] = rgb(style.page);
  for (const part of ["page", "disc", "water", "old", "ink", "quiet"]) page.style.setProperty("--" + part, style[part]);
  page.style.setProperty("--mark", style.ramp[Math.floor(style.ramp.length / 2)]);
  page.style.setProperty("--scheme", r + g + b < 384 ? "dark" : "light");
  for (const option of $("looks").querySelectorAll("input")) option.checked = option.value === look;
  $("own").hidden = look !== "own";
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
  const style = STYLES[look], ramp = yearColours(style), old = from();
  const pack = ([r, g, b]) => (255 << 24 | b << 16 | g << 8 | r) >>> 0;
  const table = Uint32Array.from({ length: 64 }, (_, value) => {
    const built = value % 32 && value % 32 + 1984;
    if (!built || built > year) return pack(rgb(value >= 32 ? style.water : style.disc));
    return pack(built > old ? ramp[built - old - 1] : rgb(style.old));
  });
  const image = new ImageData(SIZE, SIZE), out = new Uint32Array(image.data.buffer);
  for (let i = 0; i < out.length; i++) out[i] = table[pixels[i]];
  target.putImageData(image, 0, 0);
}

function skyline(year) { // colour and height of each year's bar
  const style = STYLES[look], ramp = yearColours(style), old = from();
  const tallest = Math.max(...city.shares.slice(old - 1984), 1e-9);
  return Array.from({ length: 30 }, (_, i) => i + 1986 > old && i + 1986 <= year
    ? [hex(ramp[i + 1985 - old]), city.shares[i + 1] / tallest] : [style.disc, 0]);
}

function show(year) {
  shown = Math.min(LAST, Math.max(from(), year));
  slider.value = shown;
  slider.setAttribute("aria-valuetext", shown === from() ? `by ${shown}` : String(shown));
  $("year").textContent = shown;
  skyline(shown).forEach(([colour, height], i) => {
    bars[i].style.setProperty("--year", colour);
    bars[i].style.setProperty("--tall", height);
  });
  if (pixels) paintMap(canvas.getContext("2d"), shown);
}

// One place on the map

function pin(x, y, words = "") {
  mark = Math.hypot(x, y) < 1 ? [x, y] : null;
  $("pin").hidden = !mark;
  if (!mark) return void ($("spot").textContent = hint);
  $("pin").style.left = (x + 1) * 50 + "%";
  $("pin").style.top = (y + 1) * 50 + "%";
  const value = pixels[Math.floor((y + 1) / 2 * SIZE) * SIZE + Math.floor((x + 1) / 2 * SIZE)], built = value % 32;
  $("spot").textContent = words + (built > 1 && built + 1984 > city.old ? `First built up in ${built + 1984}.`
    : built ? `Built up by ${city.old}.` : value >= 32 ? "Water." : "Not built up by 2015.");
}

canvas.addEventListener("click", event => {
  if (!pixels) return;
  const box = canvas.getBoundingClientRect();
  const [x, y] = [(event.clientX - box.left) / box.width * 2 - 1, (event.clientY - box.top) / box.height * 2 - 1];
  const again = mark && Math.hypot(x - mark[0], y - mark[1]) * box.width / 2 < 14;
  again ? pin(2, 2) : pin(x, y); // a second tap on the ring takes it away
});

$("here").addEventListener("click", () => {
  if (!navigator.geolocation) return void ($("spot").textContent = "This browser does not share your location.");
  $("spot").textContent = "Finding where you are. Your location stays in this browser.";
  navigator.geolocation.getCurrentPosition(async ({ coords }) => {
    await listed;
    const place = c => {
      const north = 111.2, east = 111.32 * Math.cos(coords.latitude * Math.PI / 180);
      return [(coords.longitude - c.lon) * east / c.radius, (c.lat - coords.latitude) * north / c.radius];
    };
    const near = cities.filter(c => Math.hypot(...place(c)) < 1).sort((a, b) => Math.hypot(...place(a)) - Math.hypot(...place(b)))[0];
    if (!near) return void ($("spot").textContent = "You are outside every map on this site.");
    if (near.slug !== city.slug) await open(near);
    pin(...place(near), "Where you are: ");
  }, () => ($("spot").textContent = "Your location is not available. Tap the map instead."), { enableHighAccuracy: true, timeout: 15000 });
});

// Playing

function stop() {
  clearTimeout(timer);
  timer = 0;
  $("play").textContent = "Play";
}

function play() {
  stop();
  $("play").textContent = "Pause";
  if (shown >= LAST) show(from());
  const step = () => {
    if (shown >= LAST) return stop();
    show(shown + 1);
    timer = setTimeout(step, 130);
  };
  timer = setTimeout(step, shown === from() ? 700 : 0);
}

const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

// Changing city

const side = (value, plus, minus) => `${Math.abs(value).toFixed(2)}° ${value < 0 ? minus : plus}`;
const where = () => `${city.country === city.name ? "" : city.country + ", "}${side(city.lat, "N", "S")}, ${side(city.lon, "E", "W")}`;

function note() {
  const year = from();
  if (year === city.old || city.fault > year) return city.note;
  const after = city.shares.slice(year - 1984).reduce((a, b) => a + b, 0);
  return `${after < .2 ? "Only " : ""}${Math.round(100 * after)}% of the built-up area in this circle is newer than ${year}.`;
}

function describe() {
  const other = city.slug !== first.slug;
  input.value = city.name;
  fitName();
  $("heading").textContent = other ? `How ${city.name} grew from 1985 to 2015` : opening[0];
  document.title = other ? `How ${city.name} grew, 1985 to 2015: animated map and poster` : opening[1];
  $("where").textContent = where();
  $("note").textContent = note();
  $("old").textContent = `by ${from()}`;
  $("start").classList.toggle("gone", from() > 1985);
  canvas.setAttribute("aria-label", `Map of ${city.name}, coloured by the year each part was first built up. ${note()}`);
  $("since").replaceChildren(...Array.from({ length: 2011 - city.old }, (_, i) => new Option(city.old + i, city.old + i)));
  $("since").value = Math.min(2010, from());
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
  describe();
  pin(2, 2);
  if (!keepAddress) history.pushState(null, "", address());
  show(calm ? LAST : from());
  if (!calm) play();
}

function address() {
  const query = new URLSearchParams();
  if (since > 1985) query.set("since", since);
  if (look === "own") query.set("colours", pickers.map(p => p.value.slice(1)).join("-"));
  else if (look !== "night") query.set("style", look);
  return `${root}${city.slug}/${query.size ? "?" + query : ""}`;
}

addEventListener("popstate", async () => {
  await listed;
  const slug = location.href.slice(root.length).split(/[/?#]/)[0];
  const next = cities.find(c => c.slug === slug) || first;
  if (next.slug !== city.slug) open(next, true);
});

// Searching

let options = [], active = -1;

function close() {
  list.hidden = true;
  input.setAttribute("aria-expanded", "false");
  input.removeAttribute("aria-activedescendant");
}

function highlight(index) {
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
    const names = c.keys || [plain(c.name)];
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
  highlight(options.length ? 0 : -1);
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
    highlight((active + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length);
  } else if (event.key === "Enter") choose(options[active]);
});

// Saving: the same layout as Sheet in city_growth/poster.py, in units of which 2400 fit in the shorter side

const FACE = "Figtree, system-ui, sans-serif";

function drawSheet(pen, [width, height], year, map, stamp) {
  const unit = Math.min(width, height) / 2400, style = STYLES[look], old = from(), { ink, quiet } = style;
  const wide = width > height, down = wide ? -1575 : (height / unit - 3200) / 2;
  const left = wide ? 2440 : 160, span = wide ? width / unit - 2600 : 2080, top = wide ? 160 : 160 + down;
  const text = (words, x, y, size, weight, colour, align = "left") => {
    pen.font = `${weight} ${size}px ${FACE}`;
    if (align === "left") pen.font = `${weight} ${Math.min(size, size * span / pen.measureText(words).width)}px ${FACE}`;
    pen.fillStyle = colour;
    pen.textAlign = align;
    pen.fillText(words, x, y);
  };
  pen.setTransform(unit, 0, 0, unit, 0, 0);
  pen.fillStyle = style.page;
  pen.fillRect(0, 0, width / unit, height / unit);
  pen.save();
  pen.beginPath();
  pen.arc(1200, top + 1040, 1040, 0, 7);
  pen.clip();
  pen.imageSmoothingQuality = "high";
  pen.drawImage(map, 160, top, 2080, 2080);
  pen.restore();
  if (mark) for (const [line, colour] of [[20, style.page], [11, ink]]) {
    pen.beginPath();
    pen.arc(160 + (mark[0] + 1) * 1040, top + (mark[1] + 1) * 1040, 28, 0, 7);
    pen.lineWidth = line;
    pen.strokeStyle = colour;
    pen.stroke();
  }
  if (stamp) text(year, 160, top + 95, 130, 700, ink);

  pen.translate(0, down);
  text(city.name, left - 4, 2555, 218, 700, ink);
  text(where(), left, 2684, 55, 450, quiet);
  const start = left + span * .154, cell = (left + span - start) / 30;
  pen.fillStyle = style.old;
  pen.fillRect(left, 2790, span * .144, 56);
  skyline(year).forEach(([colour, tall], i) => {
    pen.fillStyle = colour;
    pen.fillRect(start + i * cell, 2790 - 84 * tall, cell + .5, 56 + 84 * tall);
  });
  text(`by ${old}`, left, 2913, 47, 450, ink);
  for (const [label, x, align] of [[1986, start, "left"], [1995, start + 9.5 * cell, "center"], [2005, start + 19.5 * cell, "center"], [2015, left + span, "right"]])
    if (label > old || label > 1986) text(label, x, 2913, 47, 450, label <= old ? quiet : ink, align);
  text(note(), left, 3028, 55, 450, ink);
  const credit = [`Circle ${2 * city.radius} km across. Data: World Settlement Footprint Evolution, DLR, CC BY 4.0.`];
  if (city.water) credit.push("Water: EC JRC/Google.");
  (wide ? credit : [credit.join(" ")]).forEach((line, i) => text(line, left, 3106 + 54 * i, 37, 450, quiet));
}

function save(blob, ending) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = [city.slug, look, $("size").value].join("-").replace("-poster", "") + "." + ending;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  $("status").textContent = `Saved ${link.download}`;
}

function sheet(shortest) { // a canvas of the chosen shape, and one for the map
  const size = SIZES[$("size").value], scale = shortest ? shortest / Math.min(...size) : 1;
  const [width, height] = size.map(side => 2 * Math.round(side * scale / 2)); // video needs even sides
  const paper = Object.assign(document.createElement("canvas"), { width, height });
  return [paper, paper.getContext("2d"), Object.assign(document.createElement("canvas"), { width: SIZE, height: SIZE })];
}

$("poster").addEventListener("click", async () => {
  if (!pixels) return;
  await document.fonts.ready;
  const [paper, pen, map] = sheet();
  paintMap(map.getContext("2d"), LAST);
  drawSheet(pen, [paper.width, paper.height], LAST, map);
  paper.toBlob(blob => save(blob, "png"), "image/png");
});

$("video").addEventListener("click", async () => {
  const kind = ["video/mp4;codecs=avc1.640033", "video/mp4", "video/webm;codecs=vp9", "video/webm"]
    .find(type => window.MediaRecorder?.isTypeSupported(type));
  if (!kind) return void ($("status").textContent = "This browser cannot record video. The command-line tool makes animated GIFs.");
  if (!pixels) return;
  await document.fonts.ready;
  stop();
  const controls = document.querySelectorAll("button, select, #looks input, #own input, #city, #until");
  controls.forEach(c => (c.disabled = true));
  canvas.style.pointerEvents = "none";
  const [paper, pen, map] = sheet(1080), start = from();
  let painted = 0;
  const frame = year => {
    if (year !== painted) paintMap(map.getContext("2d"), painted = year);
    drawSheet(pen, [paper.width, paper.height], year, map, true);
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
  canvas.style.pointerEvents = "";
  save(new Blob(parts, { type: kind }), kind.includes("mp4") ? "mp4" : "webm");
});

$("share").addEventListener("click", async () => {
  const link = { title: document.title, text: `${city.name}: ${note()}`, url: address() };
  try {
    if (navigator.share && matchMedia("(pointer: coarse)").matches) return await navigator.share(link);
    await navigator.clipboard.writeText(link.url);
    $("status").textContent = "Link copied";
  } catch (error) {
    if (error.name !== "AbortError") $("status").textContent = `Copy this link: ${link.url}`;
  }
});

// Start

const asked = new URLSearchParams(location.search);
const bars = Array.from({ length: 30 }, () => $("ramp").appendChild(document.createElement("i")));
const own = (asked.get("colours") || "").split("-");
if (own.length === 3 && own.every(c => /^[0-9a-f]{6}$/i.test(c))) own.forEach((c, i) => (pickers[i].value = "#" + c));
STYLES.own = ownStyle(...pickers.map(p => p.value));
for (const [name, style] of Object.entries(STYLES)) {
  const option = document.createElement("input"), words = name === "own" ? "Your own colours" : name[0].toUpperCase() + name.slice(1);
  Object.assign(option, { type: "radio", name: "look", value: name, title: words });
  option.setAttribute("aria-label", words);
  option.style.setProperty("--sample", name === "own" ? "conic-gradient(#d33, #dd3, #3b3, #3bd, #33d, #d3d, #d33)"
    : `radial-gradient(${style.old} 30%, ${style.ramp[1]} 31% 52%, ${style.ramp[3]} 53%)`);
  option.addEventListener("change", () => { setLook(name); history.replaceState(null, "", address()); });
  $("looks").append(option);
}
for (const picker of pickers) picker.addEventListener("input", () => { setLook("own"); history.replaceState(null, "", address()); });
$("since").addEventListener("change", () => {
  since = Number($("since").value);
  describe();
  history.replaceState(null, "", address());
  stop();
  show(calm ? LAST : from());
  if (!calm) play();
});
slider.addEventListener("input", () => { stop(); show(Number(slider.value)); });
$("play").addEventListener("click", () => (timer ? stop() : play()));
addEventListener("resize", fitName);
document.fonts.ready.then(fitName);
since = Math.min(2010, Math.max(1985, Number(asked.get("since")) || 1985));
setLook(own.length === 3 ? "own" : asked.get("style"));
describe();
open(city, true);
