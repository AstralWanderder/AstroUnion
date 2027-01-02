(function () {
  var THEME_KEY = 'ar-theme-pref';
  var LANG_KEY = 'astro_lang';
  var SESS_KEY = 'astro_session_lang';

  function lsGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function ssGet(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } }
  function ssSet(k, v) { try { sessionStorage.setItem(k, v); } catch (e) {} }

  function applyTheme(pref) {
    var p = (pref === 'auto' || pref === 'light' || pref === 'dark') ? pref : 'dark';
    var dark = p === 'dark' || (p === 'auto' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    document.documentElement.setAttribute('data-theme-pref', p);
    document.querySelectorAll('[data-set-theme]').forEach(function (b) {
      var active = b.getAttribute('data-set-theme') === p;
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
  }

  var saved = lsGet(THEME_KEY);
  if (!saved) {
    var legacy = lsGet('astro_theme');
    if (legacy === 'light' || legacy === 'dark') saved = legacy;
  }
  applyTheme(saved || 'dark');

  document.querySelectorAll('[data-set-theme]').forEach(function (b) {
    b.addEventListener('click', function () {
      var p = b.getAttribute('data-set-theme');
      lsSet(THEME_KEY, p);
      applyTheme(p);
    });
  });

  if (window.matchMedia) {
    var mq = window.matchMedia('(prefers-color-scheme: dark)');
    var onSys = function () {
      var cur = lsGet(THEME_KEY) || 'dark';
      if (cur === 'auto') applyTheme('auto');
    };
    if (mq.addEventListener) mq.addEventListener('change', onSys);
    else if (mq.addListener) mq.addListener(onSys);
  }

  document.querySelectorAll('.hero-stats .num[data-target]').forEach(function (el) {
    if (el.getAttribute('data-counted')) return;
    el.setAttribute('data-counted', '1');
    var target = parseInt(el.getAttribute('data-target'), 10);
    if (isNaN(target) || target <= 0) return;
    var dur = 1200, start = null;
    function step(ts) {
      if (!start) start = ts;
      var p = Math.min((ts - start) / dur, 1);
      var e = 1 - Math.pow(1 - p, 3);
      el.textContent = String(Math.round(e * target));
      if (p < 1) requestAnimationFrame(step);
      else el.textContent = String(target);
    }
    requestAnimationFrame(step);
  });

  document.querySelectorAll('[data-lang-choice]').forEach(function (a) {
    a.addEventListener('click', function () {
      var v = a.getAttribute('data-lang-choice');
      if (v === 'zh' || v === 'en') {
        lsSet(LANG_KEY, v);
        ssSet(SESS_KEY, v);
      }
    });
  });

  if (document.documentElement.hasAttribute('data-no-auto-lang')) return;
  var pageLang = document.documentElement.lang === 'en' ? 'en' : 'zh';
  var manual = lsGet(LANG_KEY);
  var sess = ssGet(SESS_KEY);
  var targetLang = null;

  if (manual === 'zh' || manual === 'en') {
    targetLang = manual;
    ssSet(SESS_KEY, manual);
  } else if (sess === 'zh' || sess === 'en') {
    targetLang = sess;
  } else {
    var zhTzNames = ['Asia/Shanghai', 'Asia/Chongqing', 'Asia/Harbin', 'Asia/Urumqi', 'Asia/Hong_Kong', 'Asia/Macau', 'Asia/Taipei', 'PRC', 'CST', 'Etc/GMT-8'];
    var tz = '';
    try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) {}
    var isZh = zhTzNames.indexOf(tz) >= 0;
    if (!isZh && !tz && new Date().getTimezoneOffset() === -480) isZh = true;
    targetLang = isZh ? 'zh' : 'en';
    ssSet(SESS_KEY, targetLang);
  }

  if (targetLang !== pageLang) {
    var sel = targetLang === 'en'
      ? 'link[rel="alternate"][hreflang="en"]'
      : 'link[rel="alternate"][hreflang="zh-CN"]';
    var link = document.querySelector(sel);
    if (link && link.href) {
      var u = new URL(link.href, location.href);
      var dest = u.pathname + u.search + u.hash;
      var cur = location.pathname + location.search + location.hash;
      if (dest !== cur) location.replace(dest);
    }
  }
})();
