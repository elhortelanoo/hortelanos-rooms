// Qué campos de un manifiesto pueden cambiar de una versión publicada a la siguiente. Lo usan verify-pack.mjs y
// tests/test_pack_manifest.mjs.
//
// Pueden cambiar la versión, el lanzador mínimo y engine.rooms (el commit de este repo con el que se compiló, que es
// otro en cada versión); añadir campos también se puede. Todo lo demás sigue igual.
const FREE = ['contentVersion', 'compat.minLauncherVersion', 'engine.rooms'];

/** Los campos de `before` que faltan en `after` o cambian sin poder. `ported`: los que cambian por venir de otro motor. */
export function changedFields(before, after, ported = []) {
  const errors = [];
  const keep = (a, b, path) => {
    if (ported.includes(path)) return;
    if (FREE.includes(path) && typeof a === typeof b) return;
    if (a && typeof a === 'object' && !Array.isArray(a)) {
      for (const [k, v] of Object.entries(a)) keep(v, b?.[k], path ? `${path}.${k}` : k);
    } else if (JSON.stringify(a) !== JSON.stringify(b)) {
      errors.push(`Cambia o falta un campo del pack publicado: ${path} (${JSON.stringify(a)} -> ${JSON.stringify(b)}).`);
    }
  };
  keep(before, after, '');
  return errors;
}
