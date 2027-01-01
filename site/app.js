// The page: choosing a city, moving the map, playing the years and saving files. poster.js does the drawing.
import { kmPerDegree } from "./streets.js";
import { FACE, buildScene, dark, layout, makePainter, ownStyle, smooth, toPdf, toSvg } from "./poster.js";

const $ = id => document.getElementById(id);
const root = new URL(document.documentElement.dataset.root, location.href).href;
const STYLES = JSON.parse($("styles").textContent), SIZES = JSON.parse($("sizes").textContent);
const first = JSON.parse($("first").textContent);
const LAST = 2015, GRID = 1200, REACH = 1.95, CLOSEST = 2; // the grid of years: cells, and its reach in radii of the city; km
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const plain = text => text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
const canvas = $("sheet"), input = $("city"), list = $("matches"), slider = $("until"), looks = $("looks");
const opening = [$("heading").textContent, document.title], hint = $("spot").textContent;

let city = first, cities = [first];
let exact = null, years = null, scene = null, painter = null, poster = {}; // what is drawn now; exact: the years before smoothing, for counting
let view = { x: 0, y: 0, radius: first.radius }, mark = null; // km east and south of the middle of the city
let shown = LAST, timer = 0, loading = 0, look = "ember", since = 1985;
let arriving = null;
const listed = () => (arriving ||= fetch(root + "cities.json").then(r => r.json()).then(all => { // 1 MB, so only after the map or for a search
  for (const c of all) c.keys = [c.name, ...c.also].map(plain);
  cities = all;
}).catch(() => { arriving = null; }));

const say = text => ($("status").textContent = text);
const from = () => Math.max(city.old, since); // everything up to this year counts as old
const whole = () => view.radius === city.radius && !view.x && !view.y;

// What the poster says

const side = (value, plus, minus) => `${Math.abs(value).toFixed(2)}° ${value < 0 ? minus : plus}`;

function position() { // latitude and longitude of the middle of the map
  const [down, across] = kmPerDegree(city.lat);
  return [city.lat - view.y / down, city.lon + view.x / across];
}

function where() {
  const [lat, lon] = position();
  return `${["", city.name].includes(city.country) ? "" : city.country + "   "}${side(lat, "N", "S")}   ${side(lon, "E", "W")}`;
}

function measure() { // the share of each year in the built-up land on the map
  if (whole() || !exact) return city.shares;
  const counts = new Array(31).fill(0), reach = REACH * city.radius, cell = 2 * reach / GRID;
  for (let row = 0; row < GRID; row++) {
    const y = (row + .5) * cell - reach - view.y, half = Math.sqrt(view.radius ** 2 - y ** 2);
    if (!(half > 0)) continue;
    const start = Math.ceil((view.x - half + reach) / cell - .5), end = Math.floor((view.x + half + reach) / cell - .5);
    for (let i = Math.max(0, start); i <= Math.min(GRID - 1, end); i++) if (exact[row * GRID + i]) counts[exact[row * GRID + i] - 1]++;
  }
  const all = counts.reduce((a, b) => a + b, 0);
  return counts.map(c => c / (all || 1));
}

function note(shares) {
  const year = from(), all = shares.reduce((a, b) => a + b, 0);
  if (city.fault > year || (whole() && year === city.old)) return city.note;
  if (!all) return "Nothing was built up here by 2015.";
  const after = shares.slice(year - 1984).reduce((a, b) => a + b, 0), area = `of the built-up area within ${Number(view.radius.toFixed(1))} km`;
  const share = after > 0 && after < .01 ? "Less than 1%" : `${after < .2 ? "Only " : ""}${Math.round(100 * after)}%`;
  return year === city.old ? `${share} ${area} appeared after ${year}.${city.old > 1985 ? " Earlier dates are missing." : ""}` : `${share} ${area} is newer than ${year}.`;
}

function compose() { // keeps the same object, because the painter reads the words from it
  const shares = measure();
  Object.assign(poster, { title: $("title").value.trim() || city.name, line: $("line").value.trim() || where(), note: note(shares), shares,
    old: from(), years, reach: REACH * city.radius, view, mark });
  $("note").textContent = poster.note;
  $("title").placeholder = city.name;
  $("line").placeholder = where().replace(/ +/g, " ");
  canvas.setAttribute("aria-label", `Street map of ${city.name}, coloured by the year each area was first built up. ${poster.note}`);
}

function describe() {
  const other = city.slug !== first.slug;
  input.value = city.name;
  fitName();
  $("heading").textContent = other ? `How ${city.name} grew from 1985 to 2015` : opening[0];
  document.title = other ? `How ${city.name} grew, 1985 to 2015: street map coloured by year` : opening[1];
  $("since").replaceChildren(...Array.from({ length: 2011 - city.old }, (_, i) => new Option(city.old + i, city.old + i)));
  $("since").value = Math.min(2010, from());
}

function fitName() {
  input.style.fontSize = "";
  let size = parseFloat(getComputedStyle(input).fontSize);
  while (input.scrollWidth > input.clientWidth && size > 24) input.style.fontSize = (size -= 2) + "px";
}

// Styles

const pickers = [...$("own").querySelectorAll("input")];

function setLook(name) {
  STYLES.own = ownStyle(...pickers.map(p => p.value));
  look = Object.hasOwn(STYLES, name) ? name : "ember";
  slider.style.setProperty("--ramp", [STYLES[look].old, ...STYLES[look].ramp].join(","));
  for (const option of looks.querySelectorAll("input")) option.checked = option.value === look;
  $("own").hidden = look !== "own";
  refresh();
}

function drawSamples(turn) { // this city in every style, one at a time so that the page stays quick
  const wait = [...looks.querySelectorAll("canvas")];
  const next = () => {
    const sample = wait.shift();
    if (!sample || turn !== loading) return;
    makePainter(sample, scene, poster, STYLES[sample.dataset.look], true)(LAST);
    setTimeout(next, 30);
  };
  setTimeout(next, 200);
}

function drawOwnSample() {
  if (scene) makePainter(looks.querySelector("canvas[data-look=own]"), scene, poster, STYLES.own, true)(LAST);
}

// The map

const size = shortest => { // of the chosen shape, in pixels; video needs even sides
  const custom = $("size").value === "custom" && [$("wide").valueAsNumber, $("tall").valueAsNumber].map(v => Math.min(12000, Math.max(600, v || 2400)));
  const chosen = custom || SIZES[$("size").value], scale = shortest ? shortest / Math.min(...chosen) : 1;
  return chosen.map(v => shortest ? 2 * Math.round(v * scale / 2) : v);
};

function refresh() { // after a new style, size, year limit, view or city
  if (!years) return;
  compose();
  [canvas.width, canvas.height] = size(Math.min(1400, 560 * Math.max(1, devicePixelRatio)));
  painter = makePainter(canvas, scene, poster, STYLES[look]);
  canvas.classList.toggle("close", !whole());
  show(shown);
}

function show(year) {
  shown = Math.min(LAST, Math.max(from(), year));
  slider.min = from();
  slider.value = $("year").textContent = shown;
  painter?.(shown);
}

async function readYears(slug) {
  const answer = await fetch(`${root}maps/${slug}.webp`);
  if (!answer.ok) throw new Error("no map");
  const pen = Object.assign(document.createElement("canvas"), { width: GRID, height: GRID }).getContext("2d", { willReadFrequently: true });
  pen.drawImage(await createImageBitmap(await answer.blob(), { colorSpaceConversion: "none" }), 0, 0);
  const data = pen.getImageData(0, 0, GRID, GRID).data;
  return Uint8Array.from({ length: GRID * GRID }, (_, i) => Math.round(data[4 * i] / 8));
}

async function addStreets() { // the map of years is on screen already, so a failure here leaves something to look at
  const turn = ++loading, current = () => turn === loading;
  compose();
  try {
    const made = await buildScene(poster, city, size(), part => current() && say(`Loading streets, ${Math.round(100 * part)}%`), current);
    if (!made || !current()) return false;
    scene = made;
    say("");
    refresh();
    drawSamples(turn);
    return true;
  } catch {
    if (current()) say("The streets did not load. Check your connection and choose the city again.");
    return false;
  }
}

async function open(next, { keepAddress, at } = {}) {
  const turn = ++loading;
  stop();
  close();
  let grid, full;
  try {
    [grid, full] = await Promise.all([readYears(next.slug), next.shares ? next : fetch(`${root}maps/${next.slug}.json`).then(r => r.json())]);
  } catch {
    if (turn === loading) say(`The map of ${next.name} did not load. Check your connection and choose it again.`);
    input.value = city.name;
    return;
  }
  if (turn !== loading) return; // another city was chosen meanwhile
  [city, exact, years, scene, mark, shown] = [full, grid, smooth(grid), null, null, LAST];
  $("title").value = $("line").value = "";
  $("spot").textContent = hint;
  lookAt(at || [city.lat, city.lon, city.radius], false);
  describe();
  if (!keepAddress) history.pushState(null, "", address());
  refresh();
  if (await addStreets() && !calm && whole()) play();
}

// Moving the map. The data reaches about twice as far as the whole map shows.

function move(x, y, radius, draw = true) {
  radius = Math.min(city.radius, Math.max(Math.min(CLOSEST, city.radius), radius));
  const room = Math.max(0, REACH * city.radius - 1.06 * radius), keep = v => Math.min(room, Math.max(-room, v));
  view = { x: keep(x), y: keep(y), radius };
  $("zoom").value = 100 * Math.log(city.radius / radius) / Math.log(city.radius / CLOSEST);
  if (!draw) return;
  stop();
  history.replaceState(null, "", address());
  scene = null;
  addStreets();
}

function lookAt([lat, lon, radius], draw) {
  const [down, across] = kmPerDegree(city.lat);
  move((lon - city.lon) * across, (city.lat - lat) * down, radius, draw);
}

const kmPerPixel = () => { // of the page, not of the canvas
  const sheet = layout([canvas.width, canvas.height]);
  return sheet.width / canvas.getBoundingClientRect().width / 1200 * view.radius;
};

let drag = null;
canvas.addEventListener("pointerdown", event => {
  if (!years || event.button) return;
  drag = { x: event.clientX, y: event.clientY, moved: false };
  canvas.setPointerCapture(event.pointerId);
});
canvas.addEventListener("pointermove", event => {
  if (!drag) return;
  const shift = [event.clientX - drag.x, event.clientY - drag.y], ratio = canvas.width / canvas.getBoundingClientRect().width;
  if (!drag.moved && Math.hypot(...shift) < 6) return;
  if (!drag.moved) stop();
  drag.moved = true;
  painter(shown, { shift: shift.map(v => v * ratio) });
});
canvas.addEventListener("pointercancel", () => { drag = null; show(shown); });
canvas.addEventListener("pointerup", event => {
  if (!drag) return;
  const { moved, x, y } = drag, scale = kmPerPixel();
  drag = null;
  if (moved) return move(view.x - (event.clientX - x) * scale, view.y - (event.clientY - y) * scale, view.radius);
  const box = canvas.getBoundingClientRect(), sheet = layout([canvas.width, canvas.height]), part = sheet.width / box.width, unit = 1200 / view.radius;
  const at = [((event.clientX - box.left) * part - sheet.centre[0]) / unit + view.x, ((event.clientY - box.top) * part - sheet.centre[1]) / unit + view.y];
  mark && Math.hypot(at[0] - mark[0], at[1] - mark[1]) * unit < 45 ? pin(null) : pin(at); // a second tap takes the ring away
});
canvas.addEventListener("keydown", event => {
  const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
  if (!step || !years) return;
  event.preventDefault();
  move(view.x + step[0] * view.radius / 4, view.y + step[1] * view.radius / 4, view.radius);
});
$("zoom").addEventListener("change", () => move(view.x, view.y, city.radius * (CLOSEST / city.radius) ** ($("zoom").value / 100)));
$("reset").addEventListener("click", () => move(0, 0, city.radius));

// One place on the map

function pin(at, lead = "") {
  mark = at;
  const cell = v => Math.floor((v / city.radius / REACH + 1) / 2 * GRID), code = at && years[cell(at[1]) * GRID + cell(at[0])];
  $("spot").textContent = !at ? hint : lead + (code > city.old - 1984 ? `First built up around ${code + 1984}.` : code ? `Built up by ${city.old}.` : "Not built up by 2015.");
  compose();
  show(shown);
}

async function goTo(lat, lon, lead) {
  await listed();
  const place = c => { const [down, across] = kmPerDegree(c.lat); return [(lon - c.lon) * across, (c.lat - lat) * down]; };
  const near = cities.filter(c => Math.hypot(...place(c)) < 1.5 * c.radius).sort((a, b) => Math.hypot(...place(a)) - Math.hypot(...place(b)))[0];
  if (!near) return false;
  const at = place(near), inside = Math.hypot(...at) < near.radius;
  if (near.slug !== city.slug) await open(near, { at: inside ? null : [lat, lon, near.radius] });
  else if (Math.hypot(at[0] - view.x, at[1] - view.y) > view.radius) lookAt([lat, lon, view.radius]);
  pin(at, lead);
  return true;
}

$("here").addEventListener("click", () => {
  if (!navigator.geolocation) return void ($("spot").textContent = "This browser does not share your location.");
  $("spot").textContent = "Finding where you are. Your location stays in this browser.";
  navigator.geolocation.getCurrentPosition(async ({ coords }) => {
    if (!await goTo(coords.latitude, coords.longitude, "Where you are: ")) $("spot").textContent = "You are outside every map on this site.";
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

// The address. The view goes behind the #, which browsers do not send to the server.

function address() {
  const query = new URLSearchParams();
  if (since > 1985) query.set("since", since);
  if (look === "own") query.set("colours", pickers.map(p => p.value.slice(1)).join("-"));
  else if (look !== "ember") query.set("style", look);
  const [lat, lon] = position();
  return `${root}${city.slug}/${query.size ? "?" + query : ""}${whole() ? "" : `#at=${lat.toFixed(4)},${lon.toFixed(4)},${view.radius.toFixed(2)}`}`;
}

const askedView = () => {
  const numbers = location.hash.startsWith("#at=") ? location.hash.slice(4).split(",").map(Number) : [];
  return numbers.length === 3 && numbers.every(Number.isFinite) ? numbers : null;
};

addEventListener("popstate", async () => {
  await listed();
  const slug = location.href.slice(root.length).split(/[/?#]/)[0], next = cities.find(c => c.slug === slug) || first, at = askedView();
  if (next.slug !== city.slug || (at && !address().endsWith(location.hash))) open(next, { keepAddress: true, at });
});

// Searching

let options = [], active = -1, spotAsked = null; // spotAsked: typed coordinates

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

function closeness(c, wanted) { // 0 is the same name, 9 is no match
  const names = c.keys || [plain(c.name)];
  if (names.includes(wanted) || plain(c.country) === wanted) return 0;
  if (names[0].startsWith(wanted)) return 1;
  if (names.some(n => n.startsWith(wanted))) return 2;
  if (plain(c.country).startsWith(wanted)) return 3;
  return names[0].includes(" " + wanted) ? 4 : 9;
}

function matching(wanted, order) {
  const found = cities.map(c => [closeness(c, wanted), c]).filter(([r]) => r < 9), named = found.some(([r]) => r < 2);
  return found.filter(([r]) => r !== 2 || !named) // the start of an old or foreign name counts only if nothing else fits
    .sort(([a, x], [b, y]) => a - b || order(x, y)).map(([, c]) => c);
}

function suggest() {
  const wanted = plain(input.value), pair = input.value.match(/^\s*(-?\d+(?:\.\d+)?)[\s,]+(-?\d+(?:\.\d+)?)\s*$/);
  spotAsked = pair && [Number(pair[1]), Number(pair[2])];
  options = wanted ? matching(wanted, (x, y) => y.population - x.population).slice(0, 8) : [];
  list.replaceChildren(...options.map((c, i) => {
    const item = document.createElement("li"), country = document.createElement("span");
    item.id = `match${i}`;
    item.role = "option";
    country.textContent = c.area;
    item.append(c.name, country);
    item.addEventListener("pointerdown", event => { event.preventDefault(); choose(c); });
    return item;
  }));
  if (spotAsked) {
    const item = document.createElement("li");
    item.className = "none";
    item.textContent = "Press Enter to show this position.";
    list.append(item);
  } else if (wanted && !options.length) {
    const item = document.createElement("li"), link = document.createElement("a");
    item.className = "none";
    link.href = "#anywhere";
    link.textContent = "See how to add it";
    link.addEventListener("pointerdown", event => event.preventDefault());
    link.addEventListener("click", () => { input.value = city.name; fitName(); close(); });
    item.append("No city on this site has that name. ", link, ".");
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

input.addEventListener("focus", () => { input.select(); listed(); });
input.addEventListener("input", async () => {
  fitName();
  await listed();
  if (document.activeElement === input) suggest();
});
input.addEventListener("blur", () => { input.value = city.name; fitName(); setTimeout(close, 150); });
input.addEventListener("keydown", event => {
  if (event.key === "Escape") return input.blur();
  if (event.key === "Enter" && spotAsked) {
    const [lat, lon] = spotAsked;
    input.blur();
    return void goTo(lat, lon, "").then(found => found || say("No map on this site covers that position."));
  }
  if (list.hidden || !options.length) return;
  if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    highlight((active + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length);
  } else if (event.key === "Enter") choose(options[active]);
});

// The list of cities: those that grew the most, or those that match what is typed above it

const table = document.querySelector(".ranking ol"), grown = [...table.children], SHORT = 30;

function fill(rows, short = rows.length > SHORT) {
  table.replaceChildren(...rows);
  table.classList.toggle("short", short); // hides the rows after the first 30
  $("more").hidden = !short;
  $("more").textContent = `Show all ${rows.length.toLocaleString("en")} cities`;
}

function row(c) {
  const item = document.createElement("li"), link = document.createElement("a"), area = document.createElement("span");
  if (c.rank) item.value = c.rank;
  link.href = `${root}${c.slug}/`;
  area.textContent = c.area;
  link.append(`${c.name} `, area);
  item.append(link, ` ${c.share || ""}`);
  return item;
}

$("find").addEventListener("input", async () => {
  await listed();
  const wanted = plain($("find").value), last = cities.length + 1;
  if (!wanted) { $("found").textContent = ""; return fill(grown); }
  const found = matching(wanted, (x, y) => (x.rank || last) - (y.rank || last) || y.population - x.population);
  const count = found.length === 1 ? "1 city." : `${found.length.toLocaleString("en")} cities.`;
  $("found").textContent = !found.length ? "No city or country on this site has that name."
    : found.every(c => c.rank) ? count : `${count} Without a number: early satellite images are missing or faulty.`;
  fill(found.map(row));
});
$("more").addEventListener("click", () => fill([...table.children], false));
fill(grown);

// Saving

function save(blob, ending) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = [plain(poster.title).replace(/[^\p{L}\p{N}]+/gu, "-") || city.slug, look, $("size").value].join("-").replace("-poster", "") + "." + ending;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
  say(`Saved ${link.download}`);
}

function paper(shortest) {
  const sheet = size(shortest), phone = /iP(hone|ad|od)|Android/.test(navigator.userAgent) || (navigator.maxTouchPoints > 1 && /Mac/.test(navigator.userAgent));
  const scale = Math.min(1, Math.sqrt((phone ? 16.7e6 : 40e6) / (sheet[0] * sheet[1]))); // what browsers and their memory allow
  return Object.assign(document.createElement("canvas"), { width: Math.floor(sheet[0] * scale), height: Math.floor(sheet[1] * scale) });
}

async function savePicture(type, ending) {
  const sheet = paper();
  makePainter(sheet, scene, poster, STYLES[look])(LAST);
  const blob = await new Promise(done => sheet.toBlob(done, type, .95));
  if (!blob) return say("This browser cannot make so large a picture. Choose a smaller size.");
  save(ending === "pdf" ? await toPdf(blob, [sheet.width, sheet.height]) : blob, ending);
}

async function saveVideo() {
  const kind = ["video/mp4;codecs=avc1.640033", "video/mp4", "video/webm;codecs=vp9", "video/webm"].find(type => window.MediaRecorder?.isTypeSupported(type));
  if (!kind) return say("This browser cannot record video. The command-line tool makes animated GIFs.");
  const sheet = paper(1080), paint = makePainter(sheet, scene, poster, STYLES[look]), start = from();
  paint(start, { stamp: true });
  const recorder = new MediaRecorder(sheet.captureStream(30), { mimeType: kind, videoBitsPerSecond: 16e6 }), parts = [];
  recorder.ondataavailable = event => parts.push(event.data);
  const finished = new Promise(done => (recorder.onstop = done));
  recorder.start();
  const began = performance.now(), length = 1000 + 130 * (LAST - start) + 2500;
  await new Promise(done => {
    const clock = setInterval(() => {
      const passed = performance.now() - began;
      paint(Math.min(LAST, Math.max(start, start + Math.floor((passed - 1000) / 130) + 1)), { stamp: true });
      say(`Recording, ${Math.max(0, Math.ceil((length - passed) / 1000))} seconds left`);
      if (passed >= length) done(clearInterval(clock));
    }, 1000 / 30);
  });
  recorder.stop();
  await finished;
  save(new Blob(parts, { type: kind }), kind.includes("mp4") ? "mp4" : "webm");
}

const savers = {
  png: () => savePicture("image/png", "png"),
  pdf: () => savePicture("image/jpeg", "pdf"),
  svg: async () => save(new Blob([await toSvg(scene, poster, STYLES[look], size(), root + "Figtree.ttf")], { type: "image/svg+xml" }), "svg"),
  video: saveVideo,
};

$("save").addEventListener("click", async () => {
  if (!scene) return say("Wait for the streets to load.");
  await document.fonts.load(`800 20px ${FACE}`);
  stop();
  const controls = document.querySelectorAll("main :is(button, select, input)");
  controls.forEach(c => (c.disabled = true));
  canvas.style.pointerEvents = "none";
  say("Drawing");
  await new Promise(done => setTimeout(done, 30));
  try {
    await savers[$("format").value]();
  } catch {
    say("The file could not be made. Try a smaller size.");
  } finally {
    controls.forEach(c => (c.disabled = false));
    canvas.style.pointerEvents = "";
  }
});

$("share").addEventListener("click", async () => {
  const link = { title: document.title, text: `${city.name}: ${poster.note}`, url: address() };
  try {
    if (navigator.share && matchMedia("(pointer: coarse)").matches) return await navigator.share(link);
    await navigator.clipboard.writeText(link.url);
    say("Link copied");
  } catch (error) {
    if (error.name !== "AbortError") say(`Copy this link: ${link.url}`);
  }
});

// Start

const asked = new URLSearchParams(location.search), own = (asked.get("colours") || "").split("-");
const ownAsked = own.length === 3 && own.every(c => /^[0-9a-f]{6}$/i.test(c));
if (ownAsked) own.forEach((c, i) => (pickers[i].value = "#" + c));
STYLES.own = ownStyle(...pickers.map(p => p.value));
for (const [name, style] of Object.entries(STYLES)) {
  const label = document.createElement("label"), option = document.createElement("input"), sample = document.createElement("canvas");
  Object.assign(option, { type: "radio", name: "look", value: name });
  Object.assign(sample, { width: 144, height: 192 });
  sample.dataset.look = name;
  sample.style.background = style.page;
  label.append(option, sample, name === "own" ? "Your own" : name[0].toUpperCase() + name.slice(1));
  option.addEventListener("change", () => { setLook(name); history.replaceState(null, "", address()); });
  looks.append(label);
}
for (const picker of pickers) picker.addEventListener("input", () => { setLook("own"); drawOwnSample(); history.replaceState(null, "", address()); });
$("since").addEventListener("change", () => {
  since = Number($("since").value);
  history.replaceState(null, "", address());
  stop();
  refresh();
  drawSamples(loading);
  show(calm ? LAST : from());
  if (!calm) play();
});
$("size").addEventListener("change", () => { $("custom").hidden = $("size").value !== "custom"; stop(); refresh(); addStreets(); });
for (const id of ["wide", "tall"]) $(id).addEventListener("change", () => { refresh(); addStreets(); });
for (const id of ["title", "line"]) $(id).addEventListener("input", () => { compose(); show(shown); });
slider.addEventListener("input", () => { stop(); show(Number(slider.value)); });
$("play").addEventListener("click", () => (timer ? stop() : play()));
addEventListener("resize", fitName);
document.fonts.load("800 20px Figtree").then(() => { fitName(); show(shown); });
since = Math.min(2010, Math.max(1985, Number(asked.get("since")) || 1985));
setLook(ownAsked ? "own" : asked.get("style"));
describe();
open(city, { keepAddress: true, at: askedView() }).then(listed);
