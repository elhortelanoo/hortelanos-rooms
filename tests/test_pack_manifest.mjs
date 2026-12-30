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
import { changedFields } from '../scripts/pack-fields.mjs';

const ROOT = resolve(fileURLToPath(new URL('..', import.meta.url)));
const launcher = resolve(process.env.LAUNCHER_DIR ?? join(ROOT, 'build', 'launcher'));
const json = (p) => JSON.parse(readFileSync(p, 'utf8'));
const { validate } = await import(pathToFileURL(join(launcher, 'scripts', 'json-schema-lite.mjs')));

const schema = json(join(ROOT, 'docs', 'pack-v2.schema.json'));
assert.deepEqual(schema, json(join(launcher, 'docs', 'pack-v2.schema.json')), 'docs/pack-v2.schema.json no es el del lanzador');

const freeSchema = json(join(ROOT, 'docs', 'pack-v2-free.schema.json'));

const checkedNext = [];
const work = mkdtempSync(join(tmpdir(), 'pack-manifest-'));
try {
  for (const room of readdirSync(join(ROOT, 'rooms'))) {
    const free = json(join(ROOT, 'rooms', room, 'room.json')).kind === 'free';
    const out = join(work, `${room}.json`);
    execFileSync('python3', [join(ROOT, 'scripts', 'gen-room-config.py'), room, '--manifest', out, '--version', '9.9.9', '--rooms-commit', 'fedcba987654'], { stdio: 'pipe' });
    const manifest = json(out);
    if (free) { // no es un daily: ni semilla ni protocolo, y su propio esquema
      assert.deepEqual(validate(freeSchema, manifest), [], `${room}: no cumple el esquema de los juegos libres`);
      assert.notDeepEqual(validate(schema, manifest), [], `${room}: un juego libre no puede pasar por un daily`);
      for (const key of ['protocolId', 'client', 'modes', 'archive']) {
        assert.notDeepEqual(validate(freeSchema, { ...manifest, [key]: {} }), [], `${room}: un juego libre no lleva ${key}`);
      }
      console.log(`OK manifiesto libre de ${manifest.id}`);
      continue;
    }
    assert.notDeepEqual(validate(freeSchema, manifest), [], `${room}: un daily no puede pasar por un juego libre`);
    assert.notDeepEqual(validate(schema, { ...manifest, kind: 'free' }), [], `${room}: un daily no admite kind`);
    assert.deepEqual(validate(schema, manifest), [], `${room}: no cumple el esquema`);
    const before = json(join(launcher, 'games', manifest.id, 'game.manifest.json'));
    for (const key of Object.keys(before)) assert.ok(key in manifest, `${room}: falta ${key}`);
    // Una room portada desde otro motor (pack.portedFrom: su protocolo publicado) cambia de protocolo, ROM y modos a
    // propósito; el juego, la semilla, el rival, el retrato y las claves del progreso guardado no pueden cambiar.
    const portedFrom = json(join(ROOT, 'rooms', room, 'room.json')).pack.portedFrom;
    if (portedFrom && before.protocolId === portedFrom) {
      for (const key of ['id', 'name', 'client']) assert.deepEqual(manifest[key], before[key], `${room}: cambia ${key}`);
    } else {
      for (const key of ['id', 'name', 'protocolId', 'rom', 'client', 'modes']) {
        assert.deepEqual(manifest[key], before[key], `${room}: cambia ${key}`);
      }
    }
    for (const v of manifest.rival?.variants ?? []) assert.equal(v.hideOnCard === true, Boolean(v.achievement), `${room}: variante ${v.id}: hideOnCard y achievement van juntos`);
    // La siguiente versión de un pack publicado (scripts/pack-fields.mjs): otro commit en engine.rooms vale; tocar o
    // quitar cualquier otro campo, no.
    if (before.engine) {
      const next = structuredClone(before);
      next.contentVersion = '9.9.9';
      next.engine.rooms = 'fedcba987654';
      assert.deepEqual(changedFields(before, next), [], `${room}: engine.rooms tiene que poder cambiar`);
      const leaves = (o, path = []) => Object.entries(o).flatMap(([k, v]) => (v && typeof v === 'object' && !Array.isArray(v) ? leaves(v, [...path, k]) : [[...path, k]]));
      for (const path of leaves(before)) {
        const name = path.join('.');
        const change = (value) => {
          const copy = structuredClone(before);
          const parent = path.slice(0, -1).reduce((o, k) => o[k], copy);
          if (value === undefined) delete parent[path.at(-1)];
          else parent[path.at(-1)] = value;
          return changedFields(before, copy).length;
        };
        assert.equal(change(undefined), 1, `${room}: se puede quitar ${name}`);
        if (!['contentVersion', 'compat.minLauncherVersion', 'engine.rooms'].includes(name)) assert.equal(change('otro valor'), 1, `${room}: se puede cambiar ${name}`);
      }
      assert.deepEqual(changedFields(before, { ...manifest, contentVersion: '9.9.9' }), [], `${room}: el próximo pack cambia un campo publicado`);
      checkedNext.push(room);
    }
    console.log(`OK manifiesto v2 de ${manifest.id}`);
  }
} finally {
  rmSync(work, { recursive: true, force: true });
}
for (const room of ['steven', 'cintia']) assert.ok(checkedNext.includes(room), `${room}: su pack publicado no trae engine y no se ha comprobado`);
