# three.js empaquetado

`three-0.170.0-3.min.js` es three.js 0.170.0 (licencia MIT) con **solo** las clases que usan `site/escena.js` y `site/motor3d.js` (más `RoomEnvironment`, de `three/addons`), empaquetado y minificado con esbuild una vez, en local. Así la escena 3D funciona sin conexión y sin CDN, y Vercel no instala nada (`installCommand: ""`). Pesa ≈ 494 KB contra los 692 KB de `three.module.min.js` completo.

Para rehacerlo (por ejemplo, si `escena.js` usa una clase nueva): agrega la clase a `entrada.mjs` y, en una carpeta vacía fuera del repo:

```bash
npm i esbuild@0.24.0      # primero: npm i borra de node_modules lo que no instaló él
npm pack three@0.170.0 && mkdir -p node_modules/three && tar xzf three-0.170.0.tgz -C node_modules/three --strip-components 1
npx esbuild entrada.mjs --bundle --format=esm --minify --target=es2020 --legal-comments=none --outfile=three-0.170.0.min.js
```

Copia el archivo aquí y pon su `sha256` en `version.json` (`shasum -a 256 three-0.170.0.min.js`); el build falla si no coinciden. Cada vez que lo rehagas (aunque sea la misma versión de three.js), cambia el nombre del archivo (`three-0.170.0-3.min.js` → `-4`…), `archivo` y `cache` en `version.json` y el `import` de `escena.js` y `motor3d.js`: el service worker usa `cache` como llave, y con la misma llave quien ya visitó la app se quedaría con el paquete viejo.
