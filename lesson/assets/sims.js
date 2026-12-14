/*
 * Mô phỏng tương tác của bài giảng tuning SQL Server.
 * Mỗi khối <div class="sim" data-sim="…" data-json="…"> nhận số đo thật do lab/build_lesson.py nhúng vào;
 * không có số nào tự bịa trong file này, chỉ có công thức mô hình ghi rõ trên giao diện.
 */
(function () {
  "use strict";
  function fmt(n) { return Math.round(n).toLocaleString("vi-VN"); }
  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }
  function bar(label, value, max, cls) {
    var row = el("div", "sim-bar " + (cls || ""));
    row.append(el("span", "sim-bar-l", label));
    var track = el("span", "sim-bar-t");
    var fill = el("span", "sim-bar-f");
    fill.style.width = Math.max(0.6, 100 * value / max) + "%";
    track.append(fill);
    row.append(track);
    row.append(el("span", "sim-bar-v", fmt(value)));
    return row;
  }

  /* ---------- B+ tree: point seek vs range seek trên PK_TRANSACTION_COMPARE_DETAIL ---------- */
  function btree(box, d) {
    var perLeaf = d.rows / d.leaf;
    var LEAVES = 14, MIDS = 5;
    var ui = el("div", "sim-ui");
    ui.innerHTML =
      '<label><input type="radio" name="bt-' + d.id + '" value="point" checked> Một giá trị (<code>DETAIL_ID = x</code>)</label>' +
      '<label><input type="radio" name="bt-' + d.id + '" value="range"> Một khoảng (<code>DETAIL_ID BETWEEN 1 AND x</code>)</label>' +
      '<div class="sim-slider"><span class="sim-k"></span><input type="range" min="0" max="1000" value="0"><b class="sim-x"></b></div>';
    var svg = el("div", "sim-tree");
    var out = el("div", "sim-out");
    box.append(ui, svg, out);
    var range = ui.querySelector('input[type=range]');
    function mode() { return ui.querySelector('input[type=radio]:checked').value; }
    function value() {
      var t = +range.value / 1000;
      if (mode() === "point") return Math.max(1, Math.round(1 + t * (d.rows - 1)));
      return Math.max(1, Math.round(Math.pow(10, t * Math.log10(d.rows))));   // thang log: 1 → 620.004 dòng
    }
    function draw() {
      var m = mode(), x = value();
      ui.querySelector(".sim-k").textContent = m === "point" ? "x =" : "số dòng =";
      ui.querySelector(".sim-x").textContent = fmt(x);
      var firstLeaf, lastLeaf, leafPages;
      if (m === "point") {
        firstLeaf = lastLeaf = Math.min(LEAVES - 1, Math.floor((x - 1) / d.rows * LEAVES));
        leafPages = 1;
      } else {
        leafPages = Math.ceil(x / perLeaf);
        firstLeaf = 0;
        lastLeaf = Math.min(LEAVES - 1, Math.floor((x - 1) / d.rows * LEAVES));
      }
      var mid = Math.min(MIDS - 1, Math.floor(firstLeaf / LEAVES * MIDS));
      var W = 700, h = '<svg viewBox="0 0 ' + W + ' 190" role="img" aria-label="Đường đi trên B+ tree">';
      function node(cx, y, w, label, on, sub) {
        h += '<rect x="' + (cx - w / 2) + '" y="' + y + '" width="' + w + '" height="30" rx="5" class="' + (on ? "n-on" : "n") + '"/>' +
          '<text x="' + cx + '" y="' + (y + 19) + '" text-anchor="middle" class="' + (on ? "t-on" : "t") + '">' + label + '</text>';
        if (sub) h += '<text x="' + cx + '" y="' + (y + 44) + '" text-anchor="middle" class="t-s">' + sub + '</text>';
      }
      var rootX = W / 2, midX = [], leafX = [];
      for (var i = 0; i < MIDS; i++) midX.push(70 + i * (W - 140) / (MIDS - 1));
      for (var j = 0; j < LEAVES; j++) leafX.push(25 + j * (W - 50) / (LEAVES - 1));
      h += '<line x1="' + rootX + '" y1="40" x2="' + midX[mid] + '" y2="78" class="e-on"/>';
      h += '<line x1="' + midX[mid] + '" y1="108" x2="' + leafX[firstLeaf] + '" y2="148" class="e-on"/>';
      if (lastLeaf > firstLeaf) h += '<line x1="' + leafX[firstLeaf] + '" y1="178" x2="' + leafX[lastLeaf] + '" y2="178" class="e-on e-leaf"/>';
      node(rootX, 10, 110, "root", true, "");
      for (i = 0; i < MIDS; i++) node(midX[i], 78, 92, i === MIDS - 2 ? "…" : "tầng giữa", i === mid, "");
      for (j = 0; j < LEAVES; j++) node(leafX[j], 148, 40, j === LEAVES - 3 ? "…" : "lá", j >= firstLeaf && j <= lastLeaf, "");
      h += "</svg>";
      svg.innerHTML = h;
      var total = 2 + leafPages;
      var txt = '<p><b>' + fmt(total) + ' page</b> = root 1 + tầng giữa 1 + page lá ' + fmt(leafPages) +
        (m === "point" ? " (một đường từ gốc xuống)." : " (seek tới đầu khoảng, rồi đi dọc leaf level qua con trỏ Next).") + '</p>';
      txt += '<p class="sim-note">Mô hình: ' + fmt(d.rows) + ' dòng / ' + fmt(d.leaf) + ' page lá ≈ ' + perLeaf.toFixed(1).replace(".", ",") +
        ' dòng mỗi page lá. Đo thật: point seek 02a = <b>' + fmt(d.point) + '</b> reads; range 02c (' + fmt(d.rangeRows) + ' dòng) = <b>' + fmt(d.rangeReads) +
        '</b> reads, mô hình cho ' + fmt(2 + Math.ceil(d.rangeRows / perLeaf)) + '. Cả hai đều hiện tên “Clustered Index Seek”.</p>';
      out.innerHTML = txt;
    }
    ui.addEventListener("input", draw);
    ui.addEventListener("change", function (e) { if (e.target.type === "radio") { range.value = e.target.value === "range" ? 640 : 0; } draw(); });
    draw();
  }

  /* ---------- Tipping point: số đo 03t, mỗi N có seek + lookup, scan, và lựa chọn của optimizer ---------- */
  function tipping(box, d) {
    var pts = d.points;
    var ui = el("div", "sim-ui");
    ui.innerHTML = '<div class="sim-slider"><span class="sim-k">số dòng cần lấy =</span><input type="range" min="0" max="' + (pts.length - 1) + '" value="3" step="1"><b class="sim-x"></b></div>';
    var bars = el("div", "sim-bars");
    var out = el("div", "sim-out");
    box.append(ui, bars, out);
    var range = ui.querySelector("input");
    function draw() {
      var p = pts[+range.value];
      ui.querySelector(".sim-x").textContent = fmt(p.n) + " (" + (100 * p.n / d.rows).toFixed(2).replace(".", ",") + " % bảng)";
      var max = Math.max(p.seek, p.scan);
      bars.innerHTML = "";
      bars.append(bar("Seek + Key Lookup", p.seek, max, p.auto === "seek" ? "pick" : ""));
      bars.append(bar("Clustered Index Scan", p.scan, max, p.auto === "scan" ? "pick" : ""));
      var cheaper = p.seek < p.scan ? "seek + lookup" : "scan";
      out.innerHTML = '<p>Optimizer chọn <b>' + (p.auto === "seek" ? "seek + lookup" : "scan") + '</b>; theo logical reads, <b>' + cheaper + '</b> rẻ hơn' +
        (cheaper === (p.auto === "seek" ? "seek + lookup" : "scan") ? "." : " — optimizer so <i>cost ước tính</i>, không so reads, nên quanh điểm cắt hai cách có thể lệch nhau.") + '</p>' +
        '<p class="sim-note">Số đo thật, demo 03t_' + p.n + '_seek / _scan / _auto. Điểm cắt này chỉ đúng cho bảng và index này: dòng hẹp hơn thì scan rẻ hơn và điểm cắt đến sớm hơn.</p>';
    }
    range.addEventListener("input", draw);
    draw();
  }

  /* ---------- Parameter sniffing: plan compile theo một giá trị, chạy với giá trị khác ---------- */
  function sniffing(box, d) {
    var ui = el("div", "sim-ui sim-grid");
    function radios(name, label) {
      return '<fieldset><legend>' + label + '</legend>' + d.values.map(function (v, i) {
        return '<label><input type="radio" name="' + name + '-' + d.id + '" value="' + v.id + '"' + (i === 0 ? " checked" : "") + '> COMPARE_ID = ' + v.id + ' (' + fmt(v.rows) + ' dòng)</label>';
      }).join("") + '</fieldset>';
    }
    ui.innerHTML = radios("c", "Tham số lúc compile (lần chạy đầu)") + radios("x", "Tham số của lần chạy này") +
      '<label class="sim-check"><input type="checkbox"> <code>OPTION (RECOMPILE)</code>: compile lại cho mỗi lần chạy</label>';
    var out = el("div", "sim-out");
    box.append(ui, out);
    function pick(n) { return ui.querySelector('input[name="' + n + '-' + d.id + '"]:checked').value; }
    function draw() {
      var rec = ui.querySelector("input[type=checkbox]").checked;
      var c = rec ? pick("x") : pick("c"), x = pick("x");
      var cv = d.values.filter(function (v) { return v.id === c; })[0], xv = d.values.filter(function (v) { return v.id === x; })[0];
      var plan = cv.plan, m = d.cells[plan + "_" + x];
      ui.querySelectorAll('input[name="c-' + d.id + '"]').forEach(function (r) { r.disabled = rec; });
      var bad = plan !== xv.plan;
      out.innerHTML = '<table class="metrics"><tbody>' +
        '<tr><td>Plan được dùng</td><td><b>' + d.planName[plan] + '</b>' + (rec ? " (compile riêng cho lần này)" : " (lấy từ plan cache)") + '</td></tr>' +
        '<tr><td>Estimated rows (lúc compile)</td><td>' + fmt(cv.rows) + '</td></tr>' +
        '<tr><td>Actual rows</td><td>' + fmt(xv.rows) + '</td></tr>' +
        '<tr><td>Logical reads</td><td><b>' + fmt(m.reads) + '</b></td></tr>' +
        '<tr><td>CPU / elapsed</td><td>' + fmt(m.cpu) + ' / ' + fmt(m.elapsed) + ' ms</td></tr></tbody></table>' +
        '<p class="' + (bad ? "sim-bad" : "sim-good") + '">' + (bad
          ? "Plan được compile cho một phân bố khác với lần chạy này — đây là lúc sniffing gây hại."
          : "Plan khớp với giá trị đang chạy: sniffing đang giúp (plan đúng cho dữ liệu thật).") + '</p>' +
        '<p class="sim-note">Số đo thật: ' + m.src + '. Ô “scan với 752” lấy từ 13n (biến cục bộ → plan scan) vì cùng hình dạng query. Giả định plan được dùng lại; chưa tính PSP (xem đoạn dưới).</p>';
    }
    ui.addEventListener("change", draw);
    draw();
  }

  var SIMS = { btree: btree, tipping: tipping, sniffing: sniffing };
  [].forEach.call(document.querySelectorAll(".sim[data-sim]"), function (box, i) {
    var f = SIMS[box.dataset.sim];
    if (!f) return;
    var d = JSON.parse(box.dataset.json);
    d.id = i;
    try { f(box, d); } catch (e) { box.append(el("p", "sim-note", "Không chạy được mô phỏng: " + e.message)); }
  });
})();
