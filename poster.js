// Draws the poster, on a canvas or as SVG. The layout and the colours follow cityrings/poster.py.
//
// A poster is { title, line, note, shares, old, mark, years, reach, view }: years is a square grid of
// codes, 1 (1985) to 31 (2015) or 0, that reaches so many km from the middle of the city, and view is
// { x, y, radius } in km from there.
import { BUILDING, PARK, RIVER, WATER, WIDTHS, readStreets } from "./streets.js";

export const FACE = "Figtree, system-ui, sans-serif";
const blank = (width, height) => Object.assign(document.createElement("canvas"), { width, height }).getContext("2d");
const ruler = blank(1, 1);

// Colours

const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
const hex = c => "#" + c.map(v => Math.round(v).toString(16).padStart(2, "0")).join("");
const mix = (a, b, part) => hex(rgb(a).map((v, i) => v + (rgb(b)[i] - v) * part));
export const dark = colour => { const [r, g, b] = rgb(colour); return r * .299 + g * .587 + b * .114 < 128; };

function colours(style, until) { // for 0 (not built up by 2015), 1 (1985) to 31 (2015); everything up to `until` is old
  const stops = style.ramp.map(rgb), old = until - 1984, count = 31 - old;
  return Array.from({ length: 32 }, (_, code) => {
    if (code <= old) return code ? style.old : style.rural;
    const at = (code - old - 1) / (count - 1) * (stops.length - 1), k = Math.min(Math.floor(at), stops.length - 2);
    return hex(stops[k].map((c, j) => Math.floor(c + (stops[k + 1][j] - c) * (at - k))));
  });
}

export function ownStyle(page, ...ramp) {
  const ink = dark(page) ? "#f5f5f5" : "#161616";
  return { page, water: mix(page, "#2b7fb0", .3), park: mix(page, "#3f9a55", .14), rural: mix(page, ink, .16), old: mix(page, ink, .45), ink, quiet: mix(page, ink, .68), ramp };
}

// The sheet: positions in units, of which 2400 fit in the width, or in the height of a wide sheet

export function layout([width, height]) {
  const wide = width > 1.2 * height, unit = (wide ? height : width) / 2400, sheet = { unit, width: width / unit, height: height / unit, wide };
  const spare = sheet.height - 3200;
  return wide ? { ...sheet, centre: [(sheet.width + 1300) / 2, 1200], span: 1420, down: -930 }
    : { ...sheet, centre: [1200, 1270 + spare / 2], span: 2080, down: spare * (spare > 1000 ? .75 : 1) };
}

// The map as SVG paths in units, which a canvas can draw too

export function smooth(years) { // without lone dots: each cell takes the commonest value around it, as in Scene._calm
  const side = Math.sqrt(years.length), counts = new Uint8Array(32), [common, wide, out] = [0, 0, 0].map(() => new Uint8Array(years.length));
  for (let i = 0; i < years.length; i++) {
    const code = years[i], up = i - side, down = i + side, x = i % side;
    if (code === years[i - 1] && code === years[i + 1] && code === years[up] && code === years[down] && code === years[up - 1]
        && code === years[up + 1] && code === years[down - 1] && code === years[down + 1]) { common[i] = code; continue; } // most cells
    counts.fill(0);
    for (let row = up < 0 ? i : up; row <= Math.min(years.length - 1, down); row += side)
      for (let j = x ? row - 1 : row; j <= (x < side - 1 ? row + 1 : row); j++) counts[years[j]]++;
    let best = 0;
    for (let c = 1; c < 32; c++) if (counts[c] > counts[best]) best = c;
    common[i] = counts[best] > 2 ? best : code;
  }
  for (let i = 0; i < years.length; i++) wide[i] = Math.max(common[i], i % side ? common[i - 1] : 0, (i + 1) % side ? common[i + 1] : 0);
  for (let i = 0; i < years.length; i++) out[i] = common[i] || Math.max(wide[i], wide[i - side] || 0, wide[i + side] || 0); // gaps fill from the sides
  return out;
}

const area = p => { let sum = 0; for (let i = 2; i < p.length; i += 2) sum += p[i - 2] * p[i + 1] - p[i] * p[i - 1]; return sum / 2; };

export async function buildScene(poster, place, size, progress, current) {
  const sheet = layout(size), { view, years, reach } = poster, [cx, cy] = sheet.centre, scale = 1200 / view.radius, cells = Math.sqrt(years.length);
  const left = sheet.wide ? 1050 : 0, foot = sheet.wide ? sheet.height : 2420 + sheet.down; // the words hide the rest
  const box = [(cx - left) / scale - view.x, cy / scale - view.y, (sheet.width - cx) / scale + view.x, (foot - cy) / scale + view.y];
  const tiles = await readStreets(place.lat, place.lon, box, progress, current);
  if (!current()) return null;
  const cell = km => Math.min(cells - 1, Math.max(0, Math.floor((km / reach + 1) / 2 * cells)));
  const codeAt = (x, y) => years[cell((y - cy) / scale + view.y) * cells + cell((x - cx) / scale + view.x)];
  const parts = { water: [], rivers: [], parks: [], buildings: new Map(), streets: new Map() };
  const add = (map, key, text) => map.has(key) ? map.get(key).push(text) : map.set(key, [text]);
  const at = v => Math.round(v * 10) / 10;
  for (const { found, km: [east, south] } of tiles) for (const [kind, lines] of found) for (const line of lines) {
    const p = line.map((v, i) => at(i % 2 ? cy + (south(v) - view.y) * scale : cx + (east(v) - view.x) * scale));
    let lowX = Infinity, highX = -Infinity, lowY = Infinity, highY = -Infinity;
    for (let i = 0; i < p.length; i += 2) { lowX = Math.min(lowX, p[i]); highX = Math.max(highX, p[i]); lowY = Math.min(lowY, p[i + 1]); highY = Math.max(highY, p[i + 1]); }
    if (highX < 0 || highY < 0 || lowX > sheet.width || lowY > sheet.height) continue;
    if (kind >= WATER) {
      const path = `M${p.join(" ")}`;
      if (kind === BUILDING) { if (area(p) > 0) add(parts.buildings, codeAt((lowX + highX) / 2, (lowY + highY) / 2), path + "z"); }
      else parts[{ [WATER]: "water", [RIVER]: "rivers", [PARK]: "parks" }[kind]].push(path + (kind === RIVER ? "" : "z"));
      continue;
    }
    for (let i = 2, from = 0, code = codeAt((p[0] + p[2]) / 2, (p[1] + p[3]) / 2); i < p.length; i += 2) { // cut where the year changes
      const last = i + 2 >= p.length, next = last ? -1 : codeAt((p[i] + p[i + 2]) / 2, (p[i + 1] + p[i + 3]) / 2);
      if (next === code) continue;
      add(parts.streets, (5 - kind) * 32 + code, `M${p.slice(from, i + 2).join(" ")}`);
      [from, code] = [i, next];
    }
  }
  const join = list => ({ d: list.join(""), path: new Path2D(list.join("")) });
  return {
    widths: WIDTHS.map(w => w * Math.sqrt(12 / view.radius)),
    water: join(parts.water), rivers: join(parts.rivers), parks: join(parts.parks),
    buildings: [...parts.buildings].map(([code, list]) => ({ code, ...join(list) })),
    streets: [...parts.streets].sort(([a], [b]) => a - b).map(([key, list]) => ({ kind: 5 - (key >> 5), code: key & 31, ...join(list) })), // main roads last
  };
}

// The words and the skyline: { text, x, y, size, weight, colour, anchor } and { x, y, width, height, colour }

const length = (text, size, weight) => { ruler.font = `${weight} ${size}px ${FACE}`; return ruler.measureText(text).width; };

function* wordsAndBoxes(sheet, style, table, poster, code) {
  const left = 160, { span, down } = sheet, { ink, quiet } = style, old = poster.old - 1984, start = left + span * .12, cell = span * .88 / 30;
  const text = (x, y, words, size, weight, colour, anchor = "start") =>
    ({ text: words, x, y: y + down, size: anchor === "start" ? Math.min(size, size * span / length(words, size, weight)) : size, weight, colour, anchor });
  yield text(left - 6, 2540, poster.title, 250, 800, ink);
  yield text(left, 2664, poster.line, 58, 500, quiet);
  yield { x: left, y: 2866 + down, width: span * .11, height: 34, colour: style.old };
  const tallest = Math.max(...poster.shares.slice(old), 1e-9);
  for (let i = 0; i < 30; i++) {
    const seen = i + 2 > old && i + 2 <= code, tall = seen ? 130 * poster.shares[i + 1] / tallest : 0;
    yield { x: start + i * cell, y: 2866 - tall + down, width: cell + .5, height: 34 + tall, colour: seen ? table[i + 2] : style.rural };
  }
  yield text(left, 2962, `by ${poster.old}`, 46, 500, quiet);
  for (const [year, x, anchor] of [[1986, start, "start"], [1995, start + 9.5 * cell, "middle"], [2005, start + 19.5 * cell, "middle"], [2015, left + span, "end"]])
    if (year > poster.old) yield text(x, 2962, String(year), 46, 500, quiet, anchor);
  yield text(left, 3050, poster.note, 56, 600, ink);
  const credit = ["Streets: © OpenMapTiles © OpenStreetMap contributors.", "Years: WSF Evolution, DLR, CC BY 4.0."];
  for (const [i, line] of (sheet.wide ? credit : [credit.join(" ")]).entries()) yield text(left, 3118 + 48 * i, line, 34, 450, quiet);
}

// Painting. A painter keeps the map drawn so far, so that the next year only adds its own.

export function makePainter(canvas, scene, poster, style, plain = false) { // plain: for very small pictures
  const size = [canvas.width, canvas.height], pen = canvas.getContext("2d"), sheet = layout(size), { unit, centre: [cx, cy] } = sheet;
  const table = colours(style, poster.old), walls = table.map(c => mix(c, style.page, .28)), old = poster.old - 1984;
  const layer = blank(...size), tint = blank(...size), small = blank(Math.ceil(size[0] / 10), Math.ceil(size[1] / 10)), scale = 1200 / poster.view.radius;
  let upTo = 0;

  function land(from, to) { // built-up land, faintly in the colour of its year
    const cells = Math.sqrt(poster.years.length), grid = blank(cells, cells), image = grid.createImageData(cells, cells), out = new Uint32Array(image.data.buffer);
    const packed = table.map(rgb).map(([r, g, b]) => (43 << 24 | b << 16 | g << 8 | r) >>> 0);
    for (let i = 0; i < out.length; i++) if (poster.years[i] >= from && poster.years[i] <= to) out[i] = packed[poster.years[i]];
    grid.putImageData(image, 0, 0);
    tint.setTransform(1, 0, 0, 1, 0, 0);
    tint.clearRect(0, 0, ...size);
    tint.setTransform(unit, 0, 0, unit, 0, 0);
    tint.imageSmoothingEnabled = false;
    tint.drawImage(grid.canvas, cx - (poster.reach + poster.view.x) * scale, cy - (poster.reach + poster.view.y) * scale, 2 * poster.reach * scale, 2 * poster.reach * scale);
    if (scene) { // the squares of the satellite data reach into the water: cut them at the shore
      tint.globalCompositeOperation = "destination-out";
      tint.fill(scene.water.path);
      tint.globalCompositeOperation = "source-over";
    }
    layer.setTransform(1, 0, 0, 1, 0, 0);
    layer.drawImage(tint.canvas, 0, 0);
    layer.setTransform(unit, 0, 0, unit, 0, 0);
  }
  function build(from, to, one) {
    if (!scene) return;
    for (const { code, path } of scene.buildings) if (code >= from && code <= to) {
      layer.fillStyle = one ? walls[0] : walls[code];
      layer.fill(path);
    }
    for (const { kind, code, path } of scene.streets) if (code >= from && code <= to) {
      if (plain && kind > 3) continue;
      layer.strokeStyle = one || table[code];
      layer.lineWidth = scene.widths[kind] * (plain ? 2 : 1);
      layer.stroke(path);
    }
  }
  function begin() {
    layer.setTransform(1, 0, 0, 1, 0, 0);
    layer.fillStyle = style.page;
    layer.fillRect(0, 0, ...size);
    layer.setTransform(unit, 0, 0, unit, 0, 0);
    layer.lineJoin = "round";
    if (scene) {
      layer.fillStyle = style.park;
      layer.fill(scene.parks.path);
      layer.fillStyle = layer.strokeStyle = style.water;
      layer.fill(scene.water.path);
      layer.lineWidth = 9;
      layer.stroke(scene.rivers.path);
    }
    if (!plain) build(0, 31, style.rural);
    land(1, old);
    build(1, old);
    upTo = old;
  }
  function veil() {
    const start = sheet.wide ? 2150 : 1990 + sheet.down, end = sheet.wide ? 1050 : start + 430;
    const fade = sheet.wide ? pen.createLinearGradient(start, 0, end, 0) : pen.createLinearGradient(0, start, 0, end);
    for (let i = 0; i <= 8; i++) fade.addColorStop(i / 8, style.page + Math.round(247 * (i / 8) ** 2 * (3 - i / 4)).toString(16).padStart(2, "0"));
    pen.fillStyle = fade;
    pen.fillRect(0, 0, sheet.width, sheet.height);
  }

  return function paint(year, { stamp = false, shift = [0, 0] } = {}) { // shift: pixels, while the map is dragged
    const code = year - 1984;
    if (code < upTo || !upTo) begin();
    if (code > upTo) {
      land(upTo + 1, code);
      build(upTo + 1, code);
      upTo = code;
    }
    pen.setTransform(1, 0, 0, 1, 0, 0);
    pen.fillStyle = style.page;
    pen.fillRect(0, 0, ...size);
    pen.drawImage(layer.canvas, ...shift);
    if (dark(style.page) && !plain) { // the streets glow
      small.drawImage(layer.canvas, 0, 0, small.canvas.width, small.canvas.height);
      pen.globalCompositeOperation = "screen";
      pen.globalAlpha = .5;
      pen.imageSmoothingQuality = "high";
      pen.drawImage(small.canvas, ...shift, ...size);
      pen.globalCompositeOperation = "source-over";
      pen.globalAlpha = 1;
    }
    pen.setTransform(unit, 0, 0, unit, 0, 0);
    veil();
    const spot = poster.mark && [cx + (poster.mark[0] - poster.view.x) * scale + shift[0] / unit, cy + (poster.mark[1] - poster.view.y) * scale + shift[1] / unit];
    if (spot) for (const [width, colour] of [[22, style.page], [12, style.ink]]) {
      pen.beginPath();
      pen.arc(...spot, 30, 0, 7);
      pen.lineWidth = width;
      pen.strokeStyle = colour;
      pen.stroke();
    }
    if (stamp) {
      pen.font = `800 170px ${FACE}`;
      pen.textAlign = "left";
      pen.lineJoin = "round";
      pen.lineWidth = 28;
      pen.strokeStyle = style.page;
      pen.strokeText(year, 160, 280);
      pen.fillStyle = style.ink;
      pen.fillText(year, 160, 280);
    }
    for (const item of wordsAndBoxes(sheet, style, table, poster, code)) {
      pen.fillStyle = item.colour;
      if (item.text === undefined) { pen.fillRect(item.x, item.y, item.width, item.height); continue; }
      pen.font = `${item.weight} ${item.size}px ${FACE}`;
      pen.textAlign = { start: "left", middle: "center", end: "right" }[item.anchor];
      pen.fillText(item.text, item.x, item.y);
    }
  };
}

// Files

export async function toSvg(scene, poster, style, size, fontUrl) { // in layers: water, parks, and the streets of every five years
  const sheet = layout(size), table = colours(style, poster.old), old = poster.old - 1984, [cx, cy] = sheet.centre, scale = 1200 / poster.view.radius;
  const safe = text => String(text).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`);
  const font = await fetch(fontUrl).then(r => r.blob()).then(blob => new Promise(done => {
    const reader = new FileReader();
    reader.onload = () => done(reader.result.split(",")[1]);
    reader.readAsDataURL(blob);
  }));
  const ends = [old, ...[6, 11, 16, 21, 26, 31].filter(code => code > old)];
  const layers = [["streets-after-2015-or-rural", 0, 0, style.rural], [`streets-by-${poster.old}`, 1, old, style.old],
    ...ends.slice(1).map((end, i) => [`streets-${ends[i] + 1985}-${end + 1984}`, ends[i] + 1, end, table[Math.floor((ends[i] + 1 + end) / 2)]])];
  const within = (list, from, to) => list.filter(({ code }) => code >= from && code <= to);
  const fade = sheet.wide ? [1050, 0, 1100, 2400] : [0, 1990 + sheet.down, 2400, 430];
  const stops = [0, .3, .7, 1].map((at, i) => `<stop offset="${at}" stop-color="${style.page}" stop-opacity="${sheet.wide ? [.97, .77, .2, 0][i] : [0, .2, .77, .97][i]}"/>`).join("");
  const solid = sheet.wide ? [0, 0, 1050, 2400] : [0, fade[1] + 430, 2400, sheet.height - fade[1] - 430];
  const box = ([x, y, width, height], fill) => `<rect x="${x}" y="${y}" width="${width}" height="${height}" ${fill}/>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${sheet.width} ${sheet.height}" width="${size[0] / 300 * 25.4}mm" height="${size[1] / 300 * 25.4}mm">
<title>${safe(poster.title)}</title>
<defs><style>@font-face{font-family:Figtree;font-weight:300 900;src:url(data:font/ttf;base64,${font})}</style>
<linearGradient id="fade" ${sheet.wide ? "" : 'x2="0" y2="1"'}>${stops}</linearGradient></defs>
<rect id="page" width="100%" height="100%" fill="${style.page}"/>
<path id="park" fill="${style.park}" d="${scene.parks.d}"/>
<path id="water" fill="${style.water}" d="${scene.water.d}"/>
<path id="rivers" fill="none" stroke="${style.water}" stroke-width="9" d="${scene.rivers.d}"/>
${layers.map(([name, from, to, colour]) => `<g id="${name}" fill="none" stroke="${colour}" stroke-linecap="round" stroke-linejoin="round">
<path fill="${colour}" stroke="none" opacity=".72" d="${within(scene.buildings, from, to).map(b => b.d).join("")}"/>
${[5, 4, 3, 2, 1, 0].map(kind => `<path stroke-width="${scene.widths[kind].toFixed(1)}" d="${within(scene.streets, from, to).filter(s => s.kind === kind).map(s => s.d).join("")}"/>`).join("\n")}
</g>`).join("\n")}
<g id="space-for-words">${box(solid, `fill="${style.page}" opacity=".97"`)}${box(fade, 'fill="url(#fade)"')}</g>
${poster.mark ? `<circle id="mark" cx="${cx + (poster.mark[0] - poster.view.x) * scale}" cy="${cy + (poster.mark[1] - poster.view.y) * scale}" r="30" fill="none" stroke="${style.ink}" stroke-width="12"/>` : ""}
<g id="words" font-family="Figtree, sans-serif" shape-rendering="crispEdges" style="white-space:pre">
${[...wordsAndBoxes(sheet, style, table, poster, 31)].map(item => item.text === undefined ? box([item.x, item.y, item.width, item.height], `fill="${item.colour}"`)
    : `<text x="${item.x}" y="${item.y}" font-size="${item.size}" font-weight="${item.weight}" fill="${item.colour}" text-anchor="${item.anchor}">${safe(item.text)}</text>`).join("\n")}
</g>
</svg>
`;
}

export async function toPdf(jpeg, [width, height]) { // one page with the picture, at 300 dots per inch
  const [w, h] = [width, height].map(side => (side * 72 / 300).toFixed(2)), picture = new Uint8Array(await jpeg.arrayBuffer()), parts = [], places = [];
  const place = `q ${w} 0 0 ${h} 0 0 cm /I Do Q`;
  let at = 0;
  const write = part => { parts.push(part); at += part.length; }; // all text here is plain ASCII, one byte a letter
  const object = (head, data) => {
    places.push(at);
    write(`${places.length} 0 obj\n${head}\n`);
    if (data) { write("stream\n"); write(data); write("\nendstream\n"); }
    write("endobj\n");
  };
  write("%PDF-1.4\n");
  object("<< /Type /Catalog /Pages 2 0 R >>");
  object("<< /Type /Pages /Kids [3 0 R] /Count 1 >>");
  object(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${w} ${h}] /Resources << /XObject << /I 4 0 R >> >> /Contents 5 0 R >>`);
  object(`<< /Type /XObject /Subtype /Image /Width ${width} /Height ${height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${picture.length} >>`, picture);
  object(`<< /Length ${place.length} >>`, place);
  const table = at;
  write(`xref\n0 6\n0000000000 65535 f \n${places.map(p => `${String(p).padStart(10, "0")} 00000 n \n`).join("")}trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${table}\n%%EOF\n`);
  return new Blob(parts, { type: "application/pdf" });
}
