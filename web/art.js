/* Procedural pixel art for The Yule Files.
 *
 * Everything is drawn on a 320x180 logical canvas and scaled up by CSS with
 * image-rendering: pixelated. If a PNG exists at /static/art/<background>.png
 * or /static/art/sprites/<npc>.png it is used instead of the procedural
 * version, so the placeholders can be replaced one asset at a time.
 */
(function () {
  const W = 320;
  const H = 180;

  const P = {
    k: '#0a0a14', white: '#ffffff', ink: '#141428',
    night0: '#0b1026', night1: '#131b3f', night2: '#1d2a5c', night3: '#2b3b7a',
    snow1: '#eef4ff', snow2: '#c9d7f2', snow3: '#9db0d8', snow4: '#6d82ad',
    win1: '#ffd27a', win2: '#ff9d3b', winOff: '#2a2545',
    red1: '#c62b3d', red2: '#7d1524', red3: '#e8526a',
    green1: '#1f5a3a', green2: '#2f8a52', plastic: '#2dbd6b',
    purple: '#5a3d8a', pink: '#e86aa6', teal: '#2aa6a0', blue: '#3b6fd6', cyan: '#69d2e7',
    yellow: '#f4d35e', orange: '#ee7b30', gold: '#d9a441',
    wood1: '#4a2f1d', wood2: '#6b4226', wood3: '#8c5a35', wood4: '#2e1a10',
    grey1: '#3b4252', grey2: '#4f5668', grey3: '#6b7280', grey4: '#9aa5b8', metal: '#9aa5b8', metalD: '#5b6575',
    skin1: '#f3c9a6', skin2: '#d19a74',
    fur: '#4fbf4f', furD: '#2e8b3a', robe: '#c9b8d8', robeD: '#9a8bb0',
    coat: '#4a5568', coatD: '#2d3748', glow: '#fff1b8', flour: '#f7f7ff',
    brown: '#6b4226', brownD: '#3d2516',
  };

  const LEGEND = {
    k: 'k', a: 'k', e: 'k', w: 'white', i: 'white', s: 'skin1', S: 'skin2',
    r: 'red1', R: 'red2', x: 'red3', g: 'green2', G: 'green1', b: 'blue', B: 'night3',
    y: 'yellow', o: 'orange', p: 'pink', P: 'purple', n: 'brown', N: 'brownD',
    c: 'coat', C: 'coatD', m: 'metal', M: 'metalD', l: 'glow', f: 'fur', F: 'furD',
    t: 'robe', T: 'robeD', h: 'brownD', d: 'gold', v: 'cyan',
  };

  const SPRITES = {
    pc: [
      '...hhhh...', '..hhhhhh..', '..hssssh..', '..hsksks..', '..ssssss..', '...ssss...',
      '..cccccc..', '.cccccccc.', '.cccybccc.', '.lccCbCcc.', '.cccCCccc.', '..cccccc..',
      '..NN..NN..', '..NN..NN..', '.kk....kk.',
    ],
    vex: [
      '....g.....', '...ggg....', '..ggggg...', '.gsssssg..', '.sksskss..', '..sssss...',
      '..rrrrr...', '.rrrggrr..', '.rrgggrrr.', '..rsssr...', '..NN.NN...', '..kk.kk...',
    ],
    brad: [
      '.....rr.......', '....rrrr......', '...rrrrrr.....', '...wwwwww.....', '..ssssssss....',
      '..sskssksss...', '..wwssssww....', '..wwwwwwww....', '...wwwwww.....', '..rrrwwrrr....',
      '.rrrrwwrrrr...', '.rrrrrrrrrr...', '.rRrryyyyrr...', '.rrrrrrrrrr...', '.rrrrrrrrr.oo.',
      '..rrrrrrrrr...', '..rrr..rrr....', '..rrr..rrr....', '..kkk..kkk....',
    ],
    mayor: [
      '...dddddd...', '..dddddddd..', '..dssssssd..', '..dskssksd..', '..dssssssd..', '...swswsw...',
      '...ssssss...', '..rrrrrrrr..', '.rrryyrrrrr.', '.rrrrrrrrrr.', '.rrrryyrrrr.', '.rrrrrrrrrr.',
      '..rrrrrrrr..', '..rrrrrrrr..', '...NN..NN...', '...kk..kk...',
    ],
    gerald: [
      '...hhhh...', '..hhhhhh..', '..hssssh..', '..smsmsm..', '..ssssss..', '...ssss...',
      '..mmmmmm..', '.mmmbbmmm.', '.mmmmbmmm.', '.mmmbbmmm.', '.mmmbbmmm.', '..mmmmmm..',
      '..NN..NN..', '..NN..NN..', '..kk..kk..',
    ],
    pip: [
      '..wwwwww..', '.wwwwwwww.', '.wssssssw.', '.wskskssw.', '..sswwss..', '..ssssss..',
      '..gggggg..', '.gggggggg.', '.ggrrrrgg.', '.gggggggg.', '..gggggg..', '..NN..NN..',
      '..kk..kk..',
    ],
    tilly: [
      '..hhhh..', '.hhhhhh.', '.hssssh.', '.hsksks.', '.hssssh.', '..ssss..', '.pppppp.', 'pppppppp',
      'ppppppvv', '.pppppp.', '..NN.NN.', '..kk.kk.',
    ],
    prancer: [
      '...n...n............', '..nn...nn...........', '...n...n............', '...nnnnn............',
      '..nnnnnnn...........', '..nknnnnn...........', '..nnnnnnn...........', '...nnnnn............',
      '...nndnnnnnnnnnnnn..', '..nnnnnnnnnnnnnnnnn.', '..nnnnnnnnnnnnnnnnn.', '...nnn..nnn...nnn...',
      '...nnn..nnn...nnn...', '..kkk..kkk...kkk....',
    ],
    nick: [
      '....ffffff....', '...ffffffff...', '...fkffkfff...', '...ffffffff...', '...ffFwwFff...',
      '..ffffffffff..', '...ffffffff...', '..tttttttttt..', '.tttttttttttt.', '.ttttTttTtttt.',
      '.ttttTttTtttt.', '.tttttttttttt.', '.tttttttttttt.', '..tttttttttt..', '..ttt....ttt..',
      '..fff....fff..', '.kkk......kkk.',
    ],
    dog: [
      '..nn........', '.nnnn.......', '.nnknn......', '.nnnnn......', '.nwwnnnnnnn.', '..nnnnnnnnn.',
      '..nnnnnnnnn.', '..nn.nn.nn..', '..kk.kk.kk..',
    ],
    patrol: [
      '...hhhh...', '..hhhhhh..', '..hssssh..', '..ssssss..', '...ssss...', '..mmmmmm..', '.mmrmmmmp.',
      '.mmmrrmmm.', '.mmmrrmmm.', '.mmmmrrmm.', '.mmmmmmmm.', '..mmmmmm..', '..NN..NN..', '..NN..NN..',
      '..kk..kk..',
    ],
    hilda: [
      '...tttt...', '..tttttt..', '..tsssst..', '..ssksks..', '..ssssss..', '...ssss...', '..nnnnnn..',
      '.nnwwwwnn.', '.nnwwwwnn.', '.nnwwwwnn.', '..nnnnnn..', '..NN..NN..', '..kk..kk..',
    ],
  };

  const SPRITE_HEIGHT = { dog: 18, prancer: 28, nick: 36, brad: 38, mayor: 32, pc: 30, patrol: 30, gerald: 30, vex: 24, pip: 26, tilly: 24, hilda: 26 };

  // ------------------------------------------------------------ primitives
  function rect(ctx, x, y, w, h, color) {
    ctx.fillStyle = P[color] || color;
    ctx.fillRect(Math.round(x), Math.round(y), Math.round(w), Math.round(h));
  }
  function px(ctx, x, y, color) {
    ctx.fillStyle = P[color] || color;
    ctx.fillRect(Math.round(x), Math.round(y), 1, 1);
  }
  function hash(n) {
    const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
    return x - Math.floor(x);
  }
  function bands(ctx, colors, top, bottom) {
    const n = colors.length;
    const span = bottom - top;
    for (let i = 0; i < n; i++) rect(ctx, 0, top + Math.floor(i * span / n), W, Math.ceil(span / n) + 1, colors[i]);
  }
  function stars(ctx, t, count, maxY) {
    for (let i = 0; i < count; i++) {
      const x = Math.floor(hash(i) * W);
      const y = Math.floor(hash(i + 99) * maxY);
      const twinkle = (Math.floor(t / 7) + i) % 6 === 0;
      px(ctx, x, y, twinkle ? 'white' : 'snow3');
    }
  }
  function snow(ctx, t, count) {
    for (let i = 0; i < count; i++) {
      const speed = 0.2 + hash(i + 7) * 0.5;
      const y = (hash(i) * H + t * speed) % H;
      const x = (hash(i + 31) * W + Math.sin(t * 0.05 + i) * 6 + W) % W;
      px(ctx, x, y, 'snow1');
    }
  }
  function stringLights(ctx, x1, y1, x2, y2, count, t) {
    const colors = ['red1', 'yellow', 'green2', 'blue', 'orange', 'pink'];
    for (let i = 0; i < count; i++) {
      const f = i / (count - 1);
      const x = x1 + (x2 - x1) * f;
      const y = y1 + (y2 - y1) * f + Math.sin(f * Math.PI) * 9;
      px(ctx, x, y, 'ink');
      const on = (Math.floor(t / 9) + i) % 4 !== 0;
      if (on) {
        px(ctx, x, y + 1, colors[i % colors.length]);
        px(ctx, x, y + 2, colors[i % colors.length]);
      } else {
        px(ctx, x, y + 1, 'night3');
      }
    }
  }
  function house(ctx, x, groundY, w, h, body, roof, lit, lean) {
    lean = lean || 0;
    rect(ctx, x, groundY - h, w, h, body);
    rect(ctx, x, groundY - h, w, 1, 'ink');
    rect(ctx, x, groundY - h, 1, h, 'ink');
    rect(ctx, x + w - 1, groundY - h, 1, h, 'ink');
    const roofH = Math.floor(w / 2.2);
    for (let i = 0; i < roofH; i++) {
      const half = Math.round((w / 2) * (1 - i / roofH));
      const cx = x + w / 2 + lean * (i / roofH);
      rect(ctx, cx - half, groundY - h - i - 1, half * 2, 1, roof);
    }
    const cols = Math.max(1, Math.floor(w / 9));
    const rows = Math.max(1, Math.floor(h / 11));
    for (let r = 0; r < rows; r++) {
      for (let c = 0; c < cols; c++) {
        const wx = x + 3 + c * 9;
        const wy = groundY - h + 4 + r * 11;
        if (wx + 4 < x + w - 1) rect(ctx, wx, wy, 4, 5, lit[(r * cols + c) % lit.length] ? 'win1' : 'winOff');
      }
    }
  }
  function moon(ctx, x, y, r) {
    for (let dy = -r; dy <= r; dy++) {
      const half = Math.floor(Math.sqrt(r * r - dy * dy));
      rect(ctx, x - half, y + dy, half * 2 + 1, 1, 'snow1');
    }
    rect(ctx, x - 2, y - 2, 2, 2, 'snow2');
    rect(ctx, x + 2, y + 3, 3, 2, 'snow2');
  }
  function mountain(ctx, baseX, baseY, peakX, peakY, color, withShack) {
    const steps = baseY - peakY;
    for (let i = 0; i < steps; i++) {
      const f = i / steps;
      const half = Math.round((baseX - peakX) * f) + 2;
      rect(ctx, peakX - half, peakY + i, half * 2, 1, color);
    }
    rect(ctx, peakX - 6, peakY + 4, 12, 2, 'snow2');
    if (withShack) {
      rect(ctx, peakX - 3, peakY - 4, 7, 5, 'wood4');
      rect(ctx, peakX - 2, peakY - 5, 5, 1, 'brownD');
      rect(ctx, peakX + 1, peakY - 3, 1, 1, 'win1');
    }
  }
  function snowGround(ctx, topY) {
    rect(ctx, 0, topY, W, H - topY, 'snow2');
    rect(ctx, 0, topY, W, 2, 'snow1');
    for (let i = 0; i < 40; i++) px(ctx, Math.floor(hash(i + 5) * W), topY + 6 + Math.floor(hash(i + 17) * (H - topY - 8)), 'snow3');
  }

  // ------------------------------------------------------------- painters
  function square(ctx, t) {
    bands(ctx, ['night0', 'night0', 'night1', 'night2'], 0, 118);
    stars(ctx, t, 60, 90);
    moon(ctx, 296, 22, 8);
    mountain(ctx, 320, 110, 278, 52, 'night2', true);
    for (let i = 0; i < 18; i++) px(ctx, 268 + i * 0.2 + Math.sin(i) * 3, 108 - i * 3, 'snow3');
    stringLights(ctx, 0, 34, 160, 28, 22, t);
    stringLights(ctx, 160, 28, 320, 40, 22, t);
    // back row of crooked houses
    house(ctx, 4, 118, 22, 30, 'purple', 'pink', [1, 0, 1, 1], -4);
    house(ctx, 30, 118, 16, 26, 'teal', 'purple', [0, 1, 1], 3);
    house(ctx, 52, 118, 18, 34, 'pink', 'teal', [1, 1, 0, 0], -3);
    house(ctx, 160, 118, 18, 30, 'blue', 'pink', [1, 0, 1], 4);
    house(ctx, 182, 118, 20, 24, 'teal', 'orange', [0, 1, 1, 1], -2);
    house(ctx, 250, 118, 22, 28, 'purple', 'teal', [1, 1, 0], 3);
    house(ctx, 280, 118, 18, 36, 'pink', 'purple', [1, 0, 1], -4);
    snowGround(ctx, 118);
    // the plastic tree (leaning left)
    const baseX = 128, baseY = 120, height = 72;
    rect(ctx, baseX - 2, baseY - 4, 5, 8, 'wood4');
    for (let i = 0; i < height; i++) {
      const f = i / height;
      const half = Math.max(1, Math.round(26 * (1 - f)));
      const cx = baseX - i * 0.28;
      const tier = i % 9;
      rect(ctx, cx - half, baseY - i, half * 2, 1, tier < 3 ? 'green1' : 'plastic');
    }
    for (let i = 0; i < 16; i++) {
      const f = i / 16;
      const y = baseY - 4 - f * (height - 8);
      const x = baseX - (baseY - y) * 0.28 + (i % 2 ? 1 : -1) * (26 * (1 - f) - 3);
      const on = (Math.floor(t / 8) + i) % 3 !== 0;
      px(ctx, x, y, on ? ['red1', 'yellow', 'blue', 'orange'][i % 4] : 'night3');
    }
    rect(ctx, baseX + 20, baseY - height - 1, 4, 2, 'orange');
    rect(ctx, baseX + 19, baseY - height + 1, 6, 2, 'orange');
    // carolers (three, unblinking)
    for (let i = 0; i < 3; i++) {
      const x = 62 + i * 8;
      rect(ctx, x, 104, 6, 14, 'red1');
      rect(ctx, x + 1, 99, 4, 5, 'skin1');
      rect(ctx, x + 1, 98, 4, 1, 'red2');
      px(ctx, x + 2, 101, 'k'); px(ctx, x + 4, 101, 'k');
      px(ctx, x + 3, 103, 'k');
    }
    // smile checkpoint table
    rect(ctx, 178, 126, 24, 3, 'wood3');
    rect(ctx, 180, 129, 2, 6, 'wood4');
    rect(ctx, 198, 129, 2, 6, 'wood4');
    rect(ctx, 182, 118, 12, 8, 'white');
    for (let i = 0; i < 4; i++) rect(ctx, 183, 119 + i * 2, 10, 1, i < 2 ? 'red1' : 'green2');
    rect(ctx, 202, 114, 4, 12, 'teal');
    rect(ctx, 203, 111, 3, 3, 'skin1');
    // cocoa stand (the one normal thing here)
    rect(ctx, 154, 112, 24, 3, 'red1');
    rect(ctx, 154, 115, 1, 11, 'wood4'); rect(ctx, 177, 115, 1, 11, 'wood4');
    rect(ctx, 160, 120, 8, 6, 'metalD'); rect(ctx, 161, 121, 6, 4, 'brown'); rect(ctx, 164, 117, 1, 3, 'metalD');
    for (let i = 0; i < 3; i++) px(ctx, 162 + i * 2 + Math.sin((t + i * 9) / 5), 117 - ((t + i * 4) % 7), 'snow1');
    // podium with microphone
    rect(ctx, 224, 122, 24, 12, 'wood3');
    rect(ctx, 224, 122, 24, 2, 'wood2');
    rect(ctx, 236, 116, 1, 6, 'metal');
    rect(ctx, 235, 114, 3, 2, 'k');
    // notice board
    rect(ctx, 284, 102, 22, 16, 'wood4');
    rect(ctx, 286, 104, 9, 11, 'white');
    rect(ctx, 297, 104, 7, 6, 'snow1');
    rect(ctx, 297, 112, 7, 3, 'yellow');
    snow(ctx, t, 50);
  }

  function tavern(ctx, t) {
    rect(ctx, 0, 0, W, 140, 'wood1');
    for (let y = 10; y < 140; y += 12) rect(ctx, 0, y, W, 1, 'wood4');
    for (let x = 0; x < W; x += 32) rect(ctx, x, 0, 1, 140, 'wood4');
    rect(ctx, 0, 108, W, 32, 'wood2');
    rect(ctx, 0, 140, W, 40, 'wood3');
    for (let y = 146; y < H; y += 8) rect(ctx, 0, y, W, 1, 'wood4');
    for (let x = 0; x < W; x += 40) rect(ctx, x + 10, 140, 1, 40, 'wood4');
    // window with snow outside
    rect(ctx, 40, 40, 32, 44, 'wood4');
    rect(ctx, 43, 43, 26, 38, 'night1');
    rect(ctx, 56, 43, 1, 38, 'wood4'); rect(ctx, 43, 61, 26, 1, 'wood4');
    for (let i = 0; i < 8; i++) px(ctx, 44 + (hash(i) * 24 + t * 0.1) % 24, 44 + (hash(i + 3) * 36 + t * 0.3) % 36, 'snow1');
    // shelves with bottles
    for (const sy of [52, 74, 96]) {
      rect(ctx, 92, sy + 8, 160, 2, 'wood4');
      for (let i = 0; i < 16; i++) {
        const bx = 96 + i * 10;
        rect(ctx, bx, sy, 3, 8, ['green1', 'orange', 'red2', 'blue', 'yellow'][i % 5]);
        rect(ctx, bx + 1, sy - 2, 1, 2, 'metalD');
      }
    }
    // neon
    rect(ctx, 118, 22, 70, 3, 'pink');
    rect(ctx, 118, 27, 52, 3, (Math.floor(t / 20) % 5 === 0) ? 'night3' : 'cyan');
    rect(ctx, 122, 32, 60, 2, 'cyan');
    // dartboard + corner booth
    rect(ctx, 186, 60, 10, 10, 'red1'); rect(ctx, 188, 62, 6, 6, 'snow1'); rect(ctx, 190, 64, 2, 2, 'red1');
    rect(ctx, 180, 98, 36, 4, 'red2');
    rect(ctx, 180, 102, 36, 28, 'red1');
    rect(ctx, 182, 110, 32, 14, 'wood3');
    // TV on the wall
    rect(ctx, 274, 56, 22, 15, 'k');
    for (let y = 0; y < 12; y++) for (let x = 0; x < 19; x++) px(ctx, 275 + x, 57 + y, hash(x * 31 + y * 17 + Math.floor(t / 2)) > 0.5 ? 'grey4' : 'grey2');
    // plaque for the bicycle
    rect(ctx, 258, 92, 28, 8, 'white');
    rect(ctx, 260, 94, 24, 1, 'grey3'); rect(ctx, 260, 96, 18, 1, 'grey3');
    // the bicycle (indoors)
    const bx = 272, by = 134;
    for (let a = 0; a < 16; a++) {
      const ang = (a / 16) * Math.PI * 2;
      px(ctx, bx - 8 + Math.cos(ang) * 6, by - 6 + Math.sin(ang) * 6, 'metalD');
      px(ctx, bx + 8 + Math.cos(ang) * 6, by - 6 + Math.sin(ang) * 6, 'metalD');
    }
    rect(ctx, bx - 8, by - 12, 16, 1, 'metalD');
    rect(ctx, bx - 8, by - 12, 1, 6, 'metalD');
    rect(ctx, bx + 7, by - 12, 1, 6, 'metalD');
    rect(ctx, bx - 1, by - 12, 2, 10, 'metalD');
    rect(ctx, bx - 3, by - 14, 4, 2, 'brownD');
    // door
    rect(ctx, 8, 96, 24, 44, 'wood4');
    rect(ctx, 11, 100, 18, 18, 'night1');
    px(ctx, 27, 122, 'gold');
    // bowl of pepernoten
    rect(ctx, 106, 114, 12, 4, 'brown');
    rect(ctx, 107, 116, 10, 2, 'brownD');
    for (let i = 0; i < 5; i++) px(ctx, 108 + i * 2, 113, 'brownD');
    // stools
    for (const sx of [120, 200, 232]) { rect(ctx, sx, 126, 10, 3, 'red2'); rect(ctx, sx + 4, 129, 2, 11, 'metalD'); }
  }
  function tavernOverlay(ctx) {
    // bar counter in front of the bartender
    rect(ctx, 90, 118, 180, 3, 'wood2');
    rect(ctx, 90, 121, 180, 14, 'wood4');
    rect(ctx, 90, 121, 180, 1, 'wood2');
    for (let x = 96; x < 270; x += 20) rect(ctx, x, 124, 1, 10, 'wood1');
    rect(ctx, 100, 115, 24, 3, 'metalD');
  }
  function squareOverlay(ctx) {
    rect(ctx, 156, 126, 20, 10, 'wood3');
    rect(ctx, 156, 126, 20, 1, 'wood2');
    rect(ctx, 158, 128, 2, 8, 'wood4'); rect(ctx, 172, 128, 2, 8, 'wood4');
    for (let x = 159; x < 175; x += 4) rect(ctx, x, 130, 1, 6, 'wood2');
  }

  function council(ctx, t) {
    rect(ctx, 0, 0, W, 140, 'grey1');
    rect(ctx, 0, 0, W, 24, 'grey2');
    rect(ctx, 0, 140, W, 40, 'grey2');
    for (let y = 146; y < H; y += 10) rect(ctx, 0, y, W, 1, 'grey1');
    for (let x = 0; x < W; x += 24) rect(ctx, x, 140, 1, 40, 'grey1');
    for (let x = 0; x < W; x += 24) rect(ctx, x, 24, 1, 116, 'grey2');
    // pipes
    rect(ctx, 0, 18, W, 2, 'metalD'); rect(ctx, 40, 20, 2, 10, 'metalD'); rect(ctx, 250, 20, 2, 10, 'metalD');
    // fluorescent tubes, flickering
    const flicker = (Math.floor(t / 23) % 11) === 0;
    for (const x of [40, 180]) { rect(ctx, x, 8, 80, 2, flicker ? 'grey4' : 'white'); rect(ctx, x, 10, 80, 1, 'glow'); }
    // indoor rain
    for (let i = 0; i < 14; i++) {
      const x = 44 + Math.floor(hash(i) * 240);
      const y = 24 + ((hash(i + 9) * 110 + t * (0.6 + hash(i) * 0.5)) % 110);
      px(ctx, x, y, 'snow3'); px(ctx, x, y - 1, 'snow1');
    }
    // puddles
    rect(ctx, 120, 150, 30, 1, 'snow3'); rect(ctx, 210, 160, 20, 1, 'snow3');
    // restricted sign
    rect(ctx, 128, 30, 48, 9, 'white'); rect(ctx, 132, 33, 40, 2, 'red1');
    // back-row cabinets
    for (let i = 0; i < 5; i++) {
      const x = 126 + i * 16;
      rect(ctx, x, 96, 15, 30, 'grey3');
      rect(ctx, x, 96, 15, 1, 'grey4');
      for (let d = 0; d < 4; d++) { rect(ctx, x + 1, 98 + d * 7, 13, 5, 'grey2'); rect(ctx, x + 5, 99 + d * 7, 4, 2, 'gold'); }
    }
    // stairs on the left
    for (let i = 0; i < 6; i++) rect(ctx, 4 + i * 4, 138 - i * 4, 30 - i * 4, 4, 'grey3');
    // Gerald's desk
    rect(ctx, 82, 120, 36, 3, 'grey4'); rect(ctx, 84, 123, 32, 14, 'grey3');
    rect(ctx, 86, 110, 6, 10, 'metalD'); rect(ctx, 84, 108, 10, 3, 'glow');
    rect(ctx, 100, 116, 10, 4, 'white'); rect(ctx, 112, 117, 7, 3, 'snow1');
    // production window
    rect(ctx, 192, 56, 92, 56, 'metalD');
    rect(ctx, 195, 59, 86, 50, '#3a2a4a');
    rect(ctx, 195, 59, 86, 2, 'pink');
    for (let i = 0; i < 12; i++) px(ctx, 197 + i * 7, 63 + (i % 3), 'pink');
    // conveyor with flour bags
    rect(ctx, 195, 98, 86, 6, 'k');
    for (let i = 0; i < 20; i++) rect(ctx, 195 + ((i * 5 + t * 0.5) % 84), 99, 3, 1, 'grey3');
    for (let i = 0; i < 6; i++) {
      const bx = 196 + ((i * 15 + t * 0.5) % 82);
      rect(ctx, bx, 90, 7, 8, 'flour'); rect(ctx, bx + 1, 90, 5, 1, 'snow3'); rect(ctx, bx + 2, 93, 3, 1, 'red1');
    }
    // elf workers (backs turned, white dust)
    for (let i = 0; i < 3; i++) {
      const x = 204 + i * 24;
      rect(ctx, x, 74, 7, 16, 'green2'); rect(ctx, x + 1, 70, 5, 4, 'skin1'); rect(ctx, x + 1, 69, 5, 1, 'white'); px(ctx, x + 3, 72, 'white');
    }
  }

  function barn(ctx, t) {
    rect(ctx, 0, 0, W, 136, 'wood1');
    for (let y = 8; y < 136; y += 10) rect(ctx, 0, y, W, 1, 'wood4');
    rect(ctx, 0, 136, W, 44, 'brownD');
    for (let i = 0; i < 60; i++) px(ctx, Math.floor(hash(i + 40) * W), 138 + Math.floor(hash(i + 70) * 40), 'brown');
    // open door on the right showing the trail
    rect(ctx, 232, 16, 88, 120, 'wood4');
    rect(ctx, 236, 20, 84, 116, 'night1');
    for (let i = 0; i < 20; i++) px(ctx, 238 + hash(i + 2) * 80, 22 + hash(i + 8) * 60, 'snow3');
    mountain(ctx, 320, 120, 290, 50, 'night2', true);
    for (let i = 0; i < 14; i++) px(ctx, 300 - i * 4 + Math.sin(i) * 2, 124 - i * 5, 'snow3');
    rect(ctx, 236, 124, 84, 12, 'snow2');
    // stalls on the left
    for (let i = 0; i < 3; i++) {
      const x = 14 + i * 36;
      rect(ctx, x, 100, 3, 36, 'wood4');
      rect(ctx, x, 108, 34, 2, 'wood3');
      rect(ctx, x, 120, 34, 2, 'wood3');
    }
    rect(ctx, 118, 100, 3, 36, 'wood4');
    // hay bales
    rect(ctx, 50, 126, 18, 10, 'yellow'); rect(ctx, 50, 129, 18, 1, 'gold'); rect(ctx, 50, 133, 18, 1, 'gold');
    rect(ctx, 122, 128, 16, 8, 'yellow'); rect(ctx, 122, 131, 16, 1, 'gold');
    // leash post
    rect(ctx, 94, 118, 3, 18, 'wood4');
    // lantern
    rect(ctx, 150, 54, 2, 10, 'metalD');
    const glowOn = (Math.floor(t / 6) % 9) !== 0;
    rect(ctx, 146, 64, 10, 8, 'k'); rect(ctx, 148, 66, 6, 4, glowOn ? 'glow' : 'orange');
    if (glowOn) { rect(ctx, 147, 65, 8, 6, 'rgba(255,241,184,0.08)'); }
    // hayloft
    rect(ctx, 238, 84, 82, 3, 'wood3');
    rect(ctx, 238, 87, 3, 49, 'wood4');
    for (let y = 90; y < 136; y += 6) { rect(ctx, 240, y, 8, 1, 'wood3'); }
    rect(ctx, 244, 60, 8, 1, 'wood3'); rect(ctx, 246, 54, 4, 1, 'wood3');
    rect(ctx, 262, 74, 20, 10, 'yellow');
    // hay dust
    for (let i = 0; i < 10; i++) px(ctx, 20 + hash(i) * 200, 40 + ((hash(i + 4) * 90 + t * 0.2) % 90), 'gold');
  }

  function hideout(ctx, t) {
    rect(ctx, 0, 0, W, 140, 'brown');
    for (let y = 10; y < 140; y += 14) rect(ctx, 0, y, W, 1, 'wood4');
    for (let x = 0; x < W; x += 46) rect(ctx, x, 0, 1, 140, 'wood4');
    rect(ctx, 0, 140, W, 40, 'wood1');
    for (let x = 0; x < W; x += 28) rect(ctx, x, 140, 1, 40, 'wood4');
    // dim vignette
    rect(ctx, 0, 0, W, 10, 'rgba(0,0,0,0.35)');
    rect(ctx, 0, 0, 10, H, 'rgba(0,0,0,0.3)'); rect(ctx, W - 10, 0, 10, H, 'rgba(0,0,0,0.3)');
    // window with the mountain
    rect(ctx, 198, 44, 40, 36, 'wood4');
    rect(ctx, 201, 47, 34, 30, 'night1');
    mountain(ctx, 235, 77, 218, 54, 'night2', false);
    rect(ctx, 218, 47, 1, 30, 'wood4'); rect(ctx, 201, 61, 34, 1, 'wood4');
    for (let i = 0; i < 10; i++) px(ctx, 202 + (hash(i) * 32 + t * 0.1) % 32, 48 + (hash(i + 5) * 28 + t * 0.3) % 28, 'snow1');
    // couch
    rect(ctx, 148, 112, 60, 14, 'red2');
    rect(ctx, 148, 124, 60, 12, 'red1');
    rect(ctx, 148, 118, 60, 2, 'red3');
    rect(ctx, 146, 112, 4, 24, 'red2'); rect(ctx, 206, 112, 4, 24, 'red2');
    rect(ctx, 154, 116, 20, 6, 'robe'); // blanket
    // TV with coat-hanger antenna and static
    rect(ctx, 240, 102, 38, 24, 'k');
    for (let y = 0; y < 18; y++) for (let x = 0; x < 32; x++) px(ctx, 243 + x, 105 + y, hash(x * 13 + y * 7 + Math.floor(t / 2)) > 0.55 ? 'grey4' : 'grey1');
    rect(ctx, 258, 96, 1, 6, 'metal'); rect(ctx, 252, 92, 13, 1, 'metal'); rect(ctx, 252, 92, 1, 4, 'metal');
    rect(ctx, 244, 126, 30, 4, 'wood4');
    // TV tray with the form
    rect(ctx, 134, 118, 22, 3, 'metalD'); rect(ctx, 144, 121, 2, 12, 'metalD');
    rect(ctx, 138, 116, 12, 2, 'white');
    // lamp
    rect(ctx, 60, 100, 2, 24, 'metalD'); rect(ctx, 54, 96, 14, 4, 'glow'); rect(ctx, 56, 92, 10, 4, 'gold');
    // dog bed (empty until the dog shows up)
    rect(ctx, 64, 130, 20, 6, 'robeD'); rect(ctx, 66, 132, 16, 3, 'robe');
    // ham on TV glow flicker
    rect(ctx, 0, 102, W, 1, 'rgba(255,255,255,0.05)');
  }

  const PAINTERS = { square, tavern, council, barn, hideout };
  const OVERLAYS = { tavern: tavernOverlay, square: squareOverlay };

  // --------------------------------------------------------------- sprites
  function drawSprite(ctx, map, x, y, scale) {
    if (!map) return;
    scale = scale || 2;
    const w = map[0].length;
    const h = map.length;
    const ox = Math.round(x - (w * scale) / 2);
    const oy = Math.round(y - h * scale);
    for (let r = 0; r < h; r++) {
      const row = map[r];
      for (let c = 0; c < row.length; c++) {
        const ch = row[c];
        if (ch === '.') continue;
        const color = P[LEGEND[ch]] || '#ff00ff';
        ctx.fillStyle = color;
        ctx.fillRect(ox + c * scale, oy + r * scale, scale, scale);
      }
    }
  }
  function drawImageSprite(ctx, img, x, y, targetHeight) {
    const scale = targetHeight / img.height;
    const w = img.width * scale;
    ctx.drawImage(img, Math.round(x - w / 2), Math.round(y - targetHeight), Math.round(w), Math.round(targetHeight));
  }
  function marker(ctx, x, y, t, color) {
    const bob = Math.round(Math.sin(t / 6) * 1.5);
    px(ctx, x, y - 4 + bob, color); px(ctx, x - 1, y - 5 + bob, color); px(ctx, x + 1, y - 5 + bob, color); px(ctx, x, y - 6 + bob, color);
    px(ctx, x - 1, y - 3 + bob, 'k'); px(ctx, x + 1, y - 3 + bob, 'k');
  }

  function drawFrame(ctx, view, images, frame) {
    const scene = view.scene;
    const painter = PAINTERS[scene.background] || square;
    ctx.imageSmoothingEnabled = false;
    if (images.background) ctx.drawImage(images.background, 0, 0, W, H);
    else painter(ctx, frame);
    // player
    const [pcx, pcy] = scene.pc_xy;
    if (images.sprites.pc) drawImageSprite(ctx, images.sprites.pc, pcx, pcy, 34);
    else drawSprite(ctx, SPRITES.pc, pcx, pcy);
    // NPCs
    for (const pin of scene.pins) {
      if (pin.type !== 'npc') continue;
      const id = pin.npc;
      if (images.sprites[id]) drawImageSprite(ctx, images.sprites[id], pin.x, pin.y, SPRITE_HEIGHT[id] || 30);
      else drawSprite(ctx, SPRITES[id] || SPRITES.vex, pin.x, pin.y);
    }
    const overlay = OVERLAYS[scene.background];
    if (overlay && !images.background) overlay(ctx, frame);
    for (const pin of scene.pins) {
      if (pin.type === 'prop') marker(ctx, pin.x, pin.y, frame, pin.locked ? 'grey3' : 'gold');
      if (pin.type === 'exit') marker(ctx, pin.x, pin.y, frame, pin.locked ? 'grey3' : 'snow1');
    }
  }

  window.YuleArt = { drawFrame, W, H, PALETTE: P, SPRITES };
})();
