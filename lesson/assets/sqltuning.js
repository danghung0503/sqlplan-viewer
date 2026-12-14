/*
 * Bài giảng tuning SQL Server: hành vi nhỏ của trang (không dùng lesson.js của khoá System Design).
 *  - h2/h3 có data-extra: nhãn "bổ sung" (kiến thức mở rộng).
 *  - Mục lục bên phải dựng từ h2/h3 có id; đánh dấu mục đang đọc.
 *  - Nút "Mục lục" trên màn hình hẹp mở/đóng nav.course.
 */
(function () {
  "use strict";
  var heads = [].slice.call(document.querySelectorAll("article h2[id], article h3[id]"));
  // phần kiến thức mở rộng: chỉ gắn nhãn "bổ sung"
  heads.forEach(function (h) {
    if (!h.hasAttribute("data-extra")) return;
    var line = document.createElement("div");
    line.className = "orig";
    line.innerHTML = '<span class="extra">bổ sung</span>';
    h.after(line);
  });
  var toc = document.querySelector(".toc ol");
  if (toc) {
    var parent = null;
    heads.forEach(function (h) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = "#" + h.id;
      a.textContent = h.dataset.short || h.textContent;
      a.dataset.for = h.id;
      if (h.hasAttribute("data-adv")) a.className = "adv";
      li.append(a);
      if (h.tagName === "H2") { toc.append(li); parent = li; }
      else if (parent) {
        var sub = parent.querySelector("ol");
        if (!sub) { sub = document.createElement("ol"); parent.append(sub); }
        sub.append(li);
      }
    });
    var links = [].slice.call(toc.querySelectorAll("a"));
    var obs = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        links.forEach(function (l) { l.classList.toggle("on", l.dataset.for === e.target.id); });
      });
    }, { rootMargin: "0px 0px -70% 0px" });
    heads.forEach(function (h) { obs.observe(h); });
  }
  var tocBtn = document.querySelector(".toc-btn");
  var tocBox = document.querySelector(".toc");
  if (tocBtn && tocBox) {
    tocBtn.addEventListener("click", function () {
      var open = tocBox.classList.toggle("open");
      tocBtn.setAttribute("aria-expanded", String(open));
    });
    tocBox.addEventListener("click", function (e) {
      if (e.target.tagName === "A") { tocBox.classList.remove("open"); tocBtn.setAttribute("aria-expanded", "false"); }
    });
  }
  var toggle = document.querySelector(".nav-toggle");
  var course = document.querySelector(".course");
  if (toggle && course) {
    toggle.addEventListener("click", function () {
      var open = course.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(open));
    });
  }
})();

/* Lõi / nâng cao: mở <details> đang chứa đích của link (#id) để anchor tới mục hoặc biến thể bị thu gọn vẫn dùng được. */
(function () {
  "use strict";
  function openFor(id) {
    var el = id && document.getElementById(id);
    if (!el) return;
    var h = el.matches("h2[data-adv], h3[data-adv]") ? el.nextElementSibling : null;
    if (h && h.tagName === "DETAILS") h.open = true;
    for (var p = el.parentElement; p; p = p.parentElement) if (p.tagName === "DETAILS") p.open = true;
    el.scrollIntoView();
  }
  function fromHash() { openFor(decodeURIComponent(location.hash.slice(1))); }
  window.addEventListener("hashchange", fromHash);
  if (location.hash) window.addEventListener("load", fromHash);
})();

