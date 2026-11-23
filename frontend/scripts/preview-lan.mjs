// Aperçu sur téléphone : sert la version compilée (dist/) sur le réseau local, sans dépendance.
// Usage (PowerShell, depuis frontend/) : node scripts/preview-lan.mjs [port]
// Toute adresse sans fichier renvoie index.html (navigation Angular). Développement uniquement.
// Les appels /api/ sont relayés vers le serveur Django local (127.0.0.1:8000), comme `npm start`.
import { createServer, request } from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import { networkInterfaces } from 'node:os';
import { extname, join, normalize, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../dist/ecitoyen/browser/', import.meta.url));
const port = Number(process.argv[2] ?? 4300);
const types = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8', '.svg': 'image/svg+xml', '.ico': 'image/x-icon',
  '.woff2': 'font/woff2', '.woff': 'font/woff', '.png': 'image/png', '.webp': 'image/webp', '.txt': 'text/plain',
};

async function resolve(urlPath) {
  const clean = normalize(decodeURIComponent(urlPath.split('?')[0])).replace(/^([/\\])+/, '');
  const file = join(root, clean);
  if (!file.startsWith(root.endsWith(sep) ? root : root + sep)) return null;
  try {
    if ((await stat(file)).isFile()) return file;
  } catch { /* fichier absent : route de l'application */ }
  return extname(clean) ? null : join(root, 'index.html');
}

const API = { host: '127.0.0.1', port: 8000 };

function proxy(req, res) {
  const upstream = request(
    { ...API, path: req.url, method: req.method, headers: { ...req.headers, host: `${API.host}:${API.port}` } },
    (answer) => {
      res.writeHead(answer.statusCode ?? 502, answer.headers);
      answer.pipe(res);
    },
  );
  upstream.on('error', () => {
    res.writeHead(502, { 'Content-Type': 'application/json; charset=utf-8' });
    res.end(JSON.stringify({ error: { code: 'SERVICE_UNAVAILABLE', message: 'Serveur Django injoignable.', details: [] } }));
  });
  req.pipe(upstream);
}

createServer(async (req, res) => {
  if ((req.url ?? '').startsWith('/api/')) { proxy(req, res); return; }
  const file = await resolve(req.url ?? '/');
  if (!file) { res.writeHead(404).end(); return; }
  const body = await readFile(file);
  res.writeHead(200, { 'Content-Type': types[extname(file)] ?? 'application/octet-stream', 'Cache-Control': 'no-cache' });
  res.end(body);
}).listen(port, '0.0.0.0', () => {
  const candidates = Object.entries(networkInterfaces()).flatMap(([name, list]) =>
    (list ?? []).filter((i) => i.family === 'IPv4' && !i.internal).map((i) => ({ name, url: `http://${i.address}:${port}` })));
  // Les cartes virtuelles (VirtualBox, WSL, Hyper-V) ne sont pas joignables depuis un téléphone.
  const wifi = candidates.filter((candidate) => /wi-?fi|wlan/i.test(candidate.name));
  const addresses = (wifi.length ? wifi : candidates).map((candidate) => candidate.url);
  console.log(`Aperçu prêt.\n  Sur ce PC : http://localhost:${port}\n  Sur le téléphone (même Wi-Fi) :\n  ${addresses.join('\n  ')}`);
});
