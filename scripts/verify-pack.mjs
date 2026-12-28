#!/usr/bin/env node
// Comprobaciones de un zip de pack v2 con el código del lanzador (checkPack de scripts/publish-pack.mjs y
// scripts/verify-protocol.sh). Lo llama scripts/verify-pack.sh.
//
//   node scripts/verify-pack.mjs <carpeta-del-lanzador> <zip> <versión>
import { execFileSync } from 'node:child_process';
import { cpSync, mkdtempSync, readdirSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { gunzipSync } from 'node:zlib';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = resolve(fileURLToPath(new URL('..', import.meta.url)));
const [launcherArg, zip, version] = process.argv.slice(2);
if (!version) throw new Error('uso: verify-pack.mjs <lanzador> <zip> <versión>');
const launcher = resolve(launcherArg);
const fromLauncher = (p) => import(pathToFileURL(join(launcher, p)));
const json = (p) => JSON.parse(readFileSync(p, 'utf8'));
const { checkPack, loadPack, loadV2Context, unpackZip, compareVersions, FIRST_V2_LAUNCHER } = await fromLauncher('scripts/publish-pack.mjs');

const errors = [];
const warnings = [];
// El esquema es el del lanzador; la copia de este repo no puede separarse de él.
if (JSON.stringify(json(join(ROOT, 'docs/pack-v2.schema.json'))) !== JSON.stringify(json(join(launcher, 'docs/pack-v2.schema.json')))) {
  errors.push('docs/pack-v2.schema.json no es el del lanzador (rama web).');
}

const work = mkdtempSync(join(tmpdir(), 'verify-pack-'));
const staged = join(launcher, 'games', '_verify-pack');
try {
  const pack = loadPack(unpackZip(readFileSync(zip), join(work, 'pack')));
  const { manifest, symbols, romSha, files } = pack;
  const catalog = json(join(launcher, 'catalog/catalog.json'));
  const catalogGame = catalog.games.find((g) => g.id === manifest.id);
  if (!catalogGame) throw new Error(`${manifest.id} no está en el catálogo del lanzador.`);

  // Los packs v2 exigen un lanzador con lector v2. Mientras el catálogo diga una versión anterior, publish-pack
  // los rechaza: aquí se avisa y se comprueba todo lo demás como si ya estuviera.
  let web = catalog.launcher;
  const needed = manifest.compat?.minLauncherVersion ?? FIRST_V2_LAUNCHER;
  if (compareVersions(web.version, needed) < 0) {
    warnings.push(`El pack exige el lanzador ${needed} y la web declara la ${web.version}: publish-pack lo rechazará hasta que se suba.`);
    web = { ...web, version: needed };
  }

  // Una room portada desde otro motor (pack.portedFrom en su room.json: el protocolo publicado) cambia de protocolo, ROM y
  // modos a propósito. Mientras el catálogo diga el protocolo antiguo, publish-pack la rechaza: se avisa y se sigue.
  const portedFrom = readdirSync(join(ROOT, 'rooms')).map((r) => json(join(ROOT, 'rooms', r, 'room.json')).pack)
    .find((p) => p.id === manifest.id)?.portedFrom;
  if (portedFrom && catalogGame.protocolId === portedFrom) {
    warnings.push(`El catálogo declara ${portedFrom} para ${manifest.id} y el pack trae ${manifest.protocolId}: publish-pack lo rechazará hasta que se cambie en el lanzador.`);
    catalogGame.protocolId = manifest.protocolId;
  }

  const current = json(join(launcher, catalogGame.packPath, 'game.manifest.json'));
  const result = checkPack({
    catalogGame, launcher: web, currentVersion: current.contentVersion, tagVersion: version,
    manifest, symbols, romSha, tables: {}, v2: await loadV2Context(pack),
  });
  errors.push(...result.errors);
  warnings.push(...result.warnings);

  // v2 añade campos y no quita ninguno: lo del pack publicado hoy sigue igual (salvo versión y lanzador mínimo).
  const ported = portedFrom && current.protocolId === portedFrom ? ['protocolId', 'rom', 'compat.runnerAdapters'] : [];
  const keep = (before, after, path) => {
    if (ported.includes(path)) return;
    if (path === 'contentVersion' || path === 'compat.minLauncherVersion') return;
    if (before && typeof before === 'object' && !Array.isArray(before)) {
      for (const [k, v] of Object.entries(before)) keep(v, after?.[k], path ? `${path}.${k}` : k);
    } else if (JSON.stringify(before) !== JSON.stringify(after)) {
      errors.push(`Cambia o falta un campo del pack publicado: ${path} (${JSON.stringify(before)} -> ${JSON.stringify(after)}).`);
    }
  };
  keep(current, manifest, '');

  // Una variante reservada lleva las dos cosas: oculta en la tarjeta y con su logro.
  for (const v of manifest.rival?.variants ?? []) {
    if ((v.hideOnCard === true) !== Boolean(v.achievement)) {
      errors.push(`La variante ${v.id} debe llevar hideOnCard y achievement a la vez, o ninguno.`);
    }
  }
  if (!files.has('licenses.txt')) errors.push('Falta licenses.txt.');
  if (!files.has(manifest.client?.titleAsset)) errors.push(`Falta client.titleAsset (${manifest.client?.titleAsset}).`);
  const rom = gunzipSync(readFileSync(join(work, 'pack', manifest.rom.path)));
  const magic = Buffer.from(manifest.rom.configMagic);
  const first = rom.indexOf(magic);
  if (first < 0 || rom.indexOf(magic, first + 1) >= 0) errors.push(`La firma ${manifest.rom.configMagic} debe aparecer una sola vez en la ROM.`);

  cpSync(join(work, 'pack'), staged, { recursive: true });
  execFileSync('bash', ['scripts/verify-protocol.sh', 'games/_verify-pack'], { cwd: launcher, stdio: 'inherit' });
} finally {
  rmSync(work, { recursive: true, force: true });
  rmSync(staged, { recursive: true, force: true });
}

for (const w of warnings) console.log(`AVISO: ${w}`);
for (const e of errors) console.error(`ERROR: ${e}`);
if (errors.length) process.exit(1);
console.log(`OK: pack v2 ${version} válido (${zip}).`);
