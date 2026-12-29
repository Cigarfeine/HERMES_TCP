'use strict';

const el = id => document.getElementById(id);
const enc = new TextEncoder();
const dec = new TextDecoder('utf-8', { fatal: true });
const limit = 10 * 1024 * 1024;
const poolLimit = 32 * 1024 * 1024;
const maxMessages = 250;
const historyByRoom = new Map();
const unseen = new Map();

let socket;
let me = '';
let roomToken = '';
let active = 'ALL';
let users = [];
let stored = 0;
let joined = false;
let manualLeave = false;
let reconnecting = false;
let retryTimer = null;
let retryDelay = 1000;
let currentMode = 'paper';
let toastTimer = null;

const hostLabel = location.host || 'Local Wi-Fi';
const hostOnly = location.hostname || hostLabel;
const portOnly = location.port || '8890';

el('address').textContent = 'Laptop · ' + hostLabel;
el('ticket-host').textContent = hostOnly;
el('ticket-port').textContent = portOnly;
el('lobby-eyebrow').textContent = 'Local room · Port ' + portOnly;
el('sidebar-host').textContent = hostLabel;
el('canvas-host-label').textContent = 'Hermes TCP · ' + hostOnly;
el('canvas-status-label').textContent = 'Port ' + portOnly;

const params = new URLSearchParams(location.search);
const urlToken = (params.get('t') || '').trim();
if (urlToken) {
  el('token').value = urlToken.toUpperCase();
  history.replaceState(null, '', '/');
}

fetch('/update/info', { cache: 'no-store' })
  .then(r => (r.ok ? r.json() : null))
  .then(info => {
    if (info && info.versionName) {
      el('apk-link-text').textContent = 'Download Android app (v' + info.versionName + ')';
      el('apk-wrap').hidden = false;
    }
  })
  .catch(() => {});

const GLYPHS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
const ASCII_RAMP = ' .:-=+*#%@';
const reducedMotion = Boolean(
  window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches
);

function murmur3Glyph(index, step, code) {
  let h = (Math.imul(0x466f45d, index) ^ Math.imul(0x127409f, step) ^ Math.imul(0x4f9ffb7, code)) >>> 0;
  h ^= h >>> 16;
  h = Math.imul(h, 0x85ebca6b) >>> 0;
  h ^= h >>> 13;
  h = Math.imul(h, 0xc2b2ae35) >>> 0;
  h ^= h >>> 16;
  return GLYPHS[h % GLYPHS.length];
}

function initOdometer() {
  document.querySelectorAll('[data-odometer]').forEach(node => {
    if (node.dataset.odoReady === '1') return;
    node.dataset.odoReady = '1';
    const raw = node.textContent || '';
    node.textContent = '';
    for (let i = 0; i < raw.length; i++) {
      const ch = raw[i];
      if (ch === ' ') {
        const sp = document.createElement('span');
        sp.textContent = '\u00A0';
        node.appendChild(sp);
        continue;
      }
      const cell = document.createElement('span');
      cell.className = 'odo-cell';
      const col = document.createElement('span');
      col.className = 'odo-col';
      col.setAttribute('data-i', String(Math.min(i, 12)));
      const code = ch.charCodeAt(0);
      const seq = [ch];
      for (let step = 1; step <= 4; step++) {
        seq.push(murmur3Glyph(i + 1, step, code));
      }
      seq.push(ch);
      for (let s = 0; s < seq.length; s++) {
        const g = document.createElement('span');
        g.textContent = seq[s];
        col.appendChild(g);
      }
      cell.appendChild(col);
      node.appendChild(cell);
    }
  });
}

function setMode(mode) {
  if (mode !== 'paper' && mode !== 'charcoal' && mode !== 'oled') mode = 'paper';
  currentMode = mode;
  document.body.setAttribute('data-mode', mode);
  document.querySelectorAll('.mode-btn').forEach(btn => {
    btn.setAttribute('aria-pressed', String(btn.dataset.modeBtn === mode));
  });
  try {
    localStorage.setItem('hermes-theme', mode);
  } catch {}
}

let savedMode = 'paper';
try {
  const storedMode = localStorage.getItem('hermes-theme');
  if (storedMode === 'paper' || storedMode === 'charcoal' || storedMode === 'oled') {
    savedMode = storedMode;
  }
} catch {}
setMode(savedMode);

document.querySelectorAll('.mode-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    setMode(btn.dataset.modeBtn);
  });
});

function buildAsciiGrid(seed, progress) {
  const cols = Math.max(48, Math.min(120, Math.floor(window.innerWidth / 9)));
  const rows = Math.max(24, Math.min(54, Math.floor(window.innerHeight / 15)));
  const cx = cols / 2;
  const cy = rows / 2;
  const lines = [];
  for (let r = 0; r < rows; r++) {
    let row = '';
    for (let c = 0; c < cols; c++) {
      const dx = (c - cx) / cx;
      const dy = (r - cy) / cy;
      const dist = Math.sqrt(dx * dx + dy * dy);
      const wave = Math.sin(dist * 7.5 - seed * 2.4 + Math.atan2(dy, dx) * 2.0);
      const mask = 1 - Math.abs(progress - 0.5) * 0.6;
      const norm = Math.max(0, Math.min(0.999, (wave * 0.5 + 0.5) * mask));
      row += ASCII_RAMP[Math.floor(norm * ASCII_RAMP.length)];
    }
    lines.push(row);
  }
  return lines.join('\n');
}

function flashCurtain(cb) {
  if (reducedMotion) {
    if (cb) cb();
    return;
  }
  const curtain = el('ascii-curtain');
  const grid = el('ascii-curtain-grid');
  let tick = 0;
  let swapped = false;
  grid.textContent = buildAsciiGrid(0, 0.1);
  curtain.classList.add('is-active');
  const shimmer = setInterval(() => {
    tick += 1;
    const prog = Math.min(1, tick / 6);
    grid.textContent = buildAsciiGrid(tick * 0.9, prog);
    if (!swapped && tick >= 3) {
      swapped = true;
      if (cb) cb();
    }
    if (tick >= 6) {
      clearInterval(shimmer);
      curtain.classList.remove('is-active');
    }
  }, 44);
}

function showToast(text, isErr) {
  const t = el('room-toast');
  const txt = el('room-toast-text');
  txt.textContent = text;
  t.setAttribute('data-kind', isErr ? 'err' : 'info');
  t.classList.add('is-open');
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    t.classList.remove('is-open');
  }, 2600);
}

function triggerShake(node) {
  if (!node || reducedMotion) return;
  node.classList.remove('shake-err');
  void node.offsetWidth;
  node.classList.add('shake-err');
}

function makeSvgFile() {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  svg.setAttribute('width', '16');
  svg.setAttribute('height', '16');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('fill', 'none');
  svg.setAttribute('stroke', 'currentColor');
  svg.setAttribute('stroke-width', '2');
  svg.setAttribute('stroke-linecap', 'round');
  svg.setAttribute('stroke-linejoin', 'round');
  svg.setAttribute('class', 'file-card-icon');
  svg.setAttribute('aria-hidden', 'true');
  const p1 = document.createElementNS(ns, 'path');
  p1.setAttribute('d', 'M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z');
  const p2 = document.createElementNS(ns, 'path');
  p2.setAttribute('d', 'M14 2v6h6');
  svg.appendChild(p1);
  svg.appendChild(p2);
  return svg;
}

function formatBytes(n) {
  if (n >= 1024 * 1024) return (n / (1024 * 1024)).toFixed(1) + ' MiB';
  if (n >= 1024) return Math.round(n / 1024) + ' KiB';
  return n.toLocaleString() + ' B';
}

const statusLine = text => {
  el('status').textContent = text;
};

const ready = () => socket?.readyState === WebSocket.OPEN;

function openSidebar() {
  el('room-sidebar').classList.add('is-open');
  el('mobile-drawer-backdrop').hidden = false;
}

function closeSidebar() {
  el('room-sidebar').classList.remove('is-open');
  el('mobile-drawer-backdrop').hidden = true;
}

function updateActiveIndicator() {
  const container = el('peer-nav-container');
  const indicator = el('peer-active-indicator');
  if (!container || !indicator) return;
  let activeEl = null;
  container.querySelectorAll('[data-thread-id]').forEach(btn => {
    if (btn.getAttribute('data-thread-id') === active) activeEl = btn;
  });
  if (!activeEl || activeEl.offsetParent === null) {
    indicator.style.opacity = '0';
    return;
  }
  const cRect = container.getBoundingClientRect();
  const aRect = activeEl.getBoundingClientRect();
  indicator.style.transform = 'translateY(' + Math.round(aRect.top - cRect.top + 6) + 'px)';
  indicator.style.height = Math.max(16, Math.round(aRect.height - 12)) + 'px';
  indicator.style.opacity = '1';
}

function peerListNames() {
  return [...new Set([...users, ...historyByRoom.keys(), active])].filter(
    name => name !== 'ALL' && name !== me
  );
}

function renderSidebarPeers() {
  const inp = el('peer-search');
  const rawQ = inp.value.trim();
  const q = rawQ.toLowerCase();
  el('clear-search-btn').hidden = rawQ.length === 0;

  const grpMatches = !q || 'group chat'.indexOf(q) !== -1;
  el('channel-section').hidden = !grpMatches;
  const grpBtn = el('group-thread-btn');
  const grpAct = active === 'ALL';
  grpBtn.classList.toggle('is-active', grpAct);
  el('group-unread-dot').hidden = !((unseen.get('ALL') || 0) > 0 && !grpAct);

  const onEl = el('online-list');
  const offEl = el('offline-list');
  const onRows = [];
  const offRows = [];

  for (const name of peerListNames()) {
    if (q && name.toLowerCase().indexOf(q) === -1) continue;
    const isOnline = users.includes(name);
    const isAct = active === name;
    const count = unseen.get(name) || 0;

    const btn = document.createElement('button');
    btn.type = 'button';
    btn.setAttribute('data-thread-id', name);
    btn.className = 'peer-row font-ca-mono' + (isAct ? ' is-active' : '');

    const label = document.createElement('span');
    label.className = 'truncate';
    label.textContent = name;
    btn.appendChild(label);

    if (count > 0 && !isAct) {
      const dot = document.createElement('span');
      dot.className = 'peer-unread-dot';
      dot.setAttribute('aria-hidden', 'true');
      btn.appendChild(dot);
    } else if (!isOnline) {
      const off = document.createElement('span');
      off.className = 'peer-off-label';
      off.textContent = 'off';
      btn.appendChild(off);
    }

    btn.addEventListener('click', () => {
      switchThread(name);
    });

    if (isOnline) onRows.push(btn);
    else offRows.push(btn);
  }

  onEl.replaceChildren(...onRows);
  offEl.replaceChildren(...offRows);
  el('online-section').hidden = onRows.length === 0;
  el('offline-section').hidden = offRows.length === 0;

  const emptyEl = el('peer-empty-state');
  const totalMatches = (grpMatches ? 1 : 0) + onRows.length + offRows.length;
  emptyEl.hidden = totalMatches > 0;
  if (totalMatches === 0) {
    el('peer-empty-query').textContent = '"' + rawQ + '"';
  }

  requestAnimationFrame(updateActiveIndicator);
}

function switchThread(next) {
  active = next;
  unseen.delete(active);
  el('message').value = '';
  roster();
  render();
  closeSidebar();
}

function roster() {
  const options = [new Option('Group chat', 'ALL')];
  for (const name of peerListNames()) {
    options.push(new Option(name + (users.includes(name) ? '' : ' · offline'), name));
  }
  for (const o of options) {
    if (unseen.get(o.value)) o.text += ' (' + unseen.get(o.value) + ')';
  }
  el('target').replaceChildren(...options);
  el('target').value = active;

  el('online').textContent = reconnecting ? 'Reconnecting...' : users.length + ' online';
  el('me-label').textContent = me;
  el('me-sep').hidden = !me;

  el('active-thread-title').textContent = active === 'ALL' ? 'Group chat' : active;
  el('message').placeholder =
    active === 'ALL' ? 'Message Group chat' : 'Message ' + active;

  const allowed =
    ready() && !reconnecting && (active === 'ALL' ? users.length > 1 : users.includes(active));
  el('message').disabled = el('choose').disabled = el('send').disabled = !allowed;

  if (reconnecting) {
    statusLine('Connection lost. Reconnecting...');
  } else {
    statusLine(
      allowed
        ? ''
        : active === 'ALL'
          ? 'Waiting for someone else to join'
          : 'This person is offline'
    );
  }

  renderSidebarPeers();
}

function entry(m, animate) {
  const isMine = m.who === me;
  const wrap = document.createElement('article');
  wrap.className = 'msg-wrap' + (isMine ? ' is-mine' : '') + (animate ? ' msg-enter' : '');

  const meta = document.createElement('p');
  meta.className = 'msg-meta surface-muted font-ca-mono';
  meta.textContent = isMine ? m.time : m.who + ' · ' + m.time;
  wrap.appendChild(meta);

  const bubble = document.createElement('div');
  bubble.className = 'msg-bubble ' + (isMine ? 'bubble-mine' : 'surface-card');

  if (m.url) {
    const link = document.createElement('a');
    link.className = 'file-card font-ca-mono ' + (isMine ? 'file-card-mine' : 'file-card-peer');
    link.download = m.text;
    link.href = m.url;

    const left = document.createElement('span');
    left.className = 'file-card-left';
    left.appendChild(makeSvgFile());
    const fn = document.createElement('span');
    fn.className = 'truncate';
    fn.textContent = m.text;
    left.appendChild(fn);

    const action = document.createElement('span');
    action.className = 'file-card-action';
    action.textContent = m.size ? formatBytes(m.size) : 'Save';

    link.appendChild(left);
    link.appendChild(action);
    bubble.appendChild(link);
  } else {
    bubble.textContent = m.text;
  }

  wrap.appendChild(bubble);
  return wrap;
}

function render(animateLast) {
  const view = el('thread');
  const list = historyByRoom.get(active) || [];
  if (list.length === 0) {
    const empty = document.createElement('p');
    empty.className = 'feed-empty font-ca-mono';
    empty.textContent =
      active === 'ALL'
        ? 'No messages in Group chat yet.'
        : 'No messages with ' + active + ' yet.';
    view.replaceChildren(empty);
    return;
  }
  const nodes = list.map((m, idx) => entry(m, Boolean(animateLast && idx === list.length - 1)));
  view.replaceChildren(...nodes);
  view.scrollTop = view.scrollHeight;
}

function add(who, room, text, data) {
  const list = historyByRoom.get(room) || [];
  const item = {
    who,
    text,
    time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  };
  if (data) {
    if (stored + data.length > poolLimit) {
      statusLine('File memory full. Save your files and rejoin.');
      showToast('File memory full (32 MiB cap)', true);
      return;
    }
    item.size = data.length;
    item.url = URL.createObjectURL(new Blob([data], { type: 'application/octet-stream' }));
    stored += item.size;
  }
  list.push(item);
  if (list.length > maxMessages) {
    const old = list.shift();
    if (old.url) {
      stored -= old.size;
      URL.revokeObjectURL(old.url);
    }
  }
  historyByRoom.set(room, list);
  if (room === active) {
    render(true);
  } else {
    unseen.set(room, (unseen.get(room) || 0) + 1);
    roster();
  }
}

function incoming(frame) {
  const bytes = new Uint8Array(frame);
  const kind = bytes[0];
  if (kind === 7) {
    if (ready()) socket.send(Uint8Array.of(8));
    return;
  }
  if (kind === 8) return;
  if (kind === 3) {
    const firstJoin = el('room').hidden;
    joined = true;
    reconnecting = false;
    retryDelay = 1000;
    if (retryTimer) {
      clearTimeout(retryTimer);
      retryTimer = null;
    }
    users = dec.decode(bytes.subarray(1)).split(';').slice(1);
    const enterRoom = () => {
      el('lobby').hidden = true;
      el('room').hidden = false;
      roster();
      render(false);
    };
    if (firstJoin) flashCurtain(enterRoom);
    else enterRoom();
    return;
  }
  if (kind === 5) {
    const reason = dec.decode(bytes.subarray(1));
    if (el('room').hidden || reconnecting) {
      joined = false;
      reconnecting = false;
      if (retryTimer) {
        clearTimeout(retryTimer);
        retryTimer = null;
      }
      el('room').hidden = true;
      el('lobby').hidden = false;
      el('error').textContent = reason;
      triggerShake(el('name'));
      sizeLobbyCanvas();
    } else {
      statusLine(reason);
      showToast(reason, true);
    }
    return;
  }
  const i = bytes.indexOf(59, 1);
  const j = bytes.indexOf(59, i + 1);
  if (i < 2 || j <= i) throw Error();
  const who = dec.decode(bytes.subarray(1, i));
  const dest = dec.decode(bytes.subarray(i + 1, j));
  const room = dest === 'ALL' ? 'ALL' : who;
  if (kind === 1) {
    add(who, room, dec.decode(bytes.subarray(j + 1)));
  } else if (kind === 2) {
    const k = bytes.indexOf(58, j + 1);
    if (k <= j || bytes[k + 1] !== 58) throw Error();
    add(who, room, dec.decode(bytes.subarray(j + 1, k)), bytes.subarray(k + 2));
  }
}

function openSocket() {
  socket = new WebSocket('ws://' + location.host + '/socket');
  socket.binaryType = 'arraybuffer';
  socket.onopen = () => {
    const joinText = roomToken ? me + ';' + roomToken : me;
    socket.send(new Blob([Uint8Array.of(3), joinText]));
  };
  socket.onmessage = e => {
    try {
      incoming(e.data);
    } catch {
      statusLine('Invalid message received.');
    }
  };
  socket.onclose = () => {
    el('join').disabled = false;
    if (manualLeave) return;
    if (el('room').hidden) {
      el('error').textContent ||= 'Could not connect. Check the laptop server.';
    } else if (joined) {
      reconnecting = true;
      el('choose').disabled = el('send').disabled = el('message').disabled = true;
      el('online').textContent = 'Reconnecting...';
      statusLine('Connection lost. Reconnecting...');
      if (retryTimer) clearTimeout(retryTimer);
      retryTimer = setTimeout(() => {
        retryTimer = null;
        if (!manualLeave && joined) openSocket();
      }, retryDelay);
      retryDelay = Math.min(retryDelay * 2, 10000);
    } else {
      statusLine('Disconnected. Save your files, then leave and rejoin.');
      el('choose').disabled = el('send').disabled = el('message').disabled = true;
    }
  };
}

el('login').addEventListener('submit', e => {
  e.preventDefault();
  if (!location.host.endsWith(':8890')) {
    el('error').textContent = 'Open the room at the address shown on the laptop.';
    triggerShake(el('name'));
    return;
  }
  me = el('name').value.trim();
  roomToken = el('token').value.trim().toUpperCase();
  if (!me || me === 'ALL' || me.includes(';') || enc.encode(me).length > 64) {
    el('error').textContent = 'Choose a short name without semicolons.';
    triggerShake(el('name'));
    el('name').focus();
    return;
  }
  if (roomToken && !/^[A-Za-z0-9_-]{1,32}$/.test(roomToken)) {
    el('error').textContent = 'Room code can contain only letters, digits, - and _.';
    triggerShake(el('token'));
    el('token').focus();
    return;
  }
  manualLeave = false;
  joined = false;
  reconnecting = false;
  retryDelay = 1000;
  if (retryTimer) {
    clearTimeout(retryTimer);
    retryTimer = null;
  }
  el('error').textContent = '';
  el('join').disabled = true;
  openSocket();
});

el('target').addEventListener('change', () => {
  switchThread(el('target').value);
});

el('group-thread-btn').addEventListener('click', () => {
  switchThread('ALL');
});

el('peer-search').addEventListener('input', renderSidebarPeers);

function clearSearch() {
  el('peer-search').value = '';
  renderSidebarPeers();
  el('peer-search').focus();
}

el('clear-search-btn').addEventListener('click', clearSearch);
el('empty-clear-filter-btn').addEventListener('click', clearSearch);

el('open-sidebar-btn').addEventListener('click', openSidebar);
el('close-sidebar-btn').addEventListener('click', closeSidebar);
el('mobile-drawer-backdrop').addEventListener('click', closeSidebar);

el('composer').addEventListener('submit', e => {
  e.preventDefault();
  const text = el('message').value.trim();
  if (!text || !ready()) return;
  socket.send(new Blob([Uint8Array.of(1), active + ';' + text]));
  add(me, active, text);
  el('message').value = '';
  el('message').focus();
});

el('choose').addEventListener('click', () => el('file').click());

el('file').addEventListener('change', () => {
  const f = el('file').files[0];
  el('file').value = '';
  if (!f || !ready()) return;
  if (f.size > limit || enc.encode(f.name).length > 240 || /[\\/:\p{C}]/u.test(f.name)) {
    statusLine('Choose a file up to 10 MiB with a short, simple name.');
    showToast('File exceeds 10 MiB or has an invalid name', true);
    return;
  }
  socket.send(new Blob([Uint8Array.of(2), active + ';' + f.name + '::', f]));
  add(me, active, 'Sent file · ' + f.name);
});

el('leave').addEventListener('click', () => {
  manualLeave = true;
  if (retryTimer) {
    clearTimeout(retryTimer);
    retryTimer = null;
  }
  socket?.close();
  location.reload();
});

document.addEventListener('keydown', e => {
  if (e.key === 'Escape' && el('room-sidebar').classList.contains('is-open')) {
    closeSidebar();
  }
});

window.addEventListener('pagehide', () => {
  manualLeave = true;
  if (retryTimer) {
    clearTimeout(retryTimer);
    retryTimer = null;
  }
  socket?.close();
});

const lobbyPane = el('lobby-canvas-pane');
const lobbyCanvas = el('lobby-ascii-canvas');
const lobbyCtx = lobbyCanvas.getContext('2d');
const tooltipEl = el('spiral-tooltip');
const tooltipText = el('spiral-tooltip-text');

const RING_COUNT = 30;
const PHRASE = 'HERMES TCP.';
const RINGS = [];
for (let ri = 0; ri < RING_COUNT; ri++) {
  const frac = ri / (RING_COUNT - 1);
  const dir = ri % 2 === 0 ? 1 : -1;
  RINGS.push({
    idx: ri,
    frac,
    baseR: 0.06 + 1.39 * frac,
    speed: dir * (0.006 + (1 - frac) * (0.035 - 0.006)),
    fontSize: 14 + 16 * frac,
    angle: ri * 0.41
  });
}

const spiralStart = performance.now();
let lastFrame = spiralStart;
let holding = false;
let pointerIn = false;
let pointerX = 0;
let pointerY = 0;
let tipX = 0;
let tipY = 0;
let charge = 0;
let gather = 0;
let ripples = [{ start: 0, duration: 1.8, radialPush: 0.035, scaleBoost: 0.35, strength: 1.0 }];

function hash3(a, b, c) {
  let h = (Math.imul(0x27d4eb2d, a) ^ Math.imul(0x165667b1, b) ^ Math.imul(0x9e3779b1, c)) >>> 0;
  h ^= h >>> 15;
  h = Math.imul(h, 0x85ebca6b) >>> 0;
  h ^= h >>> 13;
  return h >>> 0;
}

function sizeLobbyCanvas() {
  if (!lobbyPane) return;
  const rect = lobbyPane.getBoundingClientRect();
  if (rect.width < 10 || rect.height < 10) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  lobbyCanvas.width = Math.floor(rect.width * dpr);
  lobbyCanvas.height = Math.floor(rect.height * dpr);
  lobbyCtx.setTransform(dpr, 0, 0, dpr, 0, 0);
}

function updateTooltip(w, h) {
  if (!pointerIn) {
    tooltipEl.classList.remove('is-visible');
    return;
  }
  let label = 'Click & hold';
  if (holding) label = charge >= 0.99 ? 'Release' : 'Keep holding';
  tooltipText.textContent = label;
  tooltipEl.setAttribute('data-charged', charge >= 0.99 && holding ? '1' : '0');

  const targetX = Math.min(w - 148, Math.max(12, pointerX + 20));
  const targetY = Math.min(h - 94, Math.max(12, pointerY + 20));
  tipX += (targetX - tipX) * 0.24;
  tipY += (targetY - tipY) * 0.24;
  tooltipEl.style.transform = 'translate3d(' + tipX.toFixed(1) + 'px,' + tipY.toFixed(1) + 'px,0)';
  tooltipEl.classList.add('is-visible');
}

function beginHold(x, y) {
  if (holding) return;
  holding = true;
  if (typeof x === 'number' && typeof y === 'number') {
    pointerX = x;
    pointerY = y;
  }
  lobbyPane.classList.add('is-holding');
}

function endHold(elapsed) {
  if (!holding) return;
  holding = false;
  lobbyPane.classList.remove('is-holding');
  ripples.push({
    start: elapsed,
    duration: 1.8,
    radialPush: 0.045,
    scaleBoost: 0.5,
    strength: Math.max(0.45, charge)
  });
}

lobbyPane.addEventListener('pointerenter', e => {
  const r = lobbyPane.getBoundingClientRect();
  pointerX = e.clientX - r.left;
  pointerY = e.clientY - r.top;
  tipX = pointerX + 20;
  tipY = pointerY + 20;
  pointerIn = true;
});
lobbyPane.addEventListener('pointermove', e => {
  const r = lobbyPane.getBoundingClientRect();
  pointerX = e.clientX - r.left;
  pointerY = e.clientY - r.top;
  pointerIn = true;
});
lobbyPane.addEventListener('pointerleave', () => {
  pointerIn = false;
  if (holding) endHold((performance.now() - spiralStart) / 1000);
});
lobbyPane.addEventListener('pointerdown', e => {
  const r = lobbyPane.getBoundingClientRect();
  pointerIn = true;
  beginHold(e.clientX - r.left, e.clientY - r.top);
});
window.addEventListener('pointerup', () => {
  if (holding) endHold((performance.now() - spiralStart) / 1000);
});
lobbyPane.addEventListener('pointercancel', () => {
  if (holding) endHold((performance.now() - spiralStart) / 1000);
});
lobbyPane.addEventListener('keydown', e => {
  if (e.key === ' ' || e.key === 'Enter') {
    e.preventDefault();
    if (!holding) beginHold(lobbyPane.clientWidth * 0.5, lobbyPane.clientHeight * 0.5);
  }
});
lobbyPane.addEventListener('keyup', e => {
  if (e.key === ' ' || e.key === 'Enter') {
    e.preventDefault();
    if (holding) endHold((performance.now() - spiralStart) / 1000);
  }
});

function drawLobby(now) {
  const elapsed = (now - spiralStart) / 1000;
  const dt = Math.min(0.05, Math.max(0.001, (now - lastFrame) / 1000));
  lastFrame = now;

  if (!el('lobby').hidden) {
    const rect = lobbyPane.getBoundingClientRect();
    const w = rect.width;
    const h = rect.height;
    if (w >= 20 && h >= 20) {
      charge = holding ? Math.min(1, charge + dt / 0.9) : Math.max(0, charge - dt / 0.45);
      const gatherFrame = dt * 60;
      gather = charge + (gather - charge) * Math.exp(-gatherFrame / 4);

      ripples = ripples.filter(rp => elapsed - rp.start < rp.duration);

      const bg = currentMode === 'oled' ? '#000000' : currentMode === 'charcoal' ? '#141414' : '#232323';
      lobbyCtx.fillStyle = bg;
      lobbyCtx.fillRect(0, 0, w, h);

      const cx = w * 0.5;
      const cy = h * 0.5;
      const unitR = Math.max(w, h) * 0.62;
      const tick9 = Math.floor(elapsed * 9);
      const shiverAmp = 0.002 * Math.min(w, h) * gather;

      lobbyCtx.textAlign = 'center';
      lobbyCtx.textBaseline = 'middle';

      for (let i = 0; i < RING_COUNT; i++) {
        const ring = RINGS[i];
        const speedMul = 1 + gather * 2.2;
        if (!reducedMotion) {
          ring.angle += ring.speed * speedMul * dt;
        }

        let wavePush = 0;
        let waveScale = 0;
        let waveGlow = 0;
        for (let rpi = 0; rpi < ripples.length; rpi++) {
          const rp = ripples[rpi];
          const p = (elapsed - rp.start) / rp.duration;
          const front = p * 1.65;
          const d = ring.baseR - front;
          const env = Math.exp(-(d * d) / 0.032) * (1 - p);
          wavePush += env * rp.radialPush * rp.strength;
          waveScale += env * rp.scaleBoost * rp.strength;
          waveGlow = Math.max(waveGlow, env * rp.strength);
        }

        const rNorm = ring.baseR * (1 - gather * 0.12) + wavePush;
        const rPx = Math.max(14, rNorm * unitR);
        if (rPx - 28 > Math.hypot(cx, cy)) continue;

        const fSize = ring.fontSize * (1 + waveScale * 0.25);
        lobbyCtx.font = '400 ' + fSize.toFixed(2) + 'px ui-monospace, monospace';

        const charStep = fSize * 0.78;
        const circ = 2 * Math.PI * rPx;
        const repeats = Math.max(1, Math.round(circ / (PHRASE.length * charStep)));
        const totalSlots = repeats * PHRASE.length;

        const baseAlpha = 0.06 + Math.pow(ring.frac, 1.15) * 0.68 + waveGlow * 0.22 + gather * 0.1;
        const dotAlpha = Math.min(0.92, 0.1 + Math.pow(ring.frac, 1.1) * 0.45 + waveGlow * 0.25);

        const skipTiny = rPx < 62;
        for (let j = 0; j < totalSlots; j++) {
          const ch = PHRASE[j % PHRASE.length];
          const staticHash = hash3(i + 11, j + 7, 19);
          const glitchHash = hash3(i + 3, j + 17, tick9 + 1);
          const angle = ring.angle + (j / totalSlots) * Math.PI * 2;

          let sx = 0;
          let sy = 0;
          if (gather > 0.01 && glitchHash % 100 < 18) {
            sx = (((glitchHash >>> 8) % 200) / 100 - 1) * shiverAmp;
            sy = (((glitchHash >>> 16) % 200) / 100 - 1) * shiverAmp;
          }

          const gx = cx + Math.cos(angle) * rPx + sx;
          const gy = cy + Math.sin(angle) * rPx + sy;
          if (gx < -28 || gx > w + 28 || gy < -28 || gy > h + 28) continue;

          const isGlitchDot = gather > 0.02 && glitchHash % 100 < 15 * gather;
          const isSparseDrop = staticHash % 100 < (i < 6 ? 34 : 14);

          if (skipTiny) {
            if (j % 2 === 0 && staticHash % 100 < 55) {
              lobbyCtx.fillStyle = 'rgba(241, 238, 231, ' + (dotAlpha * 0.65).toFixed(3) + ')';
              lobbyCtx.beginPath();
              lobbyCtx.arc(gx, gy, Math.max(0.8, fSize * 0.055), 0, Math.PI * 2);
              lobbyCtx.fill();
            }
            continue;
          }

          if (ch === ' ') {
            if (staticHash % 100 < 35) {
              lobbyCtx.fillStyle = 'rgba(241, 238, 231, ' + (dotAlpha * 0.24).toFixed(3) + ')';
              lobbyCtx.beginPath();
              lobbyCtx.arc(gx, gy, Math.max(0.8, fSize * 0.05), 0, Math.PI * 2);
              lobbyCtx.fill();
            }
            continue;
          }

          if (ch === '.') {
            lobbyCtx.fillStyle =
              gather > 0.08 && waveGlow > 0.2
                ? 'rgba(255, 145, 0, ' + Math.min(0.95, 0.55 + waveGlow * 0.4).toFixed(3) + ')'
                : 'rgba(241, 238, 231, ' + dotAlpha.toFixed(3) + ')';
            lobbyCtx.beginPath();
            lobbyCtx.arc(gx, gy, Math.max(1.1, fSize * 0.095), 0, Math.PI * 2);
            lobbyCtx.fill();
            continue;
          }

          if (isGlitchDot || isSparseDrop) {
            lobbyCtx.fillStyle = isGlitchDot
              ? 'rgba(255, 145, 0, ' + Math.min(0.9, 0.35 + gather * 0.5).toFixed(3) + ')'
              : 'rgba(241, 238, 231, ' + (dotAlpha * 0.32).toFixed(3) + ')';
            lobbyCtx.beginPath();
            lobbyCtx.arc(
              gx,
              gy,
              isGlitchDot ? Math.max(1.3, fSize * 0.09) : Math.max(0.8, fSize * 0.045),
              0,
              Math.PI * 2
            );
            lobbyCtx.fill();
            continue;
          }

          lobbyCtx.save();
          lobbyCtx.translate(gx, gy);
          lobbyCtx.rotate(angle + Math.PI / 2);
          lobbyCtx.fillStyle = 'rgba(241, 238, 231, ' + Math.min(0.92, baseAlpha).toFixed(3) + ')';
          lobbyCtx.fillText(ch, 0, 0);
          lobbyCtx.restore();
        }
      }

      updateTooltip(w, h);
    }
  }
  requestAnimationFrame(drawLobby);
}

window.addEventListener('resize', () => {
  sizeLobbyCanvas();
  updateActiveIndicator();
});

initOdometer();
sizeLobbyCanvas();
requestAnimationFrame(drawLobby);
