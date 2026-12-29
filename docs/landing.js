(function () {
  'use strict';

  var MONO_FONT = "'JetBrainsMono Nerd Font', 'Adwaita Mono', ui-monospace, 'SFMono-Regular', Menlo, Monaco, Consolas, 'Liberation Mono', monospace";
  var reducedMotionQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
  var REDUCED = !!reducedMotionQuery.matches;
  var preloaderActive = false;
  var preloaderLifting = false;
  var transitionActive = false;

  var clamp = function (v, lo, hi) { return v < lo ? lo : (v > hi ? hi : v); };
  var smoothstep = function (e0, e1, x) {
    var t = clamp((x - e0) / (e1 - e0), 0, 1);
    return t * t * (3 - 2 * t);
  };
  var easeOutExpo = function (t) { return Math.min(1, 1.001 - Math.pow(2, -10 * t)); };

  function hash01(n) {
    var x = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
    return x - Math.floor(x);
  }

  var initialScrollY = window.scrollY || 0;
  var scrollState = {
    current: initialScrollY,
    target: initialScrollY,
    lastApplied: initialScrollY,
    lastAppliedAt: 0,
    glideMin: initialScrollY,
    glideMax: initialScrollY,
    wasGliding: false,
    wheelMultiplier: 1,
    animating: false,
    animStart: 0,
    animFrom: 0,
    animTo: 0,
    animDuration: 0
  };
  var lastTick = 0;
  var lastChromeY = -1;
  var lastActiveId = '__init__';
  var forceChromeUpdate = true;
  var forceNavSlider = true;

  var layout = {
    docH: 1,
    vh: window.innerHeight || 900,
    vw: window.innerWidth || 1440,
    maxScroll: 0,
    hero: { top: 0, height: 1, travel: 1 },
    hiw: { top: 0, height: 0, bottom: 0 },
    estimate: { top: 0, height: 0, bottom: 0 },
    protocol: { top: 0, height: 0, bottom: 0 },
    repo: { top: 0, height: 0, bottom: 0 },
    surfaces: { top: 0, height: 0, bottom: 0 },
    downloads: { top: 0, height: 0, bottom: 0 },
    faq: { top: 0, height: 0, bottom: 0 },
    footerResurface: { top: 0, height: 0, bottom: 0 },
    tracked: []
  };

  function getMaxScroll() {
    return layout.maxScroll;
  }

  function applyScroll(y) {
    var clamped = clamp(y, 0, layout.maxScroll);
    scrollState.lastApplied = clamped;
    scrollState.lastAppliedAt = performance.now();
    if (scrollState.wasGliding) {
      if (clamped < scrollState.glideMin) scrollState.glideMin = clamped;
      if (clamped > scrollState.glideMax) scrollState.glideMax = clamped;
    }
    window.scrollTo(0, clamped);
  }

  function canNestedScroll(el, deltaY) {
    var node = el instanceof Element ? el : (el && el.parentElement ? el.parentElement : null);
    while (node && node !== document.body && node !== document.documentElement) {
      var cs = window.getComputedStyle(node);
      var oy = cs.overflowY;
      if ((oy === 'auto' || oy === 'scroll') && node.scrollHeight > node.clientHeight + 1) {
        if (deltaY > 0 && node.scrollTop + node.clientHeight < node.scrollHeight - 1) return true;
        if (deltaY < 0 && node.scrollTop > 1) return true;
      }
      node = node.parentElement;
    }
    return false;
  }

  function isEditableTarget(el) {
    if (!el || !(el instanceof Element)) return false;
    var tag = el.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
    if (el.isContentEditable) return true;
    return false;
  }

  function smoothScrollTo(y, opts) {
    var dest = clamp(y, 0, layout.maxScroll);
    var duration = (opts && typeof opts.duration === 'number') ? opts.duration : 1.1;
    if (REDUCED || duration <= 0) {
      scrollState.animating = false;
      scrollState.wasGliding = false;
      scrollState.target = dest;
      scrollState.current = dest;
      applyScroll(dest);
      return;
    }
    scrollState.animating = true;
    scrollState.animStart = performance.now();
    scrollState.animFrom = scrollState.current;
    scrollState.animTo = dest;
    scrollState.animDuration = duration * 1000;
    scrollState.glideMin = scrollState.current;
    scrollState.glideMax = scrollState.current;
    scrollState.wasGliding = true;
    scrollState.target = dest;
  }

  function nudgeScrollTarget(dest) {
    scrollState.animating = false;
    if (!scrollState.wasGliding) {
      scrollState.glideMin = scrollState.current;
      scrollState.glideMax = scrollState.current;
      scrollState.wasGliding = true;
    }
    scrollState.target = clamp(dest, 0, layout.maxScroll);
  }

  window.addEventListener('wheel', function (e) {
    if (preloaderActive && !preloaderLifting) {
      if (!e.ctrlKey && !e.metaKey) e.preventDefault();
      return;
    }
    if (REDUCED || e.ctrlKey || e.metaKey || e.deltaY === 0) return;
    if (canNestedScroll(e.target, e.deltaY)) return;
    var modeMult = e.deltaMode === 1 ? 24 : (e.deltaMode === 2 ? layout.vh * 0.85 : 1);
    var dy = e.deltaY * modeMult * scrollState.wheelMultiplier;
    nudgeScrollTarget(scrollState.target + dy);
    e.preventDefault();
  }, { passive: false });

  window.addEventListener('scroll', function () {
    var sy = window.scrollY;
    if (REDUCED) {
      scrollState.current = sy;
      scrollState.target = sy;
      scrollState.lastApplied = sy;
      return;
    }
    var deltaFromApplied = Math.abs(sy - scrollState.lastApplied);
    if (deltaFromApplied <= 2) return;
    var recentlyApplied = (performance.now() - scrollState.lastAppliedAt) < 120;
    if (recentlyApplied && scrollState.wasGliding) {
      if (sy >= scrollState.glideMin - 2 && sy <= scrollState.glideMax + 2) return;
    }
    scrollState.animating = false;
    scrollState.wasGliding = false;
    scrollState.current = sy;
    scrollState.target = sy;
    scrollState.lastApplied = sy;
  }, { passive: true });

  function jumpToScroll(dest) {
    scrollState.animating = false;
    scrollState.wasGliding = false;
    scrollState.current = dest;
    scrollState.target = dest;
    applyScroll(dest);
    lastChromeY = -1;
    forceChromeUpdate = true;
    renderFrame(performance.now());
  }

  document.querySelectorAll('a[href^="#"]').forEach(function (link) {
    link.addEventListener('click', function (e) {
      var href = link.getAttribute('href');
      if (!href || href.length < 2) return;
      var id = href.slice(1);
      var targetEl = document.getElementById(id);
      if (!targetEl) return;
      e.preventDefault();
      var dest = id === 'top' ? 0 : clamp(targetEl.getBoundingClientRect().top + scrollState.current, 0, layout.maxScroll);
      if (Math.abs(dest - scrollState.current) <= 80) {
        if (id === 'top' && scrollState.current <= 80) {
          if (!REDUCED) spiral.ripples.push({ start: performance.now(), strength: 0.65 });
          if (scrollState.current > 0.5) smoothScrollTo(0, { duration: 0.45 });
        } else {
          smoothScrollTo(dest, { duration: 0.45 });
        }
        return;
      }
      playCurtainTransition(function () {
        jumpToScroll(dest);
      });
    });
  });

  var scrollDiveBtn = document.getElementById('scroll-dive-btn');
  if (scrollDiveBtn) {
    scrollDiveBtn.addEventListener('click', function () {
      smoothScrollTo(layout.hero.travel, { duration: 2.8 });
    });
  }

  var ODO_ALPHA = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
  function murmurScramble(i, step, code) {
    var h = (Math.imul(0x466f45d, i) ^ Math.imul(0x127409f, step) ^ Math.imul(0x4f9ffb7, code)) >>> 0;
    h = Math.imul(h ^ (h >>> 16), 0x85ebca6b) >>> 0;
    h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35) >>> 0;
    return (h ^ (h >>> 16)) >>> 0;
  }

  function buildOdometer(el) {
    var raw = el.textContent || '';
    el.setAttribute('aria-label', raw);
    if (REDUCED) return;
    el.textContent = '';
    el.classList.add('odo-word');
    var chars = [];
    for (var i = 0; i < raw.length; i++) {
      var ch = raw[i];
      if (ch === ' ') {
        var sp = document.createElement('span');
        sp.textContent = ' ';
        sp.style.display = 'inline-block';
        sp.style.width = '0.32em';
        sp.setAttribute('aria-hidden', 'true');
        el.appendChild(sp);
        continue;
      }
      var wrap = document.createElement('span');
      wrap.className = 'odo-char';
      wrap.setAttribute('aria-hidden', 'true');
      var strip = document.createElement('span');
      strip.className = 'odo-strip';
      strip.style.transitionDelay = (28 * i) + 'ms';
      var first = document.createElement('span');
      first.textContent = ch;
      strip.appendChild(first);
      var code = ch.charCodeAt(0);
      for (var s = 1; s <= 4; s++) {
        var mid = document.createElement('span');
        mid.textContent = ODO_ALPHA[murmurScramble(i + 1, s, code) % ODO_ALPHA.length];
        strip.appendChild(mid);
      }
      var last = document.createElement('span');
      last.textContent = ch;
      strip.appendChild(last);
      wrap.appendChild(strip);
      el.appendChild(wrap);
      chars.push(wrap);
    }
    el._odoChars = chars;
  }

  function triggerOdometer(container) {
    if (REDUCED) return;
    var targets = container.hasAttribute('data-odometer') ? [container] : container.querySelectorAll('[data-odometer]');
    targets.forEach(function (el) {
      var chars = el._odoChars;
      if (!chars) return;
      chars.forEach(function (c) { c.classList.remove('is-running'); });
      void el.offsetWidth;
      chars.forEach(function (c) { c.classList.add('is-running'); });
    });
  }

  document.querySelectorAll('[data-odometer]').forEach(buildOdometer);
  document.querySelectorAll('.odo-trigger, .ca-nav-link, #learn-more-btn').forEach(function (trigger) {
    trigger.addEventListener('mouseenter', function () { triggerOdometer(trigger); });
    trigger.addEventListener('focus', function () { triggerOdometer(trigger); });
  });

  var navInner = document.getElementById('nav-inner');
  var navSlider = document.getElementById('nav-pill-slider');
  var navLinks = Array.prototype.slice.call(document.querySelectorAll('.ca-nav-link'));
  function moveNavSlider(el) {
    if (!el || !navInner || !navSlider) {
      if (navSlider) navSlider.style.opacity = '0';
      return;
    }
    var ir = navInner.getBoundingClientRect();
    var er = el.getBoundingClientRect();
    navSlider.style.width = er.width + 'px';
    navSlider.style.transform = 'translate3d(' + (er.left - ir.left + navInner.scrollLeft) + 'px,0,0)';
    navSlider.style.opacity = '1';
  }

  var heroCanvas = document.getElementById('hero-spiral-canvas');
  var heroCtx = heroCanvas ? heroCanvas.getContext('2d') : null;
  var heroPanel = document.getElementById('hero-spiral-panel');
  var heroLeft = document.getElementById('hero-left-copy');
  var heroArrive = document.getElementById('hero-arrive-layer');
  var heroTrack = document.getElementById('top');
  var tooltip = document.getElementById('spiral-tooltip');

  var spiral = {
    phrase: 'HERMES TCP · ',
    rings: [],
    w: 0,
    h: 0,
    dpr: 1,
    lastTime: performance.now(),
    hovering: false,
    holding: false,
    charge: 0,
    gather: 0,
    mouseX: -999,
    mouseY: -999,
    ripples: []
  };

  function initSpiralRings() {
    spiral.rings = [];
    var baseRRef = Math.min(window.innerWidth || 1440, window.innerHeight || 900) * 0.54;
    var phrase = 'HERMES TCP · ';
    spiral.phrase = phrase;
    for (var i = 0; i < 30; i++) {
      var t = i / 29;
      var radius = 0.06 + 1.39 * t;
      var speed = (i % 2 === 0 ? 1 : -1) * (0.006 + (1 - t) * (0.035 - 0.006));
      var fontSize = 14 + 16 * t;
      var circPx = 2 * Math.PI * radius * baseRRef;
      var charStepPx = fontSize * 0.72;
      var repeats = Math.max(1, Math.round(circPx / (phrase.length * charStepPx)));
      var count = repeats * phrase.length;
      var glyphs = [];
      for (var g = 0; g < count; g++) {
        var ch = phrase[g % phrase.length];
        var seed = i * 197 + g * 31 + 7;
        var phraseIdx = Math.floor(g / phrase.length);
        var phraseDrop = hash01(i * 43 + phraseIdx * 19 + 5) < 0.14;
        var charDrop = ch !== ' ' && ch !== '·' && (phraseDrop || hash01(seed) < 0.09);
        glyphs.push({
          ch: ch,
          isSpace: ch === ' ',
          isDot: ch === '·',
          drop: charDrop,
          blinkSeed: hash01(seed + 13),
          shiverSeed: hash01(seed + 41)
        });
      }
      spiral.rings.push({
        index: i,
        t: t,
        radius: radius,
        speed: speed,
        angle: t * 1.9,
        fontSize: fontSize,
        glyphs: glyphs
      });
    }
    if (!REDUCED) {
      spiral.ripples.push({ start: performance.now(), strength: 0.9 });
    }
  }

  function resizeHeroCanvas() {
    if (!heroCanvas || !heroCtx) return;
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var w = window.innerWidth;
    var h = window.innerHeight;
    spiral.w = w;
    spiral.h = h;
    spiral.dpr = dpr;
    heroCanvas.width = Math.round(w * dpr);
    heroCanvas.height = Math.round(h * dpr);
  }

  function updateTooltipText() {
    if (!tooltip) return;
    if (!spiral.hovering) {
      tooltip.classList.remove('is-visible');
      return;
    }
    tooltip.classList.add('is-visible');
    if (spiral.holding) {
      tooltip.textContent = spiral.charge >= 0.98 ? 'Release' : 'Keep holding';
    } else {
      tooltip.textContent = 'Click & hold';
    }
    var tx = clamp(spiral.mouseX + 20, 8, layout.vw - 140);
    var ty = clamp(spiral.mouseY + 20, 8, layout.vh - 40);
    tooltip.style.transform = 'translate3d(' + tx + 'px,' + ty + 'px,0)';
  }

  if (heroPanel) {
    heroPanel.addEventListener('pointermove', function (e) {
      spiral.mouseX = e.clientX;
      spiral.mouseY = e.clientY;
      spiral.hovering = true;
      updateTooltipText();
    });
    heroPanel.addEventListener('pointerleave', function () {
      spiral.hovering = false;
      if (spiral.holding) {
        spiral.holding = false;
        if (!REDUCED) {
          spiral.ripples.push({ start: performance.now(), strength: Math.max(0.45, spiral.charge) });
        }
      }
      updateTooltipText();
    });
    heroPanel.addEventListener('pointerdown', function () {
      spiral.holding = true;
      updateTooltipText();
    });
    window.addEventListener('pointerup', function () {
      if (spiral.holding) {
        spiral.holding = false;
        if (!REDUCED) {
          spiral.ripples.push({ start: performance.now(), strength: Math.max(0.45, spiral.charge) });
        }
        updateTooltipText();
      }
    });
  }

  initSpiralRings();
  resizeHeroCanvas();

  function renderHero(now) {
    if (!heroCtx || !heroTrack || !heroPanel) return;
    var dt = REDUCED ? 0 : Math.min(0.05, Math.max(0.001, (now - spiral.lastTime) / 1000));
    spiral.lastTime = now;

    if (!REDUCED) {
      if (spiral.holding) {
        spiral.charge = clamp(spiral.charge + dt / 0.9, 0, 1);
        spiral.gather = 1 - (1 - spiral.gather) * Math.exp(-dt * 4);
      } else {
        spiral.charge = Math.max(0, spiral.charge - dt * 2.4);
        spiral.gather = spiral.gather * Math.exp(-dt * 5.2);
      }
    }
    updateTooltipText();

    var travel = layout.hero.travel;
    var p = clamp(scrollState.current / travel, 0, 1);
    var takeover = smoothstep(0.02, 0.30, p);
    var d = Math.pow(clamp((p - 0.02) / 0.92, 0, 1), 1.3);
    var zoom = Math.pow(6, d);
    var twist = -1.2 * d;
    var arrival = 0.52;
    var m = Math.pow(clamp((p - arrival) / (0.94 - arrival), 0, 1), 1.6);
    var arriveScale = 0.5 + 0.5 * (1 - Math.pow(1 - m, 2));

    var leftClip = (1 - takeover) * 50;
    heroPanel.style.clipPath = 'inset(0 0 0 ' + leftClip.toFixed(3) + '%)';
    heroPanel.style.pointerEvents = (m > 0.72 || p > 0.94) ? 'none' : 'auto';
    heroPanel.style.visibility = p >= 0.995 ? 'hidden' : 'visible';

    if (heroLeft) {
      heroLeft.style.transform = 'translate3d(' + (-96 * takeover).toFixed(2) + 'px,0,0)';
      heroLeft.style.opacity = Math.max(0, 1 - 1.5 * takeover).toFixed(3);
      heroLeft.style.pointerEvents = takeover > 0.5 ? 'none' : 'auto';
    }
    if (heroArrive) {
      heroArrive.style.opacity = m > 0.004 ? '1' : '0';
      heroArrive.style.transform = 'scale(' + arriveScale.toFixed(4) + ')';
    }

    if (p >= 0.995) return;

    var w = spiral.w;
    var h = spiral.h;
    var dpr = spiral.dpr;
    var ctx = heroCtx;
    ctx.save();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.globalCompositeOperation = 'source-over';
    ctx.fillStyle = '#232323';
    ctx.fillRect(0, 0, w, h);

    var cx = w * (0.75 - 0.25 * d);
    var cy = h * 0.5;
    var baseR = Math.min(w, h) * 0.54;

    spiral.ripples = spiral.ripples.filter(function (rp) { return (now - rp.start) < 1800; });
    var blinkTick = Math.floor(now / (1000 / 9));

    ctx.translate(cx, cy);
    ctx.scale(zoom, zoom);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    for (var i = 0; i < spiral.rings.length; i++) {
      var ring = spiral.rings[i];
      if (!REDUCED) {
        ring.angle += ring.speed * dt;
      }
      var rNorm = ring.radius * (1 - spiral.gather * 0.12);
      var push = 0;
      var boost = 0;
      for (var rpIdx = 0; rpIdx < spiral.ripples.length; rpIdx++) {
        var rp = spiral.ripples[rpIdx];
        var age = (now - rp.start) / 1800;
        var front = age * 1.6;
        var dist = Math.abs(ring.radius - front);
        if (dist < 0.26) {
          var wave = Math.cos((dist / 0.26) * Math.PI * 0.5);
          var fade = (1 - age) * rp.strength;
          push += 0.045 * wave * fade;
          boost += 0.5 * wave * fade;
        }
      }
      var rr = (rNorm + push) * baseR;
      if (rr * zoom > Math.hypot(w, h) * 0.95) continue;
      if (rr * zoom < 4) continue;

      var fs = ring.fontSize * (1 + boost * 0.25);
      ctx.font = '500 ' + fs.toFixed(2) + 'px ' + MONO_FONT;
      var glyphs = ring.glyphs;
      var gCount = glyphs.length;
      var ringTwist = ring.angle + twist * (0.45 + 0.55 * (1 - ring.t));

      for (var g = 0; g < gCount; g++) {
        var item = glyphs[g];
        if (item.isSpace) continue;
        var theta = ringTwist + (g / gCount) * Math.PI * 2;
        var shiver = 0;
        if (!REDUCED && spiral.holding && item.shiverSeed < 0.18) {
          shiver = Math.sin(now * 0.06 + g * 1.7) * 0.002 * baseR * spiral.charge * 14;
        }
        var gx = Math.cos(theta) * (rr + shiver);
        var gy = Math.sin(theta) * (rr + shiver);
        var isBlinkDot = !REDUCED && spiral.holding && hash01(item.blinkSeed * 999 + blinkTick * 17) < 0.15;

        ctx.save();
        ctx.translate(gx, gy);
        ctx.rotate(theta + Math.PI * 0.5);
        if (item.isDot || item.drop || isBlinkDot) {
          ctx.fillStyle = item.drop && !isBlinkDot ? 'rgba(241,238,231,0.34)' : '#f1eee7';
          var dr = (item.drop && !isBlinkDot) ? Math.max(0.85, fs * 0.05) : Math.max(1.2, fs * 0.09);
          ctx.beginPath();
          ctx.arc(0, 0, dr, 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.fillStyle = '#f1eee7';
          ctx.fillText(item.ch, 0, 0);
        }
        ctx.restore();
      }
    }
    ctx.restore();

    if (m > 0.001) {
      var irisRadius = (Math.hypot(w, h) / 2) * m;
      ctx.save();
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.globalCompositeOperation = 'destination-out';
      ctx.beginPath();
      ctx.arc(w * 0.5, h * 0.5, irisRadius, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
  }

  var estimateBox = document.getElementById('estimate-receipt');
  var estimateHead = document.getElementById('estimate-head');
  function updateEstimatePrintout() {
    if (!estimateBox) return;
    if (REDUCED) {
      estimateBox.style.setProperty('--q', '1');
      if (estimateHead) estimateHead.style.opacity = '0';
      return;
    }
    var top = layout.estimate.top - scrollState.current;
    var vh = layout.vh;
    var q = clamp((vh * 0.9 - top) / (vh * 0.55), 0, 1);
    estimateBox.style.setProperty('--q', q.toFixed(4));
    if (estimateHead) {
      estimateHead.style.opacity = (q > 0.02 && q < 0.99) ? '1' : '0';
    }
  }

  var SEAM_PHRASE = 'HERMES TCP · PORT 8890 · RFC 1918 · 0X01 TEXT · 0X02 FILE · 10 MIB · UFW SCOPED · WLAN0 · ZERO CLOUD · RAM RING · 250 MSG · BINARY FRAME · WEBSOCKET · QR INVITE · NO ACCOUNTS · LAN ONLY · ';
  var SEAM_WAVE = [[0.045, 0.07], [0.12, 0.04], [0.33, 0.02]];
  var seamStates = [];

  function vNoise(x, y) {
    var xi = Math.floor(x);
    var yi = Math.floor(y);
    var xf = x - xi;
    var yf = y - yi;
    var u = xf * xf * (3 - 2 * xf);
    var v = yf * yf * (3 - 2 * yf);
    var a = hash01(xi * 12.9898 + yi * 78.233);
    var b = hash01((xi + 1) * 12.9898 + yi * 78.233);
    var c = hash01(xi * 12.9898 + (yi + 1) * 78.233);
    var d = hash01((xi + 1) * 12.9898 + (yi + 1) * 78.233);
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v;
  }
  function fbm3(x, y) {
    return vNoise(x * 0.045, y * 0.045) * 0.07
      + vNoise(x * 0.12 + 11.4, y * 0.12 + 5.1) * 0.04
      + vNoise(x * 0.33 + 3.2, y * 0.33 + 19.7) * 0.02;
  }

  function seamHash(e, t, n) {
    var r = Math.imul(e, 0x466f45d) ^ Math.imul(t, 0x127409f) ^ Math.imul(n, 0x4f9ffb7);
    r = Math.imul(r ^ (r >>> 16), 0x85ebca6b);
    r = Math.imul(r ^ (r >>> 13), 0xc2b2ae35);
    return ((r ^ (r >>> 16)) >>> 0) / 0x100000000;
  }

  function seamVNoise(x, y, seed) {
    var xi = Math.floor(x);
    var yi = Math.floor(y);
    var xf = x - xi;
    var yf = y - yi;
    var u = xf * xf * (3 - 2 * xf);
    var v = yf * yf * (3 - 2 * yf);
    var a = seamHash(xi, yi, seed);
    var b = seamHash(xi + 1, yi, seed);
    var c = seamHash(xi, yi + 1, seed);
    var d = seamHash(xi + 1, yi + 1, seed);
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  }

  function seamWave1D(x, seed) {
    var xi = Math.floor(x);
    var xf = x - xi;
    var u = xf * xf * (3 - 2 * xf);
    var a = seamHash(xi, 0, seed);
    var b = seamHash(xi + 1, 0, seed);
    return a + (b - a) * u;
  }

  function seamLogExp(e, t, n) {
    return e < t ? -n * Math.log(Math.max(e, 1e-6) / t) : -1;
  }

  function seamStep(p, rows) {
    return Math.round((0.5 - p) * 0.26 * rows * 2);
  }

  function seamHorizon(st, col) {
    var l = st.middle + st.step / 2;
    for (var i = 0; i < SEAM_WAVE.length; i++) {
      l += (seamWave1D(col * SEAM_WAVE[i][0] + 0.045 * st.step * i, 10 + i) - 0.5) * 2 * SEAM_WAVE[i][1] * st.rows;
    }
    return clamp(l, 0.14 * st.rows, 0.86 * st.rows);
  }

  function computeSeamCell(st, col, row) {
    var idx = row * st.cols + col;
    var phase = st.phase[idx];
    var edgeFade = smoothstep(0, 0.14 * st.rows, Math.min(row, st.rows - 1 - row));
    var s = 0.86 * seamVNoise(0.09 * col, 0.8 * row, 3) + 0.14 * seamHash(col, row, 4 + phase);
    var o = 0.8 * seamVNoise(0.2 * col, row, 6) + 0.2 * seamHash(col, row, 7 + phase);
    var chIdx = (col + Math.floor(seamHash(row, 0, 5) * SEAM_PHRASE.length) + 7 * phase) % SEAM_PHRASE.length;
    var isSpace = SEAM_PHRASE[chIdx] === ' ';
    st.flipWithin[idx] = seamLogExp(clamp(1 - s, 0, 1), 0.4 * edgeFade, 0.085 * st.rows);
    st.dustWithin[idx] = isSpace ? -1 : seamLogExp(clamp(o, 0, 1), 0.62 * edgeFade, 0.1 * st.rows);
    st.solid[idx] = (!isSpace && seamHash(col, row, 8) < 0.82) ? 1 : 0;
    st.char[idx] = chIdx;
  }

  function seamCellCode(st, isDarkFrom, col, row, h) {
    var idx = row * st.cols + col;
    var dist = Math.abs(row + 0.5 - h);
    var flipped = dist < st.flipWithin[idx];
    var baseDark = (row + 0.5 < h) ? isDarkFrom : !isDarkFrom;
    var isDark = flipped ? !baseDark : baseDark;
    var glyphMode = 0;
    var level = 0;
    if (flipped) {
      glyphMode = st.solid[idx] ? 1 : 0;
    } else if (dist < st.dustWithin[idx]) {
      glyphMode = 2;
      while (level < 4 && dist < st.levelWithin[level]) level++;
    }
    return isDark
      ? (glyphMode === 0 ? 0 : (2 | (glyphMode << 2) | (level << 4) | 128))
      : (1 | (glyphMode << 2) | (level << 4));
  }

  function createSeamState(canvas, mode, darkColor) {
    return {
      canvas: canvas,
      ctx: canvas.getContext('2d'),
      mode: mode,
      darkColor: darkColor || '#232323',
      cssW: 0,
      cssH: 0,
      top: 0,
      height: 0,
      dpr: 1,
      cellH: 14,
      cols: 0,
      rows: 0,
      middle: 0,
      step: 0,
      lastP: 0,
      dirty: true,
      overlayCanvas: null,
      overlayCtx: null,
      xs: new Int32Array(0),
      horizon: new Float32Array(0),
      levelWithin: new Float32Array(4),
      phase: new Uint8Array(0),
      flipWithin: new Float32Array(0),
      dustWithin: new Float32Array(0),
      solid: new Uint8Array(0),
      char: new Uint16Array(0),
      drawn: new Uint8Array(0)
    };
  }

  function resizeSeamState(st) {
    if (!st || !st.canvas) return;
    var rect = st.canvas.getBoundingClientRect();
    var cssW = Math.max(1, rect.width);
    var cssH = Math.max(1, rect.height);
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var cellH = Math.max(1, Math.round(14 * dpr));
    var cols = Math.max(8, Math.round(cssW / (14 * 0.55)));
    var rows = Math.max(8, Math.round(cssH / 14));
    st.cssW = cssW;
    st.cssH = cssH;
    st.dpr = dpr;
    st.cellH = cellH;
    st.cols = cols;
    st.rows = rows;
    st.middle = rows / 2;
    st.step = 0;
    st.dirty = true;
    st.top = rect.top + (window.scrollY || 0);
    st.height = cssH;
    st.canvas.width = Math.round(cssW * dpr);
    st.canvas.height = rows * cellH;
    var xs = new Int32Array(cols + 1);
    for (var i = 0; i <= cols; i++) {
      xs[i] = Math.round(i * st.canvas.width / cols);
    }
    st.xs = xs;
    var total = cols * rows;
    st.phase = new Uint8Array(total);
    st.flipWithin = new Float32Array(total);
    st.dustWithin = new Float32Array(total);
    st.solid = new Uint8Array(total);
    st.char = new Uint16Array(total);
    st.drawn = new Uint8Array(total);
    st.drawn.fill(255);
    st.levelWithin = Float32Array.from({ length: 4 }, function (_, t) {
      return -0.1 * rows * Math.log(Math.pow((t + 0.5) / 4, 1.4285714285714286));
    });
    for (var r = 0; r < rows; r++) {
      for (var c = 0; c < cols; c++) {
        computeSeamCell(st, c, r);
      }
    }
    st.horizon = new Float32Array(cols);
    for (var cc = 0; cc < cols; cc++) {
      st.horizon[cc] = seamHorizon(st, cc);
    }
  }

  function shimmerSeamState(st) {
    if (!st || st.cols === 0 || st.rows <= 2 || st.lastP <= 0 || st.lastP >= 1) return;
    var band = Math.max(2, Math.round(st.rows * 0.28));
    for (var i = 0; i < 12; i++) {
      var cc = Math.floor(Math.random() * st.cols);
      var h = st.horizon[cc];
      var rr = clamp(Math.round(h + (Math.random() * 2 - 1) * band), 1, st.rows - 2);
      var idx = rr * st.cols + cc;
      st.phase[idx] = (st.phase[idx] + 1) & 255;
      computeSeamCell(st, cc, rr);
      st.drawn[idx] = 255;
    }
    st.dirty = true;
  }

  function initSeams() {
    seamStates = [];
    document.querySelectorAll('canvas[data-seam]').forEach(function (canvas) {
      seamStates.push(createSeamState(
        canvas,
        canvas.getAttribute('data-seam'),
        canvas.getAttribute('data-dark') || '#232323'
      ));
    });
    resizeSeams();
  }

  function resizeSeams() {
    seamStates.forEach(resizeSeamState);
  }

  function drawSeam(st) {
    var ctx = st.ctx;
    if (!ctx || st.cols === 0 || st.rows === 0) return;
    var top = st.top - scrollState.current;
    var vh = layout.vh;
    var p = clamp((vh - top) / (vh + st.height), 0, 1);
    st.lastP = p;
    var nextStep = REDUCED ? 0 : seamStep(p, st.rows);
    if (nextStep === st.step && !st.dirty) return;
    if (nextStep !== st.step) {
      st.step = nextStep;
      for (var hc = 0; hc < st.cols; hc++) {
        st.horizon[hc] = seamHorizon(st, hc);
      }
    }
    var isDarkFrom = st.mode === 'dark-to-paper';
    var cellH = st.cellH;
    var xs = st.xs;

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.font = '500 ' + (10.36 * st.dpr).toFixed(2) + 'px ' + MONO_FONT;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    for (var r = 0; r < st.rows; r++) {
      var y = r * cellH;
      var rowOff = r * st.cols;
      for (var c = 0; c < st.cols; c++) {
        var idx = rowOff + c;
        var code = seamCellCode(st, isDarkFrom, c, r, st.horizon[c]);
        if (code === st.drawn[idx]) continue;
        st.drawn[idx] = code;
        var x = xs[c];
        var w = xs[c + 1] - x;
        var bg = code & 3;
        if (bg === 0) {
          ctx.clearRect(x, y, w, cellH);
        } else {
          ctx.globalAlpha = 1;
          ctx.fillStyle = bg === 1 ? '#f1eee7' : st.darkColor;
          ctx.fillRect(x, y, w, cellH);
          var gm = (code >> 2) & 3;
          if (gm !== 0) {
            var lvl = (code >> 4) & 7;
            ctx.globalAlpha = gm === 1 ? 1 : (gm === 2 ? (0.28 + (lvl / 4) * 0.72) : 0.045);
            ctx.fillStyle = (code & 128) ? '#f1eee7' : st.darkColor;
            ctx.fillText(SEAM_PHRASE[st.char[idx]], x + w / 2, y + 0.58 * cellH);
          }
        }
      }
    }
    ctx.globalAlpha = 1;
    st.dirty = false;
  }

  initSeams();
  if (!REDUCED) {
    setInterval(function () {
      seamStates.forEach(shimmerSeamState);
      if (footerSeam) shimmerSeamState(footerSeam);
    }, 120);
  }

  var preloaderEl = document.getElementById('preloader');
  var preloaderCanvas = document.getElementById('preloader-canvas');
  var preloaderCtx = preloaderCanvas ? preloaderCanvas.getContext('2d') : null;
  var curtain = {
    start: 0,
    rippled: false,
    safetyTimer: 0,
    w: 0,
    h: 0,
    dpr: 1,
    cellH: 16,
    cols: 0,
    rows: 0,
    xs: new Int32Array(0),
    colWave: new Float32Array(0),
    flipWithin: new Float32Array(0),
    dustWithin: new Float32Array(0),
    solid: new Uint8Array(0),
    char: new Uint16Array(0)
  };
  var transition = {
    start: 0,
    markShown: false,
    midpointDone: false,
    onMidpoint: null
  };

  function clearCurtainTimer() {
    if (curtain.safetyTimer) {
      clearTimeout(curtain.safetyTimer);
      curtain.safetyTimer = 0;
    }
  }

  function resizeCurtainCanvas() {
    if (!preloaderCanvas || !preloaderCtx || (!preloaderActive && !transitionActive)) return;
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    var w = Math.max(1, window.innerWidth || 1440);
    var h = Math.max(1, window.innerHeight || 900);
    var cellH = Math.max(1, Math.round(16 * dpr));
    var cols = Math.max(16, Math.round(w / (16 * 0.55)));
    var rows = Math.max(10, Math.round(h / 16));
    var targetW = Math.round(w * dpr);
    var targetH = rows * cellH;
    if (curtain.w === w && curtain.h === h && curtain.dpr === dpr && curtain.cols === cols && curtain.rows === rows) {
      if (preloaderCanvas.width !== targetW || preloaderCanvas.height !== targetH) {
        preloaderCanvas.width = targetW;
        preloaderCanvas.height = targetH;
      }
      return;
    }
    curtain.w = w;
    curtain.h = h;
    curtain.dpr = dpr;
    curtain.cellH = cellH;
    curtain.cols = cols;
    curtain.rows = rows;
    preloaderCanvas.width = targetW;
    preloaderCanvas.height = targetH;
    var xs = new Int32Array(cols + 1);
    for (var i = 0; i <= cols; i++) {
      xs[i] = Math.round(i * targetW / cols);
    }
    curtain.xs = xs;
    var colWave = new Float32Array(cols);
    for (var cw = 0; cw < cols; cw++) {
      colWave[cw] = (seamWave1D(cw * 0.045, 10) - 0.5) * 2.2
        + (seamWave1D(cw * 0.12, 11) - 0.5) * 1.2
        + (seamWave1D(cw * 0.33, 12) - 0.5) * 0.6;
    }
    curtain.colWave = colWave;
    var total = cols * rows;
    var flipWithin = new Float32Array(total);
    var dustWithin = new Float32Array(total);
    var solid = new Uint8Array(total);
    var chArr = new Uint16Array(total);
    for (var r = 0; r < rows; r++) {
      var rowShift = Math.floor(seamHash(r, 0, 5) * SEAM_PHRASE.length);
      var rOff = r * cols;
      for (var c = 0; c < cols; c++) {
        var idx = rOff + c;
        var s = 0.86 * seamVNoise(0.09 * c, 0.8 * r, 3) + 0.14 * seamHash(c, r, 4);
        var o = 0.8 * seamVNoise(0.2 * c, r, 6) + 0.2 * seamHash(c, r, 7);
        var chIdx = (c + rowShift) % SEAM_PHRASE.length;
        var isSpace = SEAM_PHRASE[chIdx] === ' ';
        flipWithin[idx] = (1 - s) < 0.42 ? clamp(-1.2 * Math.log(Math.max(1 - s, 1e-6) / 0.42), 0, 2.2) : -1;
        dustWithin[idx] = (!isSpace && o < 0.62) ? clamp(-1.35 * Math.log(Math.max(o, 1e-6) / 0.62), 0, 2.9) : -1;
        solid[idx] = (!isSpace && seamHash(c, r, 8) < 0.82) ? 1 : 0;
        chArr[idx] = chIdx;
      }
    }
    curtain.flipWithin = flipWithin;
    curtain.dustWithin = dustWithin;
    curtain.solid = solid;
    curtain.char = chArr;
  }

  function freeCurtainCanvas() {
    if (preloaderCanvas) {
      preloaderCanvas.width = 0;
      preloaderCanvas.height = 0;
    }
  }

  function drawCurtainWipe(progress, mode) {
    if (!preloaderCtx || !preloaderCanvas) return;
    var ctx = preloaderCtx;
    var canvasW = preloaderCanvas.width;
    var canvasH = preloaderCanvas.height;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
    var u = clamp(progress, 0, 1);
    if (u <= 0) {
      if (mode === 'reveal') {
        ctx.fillStyle = '#232323';
        ctx.fillRect(0, 0, canvasW, canvasH);
      } else {
        ctx.clearRect(0, 0, canvasW, canvasH);
      }
      return;
    }
    if (u >= 1) {
      if (mode === 'reveal') {
        ctx.clearRect(0, 0, canvasW, canvasH);
      } else {
        ctx.fillStyle = '#232323';
        ctx.fillRect(0, 0, canvasW, canvasH);
      }
      return;
    }

    var ease = u * u * (3 - 2 * u);
    var rows = curtain.rows;
    var cols = curtain.cols;
    var cellH = curtain.cellH;
    var xs = curtain.xs;
    var baseHorizon = (rows + 4) + (-5 - (rows + 4)) * ease;
    var rStart = Math.max(0, Math.floor(baseHorizon - 5));
    var rEnd = Math.min(rows - 1, Math.ceil(baseHorizon + 5));
    var bandTopY = Math.max(0, rStart * cellH);
    var bandBotY = Math.min(canvasH, (rEnd + 1) * cellH);

    ctx.clearRect(0, 0, canvasW, canvasH);
    ctx.fillStyle = '#232323';
    if (mode === 'reveal') {
      if (bandTopY > 0) ctx.fillRect(0, 0, canvasW, bandTopY);
    } else if (bandBotY < canvasH) {
      ctx.fillRect(0, bandBotY, canvasW, canvasH - bandBotY);
    }

    if (rStart <= rEnd) {
      ctx.font = '500 ' + (11.2 * curtain.dpr).toFixed(2) + 'px ' + MONO_FONT;
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      var colWave = curtain.colWave;
      var flipWithin = curtain.flipWithin;
      var dustWithin = curtain.dustWithin;
      var solid = curtain.solid;
      var charArr = curtain.char;
      var isReveal = mode === 'reveal';

      for (var r = rStart; r <= rEnd; r++) {
        var y = r * cellH;
        var rowOff = r * cols;
        var ry = r + 0.5;
        for (var c = 0; c < cols; c++) {
          var idx = rowOff + c;
          var diff = ry - (baseHorizon + colWave[c]);
          var dist = diff < 0 ? -diff : diff;
          var x = xs[c];
          var wCell = xs[c + 1] - x;
          var flipped = dist < flipWithin[idx];
          var isSolidSide = isReveal ? (diff < 0) : (diff >= 0);
          if (isSolidSide) {
            if (flipped) {
              ctx.globalAlpha = 1;
              ctx.fillStyle = '#f1eee7';
              ctx.fillRect(x, y, wCell, cellH);
              if (solid[idx]) {
                ctx.fillStyle = '#232323';
                ctx.fillText(SEAM_PHRASE[charArr[idx]], x + wCell * 0.5, y + 0.56 * cellH);
              }
            } else {
              ctx.globalAlpha = 1;
              ctx.fillStyle = '#232323';
              ctx.fillRect(x, y, wCell, cellH);
              if (dist < dustWithin[idx]) {
                ctx.globalAlpha = 0.28 + 0.72 * clamp(1 - dist / dustWithin[idx], 0, 1);
                ctx.fillStyle = '#f1eee7';
                ctx.fillText(SEAM_PHRASE[charArr[idx]], x + wCell * 0.5, y + 0.56 * cellH);
              }
            }
          } else if (flipped) {
            ctx.globalAlpha = 1;
            ctx.fillStyle = '#232323';
            ctx.fillRect(x, y, wCell, cellH);
            if (solid[idx]) {
              ctx.fillStyle = '#f1eee7';
              ctx.fillText(SEAM_PHRASE[charArr[idx]], x + wCell * 0.5, y + 0.56 * cellH);
            }
          } else if (dist < dustWithin[idx]) {
            ctx.globalAlpha = 0.28 + 0.72 * clamp(1 - dist / dustWithin[idx], 0, 1);
            ctx.fillStyle = '#232323';
            ctx.fillText(SEAM_PHRASE[charArr[idx]], x + wCell * 0.5, y + 0.56 * cellH);
          }
        }
      }
      ctx.globalAlpha = 1;
    }
  }

  function finishPreloader() {
    if (!preloaderActive) return;
    preloaderActive = false;
    preloaderLifting = false;
    clearCurtainTimer();
    if (preloaderEl) {
      preloaderEl.classList.add('is-done');
      preloaderEl.classList.remove('is-lifting', 'is-transition', 'is-mark-hidden');
    }
    freeCurtainCanvas();
    measureLayout();
  }

  function finishTransition(runPendingMidpoint) {
    if (!transitionActive) return;
    var cb = (runPendingMidpoint && !transition.midpointDone) ? transition.onMidpoint : null;
    transitionActive = false;
    transition.onMidpoint = null;
    transition.midpointDone = false;
    transition.markShown = false;
    clearCurtainTimer();
    if (preloaderEl) {
      preloaderEl.classList.add('is-done');
      preloaderEl.classList.remove('is-lifting', 'is-transition', 'is-mark-hidden');
    }
    freeCurtainCanvas();
    if (cb) cb();
  }

  function renderPreloader(now) {
    if (!preloaderActive || !preloaderCtx || !preloaderCanvas) return;
    var elapsed = Math.max(0, now - curtain.start);
    if (elapsed >= 880) {
      finishPreloader();
      return;
    }
    if (!preloaderLifting && elapsed >= 400) {
      preloaderLifting = true;
      if (preloaderEl) preloaderEl.classList.add('is-lifting');
    }
    if (!curtain.rippled && elapsed >= 540) {
      curtain.rippled = true;
      spiral.ripples.push({ start: performance.now(), strength: 1.0 });
    }
    if (elapsed < 400) {
      drawCurtainWipe(0, 'reveal');
      return;
    }
    drawCurtainWipe((elapsed - 400) / 480, 'reveal');
  }

  function renderTransition(now) {
    if (!transitionActive || !preloaderCtx || !preloaderCanvas) return;
    var elapsed = Math.max(0, now - transition.start);
    if (elapsed >= 440) {
      finishTransition(true);
      return;
    }
    if (elapsed < 180) {
      if (!transition.markShown && elapsed >= 100) {
        transition.markShown = true;
        if (preloaderEl) preloaderEl.classList.remove('is-mark-hidden');
      }
      drawCurtainWipe(elapsed / 180, 'cover');
      return;
    }
    if (!transition.midpointDone) {
      transition.midpointDone = true;
      var cb = transition.onMidpoint;
      transition.onMidpoint = null;
      drawCurtainWipe(1, 'cover');
      if (cb) cb();
      if (preloaderEl) {
        preloaderEl.classList.add('is-lifting', 'is-mark-hidden');
      }
      return;
    }
    drawCurtainWipe((elapsed - 180) / 260, 'reveal');
  }

  function playCurtainTransition(onMidpoint) {
    var cb = typeof onMidpoint === 'function' ? onMidpoint : null;
    if (REDUCED || !preloaderEl || !preloaderCtx || !preloaderCanvas) {
      if (cb) cb();
      return;
    }
    clearCurtainTimer();
    preloaderActive = false;
    preloaderLifting = false;
    transitionActive = true;
    transition.start = performance.now();
    transition.markShown = false;
    transition.midpointDone = false;
    transition.onMidpoint = cb;
    preloaderEl.classList.remove('is-done', 'is-lifting');
    preloaderEl.classList.add('is-transition', 'is-mark-hidden');
    void preloaderEl.offsetHeight;
    resizeCurtainCanvas();
    drawCurtainWipe(0, 'cover');
    curtain.safetyTimer = setTimeout(function () {
      finishTransition(true);
    }, 750);
  }

  function initPreloader() {
    if (!preloaderEl) return;
    if (REDUCED || !preloaderCtx || !preloaderCanvas) {
      preloaderActive = false;
      preloaderLifting = false;
      transitionActive = false;
      preloaderEl.classList.add('is-done');
      freeCurtainCanvas();
      return;
    }
    preloaderEl.addEventListener('click', function () {
      if (preloaderActive) finishPreloader();
    });
    preloaderActive = true;
    preloaderLifting = false;
    curtain.start = performance.now();
    curtain.rippled = false;
    resizeCurtainCanvas();
    drawCurtainWipe(0, 'reveal');
    curtain.safetyTimer = setTimeout(finishPreloader, 1300);
  }

  initPreloader();

  var protoCanvas = document.getElementById('protocol-glyph-canvas');
  var protoCtx = protoCanvas ? protoCanvas.getContext('2d') : null;
  var proto = {
    w: 0,
    h: 0,
    dpr: 1,
    cols: 0,
    rows: 0,
    mouseX: -999,
    mouseY: -999,
    ripples: [],
    vocab: 'HERMESTCP8890RFC1918WLAN0UFW0X010X0210MIBZERO'
  };

  function resizeProto() {
    if (!protoCanvas) return;
    var rect = protoCanvas.getBoundingClientRect();
    var dpr = Math.min(window.devicePixelRatio || 1, 2);
    proto.w = Math.max(1, rect.width);
    proto.h = Math.max(1, rect.height);
    proto.dpr = dpr;
    protoCanvas.width = Math.round(proto.w * dpr);
    protoCanvas.height = Math.round(proto.h * dpr);
    proto.cols = Math.max(36, Math.round(proto.w / 11));
    proto.rows = Math.max(24, Math.round(proto.h / 16));
  }

  if (protoCanvas) {
    protoCanvas.addEventListener('pointermove', function (e) {
      var rect = protoCanvas.getBoundingClientRect();
      proto.mouseX = e.clientX - rect.left;
      proto.mouseY = e.clientY - rect.top;
    });
    protoCanvas.addEventListener('pointerleave', function () {
      proto.mouseX = -999;
      proto.mouseY = -999;
    });
    protoCanvas.addEventListener('click', function (e) {
      if (REDUCED) return;
      var rect = protoCanvas.getBoundingClientRect();
      proto.ripples.push({
        x: e.clientX - rect.left,
        y: e.clientY - rect.top,
        start: performance.now()
      });
    });
  }
  resizeProto();

  function renderProtocol(now) {
    if (!protoCtx) return;
    var top = layout.protocol.top - scrollState.current;
    if (top + layout.protocol.height < -100 || top > layout.vh + 100) return;

    var ctx = protoCtx;
    var w = proto.w;
    var h = proto.h;
    ctx.save();
    ctx.setTransform(proto.dpr, 0, 0, proto.dpr, 0, 0);
    ctx.fillStyle = '#191919';
    ctx.fillRect(0, 0, w, h);

    var t = REDUCED ? 1.2 : (now / 1000);
    var cw = w / proto.cols;
    var ch = h / proto.rows;
    var cx = w * 0.77;
    var cy = h * 0.50;
    var modelW = w * 0.52;
    var majorR = Math.min(modelW, h) * 0.34;
    var minorR = majorR * 0.44;
    var eraseR = (0.35 * proto.cols / 2) * cw * 0.45;
    proto.ripples = proto.ripples.filter(function (r) { return (now - r.start) < 1800; });
    var tick24 = Math.floor(now / (1000 / 24));

    ctx.font = '500 11px ' + MONO_FONT;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    for (var r = 0; r < proto.rows; r++) {
      var py = (r + 0.5) * ch;
      for (var c = 0; c < proto.cols; c++) {
        var px = (c + 0.5) * cw;
        var leftFade = smoothstep(w * 0.42, w * 0.56, px);
        if (leftFade <= 0.01) continue;
        var dx = px - cx;
        var dy = py - cy;
        var rotX = dx * Math.cos(t * 0.22) + dy * Math.sin(t * 0.22) * 0.35;
        var rotY = -dx * Math.sin(t * 0.16) * 0.32 + dy * Math.cos(t * 0.16);
        var dist = Math.hypot(rotX, rotY);
        var torus = 1 - Math.abs(dist - majorR) / minorR;
        var sphere = 1 - Math.hypot(dx * 0.9, dy) / (majorR * 1.12);
        var b = Math.max(torus, sphere * 0.65);
        if (b <= 0.04) continue;

        var md = Math.hypot(px - proto.mouseX, py - proto.mouseY);
        if (md < eraseR && hash01(c * 31 + r * 97) > (md / eraseR) * 0.92) continue;

        var inRipple = false;
        for (var ri = 0; ri < proto.ripples.length; ri++) {
          var rp = proto.ripples[ri];
          var age = (now - rp.start) / 1800;
          var rr = Math.hypot(px - rp.x, py - rp.y);
          if (Math.abs(rr - age * Math.max(w, h) * 0.65) < 34) {
            inRipple = true;
            break;
          }
        }

        var twinkle = REDUCED ? 0.9 : (0.72 + 0.28 * Math.sin(t * 0.18 * Math.PI * 2 + c * 0.31 + r * 0.57));
        var alpha = Math.pow(Math.max(0.01, b), 0.6) * twinkle * leftFade * (inRipple ? 0.95 : 0.58);
        var charIdx = inRipple
          ? Math.floor(hash01(c * 17 + r * 53 + tick24 * 11) * proto.vocab.length)
          : ((c + r * 3) % proto.vocab.length);
        ctx.fillStyle = inRipple
          ? 'rgba(255,145,0,' + clamp(alpha, 0, 0.95).toFixed(2) + ')'
          : 'rgba(241,238,231,' + clamp(alpha, 0, 0.85).toFixed(2) + ')';
        ctx.fillText(proto.vocab[charIdx], px, py);
      }
    }
    ctx.restore();
  }

  var REPO_DATA = {
    desktop: [
      {
        folder: '',
        path: 'README.md',
        meta: 'markdown · LF',
        code: [
          '# Hermes TCP',
          '',
          'Local Wi-Fi chat and 10 MiB binary file sharing on port 8890.',
          '',
          '## Listener',
          '- One Python TCP + WebSocket + HTTP socket bound to RFC 1918 IPv4',
          '- Frame header: 4-byte unsigned BE length + 1-byte type tag',
          '- Opcodes: 0x01 text, 0x02 file, 0x03 join/roster, 0x05 error',
          '- Memory caps: 250 messages per room, 32 MiB attachment buffer',
          '',
          '## Quick Start',
          'python3 desktop/hotspot.py'
        ]
      },
      {
        folder: 'desktop/',
        path: 'desktop/hotspot.py',
        meta: 'python · LF',
        code: [
          'import socket',
          'import struct',
          '',
          'PORT = 8890',
          'MAX_FILE_BYTES = 10 * 1024 * 1024',
          'OP_TEXT = 0x01',
          'OP_FILE = 0x02',
          'OP_ROSTER = 0x03',
          'OP_ERROR = 0x05',
          '',
          'def pack_frame(opcode, payload):',
          '    header = struct.pack("!IB", len(payload), opcode)',
          '    return header + payload'
        ]
      },
      {
        folder: 'desktop/',
        path: 'desktop/hotspot_firewall.py',
        meta: 'python · LF',
        code: [
          'def allow_subnet(subnet_cidr, port=8890):',
          '    return ["ufw", "allow", "from", subnet_cidr, "port", str(port), "proto", "tcp"]',
          '',
          'def cleanup_legacy_rule(ip="192.168.43.1", port=8890):',
          '    return ["ufw", "delete", "allow", "from", ip, "port", str(port), "proto", "tcp"]'
        ]
      },
      {
        folder: 'desktop/',
        path: 'desktop/gui.py',
        meta: 'python · LF',
        code: [
          'ROOM_MESSAGE_CAP = 250',
          'ATTACHMENT_POOL_CAP = 32 * 1024 * 1024',
          '',
          'def format_qr_payload(bind_ip, port=8890):',
          '    return "hermes://join/{}:{}".format(bind_ip, port)'
        ]
      },
      {
        folder: 'docs/',
        path: 'docs/room.html',
        meta: 'html · LF',
        code: [
          '<section id="room-shell">',
          '  <header data-port="8890">192.168.43.125</header>',
          '  <main id="message-feed"></main>',
          '  <form id="composer-form"></form>',
          '</section>'
        ]
      },
      {
        folder: 'docs/',
        path: 'docs/chat.js',
        meta: 'javascript · LF',
        code: [
          'const wsUrl = (host) => "ws://" + host + ":8890/socket";',
          '',
          'function encodeText(target, body) {',
          '  return new TextEncoder().encode(target + ";" + body);',
          '}',
          '',
          'function checkLimit(bytes) {',
          '  return bytes <= 10485760;',
          '}'
        ]
      }
    ],
    mobile: [
      {
        folder: 'mobile/lib/',
        path: 'mobile/lib/main.dart',
        meta: 'dart · LF',
        code: [
          'const int hermesPort = 8890;',
          'const int maxAttachmentBytes = 10 * 1024 * 1024;',
          '',
          'Uri parseJoinQr(String raw) {',
          '  return Uri.parse(raw.trim());',
          '}',
          '',
          'String roomLabel(String ip) {',
          '  return ip + ":" + hermesPort.toString();',
          '}'
        ]
      },
      {
        folder: 'mobile/lib/',
        path: 'mobile/lib/protocol.dart',
        meta: 'dart · LF',
        code: [
          'class HermesFrame {',
          '  final int opcode;',
          '  final List<int> payload;',
          '  HermesFrame(this.opcode, this.payload);',
          '}'
        ]
      }
    ]
  };

  var activeRepoTab = 'desktop';
  var activeFilePath = 'README.md';
  var collapsedFolders = {};

  function escapeHtml(s) {
    return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function highlightLine(line) {
    if (/^\s*#/.test(line)) return '<span class="tok-comment">' + escapeHtml(line) + '</span>';
    var tokenRe = /("(?:\\.|[^"\\])*"|\b(?:import|def|return|const|function|class|final|if)\b|\b(?:8890|250|0x01|0x02|0x03|0x05|10485760|10|32|1024)\b)/g;
    var out = '';
    var last = 0;
    var m;
    while ((m = tokenRe.exec(line)) !== null) {
      if (m.index > last) out += escapeHtml(line.slice(last, m.index));
      var tok = m[0];
      if (tok[0] === '"') out += '<span class="tok-string">' + escapeHtml(tok) + '</span>';
      else if (/^(import|def|return|const|function|class|final|if)$/.test(tok)) out += '<span class="tok-keyword">' + tok + '</span>';
      else out += '<span class="tok-number">' + tok + '</span>';
      last = tokenRe.lastIndex;
    }
    if (last < line.length) out += escapeHtml(line.slice(last));
    return out;
  }

  function renderRepoTree() {
    var tree = document.getElementById('repo-file-tree');
    if (!tree) return;
    var files = REPO_DATA[activeRepoTab];
    var folders = [];
    files.forEach(function (f) {
      if (f.folder && folders.indexOf(f.folder) === -1) folders.push(f.folder);
    });
    var html = '';
    files.filter(function (f) { return !f.folder; }).forEach(function (f) {
      var act = f.path === activeFilePath;
      html += '<button type="button" data-open-file="' + f.path + '" class="ca-tree-item' + (act ? ' is-active' : '') + '"><span>' + f.path + '</span></button>';
    });
    folders.forEach(function (folder) {
      var closed = !!collapsedFolders[folder];
      html += '<button type="button" data-toggle-folder="' + folder + '" class="ca-tree-folder"><span>' + (closed ? '+' : '-') + '</span><span>' + folder + '</span></button>';
      if (!closed) {
        files.filter(function (f) { return f.folder === folder; }).forEach(function (f) {
          var act = f.path === activeFilePath;
          var name = f.path.replace(folder, '');
          html += '<button type="button" data-open-file="' + f.path + '" class="ca-tree-item ca-tree-item-nested' + (act ? ' is-active' : '') + '"><span>' + name + '</span></button>';
        });
      }
    });
    tree.innerHTML = html;
    tree.querySelectorAll('[data-open-file]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        activeFilePath = btn.getAttribute('data-open-file');
        renderRepoTree();
        renderRepoCode();
      });
    });
    tree.querySelectorAll('[data-toggle-folder]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var fd = btn.getAttribute('data-toggle-folder');
        collapsedFolders[fd] = !collapsedFolders[fd];
        renderRepoTree();
      });
    });
  }

  function renderRepoCode() {
    var files = REPO_DATA[activeRepoTab];
    var file = files.find(function (f) { return f.path === activeFilePath; }) || files[0];
    activeFilePath = file.path;
    document.getElementById('repo-active-file').textContent = file.path.toUpperCase();
    document.getElementById('repo-file-meta').textContent = file.meta;
    var codeWrap = document.getElementById('repo-code-lines');
    var mmBars = document.getElementById('repo-minimap-bars');
    codeWrap.innerHTML = '';
    mmBars.innerHTML = '';
    file.code.forEach(function (line, i) {
      var row = document.createElement('div');
      row.className = 'ca-code-line';
      var ln = document.createElement('span');
      ln.className = 'ca-code-ln';
      ln.textContent = String(i + 1);
      var txt = document.createElement('span');
      txt.className = 'ca-code-text';
      txt.innerHTML = highlightLine(line) || ' ';
      row.appendChild(ln);
      row.appendChild(txt);
      codeWrap.appendChild(row);

      var bar = document.createElement('div');
      bar.style.height = '2px';
      bar.style.width = clamp(Math.round((line.trim().length / 64) * 100), 8, 96) + '%';
      bar.style.background = line.trim() ? 'rgba(241,238,231,0.28)' : 'rgba(241,238,231,0.05)';
      mmBars.appendChild(bar);
    });
    syncCodeLens();
  }

  var repoCodeEl = document.getElementById('repo-code-lines');
  var repoMmEl = document.getElementById('repo-minimap');
  var repoLensEl = document.getElementById('repo-minimap-lens');
  function syncCodeLens() {
    if (!repoCodeEl || !repoMmEl || !repoLensEl) return;
    var ratio = repoCodeEl.scrollHeight > repoCodeEl.clientHeight
      ? repoCodeEl.scrollTop / (repoCodeEl.scrollHeight - repoCodeEl.clientHeight)
      : 0;
    var maxTop = Math.max(0, repoMmEl.clientHeight - repoLensEl.offsetHeight - 4);
    repoLensEl.style.transform = 'translate3d(0,' + (ratio * maxTop).toFixed(1) + 'px,0)';
  }
  if (repoCodeEl) repoCodeEl.addEventListener('scroll', syncCodeLens);

  var lensDragging = false;
  function scrubMinimap(clientY) {
    if (!repoMmEl || !repoCodeEl || !repoLensEl) return;
    var rect = repoMmEl.getBoundingClientRect();
    var rel = clamp((clientY - rect.top - repoLensEl.offsetHeight * 0.5) / Math.max(1, rect.height - repoLensEl.offsetHeight), 0, 1);
    repoCodeEl.scrollTop = rel * Math.max(0, repoCodeEl.scrollHeight - repoCodeEl.clientHeight);
    syncCodeLens();
  }
  if (repoMmEl) {
    repoMmEl.addEventListener('pointerdown', function (e) {
      lensDragging = true;
      repoMmEl.setPointerCapture(e.pointerId);
      scrubMinimap(e.clientY);
    });
    repoMmEl.addEventListener('pointermove', function (e) {
      if (lensDragging) scrubMinimap(e.clientY);
    });
    repoMmEl.addEventListener('pointerup', function () { lensDragging = false; });
  }

  function syncRepoTabs() {
    document.querySelectorAll('.repo-tab').forEach(function (t) {
      t.classList.toggle('is-active', t.getAttribute('data-repo-tab') === activeRepoTab);
    });
  }

  document.querySelectorAll('.repo-tab').forEach(function (tab) {
    tab.addEventListener('click', function () {
      activeRepoTab = tab.getAttribute('data-repo-tab');
      syncRepoTabs();
      activeFilePath = REPO_DATA[activeRepoTab][0].path;
      renderRepoTree();
      renderRepoCode();
    });
  });

  var repoTerm = document.getElementById('repo-terminal');
  var termOut = document.getElementById('term-output');
  var termForm = document.getElementById('term-form');
  var termInput = document.getElementById('term-input');

  function appendTerm(text, cls) {
    var row = document.createElement('div');
    row.className = 'ca-term-line' + (cls ? ' ' + cls : '');
    row.textContent = text;
    termOut.appendChild(row);
    termOut.scrollTop = termOut.scrollHeight;
  }

  function renderGitGraph() {
    var glyphs = '·░▒▓█';
    appendTerm('26-week commit activity (main · 261 commits):', 'ca-term-line-cmd');
    for (var r = 0; r < 5; r++) {
      var line = '';
      for (var w = 0; w < 26; w++) {
        var idx = Math.floor(hash01(r * 41 + w * 19 + 3) * glyphs.length);
        line += glyphs[idx];
      }
      appendTerm('  ' + line, 'ca-term-line-accent');
    }
  }

  if (termForm) {
    termForm.addEventListener('submit', function (e) {
      e.preventDefault();
      var raw = (termInput.value || '').trim();
      termInput.value = '';
      if (!raw) return;
      appendTerm('~/hermes-tcp > ' + raw, 'ca-term-line-cmd');
      var cmd = raw.toLowerCase();
      if (cmd === 'help') {
        appendTerm('commands: help, ls, tree, cat <file>, git, plop, start-host, ufw status, clear');
      } else if (cmd === 'ls') {
        appendTerm('README.md  desktop/  docs/  mobile/  tests/');
      } else if (cmd === 'tree') {
        appendTerm('desktop/{hotspot.py,hotspot_firewall.py,gui.py} docs/{room.html,chat.js} mobile/lib/{main.dart,protocol.dart}');
      } else if (cmd.indexOf('cat ') === 0) {
        var path = raw.slice(4).trim();
        var all = REPO_DATA.desktop.concat(REPO_DATA.mobile);
        var hit = all.find(function (f) { return f.path === path; });
        if (hit) hit.code.slice(0, 6).forEach(function (ln) { appendTerm(ln, 'ca-term-line-dim'); });
        else appendTerm('file not found: ' + path, 'ca-term-line-accent');
      } else if (cmd === 'git') {
        renderGitGraph();
      } else if (cmd === 'plop') {
        appendTerm('scaffolded frame handler: opcode 0x06 -> desktop/handlers/custom.py');
      } else if (cmd === 'start-host') {
        appendTerm('binding 192.168.43.125:8890 (wlan0) ... ready');
      } else if (cmd === 'ufw status') {
        appendTerm('8890/tcp  ALLOW  192.168.43.0/24  (Hermes subnet scope)');
      } else if (cmd === 'clear') {
        termOut.innerHTML = '';
      } else {
        appendTerm('unknown command: ' + raw + ' (try help)', 'ca-term-line-dim');
      }
    });
  }

  document.getElementById('repo-term-toggle').addEventListener('click', function () {
    repoTerm.classList.toggle('is-open');
    scheduleMeasureLayout();
  });

  var searchModal = document.getElementById('repo-search-modal');
  var searchInput = document.getElementById('repo-search-input');
  var searchResults = document.getElementById('repo-search-results');

  function openSearch() {
    searchModal.classList.add('is-open');
    searchInput.value = '';
    renderSearch('');
    setTimeout(function () { searchInput.focus(); }, 20);
  }
  function closeSearch() {
    searchModal.classList.remove('is-open');
  }
  function renderSearch(q) {
    var ql = q.toLowerCase();
    var all = REPO_DATA.desktop.map(function (f) { return { tab: 'desktop', path: f.path }; })
      .concat(REPO_DATA.mobile.map(function (f) { return { tab: 'mobile', path: f.path }; }));
    var matches = all.filter(function (item) { return item.path.toLowerCase().indexOf(ql) !== -1; });
    searchResults.innerHTML = matches.length
      ? matches.map(function (item) {
          return '<button type="button" data-pick-tab="' + item.tab + '" data-pick-path="' + item.path + '" class="ca-search-item"><span>' + item.path + '</span><span class="ca-search-item-tab">' + item.tab + '</span></button>';
        }).join('')
      : '<div class="ca-search-empty">No matching files.</div>';
    searchResults.querySelectorAll('[data-pick-path]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        activeRepoTab = btn.getAttribute('data-pick-tab');
        activeFilePath = btn.getAttribute('data-pick-path');
        syncRepoTabs();
        renderRepoTree();
        renderRepoCode();
        closeSearch();
      });
    });
  }
  searchInput.addEventListener('input', function () { renderSearch(searchInput.value); });
  document.getElementById('repo-search-toggle').addEventListener('click', openSearch);
  searchModal.addEventListener('click', function (e) { if (e.target === searchModal) closeSearch(); });

  renderRepoTree();
  renderRepoCode();

  var repoScaleWrap = document.getElementById('repo-scale-wrap');
  var repoSection = document.getElementById('the-repo');
  function updateRepoScale() {
    if (!repoScaleWrap || !repoSection) return;
    if (REDUCED) {
      repoScaleWrap.style.transform = 'scale(1)';
      document.documentElement.removeAttribute('data-chrome');
      return;
    }
    var top = layout.repo.top - scrollState.current;
    var height = layout.repo.height;
    var vh = layout.vh;
    var baseScale = 0.878;
    var entryP = clamp((vh - top) / (vh * 0.85), 0, 1);
    var exitP = clamp((-top) / Math.max(1, height - vh * 0.35), 0, 1);
    var blend = smoothstep(0.35, 1, entryP) * (1 - smoothstep(0, 0.65, exitP));
    var scale = baseScale + (1 - baseScale) * blend;
    repoScaleWrap.style.transform = 'scale(' + scale.toFixed(4) + ')';
    if (scale >= 0.985) {
      document.documentElement.setAttribute('data-chrome', 'hidden');
    } else {
      document.documentElement.removeAttribute('data-chrome');
    }
  }

  var ASCII_RAMP = '.:-=+*#%@';
  document.querySelectorAll('canvas[data-ascii-card]').forEach(function (canvas, idx) {
    var ctx = canvas.getContext('2d');
    var w = canvas.width;
    var h = canvas.height;
    ctx.fillStyle = '#191919';
    ctx.fillRect(0, 0, w, h);
    var cols = 60;
    var rows = 20;
    var cw = w / cols;
    var ch = h / rows;
    ctx.font = '500 10px ' + MONO_FONT;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    for (var r = 0; r < rows; r++) {
      for (var c = 0; c < cols; c++) {
        var n = 0;
        if (idx === 0) n = (c > 34 && r > 3 && r < 16) ? 0.82 : ((r === 3 || r === 16) ? 0.45 : fbm3(c * 2.2, r * 2.5) * 4.5);
        else if (idx === 1) n = c < 18 ? 0.72 : ((r > 6 && r < 13 && c > 24 && c < 52) ? 0.58 : fbm3(c * 3, r * 2) * 3.8);
        else if (idx === 2) n = (r > 5 && r < 14 && c > 4 && c < 33) ? 0.76 : ((c > 37 && c < 55 && r > 4 && r < 15) ? 0.52 : fbm3(c * 2.4, r * 3.1) * 4);
        else n = (c > 12 && c < 26 && r > 2 && r < 18) ? 0.86 : ((c > 30 && c < 50 && r > 6 && r < 14) ? 0.48 : fbm3(c * 2.7, r * 2.2) * 3.6);
        n = clamp(n, 0, 1);
        var alpha = 0.12 + 0.88 * Math.pow(n, 0.85);
        var charIdx = Math.floor(n * (ASCII_RAMP.length - 1));
        ctx.fillStyle = 'rgba(241,238,231,' + alpha.toFixed(2) + ')';
        ctx.fillText(ASCII_RAMP[charIdx], (c + 0.5) * cw, (r + 0.5) * ch);
      }
    }
  });

  var cursorMeta = document.getElementById('surface-cursor-meta');
  var metaYearRoll = document.getElementById('meta-year-roll');
  var metaTransportRoll = document.getElementById('meta-transport-roll');
  var metaFileRoll = document.getElementById('meta-file-roll');
  var metaState = { active: false, tx: -999, ty: -999, x: -999, y: -999 };

  function pushRoll(el, text, marquee) {
    var next = document.createElement('span');
    var runMarquee = marquee && !REDUCED;
    next.className = runMarquee ? 'ca-marquee-track ca-marquee-run' : 'ca-marquee-block';
    next.textContent = runMarquee ? (text + '     ' + text + '     ') : text;
    el.appendChild(next);
    while (el.children.length > 2) el.removeChild(el.firstChild);
    var idx = el.children.length - 1;
    el.style.transition = 'none';
    el.style.transform = 'translate3d(0,0,0)';
    void el.offsetHeight;
    el.style.transition = REDUCED ? 'none' : 'transform 320ms cubic-bezier(0.23,1,0.32,1)';
    el.style.transform = 'translate3d(0,' + (-idx * 1.25) + 'em,0)';
  }

  document.querySelectorAll('.ca-surface-card').forEach(function (card) {
    card.addEventListener('pointerenter', function (e) {
      metaState.active = true;
      metaState.tx = e.clientX;
      metaState.ty = e.clientY;
      if (metaState.x < -500) { metaState.x = e.clientX; metaState.y = e.clientY; }
      pushRoll(metaYearRoll, card.getAttribute('data-year'), false);
      pushRoll(metaTransportRoll, card.getAttribute('data-transport'), true);
      pushRoll(metaFileRoll, card.getAttribute('data-file'), true);
      cursorMeta.classList.add('is-visible');
    });
    card.addEventListener('pointermove', function (e) {
      metaState.tx = e.clientX;
      metaState.ty = e.clientY;
    });
    card.addEventListener('pointerleave', function () {
      metaState.active = false;
      cursorMeta.classList.remove('is-visible');
    });
  });

  var FIELD_NOTES = [
    { author: 'nina.k', role: 'Lab Network Session', quote: 'Started hotspot.py on Ubuntu, scanned the QR from Android, and moved a 2.4 MiB pcap before the campus portal finished loading.' },
    { author: 'rohan.m', role: 'Workshop Host', quote: 'Zero accounts meant eight laptops joined 192.168.43.125:8890 from the browser in under thirty seconds.' },
    { author: 'sara.p', role: 'Android Testing', quote: 'The 10 MiB limit throws an explicit 0x05 error instead of silently dropping frames when someone tries to send a huge dump.' }
  ];
  var noteIdx = 0;
  var noteTimer = null;

  function drawNoteAvatar(seed) {
    var av = document.getElementById('note-avatar-canvas');
    if (!av) return;
    var ctx = av.getContext('2d');
    ctx.fillStyle = '#232323';
    ctx.fillRect(0, 0, 68, 68);
    for (var y = 0; y < 8; y++) {
      for (var x = 0; x < 4; x++) {
        if (hash01(seed * 71 + y * 13 + x * 29) > 0.48) {
          ctx.fillStyle = (x === 1 && y === 3) ? '#ff9100' : '#f1eee7';
          ctx.fillRect(x * 8 + 2, y * 8 + 2, 7, 7);
          ctx.fillRect((7 - x) * 8 + 2, y * 8 + 2, 7, 7);
        }
      }
    }
  }

  function showNote(i) {
    noteIdx = (i + FIELD_NOTES.length) % FIELD_NOTES.length;
    var item = FIELD_NOTES[noteIdx];
    document.getElementById('note-counter').textContent = '0' + (noteIdx + 1) + ' / 03';
    document.getElementById('note-author').textContent = item.author;
    document.getElementById('note-role').textContent = item.role;
    drawNoteAvatar(noteIdx + 1);
    var qEl = document.getElementById('note-quote');
    if (noteTimer) clearInterval(noteTimer);
    if (REDUCED) {
      qEl.textContent = item.quote;
      return;
    }
    var pos = 0;
    qEl.textContent = '';
    noteTimer = setInterval(function () {
      pos += 2;
      qEl.textContent = item.quote.slice(0, pos);
      if (pos >= item.quote.length) clearInterval(noteTimer);
    }, 18);
  }
  document.getElementById('note-prev').addEventListener('click', function () { showNote(noteIdx - 1); });
  document.getElementById('note-next').addEventListener('click', function () { showNote(noteIdx + 1); });
  showNote(0);

  var EDITIONS = {
    linux: {
      eyebrow: 'Linux desktop host · Port',
      digits: '8890',
      unit: 'Single TCP + WebSocket listener',
      foot: 'Ready: python3 desktop/hotspot.py',
      url: 'https://github.com/Cigarfeine/HERMES_TCP/releases/latest/download/Hermes-linux-x86_64.tar.gz',
      aria: 'Download Hermes for Linux',
      showCmd: false,
      features: [
        '01  Host launcher with RFC 1918 IPv4 bind',
        '02  Scoped UFW allow + legacy 192.168.43.1 cleanup',
        '03  Built-in QR generator for instant phone join',
        '04  250-message RAM ring and 32 MiB file pool',
        '05  Zero cloud SDKs, containers, or daemons'
      ]
    },
    android: {
      eyebrow: 'Android 7+ client · Max MiB',
      digits: '0010',
      unit: 'Binary 0x02 attachment ceiling',
      foot: 'Scan laptop QR from mobile/lib/main.dart build',
      url: 'https://github.com/Cigarfeine/HERMES_TCP/releases/latest/download/Hermes.apk',
      aria: 'Download Hermes Android APK',
      showCmd: false,
      features: [
        '01  Native QR scanner locks onto host:8890',
        '02  Paper, Charcoal, and AMOLED theme presets',
        '03  Slide-over peer drawer with unread counts',
        '04  Tap-to-save files straight to Downloads',
        '05  Explicit 0x05 warning on oversized uploads'
      ]
    },
    source: {
      eyebrow: 'Full source repo · Relay hops',
      digits: '0000',
      unit: 'Python 3 + static HTML/JS + Dart',
      foot: 'Copy and run python3 desktop/hotspot.py locally',
      url: 'https://github.com/Cigarfeine/HERMES_TCP',
      aria: 'Open Hermes TCP source repository on GitHub',
      showCmd: true,
      features: [
        '01  Inspect every socket frame in desktop/hotspot.py',
        '02  Zero telemetry, analytics, or external requests',
        '03  Static browser room in docs/room.html',
        '04  Clean unit tests for framing and limits',
        '05  MIT-style local lab friendliness'
      ]
    }
  };

  var currentEdition = 'linux';
  var ticketOdo = document.getElementById('ticket-odometer');
  var digitStrips = [];
  function buildTicketOdometer() {
    ticketOdo.innerHTML = '';
    digitStrips = [];
    for (var i = 0; i < 4; i++) {
      var win = document.createElement('span');
      win.className = 'ca-digit-window';
      var strip = document.createElement('span');
      strip.className = 'ca-digit-strip';
      for (var loop = 0; loop < 2; loop++) {
        for (var d = 0; d <= 9; d++) {
          var s = document.createElement('span');
          s.textContent = String(d);
          strip.appendChild(s);
        }
      }
      win.appendChild(strip);
      ticketOdo.appendChild(win);
      digitStrips.push(strip);
    }
  }
  buildTicketOdometer();

  function spinTicketDigits(str, spinFull) {
    var shouldSpin = spinFull && !REDUCED;
    for (var i = 0; i < 4; i++) {
      var targetDigit = parseInt(str[i] || '0', 10);
      var strip = digitStrips[i];
      var slot = (shouldSpin ? 10 : 0) + targetDigit;
      if (shouldSpin) {
        strip.style.transition = 'none';
        strip.style.transform = 'translate3d(0,0,0)';
        void strip.offsetHeight;
        strip.style.transition = 'transform 1200ms cubic-bezier(0.23,1,0.32,1) ' + (i * 55) + 'ms';
      } else {
        strip.style.transition = 'none';
      }
      strip.style.transform = 'translate3d(0,' + (-slot * 0.96) + 'em,0)';
    }
  }

  var editionSlider = document.getElementById('edition-slider');
  var editionFeatures = document.getElementById('edition-features');
  var editionCta = document.getElementById('edition-cta');

  function positionEditionSlider(key) {
    var switchEl = document.getElementById('edition-switch');
    if (!switchEl || !editionSlider) return;
    var swRect = switchEl.getBoundingClientRect();
    switchEl.querySelectorAll('.edition-tab').forEach(function (btn) {
      var active = btn.getAttribute('data-edition') === key;
      btn.setAttribute('aria-selected', active ? 'true' : 'false');
      btn.classList.toggle('is-active', active);
      if (active) {
        var br = btn.getBoundingClientRect();
        editionSlider.style.width = br.width + 'px';
        editionSlider.style.transform = 'translate3d(' + (br.left - swRect.left - 3) + 'px,0,0)';
      }
    });
  }

  function selectEdition(key, animate) {
    currentEdition = key;
    var ed = EDITIONS[key];
    document.getElementById('edition-eyebrow').textContent = ed.eyebrow;
    document.getElementById('edition-unit').textContent = ed.unit;
    document.getElementById('edition-foot').textContent = ed.foot;
    if (editionCta) {
      editionCta.setAttribute('href', ed.url);
      editionCta.setAttribute('aria-label', ed.aria);
    }
    var cmdBox = document.getElementById('source-cmd-box');
    cmdBox.classList.toggle('is-visible', !!ed.showCmd);

    var useAnim = animate && !REDUCED;
    if (useAnim) {
      editionFeatures.style.opacity = '0';
      editionFeatures.style.transform = 'translateY(10px)';
    }
    setTimeout(function () {
      editionFeatures.innerHTML = ed.features.map(function (ln) {
        return '<div class="ca-feature-row">' + ln + '</div>';
      }).join('');
      editionFeatures.style.opacity = '1';
      editionFeatures.style.transform = 'translateY(0)';
    }, useAnim ? 120 : 0);

    spinTicketDigits(ed.digits, animate);
    positionEditionSlider(key);
  }

  document.querySelectorAll('.edition-tab').forEach(function (btn) {
    btn.addEventListener('click', function () {
      selectEdition(btn.getAttribute('data-edition'), true);
    });
  });
  document.getElementById('copy-cmd-btn').addEventListener('click', function () {
    if (navigator.clipboard) navigator.clipboard.writeText('python3 desktop/hotspot.py');
    var b = document.getElementById('copy-cmd-btn');
    b.textContent = 'Copied';
    setTimeout(function () { b.textContent = 'Copy'; }, 1200);
  });
  setTimeout(function () { selectEdition('linux', false); }, 50);

  var FAQ_ITEMS = [
    { q: 'Q.001 / Is Hermes TCP encrypted?', a: 'No. Hermes TCP is designed strictly for trusted private Wi-Fi networks and lab hotspots. Traffic is unencrypted TCP and WebSocket, and display names are unauthenticated.' },
    { q: 'Q.002 / What is the maximum file size?', a: 'Each binary 0x02 attachment is capped at 10 MiB. Oversized files return an explicit 0x05 error frame instead of stalling the shared socket.' },
    { q: 'Q.003 / Does anything touch the internet?', a: 'No. All traffic stays between RFC 1918 devices on your active Wi-Fi interface over port 8890.' },
    { q: 'Q.004 / Why does the launcher edit UFW rules?', a: 'It opens TCP 8890 only for your active Wi-Fi subnet and offers one-click cleanup for legacy 192.168.43.1 rules.' },
    { q: 'Q.005 / Where are messages stored?', a: 'Inside an in-memory 250-message buffer per room. Closing the Linux host clears the room completely.' },
    { q: 'Q.006 / Can phones join without installing an APK?', a: 'Yes. Open http://<host-ip>:8890/ in any modern mobile or desktop browser on the same Wi-Fi.' }
  ];
  var faqList = document.getElementById('faq-list');
  faqList.innerHTML = FAQ_ITEMS.map(function (item, i) {
    return '<div class="ca-faq-item" data-open="' + (i === 0 ? 'true' : 'false') + '">'
      + '<button type="button" class="ca-faq-btn">'
      + '<span>' + item.q + '</span>'
      + '<span class="ca-faq-plus" aria-hidden="true">'
      + '<svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true"><path d="M6 1.5V10.5M1.5 6H10.5" stroke="currentColor" stroke-width="1.35"></path></svg>'
      + '</span></button>'
      + '<div class="ca-faq-panel"><div><p class="ca-faq-answer">' + item.a + '</p></div></div>'
      + '</div>';
  }).join('');
  faqList.querySelectorAll('.ca-faq-item > button').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var row = btn.parentElement;
      var next = row.getAttribute('data-open') !== 'true';
      row.setAttribute('data-open', next ? 'true' : 'false');
      measureLayout();
      setTimeout(measureLayout, 360);
    });
  });

  var manifestoPhrase = 'HERMES TCP PORT 8890 RFC 1918 WLAN0 UFW SCOPED 0X01 TEXT 0X02 FILE 10 MIB ZERO CLOUD ';
  var manifestoText = manifestoPhrase.repeat(48);
  document.getElementById('surfaces-manifesto').textContent = manifestoText;
  document.getElementById('faq-manifesto').textContent = manifestoText;

  var footerTrack = document.getElementById('footer-resurface');
  var footerCanvas = document.getElementById('footer-resurface-canvas');
  var footerSeam = footerCanvas ? createSeamState(footerCanvas, 'dark-to-paper', '#232323') : null;
  function resizeFooterCanvas() {
    if (!footerSeam || !footerTrack) return;
    resizeSeamState(footerSeam);
    if (!footerSeam.overlayCanvas) {
      footerSeam.overlayCanvas = document.createElement('canvas');
      footerSeam.overlayCtx = footerSeam.overlayCanvas.getContext('2d');
    }
    footerSeam.overlayCanvas.width = footerCanvas.width;
    footerSeam.overlayCanvas.height = footerCanvas.height;
    footerSeam.dirty = true;
  }
  resizeFooterCanvas();

  function rebuildFooterOverlay() {
    var octx = footerSeam.overlayCtx;
    if (!octx) return;
    var ov = footerSeam.overlayCanvas;
    octx.setTransform(1, 0, 0, 1, 0, 0);
    octx.globalAlpha = 1;
    octx.clearRect(0, 0, ov.width, ov.height);
    var cellH = footerSeam.cellH;
    var xs = footerSeam.xs;
    var dpr = footerSeam.dpr;
    octx.font = '500 ' + (10.36 * dpr).toFixed(2) + 'px ' + MONO_FONT;
    octx.textAlign = 'center';
    octx.textBaseline = 'middle';

    for (var row = 0; row < footerSeam.rows; row++) {
      var y = row * cellH;
      var rowOff = row * footerSeam.cols;
      for (var col = 0; col < footerSeam.cols; col++) {
        var code = seamCellCode(footerSeam, true, col, row, footerSeam.horizon[col]);
        if (code === 0) continue;
        var x = xs[col];
        var cw = xs[col + 1] - x;
        var bg = code & 3;
        octx.globalAlpha = 1;
        octx.fillStyle = bg === 1 ? '#f1eee7' : '#232323';
        octx.fillRect(x, y, cw, cellH);
        var gm = (code >> 2) & 3;
        if (gm !== 0) {
          var lvl = (code >> 4) & 7;
          octx.globalAlpha = gm === 1 ? 1 : (gm === 2 ? (0.28 + (lvl / 4) * 0.72) : 0.045);
          octx.fillStyle = (code & 128) ? '#f1eee7' : '#232323';
          octx.fillText(SEAM_PHRASE[footerSeam.char[rowOff + col]], x + cw / 2, y + 0.58 * cellH);
        }
      }
    }
    octx.globalAlpha = 1;
    footerSeam.dirty = false;
  }

  function renderFooterResurface(now) {
    if (!footerSeam || !footerSeam.ctx || !footerTrack) return;
    var top = layout.footerResurface.top - scrollState.current;
    var h = layout.footerResurface.height;
    var vh = layout.vh;
    if (top + h < -40 || top > vh + 40) return;
    var p = clamp((vh - top) / (vh + h), 0, 1);
    footerSeam.lastP = p;
    var nextStep = REDUCED ? 0 : seamStep(p, footerSeam.rows);
    if (nextStep !== footerSeam.step) {
      footerSeam.step = nextStep;
      for (var hc = 0; hc < footerSeam.cols; hc++) {
        footerSeam.horizon[hc] = seamHorizon(footerSeam, hc);
      }
      footerSeam.dirty = true;
    }
    if (footerSeam.dirty) {
      rebuildFooterOverlay();
    }

    var w = Math.max(1, footerSeam.cssW);
    var rh = Math.max(1, h);
    var dpr = footerSeam.dpr;
    var ctx = footerSeam.ctx;

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
    ctx.fillStyle = '#232323';
    ctx.fillRect(0, 0, footerCanvas.width, footerCanvas.height);

    ctx.save();
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var cx = w * 0.5;
    var cy = -rh * 0.06;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    var ph = 'HERMES TCP · ';
    for (var i = 0; i < 18; i++) {
      var r = 68 + i * 42;
      var fs = 13 + i * 0.75;
      ctx.font = '500 ' + fs.toFixed(1) + 'px ' + MONO_FONT;
      var angBase = (REDUCED ? 0 : (now * 0.00018 * (i % 2 === 0 ? 1 : -1))) + i * 0.35;
      var charStepPx = fs * 0.74;
      var repeats = Math.max(1, Math.round((2 * Math.PI * r) / (ph.length * charStepPx)));
      var count = repeats * ph.length;
      for (var g = 0; g < count; g++) {
        var theta = angBase + (g / count) * Math.PI * 2;
        var gx = cx + Math.cos(theta) * r;
        var gy = cy + Math.sin(theta) * r;
        if (gy < -20 || gy > rh + 72) continue;
        var ch = ph[g % ph.length];
        if (ch === ' ') continue;
        ctx.save();
        ctx.translate(gx, gy);
        ctx.rotate(theta + Math.PI * 0.5);
        ctx.fillStyle = 'rgba(241,238,231,0.82)';
        if (ch === '·') {
          ctx.beginPath();
          ctx.arc(0, 0, 1.5, 0, Math.PI * 2);
          ctx.fill();
        } else {
          ctx.fillText(ch, 0, 0);
        }
        ctx.restore();
      }
    }
    ctx.restore();

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    var fadeH = Math.max(1, Math.round(rh * 0.24 * dpr));
    var topFade = ctx.createLinearGradient(0, 0, 0, fadeH);
    topFade.addColorStop(0, 'rgba(35,35,35,1)');
    topFade.addColorStop(0.06, 'rgba(35,35,35,1)');
    topFade.addColorStop(1, 'rgba(35,35,35,0)');
    ctx.globalAlpha = 1;
    ctx.fillStyle = topFade;
    ctx.fillRect(0, 0, footerCanvas.width, fadeH);

    if (footerSeam.overlayCanvas) {
      ctx.drawImage(footerSeam.overlayCanvas, 0, 0);
    }
  }

  var mmWrap = document.getElementById('minimap-wrap');
  var mmWhite = document.getElementById('minimap-white');
  var mmOrange = document.getElementById('minimap-orange');
  var mmViewport = document.getElementById('minimap-viewport');
  var mmClick = document.getElementById('minimap-click');

  function drawMinimapInto(canvas, color) {
    if (!canvas) return;
    var ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, 96, 54);
    var docH = Math.max(1, document.documentElement.scrollHeight);
    var docW = Math.max(1, window.innerWidth);
    ctx.fillStyle = color;
    document.querySelectorAll('main section, footer').forEach(function (sec) {
      var sr = sec.getBoundingClientRect();
      var sy = ((sr.top + window.scrollY) / docH) * 54;
      var sh = Math.max(1.5, (sr.height / docH) * 54);
      ctx.globalAlpha = sec.id === 'top' ? 0.35 : 0.22;
      ctx.fillRect(2, sy, 92, sh - 0.5);
    });
    ctx.globalAlpha = 0.85;
    document.querySelectorAll('main h1, main h2, main article, .ticket-notches').forEach(function (el) {
      var r = el.getBoundingClientRect();
      var x = clamp((r.left / docW) * 96, 2, 92);
      var y = clamp(((r.top + window.scrollY) / docH) * 54, 1, 52);
      var w = clamp((r.width / docW) * 96, 4, 92 - x);
      var h = clamp((r.height / docH) * 54, 1.2, 10);
      ctx.fillRect(x, y, w, h);
    });
    ctx.globalAlpha = 1;
  }

  if (mmClick) {
    mmClick.addEventListener('click', function (e) {
      var rect = mmClick.getBoundingClientRect();
      var p = clamp((e.clientY - rect.top) / rect.height, 0, 1);
      var dest = p * getMaxScroll();
      if (Math.abs(dest - scrollState.current) > 120) {
        playCurtainTransition(function () {
          jumpToScroll(dest);
        });
      } else {
        smoothScrollTo(dest, { duration: 0.45 });
      }
    });
  }
  setTimeout(function () {
    drawMinimapInto(mmWhite, '#ffffff');
    drawMinimapInto(mmOrange, '#ff9100');
  }, 150);

  var readmeBackdrop = document.getElementById('readme-backdrop');
  var readmeWrap = document.getElementById('readme-wrap');
  var learnMoreBtn = document.getElementById('learn-more-btn');
  var readmeClose = document.getElementById('readme-close');

  function openReadme() {
    readmeBackdrop.classList.add('is-open');
    readmeWrap.classList.add('is-open');
    scheduleMeasureLayout();
  }
  function closeReadme() {
    readmeBackdrop.classList.remove('is-open');
    readmeWrap.classList.remove('is-open');
    scheduleMeasureLayout();
  }
  learnMoreBtn.addEventListener('click', function () {
    playCurtainTransition(openReadme);
  });
  readmeClose.addEventListener('click', closeReadme);
  readmeBackdrop.addEventListener('click', closeReadme);

  document.querySelectorAll('.toc-btn').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var id = btn.getAttribute('data-toc');
      var el = document.getElementById(id);
      if (el) el.scrollIntoView({ behavior: REDUCED ? 'auto' : 'smooth', block: 'start' });
    });
  });

  var toastEl = document.getElementById('quick-toast');
  var toastDismissed = false;
  document.getElementById('toast-dismiss').addEventListener('click', function () {
    toastDismissed = true;
    toastEl.classList.add('is-hidden');
  });

  window.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      if (preloaderActive) {
        finishPreloader();
        return;
      }
      if (transitionActive) {
        finishTransition(true);
        return;
      }
      closeReadme();
      closeSearch();
      if (!toastDismissed && toastEl) {
        toastDismissed = true;
        toastEl.classList.add('is-hidden');
      }
      return;
    }
    if (preloaderActive && !preloaderLifting) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp' || e.key === 'PageDown' || e.key === 'PageUp' || e.key === ' ' || e.key === 'Home' || e.key === 'End') {
        e.preventDefault();
      }
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      openSearch();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'j') {
      e.preventDefault();
      repoTerm.classList.toggle('is-open');
      scheduleMeasureLayout();
      return;
    }
    if (REDUCED || e.ctrlKey || e.metaKey || e.altKey) return;
    if (isEditableTarget(e.target)) return;
    if (readmeWrap.classList.contains('is-open') || searchModal.classList.contains('is-open')) return;

    var key = e.key;
    var step = 0;
    var dest = null;
    if (key === 'ArrowDown') {
      step = 72;
    } else if (key === 'ArrowUp') {
      step = -72;
    } else if (key === 'PageDown') {
      step = Math.round(layout.vh * 0.85);
    } else if (key === 'PageUp') {
      step = -Math.round(layout.vh * 0.85);
    } else if (key === ' ') {
      var targetTag = e.target && e.target.tagName;
      if (targetTag === 'BUTTON' || targetTag === 'A' || targetTag === 'SUMMARY') return;
      if (e.target && e.target.getAttribute && e.target.getAttribute('role') === 'tab') return;
      step = (e.shiftKey ? -1 : 1) * Math.round(layout.vh * 0.85);
    } else if (key === 'Home') {
      dest = 0;
    } else if (key === 'End') {
      dest = layout.maxScroll;
    } else {
      return;
    }
    e.preventDefault();
    nudgeScrollTarget(dest !== null ? dest : (scrollState.target + step));
  });

  if (REDUCED) {
    document.querySelectorAll('[data-reveal]').forEach(function (el) { el.classList.add('is-in'); });
  } else {
    var revealObserver = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) entry.target.classList.add('is-in');
      });
    }, { threshold: 0.12 });
    document.querySelectorAll('[data-reveal]').forEach(function (el) { revealObserver.observe(el); });
  }

  var hiwSection = document.getElementById('how-it-works');
  var protocolSection = document.getElementById('protocol');
  var surfacesSection = document.getElementById('surfaces');
  var downloadsSection = document.getElementById('downloads');
  var faqSection = document.getElementById('faq');
  var trackedSectionEls = [hiwSection, protocolSection, repoSection, surfacesSection, downloadsSection, faqSection].filter(Boolean);

  function measureBox(el, sy) {
    if (!el) return { top: 0, height: 0, bottom: 0 };
    var r = el.getBoundingClientRect();
    var top = r.top + sy;
    return { top: top, height: r.height, bottom: top + r.height };
  }

  var measurePending = false;
  function measureLayout() {
    var sy = window.scrollY || 0;
    var vh = window.innerHeight || 1;
    var vw = window.innerWidth || 1;
    var docH = Math.max(1, document.documentElement.scrollHeight);
    layout.vh = vh;
    layout.vw = vw;
    layout.docH = docH;
    layout.maxScroll = Math.max(0, docH - vh);

    layout.hero = measureBox(heroTrack, sy);
    layout.hero.travel = Math.max(1, layout.hero.height - vh);
    layout.hiw = measureBox(hiwSection, sy);
    layout.estimate = measureBox(estimateBox, sy);
    layout.protocol = measureBox(protocolSection, sy);
    layout.repo = measureBox(repoSection, sy);
    layout.surfaces = measureBox(surfacesSection, sy);
    layout.downloads = measureBox(downloadsSection, sy);
    layout.faq = measureBox(faqSection, sy);
    layout.footerResurface = measureBox(footerTrack, sy);

    layout.tracked = trackedSectionEls.map(function (el) {
      var b = measureBox(el, sy);
      return { id: el.id, top: b.top, bottom: b.bottom };
    });

    for (var i = 0; i < seamStates.length; i++) {
      var st = seamStates[i];
      var sb = measureBox(st.canvas, sy);
      st.top = sb.top;
      st.height = sb.height;
    }

    if (scrollState.target > layout.maxScroll) scrollState.target = layout.maxScroll;
    if (scrollState.current > layout.maxScroll) scrollState.current = layout.maxScroll;
    forceChromeUpdate = true;
  }

  function scheduleMeasureLayout() {
    if (measurePending) return;
    measurePending = true;
    requestAnimationFrame(function () {
      measurePending = false;
      measureLayout();
    });
  }

  if (typeof ResizeObserver === 'function') {
    var bodyResizeObserver = new ResizeObserver(function () {
      scheduleMeasureLayout();
    });
    bodyResizeObserver.observe(document.body);
  }
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(function () {
      measureLayout();
      forceNavSlider = true;
    });
  }
  measureLayout();

  function updateChromeState() {
    var vh = layout.vh;
    var docH = layout.docH;
    var sy = scrollState.current;

    var activeId = null;
    for (var i = 0; i < layout.tracked.length; i++) {
      var sec = layout.tracked[i];
      var sTop = sec.top - sy;
      var sBot = sec.bottom - sy;
      if (sTop < vh * 0.42 && sBot > vh * 0.18) {
        activeId = sec.id;
        break;
      }
    }
    if (activeId !== lastActiveId || forceNavSlider) {
      lastActiveId = activeId;
      forceNavSlider = false;
      var activeLink = null;
      navLinks.forEach(function (lnk) {
        var isAct = lnk.getAttribute('data-section') === activeId;
        lnk.classList.toggle('is-active', isAct);
        if (isAct) activeLink = lnk;
      });
      moveNavSlider(activeLink);
    }

    if (mmWrap && mmViewport) {
      mmWrap.style.opacity = sy > 24 ? '1' : '0';
      var vpH = Math.max(6, (vh / docH) * 54);
      var vpY = (sy / docH) * 54;
      mmViewport.style.height = vpH.toFixed(1) + 'px';
      mmViewport.style.transform = 'translate3d(0,' + vpY.toFixed(1) + 'px,0)';
    }

    if (toastEl && !toastDismissed) {
      var inHiwForm = (layout.hiw.top - sy) < vh && (layout.hiw.bottom - sy) > 0;
      var inProto = (layout.protocol.top - sy) < vh * 0.9 && (layout.protocol.bottom - sy) > vh * 0.1;
      var inRepo = (layout.repo.top - sy) < vh * 0.9 && (layout.repo.bottom - sy) > vh * 0.1;
      var inSurf = (layout.surfaces.top - sy) < vh * 0.85 && (layout.surfaces.bottom - sy) > vh * 0.2;
      var inDl = (layout.downloads.top - sy) < vh * 0.85 && (layout.downloads.bottom - sy) > vh * 0.15;
      var inFaq = (layout.faq.top - sy) < vh * 0.95 && (layout.faq.bottom - sy) > vh * 0.2;
      var nearFooter = (docH - (sy + vh)) < vh * 0.95;
      var showToast = sy > vh * 2.15 && !inHiwForm && !inProto && !inRepo && !inSurf && !inDl && !inFaq && !nearFooter;
      toastEl.classList.toggle('is-hidden', !showToast);
    }
  }

  function onResize() {
    resizeHeroCanvas();
    resizeSeams();
    resizeProto();
    resizeFooterCanvas();
    if (preloaderActive || transitionActive) resizeCurtainCanvas();
    measureLayout();
    forceNavSlider = true;
    positionEditionSlider(currentEdition);
    drawMinimapInto(mmWhite, '#ffffff');
    drawMinimapInto(mmOrange, '#ff9100');
  }
  window.addEventListener('resize', onResize);

  function renderFrame(now) {
    var sy = scrollState.current;
    renderHero(now);
    var vh = layout.vh;
    for (var i = 0; i < seamStates.length; i++) {
      var st = seamStates[i];
      var sTop = st.top - sy;
      if (sTop + st.height > -60 && sTop < vh + 60) drawSeam(st);
    }
    renderProtocol(now);
    renderFooterResurface(now);
    if (forceChromeUpdate || Math.abs(sy - lastChromeY) > 0.05) {
      lastChromeY = sy;
      forceChromeUpdate = false;
      updateEstimatePrintout();
      updateRepoScale();
      updateChromeState();
    }
  }

  if (REDUCED) {
    renderFrame(performance.now());
    window.addEventListener('scroll', function () {
      scrollState.current = window.scrollY;
      scrollState.target = window.scrollY;
      forceChromeUpdate = true;
      renderFrame(performance.now());
    }, { passive: true });
    return;
  }

  function tick(now) {
    var dt = lastTick === 0 ? (1 / 60) : clamp((now - lastTick) / 1000, 0.001, 0.05);
    lastTick = now;

    if (scrollState.animating) {
      var elapsed = now - scrollState.animStart;
      var t = clamp(elapsed / scrollState.animDuration, 0, 1);
      var eased = easeOutExpo(t);
      scrollState.current = scrollState.animFrom + (scrollState.animTo - scrollState.animFrom) * eased;
      applyScroll(scrollState.current);
      if (t >= 1) {
        scrollState.animating = false;
        scrollState.wasGliding = false;
        scrollState.current = scrollState.animTo;
        scrollState.target = scrollState.animTo;
        applyScroll(scrollState.current);
      }
    } else {
      var diff = scrollState.target - scrollState.current;
      if (Math.abs(diff) > 0.05) {
        var alpha = 1 - Math.exp(-7.2 * dt);
        scrollState.current += diff * alpha;
        applyScroll(scrollState.current);
      } else if (diff !== 0) {
        scrollState.current = scrollState.target;
        scrollState.wasGliding = false;
        applyScroll(scrollState.current);
      } else if (scrollState.wasGliding && (now - scrollState.lastAppliedAt) >= 120) {
        scrollState.wasGliding = false;
      }
    }

    if (metaState.active) {
      var metaAlpha = 1 - Math.exp(-12 * dt);
      metaState.x += (metaState.tx - metaState.x) * metaAlpha;
      metaState.y += (metaState.ty - metaState.y) * metaAlpha;
      var mx = metaState.x + 20;
      var my = metaState.y + 20;
      if (mx + 344 > layout.vw) mx = metaState.x - 360;
      if (my + 132 > layout.vh) my = metaState.y - 132;
      cursorMeta.style.transform = 'translate3d(' + clamp(mx, 8, layout.vw - 348) + 'px,' + clamp(my, 8, layout.vh - 132) + 'px,0) scale(1)';
    }

    renderFrame(now);
    if (preloaderActive) renderPreloader(now);
    else if (transitionActive) renderTransition(now);
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
})();
