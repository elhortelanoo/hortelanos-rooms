// Lo que tiene que cumplir el puente de un juego libre con el launcher (docs/PROTOCOLO-MUNDO.md): los dos symbols, cada
// uno con el SHA-256 de su ROM, y el bloque de configuración una sola vez en cada ROM y sin tocar. Lo usa
// verify-free-pack.mjs; tests/test_mundo_pack.mjs lo prueba sin compilar nada.
import { createHash } from 'node:crypto';

export const CONFIG_MAGIC = 'MUNDOCAMP-CONF01';
const EWRAM = [0x02000000, 0x02040000];
const IWRAM = [0x03000000, 0x03008000];
const ROM = [0x08000000, 0x0a000000];
const ADDRESSES = {
  mundo: EWRAM, frame: IWRAM, heldKeys: IWRAM, inBattle: IWRAM, mainFunc: IWRAM, choose: ROM, chosen: ROM,
  turn: IWRAM, rng: IWRAM, battleMons: EWRAM, outcome: EWRAM,
};

function configErrors(rom, which) {
  const at = [];
  for (let i = rom.indexOf(CONFIG_MAGIC); i >= 0; i = rom.indexOf(CONFIG_MAGIC, i + 1)) at.push(i);
  if (at.length !== 1) return [`La ROM ${which} lleva la firma ${CONFIG_MAGIC} ${at.length} veces, no una.`];
  const [start] = at;
  const fields = [16, 20, 24, 28].map((offset) => (start + offset + 4 <= rom.length ? rom.readUInt32LE(start + offset) : -1));
  const errors = [];
  if (start % 4) errors.push(`El bloque ${CONFIG_MAGIC} de la ROM ${which} no está alineado a 4.`);
  if (String(fields) !== '1,0,0,0') errors.push(`El bloque ${CONFIG_MAGIC} de la ROM ${which} no está sin tocar (versión 1 y ceros): ${fields}.`);
  return errors;
}

function symbolsErrors(path, read, rom, which) {
  let data;
  try {
    data = JSON.parse(read(path).toString('utf8'));
  } catch (e) {
    return [`No se puede leer ${path}: ${e.message}`];
  }
  const errors = [];
  if (data.format !== 'mundo-v1') errors.push(`${path}: format no es mundo-v1.`);
  const sha = createHash('sha256').update(rom).digest('hex');
  if (data.romSha256 !== sha) errors.push(`${path}: romSha256 no es el de la ROM ${which}.`);
  const names = Object.keys(data.addresses ?? {});
  for (const name of names) if (!(name in ADDRESSES)) errors.push(`${path}: sobra la dirección «${name}».`);
  for (const [name, [low, high]] of Object.entries(ADDRESSES)) {
    const value = data.addresses?.[name];
    if (!Number.isInteger(value) || value < low || value >= high) errors.push(`${path}: «${name}» falta o está fuera de su memoria.`);
    else if (low === ROM[0] && value % 2 !== 1) errors.push(`${path}: «${name}» no lleva el bit Thumb.`);
  }
  return errors;
}

/** `roms`: [española, inglesa] ya descomprimidas; `read(ruta)`: un archivo del pack. */
export function mundoPackErrors(manifest, read, roms) {
  const expected = ['symbols/mundo.json', 'symbols/mundo-en.json'];
  const declared = [manifest.symbols, manifest.locales?.en?.symbols];
  const errors = [];
  roms.forEach((rom, i) => {
    const which = ['española', 'inglesa'][i];
    errors.push(...configErrors(rom, which));
    if (declared[i] !== expected[i]) errors.push(`El manifiesto no declara ${expected[i]} para la ROM ${which}.`);
    else errors.push(...symbolsErrors(declared[i], read, rom, which));
  });
  return errors;
}
