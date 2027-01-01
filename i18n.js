/**
 * AstroUnion Bilingual + Theme Engine (unified 3-state controls + timezone default)
 * - Theme: 3-state auto/light/dark via localStorage["ar-theme-pref"], default "dark" (auto follows system)
 * - Language: default by timezone (UTC+8 / China timezone -> zh, others -> en);
 *   manual 中/EN click persisted in localStorage["astro_lang"]
 */
(function () {
  var LANG_KEY = "astro_lang";
  var THEME_KEY = "ar-theme-pref";
  var curLang = "zh";
  var curPref = "dark";
  var mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;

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

  function detectThemePref() {
    var s = safeGet(THEME_KEY);
    if (s === "auto" || s === "light" || s === "dark") return s;
    var leg = safeGet("astro_theme");
    if (leg === "light" || leg === "dark") return leg;
    return "dark";
  }

  function refreshTheme() {
    var resolved = curPref === "auto" ? (mq && mq.matches ? "dark" : "light") : curPref;
    document.documentElement.setAttribute("data-theme", resolved);
    document.documentElement.setAttribute("data-theme-pref", curPref);
    document.querySelectorAll(".theme-btn[data-set-theme]").forEach(function (btn) {
      var on = btn.getAttribute("data-set-theme") === curPref;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function applyTheme(pref, save) {
    if (["auto", "light", "dark"].indexOf(pref) === -1) pref = "dark";
    curPref = pref;
    refreshTheme();
    if (save) {
      safeSet(THEME_KEY, pref);
      if (pref === "light" || pref === "dark") safeSet("astro_theme", pref);
    }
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
    document.querySelectorAll(".lang-pair [data-lang], .lang-btn[data-lang]").forEach(function (btn) {
      var on = btn.getAttribute("data-lang") === lang;
      btn.classList.toggle("lang-active", on);
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    if (save) safeSet(LANG_KEY, lang);
  }

  if (mq) {
    var onSys = function () { if (curPref === "auto") refreshTheme(); };
    if (mq.addEventListener) mq.addEventListener("change", onSys);
    else if (mq.addListener) mq.addListener(onSys);
  }

  window.astroSetLang = function (lang) { applyLang(lang, true); };
  window.astroSetTheme = function (pref) { applyTheme(pref, true); };
  window.astroGetLang = function () { return curLang; };
  window.astroGetTheme = function () { return curPref; };

  document.addEventListener("click", function (e) {
    var t = e.target;
    while (t && t !== document) {
      if (t.getAttribute && t.getAttribute("data-set-theme")) {
        applyTheme(t.getAttribute("data-set-theme"), true);
        return;
      }
      if (t.getAttribute && t.getAttribute("data-lang") && (t.classList.contains("lang-opt") || t.classList.contains("lang-btn"))) {
        applyLang(t.getAttribute("data-lang"), true);
        return;
      }
      t = t.parentNode;
    }
  });

  function init() {
    applyTheme(detectThemePref(), false);
    applyLang(detectLang(), false);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
