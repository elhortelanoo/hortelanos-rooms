#!/usr/bin/env node
// archive/names-es.json de un pack v2 a partir de la tabla que saca de la ROM el extractor del lanzador
// (scripts/extract-expansion-names.py). El filtro «traducido o no» es el del lanzador (buildExpansion).
//
//   node scripts/pack-names.mjs <carpeta-del-lanzador> <tabla.json> <names-es.json>
import { writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [launcher, table, out] = process.argv.slice(2);
if (!out) throw new Error('uso: pack-names.mjs <lanzador> <tabla.json> <names-es.json>');
const { buildExpansion } = await import(pathToFileURL(join(resolve(launcher), 'scripts', 'gen-names-es.mjs')));
const built = buildExpansion(table);
const kinds = ['species', 'moves', 'items'];
const names = Object.fromEntries(kinds.map((k) => [k, built[k].names]));
names.fallback = Object.fromEntries(kinds.map((k) => [k, built[k].fallback]));
writeFileSync(out, `${JSON.stringify(names)}\n`);
console.log(`pack-names: ${out} (${kinds.map((k) => `${k} ${Object.keys(names[k]).length}`).join(', ')})`);
