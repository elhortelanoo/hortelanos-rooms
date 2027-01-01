// Sin compilar nada: las comprobaciones del puente (scripts/mundo-pack-checks.mjs) aceptan un pack bueno y rechazan uno al
// que le falte un symbols, no cuadre romSha256 o no lleve el bloque de configuración una sola vez en cada ROM.
//
//   node tests/test_mundo_pack.mjs
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { CONFIG_MAGIC, mundoPackErrors } from '../scripts/mundo-pack-checks.mjs';

const config = Buffer.alloc(32);
config.write(CONFIG_MAGIC);
config.writeUInt32LE(1, 16);
const rom = (fill) => Buffer.concat([Buffer.alloc(64, fill), config, Buffer.alloc(64, fill)]);
const symbols = (bytes) => Buffer.from(JSON.stringify({
  format: 'mundo-v1',
  romSha256: createHash('sha256').update(bytes).digest('hex'),
  addresses: {
    mundo: 0x02000000, frame: 0x03000000, heldKeys: 0x03000004, inBattle: 0x03000008, mainFunc: 0x0300000c,
    choose: 0x08000001, chosen: 0x08000003, turn: 0x03000010, rng: 0x03000014, battleMons: 0x02000100, outcome: 0x02000200,
  },
}));

const roms = [rom(1), rom(2)];
const manifest = { symbols: 'symbols/mundo.json', locales: { en: { symbols: 'symbols/mundo-en.json' } } };
const files = { 'symbols/mundo.json': symbols(roms[0]), 'symbols/mundo-en.json': symbols(roms[1]) };
const check = (m = manifest, f = files, r = roms) => mundoPackErrors(m, (p) => {
  if (!(p in f)) throw new Error('no está');
  return f[p];
}, r);
const rejects = (errors, pattern) => assert.ok(errors.some((e) => pattern.test(e)), `esperaba ${pattern}: ${errors}`);

assert.deepEqual(check(), []);
for (const name of Object.keys(files)) rejects(check(manifest, { ...files, [name]: undefined }), /No se puede leer/);
for (const name of Object.keys(files)) { const f = { ...files }; delete f[name]; rejects(check(manifest, f), /No se puede leer/); }
rejects(check({ locales: manifest.locales }), /no declara symbols\/mundo\.json/);
rejects(check({ symbols: manifest.symbols, locales: { en: {} } }), /no declara symbols\/mundo-en\.json/);
rejects(check(manifest, { ...files, 'symbols/mundo.json': files['symbols/mundo-en.json'] }), /romSha256/);
const gone = Buffer.alloc(160, 3);
rejects(check(manifest, { ...files, 'symbols/mundo.json': symbols(gone) }, [gone, roms[1]]), /0 veces/);
const twice = Buffer.concat([roms[1], config]);
rejects(check(manifest, { ...files, 'symbols/mundo-en.json': symbols(twice) }, [roms[0], twice]), /2 veces/);
const touched = Buffer.from(roms[0]);
touched.writeUInt32LE(0xffff, 64 + 20);
rejects(check(manifest, { ...files, 'symbols/mundo.json': symbols(touched) }, [touched, roms[1]]), /sin tocar/);
const short = JSON.parse(files['symbols/mundo.json']);
delete short.addresses.rng;
rejects(check(manifest, { ...files, 'symbols/mundo.json': Buffer.from(JSON.stringify(short)) }), /«rng»/);
console.log('OK puente del pack de Mundo de Campeones');
