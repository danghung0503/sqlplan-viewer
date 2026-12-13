// Opens a page in headless Chrome through the DevTools protocol, waits until it has written
// <pre id="selftest-results"> (async tests included) and prints that JSON. Node 22+ (built-in WebSocket).
// Usage: node cdp-run.mjs <chrome> <profile-dir> <file-url> [timeoutMs]
import { spawn } from 'node:child_process';
import { readFileSync, existsSync } from 'node:fs';
import { setTimeout as sleep } from 'node:timers/promises';

const [chrome, profile, url, timeoutArg] = process.argv.slice(2);
const deadline = Date.now() + Number(timeoutArg || 60000);
const proc = spawn(chrome, ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  `--user-data-dir=${profile}`, '--remote-debugging-port=0', 'about:blank'], { stdio: 'ignore' });
const fail = (msg) => { console.error(msg); proc.kill(); process.exit(2); };

try {
  const portFile = `${profile}/DevToolsActivePort`;
  while (!existsSync(portFile)) { if (Date.now() > deadline) fail('Chrome did not start'); await sleep(100); }
  const port = readFileSync(portFile, 'utf8').split('\n')[0];
  let page;
  while (!page) {
    const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json().catch(() => []);
    page = targets.find((t) => t.type === 'page');
    if (!page) await sleep(100);
  }
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let seq = 0;
  const pending = new Map();
  ws.onmessage = (ev) => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
  const send = (method, params = {}) => new Promise((res) => { const id = ++seq; pending.set(id, res); ws.send(JSON.stringify({ id, method, params })); });

  await send('Page.navigate', { url });
  for (;;) {
    if (Date.now() > deadline) fail('timed out waiting for #selftest-results');
    const r = await send('Runtime.evaluate', { expression: "document.getElementById('selftest-results')?.textContent ?? ''", returnByValue: true });
    const text = r.result?.result?.value;
    if (text) { process.stdout.write(text); break; }
    await sleep(200);
  }
  ws.close();
} finally {
  proc.kill();
}
