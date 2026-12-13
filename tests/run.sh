#!/usr/bin/env bash
# Renders every fixture in tests/fixtures with sqlplan-viewer.html in headless Chrome (driven over the DevTools
# protocol by cdp-run.mjs, so async checks such as IndexedDB history finish) and checks the output.
# Usage: tests/run.sh            -> summary + unhandled-element report, exit 1 on any failure
#        KEEP=1 tests/run.sh     -> keep tests/out/selftest.html to open it in a browser
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
viewer="$here/../sqlplan-viewer.html"
out="$here/out"
mkdir -p "$out"
chrome="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"

python3 - "$viewer" "$here/fixtures" "$here/selftest.js" "$out/selftest.html" <<'EOF'
import base64, json, pathlib, sys
viewer, fixtures, test, dest = sys.argv[1:5]
data = {str(p.relative_to(fixtures)): base64.b64encode(p.read_bytes()).decode()
        for p in sorted(pathlib.Path(fixtures).rglob('*')) if p.is_file() and p.suffix in ('.sqlplan', '.xml')}
html = pathlib.Path(viewer).read_text(encoding='utf-8')
inject = ('<script>window.__FIXTURES=' + json.dumps(data) + ';</script>\n<script>'
          + pathlib.Path(test).read_text(encoding='utf-8') + '</script>\n</body>')
pathlib.Path(dest).write_text(html.replace('</body>', inject, 1), encoding='utf-8')
print(f'{len(data)} fixtures', file=sys.stderr)
EOF

node_bin="${NODE:-$(command -v node || ls -d "$HOME"/.nvm/versions/node/v2*/bin/node 2>/dev/null | tail -1)}"
[ -x "$node_bin" ] || { echo "node 22+ not found (set NODE=...)"; exit 2; }
rm -rf "$out/chrome-profile"
"$node_bin" "$here/cdp-run.mjs" "$chrome" "$out/chrome-profile" "file://$out/selftest.html" 120000 > "$out/results.json"

status=0
python3 - "$out/results.json" <<'EOF' || status=$?
import json, sys
res = json.load(open(sys.argv[1], encoding='utf-8'))
for f in res['files']:
    status = 'FAIL' if f['errors'] else 'ok  '
    extra = ' '.join(f'{k}={v}' for k, v in f['info'].items())
    print(f"{status} {f['name']}  {extra}")
    for e in f['errors'][:8]:
        print(f'       - {e}')
    if len(f['errors']) > 8:
        print(f"       … {len(f['errors']) - 8} more")
bad_files = sum(1 for f in res['files'] if f['errors'])
print(f"\n{len(res['files']) - bad_files}/{len(res['files'])} fixtures passed")
for c in res.get('formats', []):
    print(f"{'ok  ' if c['ok'] else 'FAIL'} format detection: {c['name']}")
u = res.get('ui', {})
print(('ok   ui: ' if u and all(v is True for v in u.values()) else 'FAIL ui: ') + json.dumps(u))
h = res.get('history', {})
print(('ok   history: ' if h and all(v is True for v in h.values()) else 'FAIL history: ') + json.dumps(h))
if res['unhandled']:
    print('\nXML parts rendered only generically or not at all (discovery report):')
    for k, v in sorted(res['unhandled'].items(), key=lambda kv: (-('DROPPED' in kv[0] or 'not shown' in kv[0]), -kv[1]['count'])):
        print(f"  {v['count']:5}× {k}   e.g. {v['example']}")
sys.exit(1 if res['failures'] else 0)
EOF
[ "${KEEP:-0}" = 1 ] || rm -rf "$out/chrome-profile" "$out/results.json"
exit $status
