// Reads streets, water, parks and buildings from the vector tiles of OpenFreeMap. Follows cityrings/streets.py.

export const WATER = 6, RIVER = 7, PARK = 8, BUILDING = 9;
export const WIDTHS = [11, 8, 6, 4, 2.1, 1.5]; // of the lines on a poster 24 km across, for classes 0 to 5
const CLASSES = { motorway: 0, trunk: 0, primary: 1, secondary: 2, tertiary: 3, minor: 4, busway: 4, rail: 5, transit: 5 };
const LAYERS = { transportation: null, water: WATER, waterway: RIVER, landcover: PARK, building: BUILDING };
const ONLY = { [RIVER]: ["river", "canal"], [PARK]: ["grass", "wood"] };
const SOURCE = "https://tiles.openfreemap.org/planet";

const words = new TextDecoder(), cache = new Map();
let source = null;

function* fields(data) { // of a protocol buffer message: [number, value]
  let at = 0;
  const number = () => {
    let value = 0, scale = 1, byte;
    do { byte = data[at++]; value += (byte & 127) * scale; scale *= 128; } while (byte > 127);
    return value;
  };
  while (at < data.length) {
    const key = number(), kind = key & 7;
    if (kind === 0) { yield [key >> 3, number()]; continue; }
    const size = kind === 2 ? number() : kind === 1 ? 8 : 4;
    yield [key >> 3, data.subarray(at, at += size)];
  }
}

function numbers(data) {
  const out = [];
  for (let at = 0; at < data.length;) {
    let value = 0, shift = 0, byte;
    do { byte = data[at++]; value |= (byte & 127) << shift; shift += 7; } while (byte > 127);
    out.push(value >>> 0);
  }
  return out;
}

function shapes(code, extent) { // drawing commands as lists of x, y, x, y ... from 0 to 1
  const lines = [];
  for (let at = 0, x = 0, y = 0; at < code.length;) {
    const command = code[at] & 7;
    let count = code[at++] >> 3;
    if (command === 7) { lines.at(-1).push(lines.at(-1)[0], lines.at(-1)[1]); continue; }
    while (count--) {
      x += (code[at] >> 1) ^ -(code[at++] & 1);
      y += (code[at] >> 1) ^ -(code[at++] & 1);
      if (command === 1) lines.push([]);
      lines.at(-1).push(x / extent, y / extent);
    }
  }
  return lines;
}

export function readTile(data, buildings) { // [[class, lines]]
  const found = [];
  for (const [n, layer] of fields(data)) {
    if (n !== 3) continue;
    let name = "", extent = 4096;
    const features = [], keys = [], values = [];
    for (const [k, value] of fields(layer)) {
      if (k === 1) name = words.decode(value);
      else if (k === 2) features.push(value);
      else if (k === 3) keys.push(words.decode(value));
      else if (k === 4) { const [[type, v]] = fields(value); values.push(type === 1 ? words.decode(v) : v); }
      else if (k === 5) extent = value;
    }
    if (!Object.hasOwn(LAYERS, name) || (name === "building" && !buildings)) continue;
    for (const feature of features) {
      const parts = Object.fromEntries(fields(feature)), tags = parts[2] ? numbers(parts[2]) : [], about = {};
      for (let i = 0; i < tags.length; i += 2) about[keys[tags[i]]] = values[tags[i + 1]];
      const kind = LAYERS[name] ?? CLASSES[about.class];
      if (kind === undefined || about.brunnel === "tunnel" || (ONLY[kind] && !ONLY[kind].includes(about.class))) continue;
      found.push([kind, shapes(numbers(parts[4]), extent)]);
    }
  }
  return found;
}

function getTile(z, x, y) {
  const key = `${z}/${x}/${y}`;
  if (!cache.has(key)) cache.set(key, (async () => {
    source ??= fetch(SOURCE).then(r => r.json());
    const answer = await fetch((await source).tiles[0].replace("{z}", z).replace("{x}", x).replace("{y}", y));
    if (!answer.ok && answer.status !== 404) throw new Error("no streets");
    return answer.ok ? readTile(new Uint8Array(await answer.arrayBuffer()), z > 13) : [];
  })().catch(error => { cache.delete(key); source = null; throw error; }));
  return cache.get(key);
}

export function kmPerDegree(lat) { // of latitude and of longitude
  const a = lat * Math.PI / 180;
  return [111.13295 - .55982 * Math.cos(2 * a) + .00117 * Math.cos(4 * a), 111.41288 * Math.cos(a) - .0935 * Math.cos(3 * a) + .00012 * Math.cos(5 * a)];
}

// Everything in a box, given in km west, north, east and south of a centre: [{ km: [x => east, y => south], found }]
export async function readStreets(lat, lon, [west, north, east, south], progress, current) {
  const sides = [west + east, north + south], zoom = Math.min(...sides) <= 10 ? 14 : Math.max(...sides) <= 64 ? 13 : 12; // buildings come with 14
  const count = 2 ** zoom, [down, across] = kmPerDegree(lat);
  const column = lon => (lon + 180) / 360 * count, row = lat => (1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * count;
  const wanted = [];
  for (let y = Math.floor(row(lat + north / down)); y <= row(lat - south / down); y++)
    for (let x = Math.floor(column(lon - west / across)); x <= column(lon + east / across); x++) wanted.push([x, y]);
  let next = 0, done = 0;
  const out = [];
  await Promise.all(Array.from({ length: 4 }, async () => { // the service allows four at a time
    while (next < wanted.length && current()) {
      const i = next++, [x, y] = wanted[i];
      const found = await getTile(zoom, (x + count) % count, y);
      out[i] = { found, km: [v => ((v + x) / count * 360 - 180 - lon) * across,
        v => (lat - Math.atan(Math.sinh(Math.PI * (1 - 2 * (v + y) / count))) * 180 / Math.PI) * down] };
      progress(++done / wanted.length);
    }
  }));
  return out;
}
