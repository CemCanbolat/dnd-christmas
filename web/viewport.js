/* Scene viewport for The Yule Files.
 *
 * One high-resolution background per location, with character sprites and
 * clickable hotspots as overlays. No canvas, no pixel scaling.
 *
 *   web/art/locations/<background>.png|.webp|.jpg   16:9 scene image
 *   web/art/npc/<id>.png|.webp|.jpg                  character image
 *
 * JPG sprites cannot be transparent, so a JPG with a flat background colour
 * (saturated magenta works; never white or black) has that colour keyed out in
 * the browser on first load. Every sprite is then trimmed to its visible bounds,
 * so its bottom edge is exactly where the character touches the ground.
 *
 * Pin x/y in content/scenes/*.json are percentages of the viewport. Sprites are
 * anchored by their bottom edge at (x, y) and sized by SPRITE_HEIGHT below, or
 * per pin with an optional "h" (percent of viewport height) in the scene JSON.
 * An optional "sprite" on a pin names a pose-variant file (e.g. "brad-standing"
 * loads npc/brad-standing); if that file is missing the npc id is used.
 * An optional "flip": true on a pin mirrors the sprite image only.
 * An optional foreground mask, locations/<background>-fg.png with alpha, is
 * drawn above the sprites so furniture can occlude characters.
 */
(function () {
  // Visible height as a percentage of the viewport height. Waist-up and seated
  // sprites are smaller so their heads match the full-body characters.
  const SPRITE_HEIGHT = {
    pc: 26, mayor: 26, 'brad-standing': 26, patrol: 26, pip: 23, tilly: 17,
    brad: 17, hilda: 15, gerald: 15, vex: 14, nick: 22, prancer: 34, dog: 7, 'dog-follow': 9, buddy: 26,
  };
  // Character ids whose image file is named differently.
  const SPRITE_FILE = {};
  // Placeholder card colours per background: [base, accent].
  const ACCENTS = {
    square: ['#1d2a5c', '#f4d35e'], tavern: ['#4a2f1d', '#ffd27a'], council: ['#3b4252', '#69d2e7'],
    barn: ['#5a3a24', '#f4d35e'], standoff: ['#5a3a24', '#f4d35e'], hideout: ['#3d2516', '#ffb36b'],
  };
  // Tried in order; jpg first because that is what the shipped art is, so the
  // browser's log shows one request per asset instead of two 404s and a hit.
  const EXTENSIONS = ['jpg', 'png', 'webp', 'jpeg'];
  // Flat-colour keying: per-channel distance below KEY_LO is fully transparent,
  // above KEY_HI fully opaque, with the soft edge in between despilled.
  const KEY_LO = 70;
  const KEY_HI = 130;
  const MAX_SPRITE_SIDE = 1200;
  const cache = { backgrounds: {}, sprites: {}, fgs: {} };
  let lastProbed = null;
  let currentView = null;
  let currentHandlers = null;

  function esc(text) {
    return String(text == null ? '' : text).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }
  function tryImage(url) {
    return new Promise((resolve) => {
      const img = new Image();
      img.onload = () => resolve({ url, img });
      img.onerror = () => resolve(null);
      img.src = url;
    });
  }
  function loadFirst(urls) {
    return urls.reduce((chain, url) => chain.then((found) => found || tryImage(url)), Promise.resolve(null));
  }
  function paths(prefix, name) {
    return EXTENSIONS.map((ext) => prefix + name + '.' + ext);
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
  function spriteIdFor(pin) {
    return (pin.sprite && cache.sprites[pin.sprite]) ? pin.sprite : pin.npc;
  }

  // ------------------------------------------------------------ sprite prep
  // Alpha from the per-channel distance to the key colour; the soft edge gets
  // the key's dominant channels pulled down to its weakest one (despill).
  function keyPixels(px, key) {
    const weak = key.indexOf(Math.min.apply(null, key));
    for (let i = 0; i < px.length; i += 4) {
      const d = Math.max(Math.abs(px[i] - key[0]), Math.abs(px[i + 1] - key[1]), Math.abs(px[i + 2] - key[2]));
      const a = (d - KEY_LO) / (KEY_HI - KEY_LO);
      if (a <= 0) { px[i + 3] = 0; continue; }
      if (a < 1) {
        for (let c = 0; c < 3; c++) {
          if (key[c] - key[weak] > 80 && px[i + c] > px[i + weak] + 50) px[i + c] = px[i + weak] + 50;
        }
        px[i + 3] = Math.round(a * 255);
      } else {
        px[i + 3] = 255;
      }
    }
  }

  // Bounding box of the visible pixels, or null when nothing is visible.
  function trimBox(px, width, height) {
    let x0 = width, y0 = height, x1 = -1, y1 = -1;
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if (px[(y * width + x) * 4 + 3] > 8) {
          if (x < x0) x0 = x;
          if (x > x1) x1 = x;
          if (y < y0) y0 = y;
          if (y > y1) y1 = y;
        }
      }
    }
    return x1 < 0 ? null : { x0, y0, x1, y1 };
  }

  // The background colour, read from the four corners; null unless they agree
  // and the colour is saturated enough to key safely.
  function cornerKey(ctx, width, height) {
    const patch = (x, y) => {
      const d = ctx.getImageData(x, y, 4, 4).data;
      const sum = [0, 0, 0];
      for (let i = 0; i < d.length; i += 4) { sum[0] += d[i]; sum[1] += d[i + 1]; sum[2] += d[i + 2]; }
      return sum.map((v) => v / 16);
    };
    const corners = [patch(0, 0), patch(width - 4, 0), patch(0, height - 4), patch(width - 4, height - 4)];
    const avg = [0, 1, 2].map((c) => corners.reduce((s, k) => s + k[c], 0) / 4);
    for (const k of corners) for (let c = 0; c < 3; c++) if (Math.abs(k[c] - avg[c]) > 40) return null;
    if (Math.max.apply(null, avg) - Math.min.apply(null, avg) < 120) return null;
    return avg;
  }

  function processSprite(img, keyIt) {
    return new Promise((resolve) => {
      const scale = Math.min(1, MAX_SPRITE_SIDE / Math.max(img.naturalWidth, img.naturalHeight));
      const width = Math.max(1, Math.round(img.naturalWidth * scale));
      const height = Math.max(1, Math.round(img.naturalHeight * scale));
      const canvas = document.createElement('canvas');
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext('2d', { willReadFrequently: true });
      ctx.drawImage(img, 0, 0, width, height);
      const image = ctx.getImageData(0, 0, width, height);
      if (keyIt) {
        const key = cornerKey(ctx, width, height);
        if (!key) return resolve(img.src);
        keyPixels(image.data, key);
      }
      const box = trimBox(image.data, width, height);
      if (!box) return resolve(img.src);
      const out = document.createElement('canvas');
      out.width = box.x1 - box.x0 + 1;
      out.height = box.y1 - box.y0 + 1;
      out.getContext('2d').putImageData(image, -box.x0, -box.y0);
      out.toBlob((blob) => resolve(blob ? URL.createObjectURL(blob) : out.toDataURL('image/png')), 'image/png');
    });
  }

  async function prepareSprite(found) {
    try {
      return await processSprite(found.img, /\.jpe?g$/i.test(found.url));
    } catch (err) {
      return found.url;
    }
  }

  function ensureSprite(id) {
    if (cache.sprites[id] !== undefined) return;
    cache.sprites[id] = null;
    const file = SPRITE_FILE[id] || id;
    const urls = paths('/static/art/npc/', file).concat(paths('/static/art/sprites/', file));
    loadFirst(urls).then((found) => {
      if (!found) return;
      return prepareSprite(found).then((url) => { cache.sprites[id] = url; rerender(); });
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
      '<div class="ph-path">web/art/locations/' + esc(key) + '.png &middot; 16:9 &middot; 1920&times;1080</div></div>';
    return el;
  }

  function spriteElement(id, label, flip) {
    const wrap = document.createElement('span');
    wrap.className = 'sprite-wrap';
    const url = cache.sprites[id];
    if (url) {
      const img = document.createElement('img');
      img.className = 'sprite';
      if (flip) img.classList.add('flip');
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
    el.className = 'pin pin-' + kind + ' ' + alignFor(pin.x) + ' ' + vAlignFor(pin.y) + (pin.locked ? ' locked' : '')
      + (onClick ? '' : (kind === 'npc pc' ? ' static' : ' info'));
    el.style.left = pin.x + '%';
    el.style.top = pin.y + '%';
    if (pin.h) el.style.setProperty('--h', pin.h + '%');
    const text = pin.locked ? (pin.locked_text || pin.label) : pin.label;
    if (text) {
      const label = document.createElement('span');
      label.className = 'pin-label';
      label.textContent = text;
      el.appendChild(label);
    }
    el.appendChild(inner);
    el.title = text || '';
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
    if (key !== lastBackground) { lastBackground = key; resetZoom(); }

    bg.innerHTML = '';
    bg.className = 'scene-bg';
    if (cache.backgrounds[key]) {
      const img = document.createElement('img');
      img.className = 'bg';
      img.src = cache.backgrounds[key];
      img.alt = scene.name;
      img.draggable = false;
      bg.appendChild(img);
    } else {
      bg.appendChild(placeholder(scene, key));
      // Not loaded yet, or it failed on an earlier visit: probe again each time
      // the scene is entered, but not on every rerender while it still loads.
      if (lastProbed !== key) {
        lastProbed = key;
        cache.backgrounds[key] = null;
        const urls = paths('/static/art/locations/', key).concat(paths('/static/art/', key));
        loadFirst(urls).then((found) => { cache.backgrounds[key] = found ? found.url : null; if (found) rerender(); });
      }
    }

    const fg = document.getElementById('scene-fg');
    if (fg) {
      fg.innerHTML = '';
      const fgKey = key + ':fg';
      if (cache.fgs[fgKey] === undefined) {
        cache.fgs[fgKey] = null;
        loadFirst(paths('/static/art/locations/', key + '-fg')).then((found) => {
          cache.fgs[fgKey] = found ? found.url : null;
          if (found) rerender();
        });
      } else if (cache.fgs[fgKey]) {
        const img = document.createElement('img');
        img.src = cache.fgs[fgKey];
        img.alt = '';
        img.draggable = false;
        fg.appendChild(img);
      }
    }

    ensureSprite('pc');
    // Build every pin, then swap in only the ones that changed. A full rebuild
    // whenever a sprite finishes loading would pull a button out from under a
    // click in flight, which is why exits sometimes needed a second click.
    const wanted = [];
    // The player gets no placeholder: nothing is drawn until web/art/npc/pc exists.
    if (cache.sprites.pc) {
      wanted.push({ key: 'pc', stamp: 'img', el: pinElement(
        { x: scene.pc_xy[0], y: scene.pc_xy[1], label: '', h: SPRITE_HEIGHT.pc },
        spriteElement('pc', view.pc.name),
        'npc pc',
        null
      ) });
    }
    for (const pin of scene.pins) {
      let inner;
      let onClick;
      let positioned = pin;
      let stamp;
      if (pin.type === 'npc') {
        ensureSprite(pin.npc);
        if (pin.sprite) ensureSprite(pin.sprite);
        const spriteId = spriteIdFor(pin);
        positioned = Object.assign({}, pin, { h: pin.h || SPRITE_HEIGHT[spriteId] || SPRITE_HEIGHT[pin.npc] || 22 });
        inner = spriteElement(spriteId, pin.label, !!pin.flip);
        stamp = (cache.sprites[spriteId] ? 'img' : 'token') + (pin.flip ? '|flip' : '') + '|' + pin.label;
      } else if (pin.type === 'prop') {
        inner = hotspot('prop');
        stamp = pin.label;
      } else {
        inner = hotspot('exit');
        onClick = () => handlers.onExit(pin);
        stamp = (pin.locked ? 'locked|' : '') + (pin.locked_text || '') + '|' + pin.label;
      }
      wanted.push({ key: pin.type + ':' + pin.id, stamp, el: pinElement(positioned, inner, pin.type, onClick) });
    }
    const current = Array.from(pins.children);
    const sameSet = current.length === wanted.length && current.every((el, i) => el.dataset.pinKey === wanted[i].key);
    if (!sameSet) {
      pins.innerHTML = '';
      for (const item of wanted) {
        item.el.dataset.pinKey = item.key;
        item.el.dataset.stamp = item.stamp;
        pins.appendChild(item.el);
      }
    } else {
      // Same pins as before: keep the live nodes, replace only what changed inside.
      wanted.forEach((item, i) => {
        if (current[i].dataset.stamp === item.stamp) return;
        item.el.dataset.pinKey = item.key;
        item.el.dataset.stamp = item.stamp;
        current[i].replaceWith(item.el);
      });
    }
  }

  // ------------------------------------------------------ zoom, pan, fullscreen
  // The scene layers sit inside #stage-zoom and scale together, so sprites stay
  // glued to the art. Panning is clamped so the scene can never be dragged
  // entirely off-screen, and a new location resets the view.
  const ZOOM_MIN = 1;
  const ZOOM_MAX = 4;
  const ZOOM_STEP = 1.25;
  let wrap = null;
  let stage = null;
  let fullscreenButton = null;
  let zoom = 1;
  let panX = 0;
  let panY = 0;
  let lastBackground = null;
  let drag = null;
  let swallowNextClick = false;

  function clampPan() {
    panX = Math.min(0, Math.max(stage.clientWidth * (1 - zoom), panX));
    panY = Math.min(0, Math.max(stage.clientHeight * (1 - zoom), panY));
  }
  function applyZoom() {
    if (!stage) return;
    clampPan();
    stage.style.transform = 'translate(' + panX + 'px, ' + panY + 'px) scale(' + zoom + ')';
    wrap.classList.toggle('zoomed', zoom > 1);
  }
  // Zoom to `next`, keeping the stage point (cx, cy) where it is on screen.
  function setZoom(next, cx, cy) {
    next = Math.min(ZOOM_MAX, Math.max(ZOOM_MIN, next));
    if (cx !== undefined) {
      panX += cx * zoom - cx * next;
      panY += cy * zoom - cy * next;
    }
    zoom = next;
    applyZoom();
  }
  function resetZoom() {
    zoom = 1;
    panX = 0;
    panY = 0;
    applyZoom();
  }
  // The stage point currently at the middle of the viewport.
  function visibleCenter() {
    const wrapRect = wrap.getBoundingClientRect();
    const stageRect = stage.getBoundingClientRect();
    return [(wrapRect.left + wrapRect.width / 2 - stageRect.left) / zoom, (wrapRect.top + wrapRect.height / 2 - stageRect.top) / zoom];
  }
  function isFullscreen() {
    return !!(document.fullscreenElement || document.webkitFullscreenElement);
  }
  function toggleFullscreen() {
    if (isFullscreen()) {
      (document.exitFullscreen || document.webkitExitFullscreen).call(document);
    } else {
      (wrap.requestFullscreen || wrap.webkitRequestFullscreen).call(wrap);
    }
  }
  function renderFullscreenButton() {
    if (!fullscreenButton) return;
    fullscreenButton.textContent = isFullscreen() ? '⤡' : '⛶';
    fullscreenButton.title = isFullscreen() ? 'Leave fullscreen (Esc)' : 'Fullscreen';
  }

  function initControls() {
    wrap = document.getElementById('viewport');
    stage = document.getElementById('stage-zoom');
    fullscreenButton = document.getElementById('btn-fullscreen');
    if (!wrap || !stage) return;
    document.getElementById('btn-zoom-in').onclick = () => setZoom(zoom * ZOOM_STEP, ...visibleCenter());
    document.getElementById('btn-zoom-out').onclick = () => setZoom(zoom / ZOOM_STEP, ...visibleCenter());
    document.getElementById('btn-zoom-reset').onclick = resetZoom;
    if (fullscreenButton) fullscreenButton.onclick = toggleFullscreen;
    document.addEventListener('fullscreenchange', renderFullscreenButton);
    document.addEventListener('webkitfullscreenchange', renderFullscreenButton);

    // The wheel over the scene zooms around the cursor instead of scrolling.
    wrap.addEventListener('wheel', (event) => {
      event.preventDefault();
      const rect = stage.getBoundingClientRect();
      setZoom(zoom * (event.deltaY < 0 ? 1.15 : 1 / 1.15), (event.clientX - rect.left) / zoom, (event.clientY - rect.top) / zoom);
    }, { passive: false });

    // Drag to pan while zoomed. The pointer is captured only once it has really
    // moved, so a plain click still lands on the exit pin underneath.
    wrap.addEventListener('pointerdown', (event) => {
      swallowNextClick = false;
      if (zoom <= 1 || event.button !== 0 || event.target.closest('.view-controls')) return;
      drag = { x: event.clientX, y: event.clientY, panX, panY, pointerId: event.pointerId, moved: false };
    });
    wrap.addEventListener('pointermove', (event) => {
      if (!drag) return;
      const dx = event.clientX - drag.x;
      const dy = event.clientY - drag.y;
      if (!drag.moved) {
        // A trackpad click jitters a few pixels; only a real drag is a drag.
        if (Math.hypot(dx, dy) < 8) return;
        drag.moved = true;
        wrap.setPointerCapture(drag.pointerId);
        wrap.classList.add('panning');
      }
      panX = drag.panX + dx;
      panY = drag.panY + dy;
      applyZoom();
    });
    const endDrag = () => {
      if (!drag) return;
      swallowNextClick = drag.moved;
      drag = null;
      wrap.classList.remove('panning');
    };
    wrap.addEventListener('pointerup', endDrag);
    wrap.addEventListener('pointercancel', endDrag);
    // The click that ends a drag must not fire an exit underneath it.
    wrap.addEventListener('click', (event) => {
      if (!swallowNextClick) return;
      swallowNextClick = false;
      event.stopPropagation();
      event.preventDefault();
    }, true);

    // Entering or leaving fullscreen, or resizing the window, changes the bounds.
    new ResizeObserver(applyZoom).observe(wrap);
    applyZoom();
  }

  window.YuleViewport = { render, initControls, SPRITE_HEIGHT, keyPixels, trimBox };
})();
