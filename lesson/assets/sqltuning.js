/*
 * Bài giảng tuning SQL Server: hành vi nhỏ của trang (không dùng lesson.js của khoá System Design).
 *  - Dưới mỗi h2/h3 có data-t="h:mm:ss": dòng "Video h:mm:ss ↗" mở đúng giây đó trên YouTube.
 *  - h2/h3 có data-extra: nhãn "[bổ sung]" (kiến thức ngoài video).
 *  - Mục lục bên phải dựng từ h2/h3 có id; đánh dấu mục đang đọc.
 *  - Nút "Mục lục" trên màn hình hẹp mở/đóng nav.course.
 */
(function () {
  "use strict";
  var VIDEO = "https://www.youtube.com/watch?v=8vQU73xVUGw";
  function secs(t) {
    return t.split(":").reduce(function (a, b) { return a * 60 + Number(b); }, 0);
  }
  var heads = [].slice.call(document.querySelectorAll("article h2[id], article h3[id]"));
  heads.forEach(function (h) {
    var line = document.createElement("div");
    line.className = "orig";
    if (h.dataset.t) {
      var label = document.createElement("span");
      label.textContent = "Video " + h.dataset.t.split(",").join(" · ");
      var a = document.createElement("a");
      a.href = VIDEO + "&t=" + secs(h.dataset.t.split(",")[0]) + "s";
      a.target = "_blank";
      a.rel = "noopener";
      a.textContent = "Mở video ↗";
      line.append(label, a);
    } else if (h.hasAttribute("data-extra")) {
      line.innerHTML = '<span class="extra">[bổ sung] ngoài video</span>';
    } else {
      return;
    }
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
