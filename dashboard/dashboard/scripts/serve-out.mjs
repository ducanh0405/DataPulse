// Serves out/ (the static export) on 127.0.0.1. Usage: node scripts/serve-out.mjs [port]. Node built-ins only.
import { createServer } from 'node:http';
import { readFile, stat } from 'node:fs/promises';
import { dirname, extname, join, normalize, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', 'out');
const port = Number(process.argv[2] ?? 4173);
const types = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json',
  '.txt': 'text/plain; charset=utf-8', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.csv': 'text/csv; charset=utf-8',
};

async function find(pathname) {
  const p = normalize(join(root, decodeURIComponent(pathname)));
  if (p !== root && !p.startsWith(root + sep)) return null; // no path escape
  const s = await stat(p).catch(() => null);
  if (s?.isDirectory()) return find(join(pathname, 'index.html'));
  return s ? p : null;
}

createServer(async (req, res) => {
  const { pathname } = new URL(req.url, 'http://x');
  const file = req.method === 'GET' || req.method === 'HEAD' ? await find(pathname) : null;
  const ok = file !== null;
  res.writeHead(ok ? 200 : 404, { 'content-type': types[extname(ok ? file : '404.html')] ?? 'application/octet-stream' });
  const body = await readFile(ok ? file : join(root, '404.html')).catch(() => 'Not found');
  res.end(req.method === 'HEAD' ? undefined : body);
}).listen(port, '127.0.0.1', () => console.log(`serving ${root} on http://127.0.0.1:${port}`));
