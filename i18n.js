/**
 * AstroUnion Bilingual + Theme Engine
 * - Theme: default dark; manual toggle (dark/light) persisted in localStorage["astro_theme"]
 * - Language: default by timezone (UTC+8 / China timezone -> zh, others -> en);
 *   manual 中/EN click persisted in localStorage["astro_lang"]
 */
(function () {
  var LANG_KEY = "astro_lang";
  var THEME_KEY = "astro_theme";
  var curLang = "zh";
  var curTheme = "dark";

  function safeGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function safeSet(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }

  function isZhTz() {
    try {
      var tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
      if (/^(Asia\/(Shanghai|Chongqing|Harbin|Urumqi)|PRC)$/i.test(tz)) return true;
    } catch (e) {}
    return new Date().getTimezoneOffset() === -480;
  }

  function detectLang() {
    var s = safeGet(LANG_KEY);
    if (s === "zh" || s === "en") return s;
    return isZhTz() ? "zh" : "en";
  }

  function detectTheme() {
    var s = safeGet(THEME_KEY);
    if (s === "light" || s === "dark") return s;
    return "dark";
  }

  function updateThemeButtons(theme) {
    document.querySelectorAll(".theme-toggle").forEach(function (btn) {
      var isDark = theme === "dark";
      var icon = isDark ? "☀️" : "🌙";
      var zh = isDark ? "切换到浅色" : "切换到深色";
      var en = isDark ? "Switch to Light" : "Switch to Dark";
      var text = curLang === "en" ? en : zh;
      btn.innerHTML = '<span class="theme-icon" aria-hidden="true">' + icon + '</span> <span class="theme-label" data-zh="' + zh + '" data-en="' + en + '">' + text + '</span>';
      btn.setAttribute("aria-label", text);
      btn.title = text;
    });
  }

  function applyTheme(theme, save) {
    if (theme !== "light" && theme !== "dark") theme = "dark";
    curTheme = theme;
    document.documentElement.setAttribute("data-theme", theme);
    if (save) safeSet(THEME_KEY, theme);
    updateThemeButtons(theme);
  }

  function applyLang(lang, save) {
    if (lang !== "zh" && lang !== "en") lang = "zh";
    curLang = lang;
    var attr = "data-" + lang;
    document.querySelectorAll("[data-zh]").forEach(function (el) {
      var val = el.getAttribute(attr);
      if (val !== null) {
        if (el.children.length === 0) el.textContent = val;
        else el.innerHTML = val;
      }
    });
    document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
    document.querySelectorAll(".lang-btn").forEach(function (btn) {
      btn.classList.toggle("lang-active", btn.getAttribute("data-lang") === lang);
    });
    if (save) safeSet(LANG_KEY, lang);
  }

  function ensureThemeButtons() {
    document.querySelectorAll("nav .links").forEach(function (box) {
      if (!box.querySelector(".theme-toggle")) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "theme-toggle";
        var lg = box.querySelector(".lang-toggle");
        if (lg && lg.parentNode === box) box.insertBefore(btn, lg.nextSibling);
        else box.appendChild(btn);
      }
    });
    // Fallback for nav without .links wrapper
    document.querySelectorAll("nav").forEach(function (nav) {
      if (!nav.querySelector(".theme-toggle") && nav.querySelector(".lang-toggle")) {
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "theme-toggle";
        var lg = nav.querySelector(".lang-toggle");
        lg.parentNode.insertBefore(btn, lg.nextSibling);
      }
    });
  }

  window.astroSetLang = function (lang) { applyLang(lang, true); };
  window.astroSetTheme = function (theme) { applyTheme(theme, true); };
  window.astroGetLang = function () { return curLang; };
  window.astroGetTheme = function () { return curTheme; };

  document.addEventListener("click", function (e) {
    var t = e.target;
    while (t && t !== document) {
      if (t.classList && t.classList.contains("lang-btn")) {
        applyLang(t.getAttribute("data-lang"), true);
        return;
      }
      if (t.classList && t.classList.contains("theme-toggle")) {
        applyTheme(curTheme === "dark" ? "light" : "dark", true);
        return;
      }
      t = t.parentNode;
    }
  });

  function init() {
    ensureThemeButtons();
    applyTheme(detectTheme(), false);
    applyLang(detectLang(), false);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
