// Semilla del día (misma especificación que seed.py; ver seed.md).
//   node shared/seed/seed.mjs --check   comprueba contra vectors.json
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const LLORON_SALT = 0x4c4c4f52;

export function daySeed(prefix, day) {
  let h = 0x811c9dc5;
  for (const ch of `${prefix}${day}`) {
    h ^= ch.charCodeAt(0);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h || 1;
}

export function mixSeed(value) {
  let s = value >>> 0;
  s ^= s >>> 16;
  s = Math.imul(s, 0x85ebca6b) >>> 0;
  s ^= s >>> 13;
  s = Math.imul(s, 0xc2b2ae35) >>> 0;
  s ^= s >>> 16;
  return s >>> 0;
}

export const lloronSeed = (seed) => mixSeed((seed ^ LLORON_SALT) >>> 0);

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1] && process.argv.includes('--check')) {
  const v = JSON.parse(readFileSync(new URL('./vectors.json', import.meta.url), 'utf8'));
  let n = 0;
  for (const [room, prefix] of Object.entries(v.prefixes)) {
    for (let i = 0; i < v.days; i += 1) {
      const d = new Date(Date.UTC(...v.start.split('-').map((x, k) => (k === 1 ? x - 1 : +x)), 12));
      d.setUTCDate(d.getUTCDate() + i);
      const day = d.toISOString().slice(0, 10);
      const s = daySeed(prefix, day);
      if (s !== v.seeds[room][i] || lloronSeed(s) !== v.lloron[room][i]) { console.error(`${room} ${day}: no coincide`); process.exit(1); }
      n += 1;
    }
  }
  console.log(`seed.mjs: ${n} fechas x 2 semillas, iguales a vectors.json`);
}
