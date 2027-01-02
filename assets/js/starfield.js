/* Astral cosmic starfield: twinkling stars + soft nebula + occasional shooting stars */
(function () {
  if (window.__astralStarfieldInit) return;
  window.__astralStarfieldInit = true;

  var STYLE_ID = "astral-starfield-style";
  if (!document.getElementById(STYLE_ID)) {
    var st = document.createElement("style");
    st.id = STYLE_ID;
    st.textContent = [
      ".sf-cosmos{position:fixed;inset:0;z-index:-1;overflow:hidden;pointer-events:none;}",
      ".sf-nebula{position:absolute;inset:-12%;background:radial-gradient(38% 32% at 18% 22%,rgba(124,92,255,.17),transparent 70%),radial-gradient(32% 28% at 82% 26%,rgba(56,189,248,.12),transparent 70%),radial-gradient(42% 36% at 56% 86%,rgba(236,72,153,.10),transparent 72%);animation:sfNebulaDrift 52s ease-in-out infinite alternate;transition:opacity .6s ease;}",
      ".sf-stars{position:absolute;inset:0;width:100%;height:100%;display:block;transition:opacity .4s ease;}",
      "html[data-theme='light'] .sf-nebula{opacity:.5;}",
      "html[data-theme='light'] .sf-stars{opacity:.45;}",
      "@keyframes sfNebulaDrift{0%{transform:translate3d(-1.5%,-1%,0) scale(1);}100%{transform:translate3d(2%,1.5%,0) scale(1.06);}}",
      "@media (prefers-reduced-motion:reduce){.sf-nebula{animation:none;}}"
    ].join("\n");
    (document.head || document.documentElement).appendChild(st);
  }

  function boot() {
    if (document.querySelector(".sf-cosmos")) return;
    var layer = document.createElement("div");
    layer.className = "sf-cosmos";
    layer.setAttribute("aria-hidden", "true");
    var neb = document.createElement("div");
    neb.className = "sf-nebula";
    var canvas = document.createElement("canvas");
    canvas.className = "sf-stars";
    layer.appendChild(neb);
    layer.appendChild(canvas);
    document.body.appendChild(layer);

    var ctx = canvas.getContext("2d");
    if (!ctx) return;
    var W = 0, H = 0, dpr = 1;
    var stars = [];
    var meteors = [];
    var nextMeteor = 3200 + Math.random() * 4500;
    var isDark = document.documentElement.getAttribute("data-theme") !== "light";
    var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var COLORS = ["255,244,220", "170,228,255", "208,190,255", "255,208,220", "255,255,255"];

    function buildStars() {
      var n = Math.min(230, Math.max(70, Math.floor(W * H / 7200)));
      stars = [];
      for (var i = 0; i < n; i++) {
        var r = 0.45 + Math.pow(Math.random(), 2.2) * 1.65;
        stars.push({
          x: Math.random() * W,
          y: Math.random() * H,
          r: r,
          a: 0.28 + Math.random() * 0.55,
          sp: 0.0005 + Math.random() * 0.0018,
          ph: Math.random() * Math.PI * 2,
          c: COLORS[Math.floor(Math.random() * COLORS.length)],
          vx: (-0.012 + Math.random() * 0.024) / 16,
          vy: (-0.028 + Math.random() * 0.016) / 16,
          glow: r > 1.45
        });
      }
    }

    function resize() {
      W = window.innerWidth || 1024;
      H = window.innerHeight || 768;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(W * dpr);
      canvas.height = Math.floor(H * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      buildStars();
      if (reduced) draw(0, 0);
    }

    function draw(now, dt) {
      ctx.clearRect(0, 0, W, H);
      var i, s, alpha;
      for (i = 0; i < stars.length; i++) {
        s = stars[i];
        if (!reduced) {
          s.x += s.vx * dt;
          s.y += s.vy * dt;
          if (s.x < -4) s.x = W + 4; else if (s.x > W + 4) s.x = -4;
          if (s.y < -4) s.y = H + 4; else if (s.y > H + 4) s.y = -4;
        }
        alpha = s.a * (0.35 + 0.65 * (0.5 + 0.5 * Math.sin(now * s.sp + s.ph)));
        if (!isDark) alpha = s.a * (0.65 + 0.35 * Math.sin(now * s.sp + s.ph));
        if (isDark && s.glow) {
          ctx.beginPath();
          ctx.arc(s.x, s.y, s.r * 3.2, 0, Math.PI * 2);
          ctx.fillStyle = "rgba(" + s.c + "," + (alpha * 0.12).toFixed(3) + ")";
          ctx.fill();
        }
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
        ctx.fillStyle = isDark ? ("rgba(" + s.c + "," + alpha.toFixed(3) + ")") : ("rgba(79,70,229," + (alpha * 0.75).toFixed(3) + ")");
        ctx.fill();
        if (isDark && s.glow && alpha > 0.62) {
          ctx.strokeStyle = "rgba(" + s.c + "," + ((alpha - 0.62) * 0.55).toFixed(3) + ")";
          ctx.lineWidth = 0.7;
          ctx.beginPath();
          ctx.moveTo(s.x - s.r * 4, s.y); ctx.lineTo(s.x + s.r * 4, s.y);
          ctx.moveTo(s.x, s.y - s.r * 4); ctx.lineTo(s.x, s.y + s.r * 4);
          ctx.stroke();
        }
      }

      if (!reduced && isDark) {
        nextMeteor -= dt;
        if (nextMeteor <= 0) {
          nextMeteor = 7000 + Math.random() * 8000;
          var dir = Math.random() < 0.5 ? 1 : -1;
          meteors.push({
            x: W * (0.15 + Math.random() * 0.7),
            y: H * (0.04 + Math.random() * 0.25),
            vx: dir * (0.42 + Math.random() * 0.25),
            vy: 0.20 + Math.random() * 0.12,
            life: 0,
            max: 850 + Math.random() * 350
          });
        }
      }
      for (i = meteors.length - 1; i >= 0; i--) {
        var m = meteors[i];
        if (!reduced) { m.x += m.vx * dt; m.y += m.vy * dt; m.life += dt; }
        if (m.life >= m.max || !isDark) { meteors.splice(i, 1); continue; }
        var fade = Math.sin(Math.PI * (m.life / m.max));
        var tail = 120 + m.life * 0.06;
        var len = Math.sqrt(m.vx * m.vx + m.vy * m.vy) || 1;
        var tx = m.x - (m.vx / len) * tail;
        var ty = m.y - (m.vy / len) * tail;
        var g = ctx.createLinearGradient(m.x, m.y, tx, ty);
        g.addColorStop(0, "rgba(255,250,235," + (0.85 * fade).toFixed(3) + ")");
        g.addColorStop(0.3, "rgba(165,228,255," + (0.35 * fade).toFixed(3) + ")");
        g.addColorStop(1, "rgba(165,228,255,0)");
        ctx.strokeStyle = g;
        ctx.lineWidth = 1.4;
        ctx.lineCap = "round";
        ctx.beginPath();
        ctx.moveTo(m.x, m.y);
        ctx.lineTo(tx, ty);
        ctx.stroke();
      }
    }

    var last = 0, running = false;
    function loop(now) {
      if (!running) return;
      var dt = last ? Math.min(50, now - last) : 16;
      last = now;
      draw(now, dt);
      requestAnimationFrame(loop);
    }
    function start() {
      if (reduced || running || document.hidden) return;
      running = true; last = 0;
      requestAnimationFrame(loop);
    }
    function stop() { running = false; }

    window.addEventListener("resize", resize);
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) stop(); else start();
    });
    if (window.MutationObserver) {
      var mo = new MutationObserver(function () {
        isDark = document.documentElement.getAttribute("data-theme") !== "light";
        if (reduced) draw(0, 0);
      });
      mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    }
    resize();
    if (reduced) draw(0, 0); else start();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot);
  else boot();
})();
