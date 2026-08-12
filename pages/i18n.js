/**
 * AstroUnion Bilingual Engine + Theme Toggle
 * - Auto-detects system language on first visit (zh-* → Chinese, else English)
 * - Persists choice in localStorage
 * - Renders [data-zh] / [data-en] attributes on every element
 * - Updates <html lang>, <title>, nav logo, and lang-toggle button state
 * - Theme: auto-detects system preference, manual toggle, persists in localStorage
 */
(function () {
  var LANG_KEY = 'astro_lang';
  var THEME_KEY = 'astro_theme';

  /* ─── Language Detection ──────────────────────────────────────── */
  function detectLang() {
    var saved = localStorage.getItem(LANG_KEY);
    if (saved === 'zh' || saved === 'en') return saved;
    var nav = (navigator.language || navigator.userLanguage || 'en').toLowerCase();
    return nav.startsWith('zh') ? 'zh' : 'en';
  }

  /* ─── Theme Detection ─────────────────────────────────────────── */
  function detectTheme() {
    var saved = localStorage.getItem(THEME_KEY);
    if (saved === 'light' || saved === 'dark') return saved;
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(THEME_KEY, theme);
    window.__astroTheme = theme;
    updateThemeToggle(theme);
  }

  function updateThemeToggle(theme) {
    document.querySelectorAll('.theme-toggle').forEach(function (btn) {
      var icon = theme === 'dark' ? '🌙' : '☀️';
      var label = theme === 'dark' ? '切换到浅色' : '切换到深色';
      var labelEn = theme === 'dark' ? 'Switch to Light' : 'Switch to Dark';
      btn.innerHTML = icon + ' <span data-zh="' + label + '" data-en="' + labelEn + '">' + label + '</span>';
      btn.setAttribute('data-zh', label);
      btn.setAttribute('data-en', labelEn);
    });
  }

  /* ─── Apply Translations ──────────────────────────────────────── */
  function applyLang(lang) {
    var attr = 'data-' + lang;
    document.querySelectorAll('[data-zh]').forEach(function (el) {
      var val = el.getAttribute(attr);
      if (val !== null) {
        if (el.children.length === 0) {
          el.textContent = val;
        } else {
          el.innerHTML = val;
        }
      }
    });
    document.documentElement.lang = lang === 'zh' ? 'zh-CN' : 'en';
    var titleEl = document.querySelector('title');
    if (titleEl) {
      var t = titleEl.getAttribute('data-' + lang);
      if (t) titleEl.textContent = t;
    }
    var logo = document.querySelector('.logo');
    if (logo) {
      var l = logo.getAttribute('data-' + lang);
      if (l) logo.innerHTML = l;
    }
    document.querySelectorAll('.lang-btn').forEach(function (btn) {
      var active = btn.getAttribute('data-lang') === lang;
      btn.classList.toggle('lang-active', active);
    });
    localStorage.setItem(LANG_KEY, lang);
    window.__astroLang = lang;
  }

  /* ─── Public API ──────────────────────────────────────────────── */
  window.astroSetLang = function (lang) { applyLang(lang); };
  window.astroSetTheme = function (theme) { applyTheme(theme); };
  window.astroGetLang = function () { return window.__astroLang || detectLang(); };
  window.astroGetTheme = function () { return window.__astroTheme || detectTheme(); };

  /* ─── Bootstrap ───────────────────────────────────────────────── */
  document.addEventListener('DOMContentLoaded', function () {
    applyLang(detectLang());
    applyTheme(detectTheme());

    document.querySelectorAll('.lang-btn').forEach(function (btn) {
      btn.addEventListener('click', function () {
        window.astroSetLang(btn.getAttribute('data-lang'));
      });
    });

    document.querySelectorAll('.theme-toggle').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var current = window.__astroTheme || detectTheme();
        window.astroSetTheme(current === 'dark' ? 'light' : 'dark');
      });
    });

    /* Listen for system theme changes */
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function (e) {
      if (!localStorage.getItem(THEME_KEY)) {
        applyTheme(e.matches ? 'dark' : 'light');
      }
    });
  });
})();