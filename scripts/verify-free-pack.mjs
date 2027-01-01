#!/usr/bin/env node
// Comprobaciones del zip de un juego libre (kind: free). Lo llama scripts/verify-pack.sh según el room.json de la room, no
// según lo que diga el zip: un daily no puede pasar por aquí poniéndose «kind».
//
//   node scripts/verify-free-pack.mjs <carpeta-del-lanzador> <zip> <versión> <id>
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { gunzipSync } from 'node:zlib';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { mundoPackErrors } from './mundo-pack-checks.mjs';

const ROOT = resolve(fileURLToPath(new URL('..', import.meta.url)));
const [launcherArg, zip, version, id] = process.argv.slice(2);
if (!id) throw new Error('uso: verify-free-pack.mjs <lanzador> <zip> <versión> <id>');
const fromLauncher = (p) => import(pathToFileURL(join(resolve(launcherArg), p)));
const { unpackZip } = await fromLauncher('scripts/publish-pack.mjs');
const { validate } = await fromLauncher('scripts/json-schema-lite.mjs');

const errors = [];
const work = mkdtempSync(join(tmpdir(), 'verify-free-'));
try {
  const dir = unpackZip(readFileSync(zip), join(work, 'pack'));
  const root = typeof dir === 'string' ? dir : join(work, 'pack');
  const manifest = JSON.parse(readFileSync(join(root, 'game.manifest.json'), 'utf8'));
  errors.push(...validate(JSON.parse(readFileSync(join(ROOT, 'docs/pack-v2-free.schema.json'), 'utf8')), manifest));
  if (manifest.id !== id) errors.push(`El id es ${manifest.id} y debe ser ${id}.`);
  if (manifest.contentVersion !== version) errors.push(`contentVersion es ${manifest.contentVersion} y debe ser ${version}.`);
  const base = /^EXPANSION_COMMIT="?([0-9a-f]+)/m.exec(readFileSync(join(ROOT, 'engine/base.lock'), 'utf8'))?.[1];
  if (!manifest.engine?.base || !base?.startsWith(manifest.engine.base)) errors.push('engine.base no es el de engine/base.lock.');

  if (readFileSync(join(root, 'licenses.txt'), 'utf8').trim().length < 200) errors.push('licenses.txt está vacío.');
  const roms = [manifest.rom?.path, manifest.locales?.en?.rom].map((p) => gunzipSync(readFileSync(join(root, p))));
  roms.forEach((rom, i) => {
    const which = ['española', 'inglesa'][i];
    const sum = rom.subarray(0xa0, 0xbd).reduce((a, b) => (a - b) & 0xff, 0);
    if (rom[0xb2] !== 0x96 || rom[0xbd] !== ((sum - 0x19) & 0xff)) errors.push(`La ROM ${which} no tiene una cabecera de GBA válida.`);
    // Las firmas de los dailies: con ellas el lanzador la tomaría por uno.
    for (const magic of ['DAILYMAX-CONF-V1', 'DAILYMAX-STATUS1', 'DAILYRED-CONF-V2', 'DAILYRED-STATUS1']) {
      if (rom.includes(magic)) errors.push(`La ROM ${which} lleva la firma ${magic} de los dailies.`);
    }
  });
  if (roms[0].equals(roms[1])) errors.push('La ROM española y la inglesa son la misma.');
  errors.push(...mundoPackErrors(manifest, (p) => readFileSync(join(root, p)), roms));
} finally {
  rmSync(work, { recursive: true, force: true });
}
for (const e of errors) console.error(`ERROR: ${e}`);
if (errors.length) process.exit(1);
console.log(`OK: pack libre ${id} ${version} válido (${zip}).`);
