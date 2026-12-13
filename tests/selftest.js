// Self-test for sqlplan-viewer.html. run.sh injects window.__FIXTURES ({ name: base64 }) and this script
// into a copy of the viewer, loads it in headless Chrome and reads the JSON written to #selftest-results.
// Checks are computed from the raw XML independently of the viewer's own parsing, then compared.
(function () {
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
  const pre = document.createElement('pre');
  pre.id = 'selftest-results';
  pre.textContent = JSON.stringify(results);
  document.body.appendChild(pre);
})();
