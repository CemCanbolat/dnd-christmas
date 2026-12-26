/* Scene viewport for The Yule Files.
 *
 * One high-resolution isometric background per location, with character sprites
 * and clickable hotspots as overlays. No canvas, no pixel scaling.
 *
 *   web/art/<background>.png|.webp|.jpg   16:9 scene image, 1920x1080 or larger
 *   web/art/sprites/<npc id>.png|.webp    transparent, full body, feet at the bottom edge
 *
 * Pin x/y in content/scenes/*.json are percentages of the viewport. Sprites are
 * anchored by their feet at (x, y) and sized by SPRITE_HEIGHT below, or per pin
 * with an optional "h" (percent of viewport height) in the scene JSON.
 */
(function () {
  // Percentage of the viewport height.
  const SPRITE_HEIGHT = { pc: 24, mayor: 24, hilda: 22, vex: 18, brad: 26, gerald: 24, pip: 18, tilly: 16, prancer: 20, nick: 30, dog: 11, patrol: 24 };
  // Placeholder card colours per background: [base, accent].
  const ACCENTS = {
    square: ['#1d2a5c', '#f4d35e'], tavern: ['#4a2f1d', '#ffd27a'], council: ['#3b4252', '#69d2e7'],
    barn: ['#5a3a24', '#f4d35e'], standoff: ['#5a3a24', '#f4d35e'], hideout: ['#3d2516', '#ffb36b'],
  };
  const cache = { backgrounds: {}, sprites: {} };
  let currentView = null;
  let currentHandlers = null;

  function esc(text) {
    return String(text == null ? '' : text).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }
  function tryImage(url) {
    return new Promise((resolve) => {
      const img = new Image();
      img.onload = () => resolve(url);
      img.onerror = () => resolve(null);
      img.src = url;
    });
  }
  function loadFirst(urls) {
    return urls.reduce((chain, url) => chain.then((found) => found || tryImage(url)), Promise.resolve(null));
  }
  function initials(label) {
    const words = String(label).replace(/[^A-Za-z ]/g, '').trim().split(/\s+/).filter(Boolean);
    return (words.slice(0, 2).map((w) => w[0].toUpperCase()).join('')) || '?';
  }
  function tone(id) {
    let hash = 0;
    for (const ch of String(id)) hash = (hash * 31 + ch.charCodeAt(0)) % 360;
    return 'hsl(' + hash + ', 55%, 62%)';
  }
  // Labels near an edge grow inward instead of overflowing the viewport.
  function alignFor(x) { return x >= 80 ? 'align-right' : x <= 20 ? 'align-left' : 'align-center'; }
  function vAlignFor(y) { return y < 16 ? 'label-below' : 'label-above'; }
  function rerender() { if (currentView && currentHandlers) render(currentView, currentHandlers); }

  function ensureSprite(id) {
    if (cache.sprites[id] !== undefined) return;
    cache.sprites[id] = null;
    loadFirst(['/static/art/sprites/' + id + '.png', '/static/art/sprites/' + id + '.webp', '/static/art/sprites/' + id + '.jpg']).then((url) => {
      cache.sprites[id] = url;
      if (url) rerender();
    });
  }

  function placeholder(scene, key) {
    const colors = ACCENTS[key] || ACCENTS.square;
    const el = document.createElement('div');
    el.className = 'scene-bg placeholder';
    el.style.setProperty('--base', colors[0]);
    el.style.setProperty('--accent', colors[1]);
    el.innerHTML =
      '<div class="iso-grid"></div><div class="frame"></div>' +
      '<div class="ph-card"><div class="ph-kicker">Background placeholder</div>' +
      '<div class="ph-title">' + esc(scene.name) + '</div>' +
      '<div class="ph-path">web/art/' + esc(key) + '.png &middot; 16:9 &middot; 1920&times;1080</div></div>';
    return el;
  }

  function spriteElement(id, label) {
    const wrap = document.createElement('span');
    wrap.className = 'sprite-wrap';
    const url = cache.sprites[id];
    if (url) {
      const img = document.createElement('img');
      img.className = 'sprite';
      img.src = url;
      img.alt = label;
      img.draggable = false;
      wrap.appendChild(img);
    } else {
      const token = document.createElement('span');
      token.className = 'token';
      token.style.setProperty('--tone', tone(id));
      token.innerHTML = '<span>' + esc(initials(label)) + '</span>';
      wrap.appendChild(token);
    }
    return wrap;
  }

  function hotspot(kind) {
    const dot = document.createElement('span');
    dot.className = 'hotspot ' + kind;
    return dot;
  }

  function pinElement(pin, inner, kind, onClick) {
    const el = document.createElement(onClick ? 'button' : 'div');
    if (onClick) el.type = 'button';
    el.className = 'pin pin-' + kind + ' ' + alignFor(pin.x) + ' ' + vAlignFor(pin.y) + (pin.locked ? ' locked' : '') + (onClick ? '' : ' static');
    el.style.left = pin.x + '%';
    el.style.top = pin.y + '%';
    if (pin.h) el.style.setProperty('--h', pin.h + '%');
    const label = document.createElement('span');
    label.className = 'pin-label';
    label.textContent = pin.locked ? (pin.locked_text || pin.label) : pin.label;
    el.appendChild(label);
    el.appendChild(inner);
    el.title = label.textContent;
    if (onClick) el.addEventListener('click', onClick);
    return el;
  }

  function render(view, handlers) {
    currentView = view;
    currentHandlers = handlers;
    const scene = view.scene;
    const key = scene.background;
    const bg = document.getElementById('scene-bg');
    const pins = document.getElementById('pins');
    if (!bg || !pins) return;

    bg.innerHTML = '';
    bg.className = 'scene-bg';
    if (cache.backgrounds[key] === undefined) {
      cache.backgrounds[key] = null;
      bg.appendChild(placeholder(scene, key));
      loadFirst(['/static/art/' + key + '.png', '/static/art/' + key + '.webp', '/static/art/' + key + '.jpg', '/static/art/' + key + '.jpeg']).then((url) => {
        cache.backgrounds[key] = url;
        if (url) rerender();
      });
    } else if (cache.backgrounds[key]) {
      const img = document.createElement('img');
      img.className = 'bg';
      img.src = cache.backgrounds[key];
      img.alt = scene.name;
      img.draggable = false;
      bg.appendChild(img);
    } else {
      bg.appendChild(placeholder(scene, key));
    }

    ensureSprite('pc');
    pins.innerHTML = '';
    pins.appendChild(pinElement(
      { x: scene.pc_xy[0], y: scene.pc_xy[1], label: view.pc.name, h: SPRITE_HEIGHT.pc },
      spriteElement('pc', view.pc.name),
      'npc pc',
      null
    ));
    for (const pin of scene.pins) {
      let inner;
      let onClick;
      let positioned = pin;
      if (pin.type === 'npc') {
        ensureSprite(pin.npc);
        positioned = Object.assign({}, pin, { h: pin.h || SPRITE_HEIGHT[pin.npc] || 22 });
        inner = spriteElement(pin.npc, pin.label);
        onClick = () => handlers.onNpc(pin.npc);
      } else if (pin.type === 'prop') {
        inner = hotspot('prop');
        onClick = () => handlers.onProp(pin.id);
      } else {
        inner = hotspot('exit');
        onClick = () => handlers.onExit(pin);
      }
      pins.appendChild(pinElement(positioned, inner, pin.type, onClick));
    }
  }

  window.YuleViewport = { render, SPRITE_HEIGHT };
})();
