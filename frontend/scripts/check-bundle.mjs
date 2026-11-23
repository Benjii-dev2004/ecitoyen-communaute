import { readdir, readFile } from 'node:fs/promises';
import { gzipSync } from 'node:zlib';
const directory = new URL('../dist/ecitoyen/browser/', import.meta.url);
// Les fichiers du service worker tournent à part : ils ne sont pas du JavaScript de l'application.
const workers = new Set(['ngsw-worker.js', 'safety-worker.js', 'worker-basic.min.js']);
const files = (await readdir(directory)).filter(name => name.endsWith('.js') && !workers.has(name));
if (!files.length) throw new Error('Aucun bundle trouvé. Lancez la compilation.');
let total = 0;
for (const file of files) total += gzipSync(await readFile(new URL(file, directory))).length;
console.log(`B14 : JavaScript complet compressé = ${Math.round(total / 1024)} Kio, limite 500 Kio.`);
if (total >= 500 * 1024) process.exit(1);
