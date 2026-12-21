// Vuelca el equipo del evento especial TAL COMO ENTRA EN COMBATE (gDailyMaxFoeDump, DAILYMAX-FOES-V1) de la ROM de pruebas.
//
//   node scripts/serve.mjs 8081 &
//   node tests/teams/dump_special.mjs [volcado.json] [semilla]
//   python3 tests/teams/verify_special.py pokeemerald-expansion volcado.json
//
// Abre el juego (?debug=1&seed=900003) en un Brave/Chrome sin pantalla y SIN SONIDO, pulsa A hasta que empieza el combate
// y lee el volcado de la memoria del emulador, igual que web/game-link.js busca el estado. Perfil desechable; solo se cierra el
// proceso propio. Necesita la ROM de pruebas (web/game/dailymaximo-debug.gba.gz).
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const [outFile = 'volcado.json', seed = '900003'] = process.argv.slice(2);
const BROWSER = process.env.BROWSER || '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser';
const BASE = process.env.BASE_URL || 'http://localhost:8081/';
const PORT = 9333 + Math.floor(Math.random() * 500);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const profile = mkdtempSync(join(tmpdir(), 'dc-dump-'));
const browser = spawn(BROWSER, ['--headless=new', '--mute-audio', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  '--window-size=900,720', '--autoplay-policy=no-user-gesture-required', '--no-first-run', 'about:blank'], { stdio: 'ignore' });
const cleanup = () => { browser.kill(); rmSync(profile, { recursive: true, force: true }); };

async function pageWs() {
  for (let i = 0; i < 60; i++) {
    try {
      const p = (await (await fetch(`http://127.0.0.1:${PORT}/json`)).json()).find((t) => t.type === 'page');
      if (p) return p.webSocketDebuggerUrl;
    } catch { /* aún no */ }
    await sleep(500);
  }
  throw new Error('El navegador no arrancó');
}

const ws = new WebSocket(await pageWs());
await new Promise((r) => (ws.onopen = r));
let nextId = 1;
const pending = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
const send = (method, params = {}) => new Promise((res) => { const id = nextId++; pending.set(id, res); ws.send(JSON.stringify({ id, method, params })); });
const evalJs = async (expr) => (await send('Runtime.evaluate', { expression: expr, returnByValue: true })).result?.result?.value;
const key = async (k, code, vk) => {
  for (const type of ['keyDown', 'keyUp']) {
    await send('Input.dispatchKeyEvent', { type, key: k, code, windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk });
    await sleep(60);
  }
};

// Busca DAILYMAX-FOES-V1 en la memoria del emulador y devuelve el volcado (44 bytes por Pokémon) o null si aún no hay.
const READ = `(() => {
  const heap = window.__emu?.getEmscriptenModule().HEAPU8; if (!heap) return null;
  const magic = new TextEncoder().encode('DAILYMAX-FOES-V1');
  const w = new Uint32Array(heap.buffer, heap.byteOffset, heap.byteLength >>> 2), m = new Uint32Array(magic.buffer);
  for (let i = 0; i < w.length - 4; i++) {
    if (w[i] !== m[0] || w[i+1] !== m[1] || w[i+2] !== m[2] || w[i+3] !== m[3]) continue;
    return Array.from(heap.subarray(i * 4, i * 4 + 24 + 6 * 44));
  }
  return null;
})()`;

function parse(b) {
  const d = new DataView(Uint8Array.from(b).buffer);
  const u16 = (o) => d.getUint16(o, true);
  const mons = [];
  for (let n = 0; n < 6; n++) {
    const o = 24 + n * 44;
    mons.push({
      species: u16(o), item: u16(o + 2), ability: u16(o + 4),
      moves: [6, 8, 10, 12].map((k) => u16(o + k)),
      stats: [14, 16, 18, 20, 22, 24].map((k) => u16(o + k)),
      level: b[o + 26], nature: b[o + 27], gender: b[o + 28],
      ivs: Array.from(b.slice(o + 30, o + 36)), evs: Array.from(b.slice(o + 36, o + 42)),
    });
  }
  return { seed: d.getUint32(16, true), trainerId: u16(20), count: u16(22), mons: mons.slice(0, u16(22)) };
}

let code = 1;
try {
  await send('Page.enable');
  await send('Page.navigate', { url: `${BASE}?debug=1&seed=${seed}` });
  await sleep(3000);
  await evalJs("document.getElementById('play').click()");
  for (let t = 0; t < 400; t++) {
    const raw = await evalJs(READ);
    if (raw) {
      const dump = parse(raw);
      if (dump.count > 0 && dump.seed === Number(seed)) {
        writeFileSync(outFile, JSON.stringify(dump, null, 2) + '\n');
        console.log(`volcado: semilla ${dump.seed}, trainerId ${dump.trainerId}, ${dump.count} Pokémon -> ${outFile}`);
        code = 0;
        break;
      }
    }
    if (t > 8) await key('x', 'KeyX', 88);   // A: avanza textos
    await sleep(900);
  }
  if (code) console.error('No llegó a empezar el combate (o no apareció el volcado) en 400 intentos.');
} finally {
  ws.close();
  cleanup();
}
process.exit(code);
