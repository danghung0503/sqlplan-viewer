/*
 * Chế độ sáng / tối cho mọi trang bài giảng.
 *
 * Nạp ĐỒNG BỘ trong <head> (ngay sau lesson.css): phần đầu gắn data-theme lên <html> trước khi trình duyệt vẽ,
 * nên mở trang không bị nháy màu. Chưa chọn gì thì theo hệ điều hành (lesson.css đã lo bằng prefers-color-scheme);
 * bấm nút thì ghi lựa chọn vào localStorage và dùng cho mọi bài — và cho tracker (cùng khoá "sd-theme", cùng origin:
 * Tổng quan, Lab, Chạy lab, Playground, khung nhúng trong mục Thực hành đều theo cùng một lựa chọn).
 */
(function () {
  var KEY = "sd-theme";
  var root = document.documentElement;
  var media = window.matchMedia("(prefers-color-scheme: dark)");

  function stored() {
    try {
      var t = localStorage.getItem(KEY);
      return t === "light" || t === "dark" ? t : null;
    } catch (e) {
      return null;
    }
  }
  function effective() {
    return stored() || (media.matches ? "dark" : "light");
  }

  var first = stored();
  if (first) root.setAttribute("data-theme", first);
  // Mục lục bên phải đã ẩn ở bài trước (lesson.js §9): đặt ngay từ <head> để bố cục không nhảy.
  try {
    if (localStorage.getItem("sd-toc") === "off") root.setAttribute("data-toc", "off");
  } catch (e) {
    // không đọc được localStorage: mục lục hiện như mặc định
  }

  var SUN = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6"/></svg>';
  var MOON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.2 14.6A8.3 8.3 0 0 1 9.4 3.8a8.3 8.3 0 1 0 10.8 10.8z"/></svg>';

  function paint(btn) {
    var dark = effective() === "dark";
    // Nút cho biết mình sẽ chuyển SANG chế độ nào, như bản gốc: đang tối thì hiện mặt trời.
    btn.innerHTML = dark ? SUN : MOON;
    var label = dark ? "Chuyển sang chế độ sáng" : "Chuyển sang chế độ tối";
    btn.setAttribute("aria-label", label);
    btn.title = label;
  }

  function mount() {
    var bar = document.querySelector("header.bar");
    if (!bar || bar.querySelector(".theme-toggle")) return;
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "theme-toggle";
    paint(btn);
    btn.addEventListener("click", function () {
      var next = effective() === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      try {
        localStorage.setItem(KEY, next);
      } catch (e) {
        // chế độ riêng tư: vẫn đổi được cho trang này, chỉ không nhớ
      }
      paint(btn);
    });
    // Đặt trước công tắc VI/EN (hoặc trước link Tracker nếu trang không có công tắc ngôn ngữ).
    var before = bar.querySelector(".lang") || bar.querySelector(".back");
    bar.insertBefore(btn, before);
    // Chưa chọn tay mà hệ điều hành đổi sáng/tối: đổi icon theo.
    media.addEventListener("change", function () {
      if (!stored()) paint(btn);
    });
    // Tracker (cùng origin, cùng khoá sd-theme) hay một tab bài giảng khác vừa đổi: theo luôn.
    window.addEventListener("storage", function (e) {
      if (e.key !== KEY) return;
      var t = stored();
      if (t) root.setAttribute("data-theme", t);
      else root.removeAttribute("data-theme");
      paint(btn);
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", mount);
  else mount();
})();
