#!/usr/bin/env bash
# Renders every fixture in tests/fixtures with sqlplan-viewer.html in headless Chrome and checks the output.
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

"$chrome" --headless=new --disable-gpu --no-first-run --no-default-browser-check \
  --user-data-dir="$out/chrome-profile" --virtual-time-budget=60000 \
  --dump-dom "file://$out/selftest.html" 2>/dev/null > "$out/dom.html"

status=0
python3 - "$out/dom.html" <<'EOF' || status=$?
import html, json, re, sys
dom = open(sys.argv[1], encoding='utf-8').read()
m = re.search(r'<pre id="selftest-results">(.*?)</pre>', dom, re.S)
if not m:
    print('FAIL: no results in DOM (script crashed?)'); sys.exit(2)
res = json.loads(html.unescape(m.group(1)))
for f in res['files']:
    status = 'FAIL' if f['errors'] else 'ok  '
    extra = ' '.join(f'{k}={v}' for k, v in f['info'].items())
    print(f"{status} {f['name']}  {extra}")
    for e in f['errors'][:8]:
        print(f'       - {e}')
    if len(f['errors']) > 8:
        print(f"       … {len(f['errors']) - 8} more")
print(f"\n{len(res['files']) - res['failures']}/{len(res['files'])} fixtures passed")
if res['unhandled']:
    print('\nXML parts rendered only generically or not at all (discovery report):')
    for k, v in sorted(res['unhandled'].items(), key=lambda kv: (-('DROPPED' in kv[0] or 'not shown' in kv[0]), -kv[1]['count'])):
        print(f"  {v['count']:5}× {k}   e.g. {v['example']}")
sys.exit(1 if res['failures'] else 0)
EOF
[ "${KEEP:-0}" = 1 ] || rm -rf "$out/chrome-profile" "$out/dom.html"
exit $status
