// Keep all matching in the tab. Each input is converted to sRGB, then to OKLab.
export function parseHex(value) {
  const match = /^#?([0-9a-f]{6})$/i.exec(String(value).trim());
  return match ? match[1].toUpperCase() : null;
}

export function fromHash(hash) {
  return /^#colour=[0-9a-f]{6}$/i.test(hash) ? parseHex(hash.slice(8)) : null;
}

export function hslHex(c) {
  if (!c || !['h', 's', 'l'].every(key => Number.isInteger(c[key]) &&
      c[key] >= 0 && c[key] <= (key === 'h' ? 360 : 100))) return null;
  const l = c.l / 100, a = (c.s / 100) * Math.min(l, 1 - l);
  return [0, 8, 4].map(n => {
    const k = (n + c.h / 30) % 12;
    const channel = l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
    return Math.round(channel * 255).toString(16).padStart(2, '0');
  }).join('').toUpperCase();
}

// sRGB D65 to OKLab. Coefficients from https://bottosson.github.io/posts/oklab/
function lab(hex) {
  const [r,g,b] = [0,2,4].map(i => {
    const v = parseInt(hex.slice(i,i+2),16) / 255;
    return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4;
  });
  const l = Math.cbrt(.4122214708*r + .5363325363*g + .0514459929*b);
  const m = Math.cbrt(.2119034982*r + .6806995451*g + .1073969566*b);
  const s = Math.cbrt(.0883024619*r + .2817188376*g + .6299787005*b);
  return [
    .2104542553*l + .793617785*m - .0040720468*s,
    1.9779984951*l - 2.428592205*m + .4505937099*s,
    .0259040371*l + .7827717662*m - .808675766*s
  ];
}

export function prepare(rows) {
  const out = [];
  for (const row of rows) {
    const hex = hslHex(row?.color);
    if (hex && row.is_public_domain === true && /^[a-f0-9-]{36}$/.test(row.image_id) &&
        Number.isSafeInteger(row.id) && row.id > 0 && Number.isInteger(row.date_start) &&
        row.credit_line && row.title) {
      out.push({row, hex, lab:lab(hex), decade: Math.floor(row.date_start/10) * 10});
    }
  }
  return out;
}

export function nearest(index, value) {
  const hex = parseHex(value);
  if (!hex) return [];
  const target = lab(hex), picks = [];
  const ranked = index.map(work => ({
    ...work, distance: Math.hypot(...work.lab.map((c,i) => c - target[i]))
  })).sort((a,b) => a.distance - b.distance || a.row.id - b.row.id);
  for (const item of ranked) {
    if (picks.every(p => p.decade !== item.decade && p.row.image_id !== item.row.image_id)) picks.push(item);
    if (picks.length === 3) break;
  }
  return picks;
}
