# Publicación del pack en un solo paso

El workflow **Release content pack** crea el borrador de la release en **dos** repos con el mismo zip, las mismas sumas y el mismo texto:

- `elhortelanoo/dailycintia` (privado), con el `GITHUB_TOKEN` normal del workflow.
- `elhortelanoo/dailycintia-content` (público; de aquí lee el lanzador), con un token propio guardado como secreto `CONTENT_REPO_TOKEN`.

Ya no hay que copiar nada a mano. Sigue habiendo un paso humano a propósito: **publicar el borrador** (el de `dailycintia-content` es el que ven los jugadores; publica también el otro para dejar constancia).

Si falta el secreto, o el token no sirve, o esa release ya existe en `dailycintia-content`, el workflow **falla en el primer minuto** con un mensaje claro y sin haber compilado ni creado nada.

## Crear el token (una sola vez)

1. En GitHub, con la cuenta `elhortelanoo`: foto de perfil → **Settings** → abajo del todo **Developer settings** → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**.
2. **Token name:** `dailycintia-content-release`. **Expiration:** 1 año (apunta la fecha; al caducar el workflow avisará y habrá que repetir esto).
3. **Resource owner:** `elhortelanoo`.
4. **Repository access:** **Only select repositories** → elige solo `dailycintia-content`.
5. **Permissions** → **Repository permissions** → **Contents: Read and write**. Nada más (Metadata: Read-only se pone solo).
6. **Generate token** y copia el valor (empieza por `github_pat_…`; solo se ve una vez).

## Guardarlo como secreto

1. Entra en el repo `elhortelanoo/dailycintia` → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**.
2. **Name:** `CONTENT_REPO_TOKEN` (exactamente así). **Secret:** pega el token. **Add secret**.
3. Para probar sin publicar nada: Actions → **Release content pack** → Run workflow con una versión nueva; el primer paso debe decir «Token correcto». Si no quieres crear un borrador, cancela la ejecución después de ese paso.
