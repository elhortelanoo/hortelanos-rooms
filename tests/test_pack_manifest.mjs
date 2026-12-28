// Sin compilar nada: el manifiesto v2 que sale de cada room.json cumple el esquema del lanzador (rama web), no
// quita ningún campo del pack publicado y sus variantes reservadas llevan hideOnCard y achievement a la vez.
//
//   LAUNCHER_DIR=<copia del lanzador> node tests/test_pack_manifest.mjs
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = resolve(fileURLToPath(new URL('..', import.meta.url)));
const launcher = resolve(process.env.LAUNCHER_DIR ?? join(ROOT, 'build', 'launcher'));
const json = (p) => JSON.parse(readFileSync(p, 'utf8'));
const { validate } = await import(pathToFileURL(join(launcher, 'scripts', 'json-schema-lite.mjs')));

const schema = json(join(ROOT, 'docs', 'pack-v2.schema.json'));
assert.deepEqual(schema, json(join(launcher, 'docs', 'pack-v2.schema.json')), 'docs/pack-v2.schema.json no es el del lanzador');

const work = mkdtempSync(join(tmpdir(), 'pack-manifest-'));
try {
  for (const room of readdirSync(join(ROOT, 'rooms'))) {
    const out = join(work, `${room}.json`);
    execFileSync('python3', [join(ROOT, 'scripts', 'gen-room-config.py'), room, '--manifest', out, '--version', '9.9.9'], { stdio: 'pipe' });
    const manifest = json(out);
    assert.deepEqual(validate(schema, manifest), [], `${room}: no cumple el esquema`);
    const before = json(join(launcher, 'games', manifest.id, 'game.manifest.json'));
    for (const key of Object.keys(before)) assert.ok(key in manifest, `${room}: falta ${key}`);
    // Una room portada desde otro motor (pack.portedFrom: su protocolo publicado) cambia de protocolo, ROM, modos y retrato
    // a propósito; el juego, la semilla, el rival y las claves del progreso guardado no pueden cambiar.
    const portedFrom = json(join(ROOT, 'rooms', room, 'room.json')).pack.portedFrom;
    if (portedFrom && before.protocolId === portedFrom) {
      const { titleAsset: _new, ...client } = manifest.client;
      const { titleAsset: _old, ...clientBefore } = before.client;
      assert.deepEqual([manifest.id, manifest.name, client], [before.id, before.name, clientBefore], `${room}: cambia la identidad del juego`);
    } else {
      for (const key of ['id', 'name', 'protocolId', 'rom', 'client', 'modes']) {
        assert.deepEqual(manifest[key], before[key], `${room}: cambia ${key}`);
      }
    }
    for (const v of manifest.rival.variants) assert.equal(v.hideOnCard === true, Boolean(v.achievement), `${room}: variante ${v.id}: hideOnCard y achievement van juntos`);
    console.log(`OK manifiesto v2 de ${manifest.id}`);
  }
} finally {
  rmSync(work, { recursive: true, force: true });
}
