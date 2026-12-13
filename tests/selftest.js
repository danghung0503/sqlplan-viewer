// Self-test for sqlplan-viewer.html. run.sh injects window.__FIXTURES ({ name: base64 }) and this script
// into a copy of the viewer, loads it in headless Chrome and reads the JSON written to #selftest-results.
// Checks are computed from the raw XML independently of the viewer's own parsing, then compared.
(async function () {
  const V = window.SqlPlanViewer;
  const results = { files: [], unhandled: {}, failures: 0 };
  const bytes = (b64) => Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)).buffer;
  const all = (el, n) => [...el.getElementsByTagNameNS('*', n)];
  const kids = (el, n) => (el ? [...el.children].filter((c) => !n || c.localName === n) : []);
  const isTrue = (v) => v === '1' || v === 'true';
  const note = (kind, name, file) => {
    const k = `${kind}: ${name}`;
    (results.unhandled[k] = results.unhandled[k] || { count: 0, example: file }).count++;
  };

  // what the viewer renders on purpose, per area
  const HANDLED_OP_CHILDREN = new Set(['Object', 'SeekPredicates', 'SeekPredicateNew', 'SeekPredicate', 'Predicate', 'SetPredicate', 'DefinedValues', 'OrderBy', 'RelOp']);
  const KNOWN_COUNTERS = new Set(['Thread', 'ActualRows', 'ActualRowsRead', 'ActualExecutions', 'ActualRebinds', 'ActualRewinds', 'ActualEndOfScans',
    'Batches', 'ActualLogicalReads', 'ActualPhysicalReads', 'ActualReadAheads', 'ActualScans', 'ActualLobLogicalReads', 'ActualLobPhysicalReads',
    'ActualCPUms', 'ActualElapsedms', 'ActualExecutionMode', 'ActualJoinType', 'ActualPageServerReads', 'SegmentReads', 'SegmentSkips', 'ActualLobReadAheads', 'InputMemoryGrant', 'OutputMemoryGrant', 'UsedMemoryGrant']);
  const HANDLED_QP_CHILDREN = new Set(['RelOp', 'MissingIndexes', 'Warnings', 'UnmatchedIndexes', 'MemoryGrantInfo', 'ParameterList', 'QueryTimeStats',
    'WaitStats', 'OptimizerStatsUsage', 'OptimizerHardwareDependentProperties', 'ThreadStat', 'TraceFlags']);
  const KNOWN_WARNINGS = new Set(['SpillToTempDb', 'SortSpillDetails', 'HashSpillDetails', 'ExchangeSpillDetails', 'ColumnsWithNoStatistics',
    'PlanAffectingConvert', 'Wait', 'MemoryGrantWarning']);

  for (const [name, b64] of Object.entries(window.__FIXTURES)) {
    const r = { name, errors: [], info: {} };
    try {
      const text = V.decode(bytes(b64));
      const doc = new DOMParser().parseFromString(text.replace(/^﻿/, '').replace(/^<\?xml[^>]*\?>/, ''), 'application/xml');
      V.render(text);
      const err = document.querySelector('#out .error');
      if (err) throw new Error('viewer error: ' + err.textContent.slice(0, 200));

      // 0. syntax-coloured XML: one coloured line per element, every attribute coloured
      const hlHtml = V.highlight(doc.documentElement, {});
      const els = doc.getElementsByTagName('*').length;
      const lines = (hlHtml.match(/class="x-line"/g) || []).length;
      const attrsN = [...doc.getElementsByTagName('*')].reduce((a, e) => a + e.attributes.length, 0);
      const attrsHl = (hlHtml.match(/class="x-an"/g) || []).length;
      if (lines !== els) r.errors.push(`XML view: ${els} elements but ${lines} coloured lines`);
      if (attrsN !== attrsHl) r.errors.push(`XML view: ${attrsN} attributes but ${attrsHl} coloured`);
      // numbered lines: every output line is one block, no raw line break hides inside a line (would break numbering)
      const lnBox = document.createElement('div');
      lnBox.innerHTML = hlHtml;
      const lnEls = lnBox.querySelectorAll('.ln');
      if (lnBox.childElementCount !== lnEls.length) r.errors.push('XML view: content outside numbered lines');
      if ([...lnEls].some((l) => l.textContent.includes('\n'))) r.errors.push('XML view: a numbered line contains a line break');
      if (lnEls.length < els) r.errors.push(`XML view: ${lnEls.length} numbered lines for ${els} elements`);

      // 0b. paste-box colouring keeps the text byte for byte (otherwise the caret drifts) and colours every tag
      const box = document.createElement('div');
      // a textarea's value always uses \n line breaks, so compare with the text as the paste box holds it
      const boxText = text.replace(/\r\n?/g, '\n');
      box.innerHTML = V.hlRaw(boxText);
      if (box.textContent !== boxText) r.errors.push('paste-box colouring changes the text');
      const tagsRaw = (text.match(/<[^!?/][^>]*>/g) || []).length;
      const tagsHl = box.querySelectorAll('.x-tag').length - (text.match(/<\/[^>]*>/g) || []).length;
      if (tagsHl !== tagsRaw) r.errors.push(`paste-box colouring: ${tagsRaw} opening tags but ${tagsHl} coloured`);

      // 1. every RelOp becomes a box
      const relops = all(doc, 'RelOp').length;
      const boxes = document.querySelectorAll('.op:not([data-node="stmt"])').length;
      r.info.relops = relops;
      if (relops !== boxes) r.errors.push(`RelOp count ${relops} but ${boxes} operator boxes`);

      // 2. every statement (incl. nested IF/UDF/proc statements and cursor operations) gets a section
      const stmts = [...doc.querySelectorAll('*')].filter((e) => /^Stmt/.test(e.localName) && e.parentElement && e.parentElement.localName === 'Statements').length
        + all(doc, 'Operation').filter((o) => o.parentElement.localName === 'CursorPlan').length;
      const sections = document.querySelectorAll('section.stmt').length;
      r.info.statements = stmts;
      if (stmts && stmts !== sections) r.errors.push(`${stmts} statements but ${sections} sections`);

      // 2b. statement list (TOC) for multi-statement batches
      const toc = document.querySelectorAll('.toc li').length;
      if (sections > 1 && toc !== sections) r.errors.push(`TOC lists ${toc} of ${sections} statements`);

      // 3. missing indexes
      const mig = all(doc, 'MissingIndex').length, mis = document.querySelectorAll('.mi').length;
      if (mig !== mis) r.errors.push(`${mig} missing indexes but ${mis} rendered`);

      // 4. per node: details/tooltips render, and nothing from the XML is lost
      for (const m of V.models) {
        let pctSum = 0;
        for (const n of m.all) {
          pctSum += n.pct;
          let html = '';
          V.showDetails(n); html += document.querySelector('#details').innerHTML;
          html += V.nodeTip(n);
          if (!n.pseudo) html += V.edgeTip(n);
          const id = n.pseudo ? 'stmt' : `node ${n.el.getAttribute('NodeId')} ${n.name}`;
          if (/\bNaN\b|\bundefined\b|>null</.test(html)) r.errors.push(`${id}: NaN/undefined/null in output`);
          if (!/class="xmlsec"/.test(document.querySelector('#details').innerHTML)) r.errors.push(`${id}: no XML section in details`);
          if (n.pseudo) continue;
          const op = n.opEl;
          const sp = op && (kids(op, 'SeekPredicates')[0] || kids(op, 'SeekPredicateNew')[0] || kids(op, 'SeekPredicate')[0]);
          if (sp) {
            if (!n.seek) r.errors.push(`${id}: SeekPredicates present but no seek text`);
            else for (const cr of all(sp, 'ColumnReference').filter((c) => c.parentElement.localName === 'RangeColumns')) {
              const col = (cr.getAttribute('Column') || '').replace(/^\[|\]$/g, '');
              if (!n.seek.includes(col)) r.errors.push(`${id}: seek text misses column ${col}`);
            }
          }
          const pr = op && kids(op, 'Predicate')[0];
          if (pr && kids(pr, 'ScalarOperator')[0]?.getAttribute('ScalarString') && !n.predicate) r.errors.push(`${id}: Predicate not shown`);
          const ob = op && kids(op, 'OrderBy')[0];
          if (ob && kids(ob, 'OrderByColumn').length !== n.orderBy.length) r.errors.push(`${id}: OrderBy has ${kids(ob, 'OrderByColumn').length} columns, shown ${n.orderBy.length}`);
          const dvExpr = op ? kids(kids(op, 'DefinedValues')[0], 'DefinedValue').filter((d) => kids(d, 'ScalarOperator').length) : [];
          if (dvExpr.length && !/Defined values/.test(html)) r.errors.push(`${id}: defined value expressions not shown`);
          const w = kids(n.el, 'Warnings')[0];
          if (w) {
            if (!n.warnings.length) r.errors.push(`${id}: Warnings element but no warning shown`);
            for (const c of w.children) if (!KNOWN_WARNINGS.has(c.localName)) note('warning (generic text)', c.localName, name);
          }
          if (op && kids(op, 'IndexScan').length === 0 && op.localName === 'IndexScan' && isTrue(op.getAttribute('Lookup'))) {
            const kind = kids(op, 'Object')[0]?.getAttribute('IndexKind');
            const want = kind === 'Heap' ? 'RID Lookup' : 'Key Lookup';
            if (n.name !== want) r.errors.push(`${id}: lookup labelled ${n.name}, expected ${want}`);
          }
          // discovery: operator children that the details panel only shows generically or drops
          if (op) for (const c of op.children) {
            if (HANDLED_OP_CHILDREN.has(c.localName)) continue;
            if (!c.children.length && !c.attributes.length) continue; // empty element, nothing to show
            const shown = html.includes(`>${c.localName}<`) || html.includes(`>${V.label(c.localName)}<`);
            note(shown ? `op child (shown, generic row) ${op.localName}` : `op child (DROPPED) ${op.localName}`, c.localName, name);
          }
          for (const c of n.counters) for (const at of c.attributes) if (!KNOWN_COUNTERS.has(at.name)) note('runtime counter (other)', at.name, name);
        }
        // exported diagram is valid SVG with one group per operator
        const svgDoc = new DOMParser().parseFromString(V.diagramSvg(m), 'image/svg+xml');
        if (svgDoc.getElementsByTagName('parsererror').length) r.errors.push(`statement ${m.idx + 1}: exported SVG does not parse`);
        else if (svgDoc.querySelectorAll('g > g').length !== m.all.length) r.errors.push(`statement ${m.idx + 1}: SVG has ${svgDoc.querySelectorAll('g > g').length} operators, expected ${m.all.length}`);
        const root = m.root;
        if (root.qp) for (const c of root.qp.children) if (!HANDLED_QP_CHILDREN.has(c.localName)) note('QueryPlan child (not shown)', c.localName, name);
        if (m.all.length > 1 && root.sub > 0 && (pctSum < 95 || pctSum > 105)) r.info[`costSum_${m.all.length}`] = Math.round(pctSum);
      }
    } catch (e) {
      r.errors.push('exception: ' + (e && e.stack ? e.stack.split('\n').slice(0, 3).join(' | ') : e));
    }
    if (r.errors.length) results.failures++;
    results.files.push(r);
  }
  // find, keyboard navigation, fit on the sample plan
  try {
    const sample = document.getElementById('sample').textContent.trim();
    V.render(sample);
    const find = document.getElementById('find');
    const q = (v) => { find.value = v; V.runFind(); return document.querySelectorAll('.op.match').length; };
    const ui = {
      findLookup: q('key lookup') === 1,
      findTable: q('transaction') === 2,
      findNode: q('node 3') === 1,
      findTwoWords: q('seek config') === 1,
      findNone: q('nothing-like-this') === 0,
      cleared: q('') === 0 && !document.querySelector('.stage.dimmed'),
    };
    const m = V.models[0];
    V.select(m.root);
    const key = (k) => document.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true }));
    key('ArrowRight'); ui.arrowRight = document.querySelector('.op.sel')?.textContent.includes('Nested Loops');
    key('ArrowRight'); key('ArrowDown'); ui.arrowDown = document.querySelector('.op.sel')?.textContent.includes('Key Lookup');
    key('ArrowLeft'); ui.arrowLeft = document.querySelector('.op.sel')?.textContent.includes('Nested Loops');
    key('x'); ui.xToggles = !document.getElementById('raw').hidden; key('x');
    V.fitZoom(); ui.fit = V.zoom > 0 && V.zoom <= 1;
    ui.xmlBoxStaysOpen = !document.getElementById('inputBox').classList.contains('collapsed');
    document.getElementById('toggleInput').click(); ui.hideXmlButton = document.getElementById('inputBox').classList.contains('collapsed');
    document.getElementById('toggleInput').click(); localStorage.removeItem('sqlplan-input-open');
    V.setInput('<a x="1"><!-- c --><b>t</b></a>');
    await new Promise((res) => requestAnimationFrame(() => requestAnimationFrame(res)));
    const hlEl = document.getElementById('xmlHl');
    ui.pasteBoxColoured = hlEl.querySelectorAll('.x-tag').length === 4 && !!hlEl.querySelector('.x-an') && !!hlEl.querySelector('.x-com')
      && getComputedStyle(document.getElementById('xml')).color !== getComputedStyle(hlEl).color;
    const edgeCases = ['', '<', '<a', '<a b="', 'text only', '<a b=\'1\' c=2 d>x</a>', '<!-- open', '<?xml version="1.0"?>\n<a/>', 'a < b > c', '<a\n  b="1"\n/>'];
    const gut = document.getElementById('xmlGut').textContent.trim().split('\n');
    ui.gutterNumbers = gut.length === 1 && gut[0] === '1';
    V.setInput('<a>\n  <b/>\n</a>');
    await new Promise((res) => requestAnimationFrame(() => requestAnimationFrame(res)));
    ui.gutterFollows = document.getElementById('xmlGut').textContent.trim() === '1\n2\n3';
    ui.pasteMinimap = !document.getElementById('xmlMap').hidden;
    V.render(sample); V.setView('xml');
    await new Promise((res) => setTimeout(res, 50));
    ui.xmlTabMinimap = !document.getElementById('rawMap').hidden && document.querySelectorAll('#rawPre .ln').length > 10;
    V.setView('plan');
    ui.pasteBoxEdgeCases = edgeCases.every((t) => { const d = document.createElement('div'); d.innerHTML = V.hlRaw(t); return d.textContent === t; });
    results.ui = ui;
    if (Object.values(ui).some((v) => !v)) results.failures++;
  } catch (e) { results.ui = { error: String(e) }; results.failures++; }

  // other formats are recognised and explained instead of failing as "not valid XML"
  const formatCases = [
    ['postgres', '[{"Plan": {"Node Type": "Seq Scan", "Relation Name": "t"}}]', 'PostgreSQL'],
    ['mysql', '{"query_block": {"select_id": 1, "table": {"table_name": "t"}}}', 'MySQL'],
    ['broken json', '{"a": ', 'does not parse'],
    ['showplan_text', 'StmtText\n--------\n  |--Clustered Index Scan(OBJECT:([t].[PK]))', 'text plan'],
    ['plain text', 'hello', 'plain text'],
  ];
  results.formats = formatCases.map(([nm, input, want]) => {
    const html = V.otherFormat(input) || '';
    const ok = html.includes(want) && html.includes('SHOWPLAN_XML');
    if (!ok) results.failures++;
    return { name: nm, ok };
  });
  results.formats.push({ name: 'xml is not flagged', ok: V.otherFormat('<ShowPlanXML/>') === null });

  // history: dedupe, rename, search by name, remove
  try {
    const H = V.History;
    const a = await H.save('<x>plan A</x>', { summary: 'SELECT * FROM orders', ops: 1 });
    const a2 = await H.save('<x>plan A</x>', { summary: 'SELECT * FROM orders', ops: 1 });
    const b = await H.save('<x>plan B</x>', { summary: 'SELECT * FROM refund_batch', ops: 2 });
    await H.rename(b.id, 'Refund batch slow query');
    const list = await H.list();
    const byName = H.search(list, 'refund slow');
    const bySql = H.search(list, 'orders');
    const checks = {
      dedupe: a.id === a2.id && list.length === 2,
      renamed: list.find((r) => r.id === b.id).name === 'Refund batch slow query',
      searchName: byName.length === 1 && byName[0].id === b.id,
      searchSql: bySql.length === 1 && bySql[0].id === a.id,
      nameRanksFirst: H.search(list, 'refund')[0].id === b.id,
    };
    await H.remove(a.id);
    checks.removed = (await H.list()).length === 1;
    const backup = await H.exportPlans();
    checks.exported = backup.plans.length === 1 && backup.plans[0].name === 'Refund batch slow query' && !('id' in backup.plans[0]);
    const imp = await H.importPlans([...backup.plans, { name: 'Restored A', text: '<x>plan A</x>' }, { name: 'junk' }]);
    const after = await H.list();
    checks.imported = imp.added === 1 && imp.merged === 1 && imp.skipped === 1 && after.length === 2 && after.some((r) => r.name === 'Restored A');
    results.history = checks;
    if (Object.values(checks).some((v) => !v)) results.failures++;
  } catch (e) {
    results.history = { error: String(e) };
    results.failures++;
  }

  const pre = document.createElement('pre');
  pre.id = 'selftest-results';
  pre.textContent = JSON.stringify(results);
  document.body.appendChild(pre);
})();
