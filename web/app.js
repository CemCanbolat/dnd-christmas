/* UI logic for The Yule Files. Talks to the FastAPI backend; the server owns all state. */
(function () {
  const $ = (sel, root) => (root || document).querySelector(sel);
  const S = { view: null, busy: false, talking: null, historyCount: 0, diceTimer: 0, lastAudio: null, ttsCache: new Map(), ttsBusy: false };

  // ---------------------------------------------------------------- utils
  function esc(text) {
    return String(text == null ? '' : text).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }
  function status(message) {
    const targets = [$('#title-status'), $('#settings-status')];
    for (const el of targets) if (el) el.textContent = '';
    const inGame = S.view && !$('#game-screen').classList.contains('hidden');
    if (!message) return;
    if (inGame) {
      let bar = $('#game-status');
      if (!bar) { bar = document.createElement('div'); bar.id = 'game-status'; bar.className = 'status'; $('#game-screen .topbar').appendChild(bar); }
      bar.textContent = message;
      clearTimeout(bar._timer);
      bar._timer = setTimeout(() => { bar.textContent = ''; }, 5000);
    } else {
      $('#title-status').textContent = message;
    }
  }
  async function api(path, body) {
    const options = body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {};
    const response = await fetch(path, options);
    if (!response.ok) {
      let detail = response.statusText;
      try { detail = (await response.json()).detail || detail; } catch (_) { /* keep statusText */ }
      throw new Error(detail);
    }
    return response.json();
  }
  function setBusy(flag) {
    S.busy = flag;
    $('#busy').classList.toggle('hidden', !flag);
    $('#free-form button').disabled = flag;
    $('#free-input').disabled = flag;
  }
  function show(id) {
    document.querySelectorAll('.screen').forEach((el) => el.classList.add('hidden'));
    $('#' + id).classList.remove('hidden');
  }

  // ---------------------------------------------------------------- title
  async function bootstrap() {
    const b = await api('/api/bootstrap');
    $('#btn-continue').classList.toggle('hidden', !b.has_save);
    $('#title-status').textContent = b.online
      ? 'GM online: ' + b.model + ' @ ' + b.base_url
      : 'GM offline: authored text only. Add an API key in Settings for the full voice.';
    if (b.last_error && !b.online) $('#title-status').textContent += ' (' + b.last_error + ')';
    if (b.actor_online) $('#title-status').textContent += ' · NPC actor: ' + b.actor_model;
    fillSettings(b.settings);
    return b;
  }
  async function newGame() {
    if (S.view && !$('#game-screen').classList.contains('hidden')) return;
    const name = $('#pc-name').value.trim();
    const result = await api('/api/new', { name });
    enterGame(result.view);
  }
  async function continueGame() {
    const result = await api('/api/state');
    enterGame(result.view);
  }
  function enterGame(view) {
    S.view = view;
    show('game-screen');
    if (view.phase === 'epilogue') return showEnding(view);
    S.talking = null;
    S.historyCount = 0;
    S.lastAudio = null;
    $('#history').innerHTML = '';
    applyViewport(view);
    renderAll();
    playLatestAudio();
  }

  // ------------------------------------------------------------ rendering
  function renderAll() {
    renderTop();
    renderHistory();
    renderPins();
    renderActions();
    renderSide();
  }
  function renderTop() {
    const v = S.view;
    $('#scene-name').textContent = v.scene.name;
    const meter = $('#suspicion-meter');
    meter.innerHTML = '';
    for (let i = 0; i < v.suspicion.max; i++) {
      const seg = document.createElement('i');
      if (i < v.suspicion.value) seg.className = 'on' + (i >= 9 ? ' max' : i >= 5 ? ' hot' : '');
      meter.appendChild(seg);
    }
    $('#suspicion-status').textContent = v.suspicion.value + '/10 · ' + v.suspicion.label;
    const act = v.act || {};
    $('#act-label').innerHTML = (v.acts || []).map((a) => '<i class="' + (a.id === act.id ? 'on' : a.id < act.id ? 'done' : '') + '"></i>').join('') + '<span>' + esc(act.title || '') + '</span>';
    $('#tikkies').textContent = v.tikkies.count ? 'Tikkies: ' + v.tikkies.count + ' open · EUR ' + v.tikkies.total.toFixed(2) : '';
  }
  function entryEl(e) {
    const div = document.createElement('div');
    div.className = 'entry ' + e.kind;
    if (e.kind === 'scene') div.innerHTML = '<div class="scene-name">' + esc(e.scene) + '</div><p>' + esc(e.text) + '</p>';
    else if (e.kind === 'npc') {
      const lines = Array.isArray(e.lines) ? e.lines : String(e.text || '').split('\n').map((l) => ({ text: l }));
      div.innerHTML = '<div class="speaker">' + esc(e.speaker) + '</div>' + (e.roll ? rollChip(e.roll) : '')
        + lines.map((l) => (l.action ? '<em class="action-beat">' + esc(l.action) + '</em>' : '') + '<p>“' + esc(l.text) + '”</p>').join('');
    }
    else if (e.kind === 'system' || e.kind === 'prop') div.innerHTML = '<p>' + esc(e.text) + '</p>';
    else if (e.kind === 'you') div.innerHTML = '<div class="you">' + esc(e.text) + '</div>' + (e.roll ? rollChip(e.roll) : '');
    else if (e.kind === 'act') div.innerHTML = '<div class="act-title">' + esc(e.title) + '</div><p>' + esc(e.text) + '</p>';
    else div.innerHTML = (e.action ? '<div class="you">' + esc(e.action) + '</div>' : '') + (e.roll ? rollChip(e.roll) : '') + (e.enemy_turn ? enemyChip(e.enemy_turn) : '') + '<p>' + esc(e.text) + '</p>';
    return div;
  }
  function rollChip(r) {
    const vs = r.vs || 'DC';
    const rolls = r.rolls && r.rolls.length > 1 ? 'adv (' + r.rolls.join('/') + ') ' : '';
    const outcome = r.hit !== undefined ? (r.hit ? ' · HIT ' + r.damage : ' · MISS') : '';
    return '<div class="roll ' + r.tier + '">' + esc(r.skill) + ' · ' + rolls + 'd20 ' + r.d20 + ' ' + (r.mod >= 0 ? '+' : '') + r.mod + ' = ' + r.total + ' vs ' + vs + ' ' + r.dc + ' · ' + esc(r.label) + outcome + '</div>';
  }
  function enemyChip(et) {
    const bonus = et.total - et.d20;
    return '<div class="roll enemy">' + esc(et.enemy) + ' · d20 ' + et.d20 + ' ' + (bonus >= 0 ? '+' : '') + bonus + ' = ' + et.total + ' vs AC ' + et.target + ' · ' + (et.hit ? 'HIT for ' + et.damage : 'miss') + '</div>';
  }
  function renderHistory() {
    const el = $('#history');
    const hist = S.view.history;
    if (S.historyCount > hist.length) { el.innerHTML = ''; S.historyCount = 0; }
    for (let i = S.historyCount; i < hist.length; i++) el.appendChild(entryEl(hist[i]));
    S.historyCount = hist.length;
    el.scrollTop = el.scrollHeight;
  }
  function renderPins() {
    applyViewport(S.view);
    // Rebuilding the pins would drop a focused button and send the focus ring
    // to the next pin, so blur whatever was clicked first.
    if (document.activeElement && document.activeElement.closest && document.activeElement.closest('#pins')) document.activeElement.blur();
    YuleViewport.render(S.view, {
      onExit: (pin) => (pin.locked ? status(pin.locked_text || 'Not yet.') : move(pin.id)),
    });
  }
  // Plays the newest history entry that has a pre-baked voice line, once per entry.
  function playLatestAudio() {
    if (!window.YuleAudio) return;
    const hist = (S.view && S.view.history) || [];
    for (let i = hist.length - 1; i >= 0; i--) {
      const entry = hist[i];
      if (entry.audio_url) {
        if (entry.audio_url !== S.lastAudio) { S.lastAudio = entry.audio_url; YuleAudio.play(entry.audio_url); }
        return;
      }
      if (entry.tts) { speak(entry); return; }
    }
  }
  // Live TTS for a line without a pre-baked file. Never blocks a turn; silent on any failure.
  async function speak(entry) {
    if (YuleAudio.isMuted()) return; // muted means no request, not just no sound
    const key = entry.tts.voice + '|' + entry.tts.text;
    if (key === S.lastAudio) return;
    S.lastAudio = key;
    if (S.ttsCache.has(key)) { YuleAudio.play(S.ttsCache.get(key)); return; }
    if (S.ttsBusy) return;
    S.ttsBusy = true;
    try {
      const query = new URLSearchParams({ text: entry.tts.text, voice: entry.tts.voice });
      const response = await fetch('/api/audio/text?' + query.toString());
      if (response.ok) {
        const url = URL.createObjectURL(await response.blob());
        S.ttsCache.set(key, url);
        YuleAudio.play(url);
      }
    } catch (err) { /* audio is decoration */ } finally { S.ttsBusy = false; }
  }
  function applyViewport(view) {
    const wrap = $('#viewport');
    const aspect = (view.viewport && view.viewport.aspect) || '16 / 9';
    const parts = aspect.split('/').map((n) => parseFloat(n));
    wrap.style.setProperty('--ar-w', parts[0]);
    wrap.style.setProperty('--ar-h', parts[1]);
  }
  function actionButton(action, onClick) {
    const b = document.createElement('button');
    b.className = 'action';
    const mod = action.modifier != null ? ' ' + (action.modifier >= 0 ? '+' : '') + action.modifier : '';
    const tag = action.kind === 'talk' ? 'talk' : action.kind === 'prop' ? 'look' : null;
    b.innerHTML = '<span class="label">' + esc(action.label) + '</span>' + (action.skill ? '<span class="skill">' + esc(action.skill) + mod + '</span>' : tag ? '<span class="skill">' + tag + '</span>' : '');
    b.onclick = onClick;
    return b;
  }
  function dispatch(action) {
    if (action.kind === 'talk') return openDialogue(action.npc);
    if (action.kind === 'prop') return inspectProp(action.prop);
    return act(action.id);
  }
  function renderActions() {
    const box = $('#actions');
    box.innerHTML = '';
    const v = S.view;
    const banner = $('#forced-banner');
    if (v.forced && v.forced_text) { banner.textContent = v.forced_text; banner.classList.remove('hidden'); }
    else banner.classList.add('hidden');
    if (v.combat) {
      const head = document.createElement('div');
      head.className = 'combat-head';
      head.textContent = 'FIGHT · ' + v.combat.name + ' ' + v.combat.hp + '/' + v.combat.max_hp + ' HP · round ' + v.combat.round;
      box.appendChild(head);
    }
    if (S.talking) return renderTalk(S.talkOptions, S.talking);
    for (const action of v.actions) box.appendChild(actionButton(action, () => dispatch(action)));
  }
  function skillMod(pc, skill) {
    const ability = pc.skills[skill];
    let mod = pc.abilities[ability].mod;
    if (pc.proficient.includes(skill)) mod += pc.prof_bonus;
    return mod;
  }
  function renderSide() {
    const v = S.view;
    const pc = v.pc;
    $('#pc-panel').innerHTML =
      '<h3>' + esc(pc.name) + '<small>' + esc(pc.class) + '</small></h3>' +
      '<div class="bars"><div class="bar hp"><span style="width:' + (pc.hp / pc.max_hp) * 100 + '%"></span><em>HP ' + pc.hp + '/' + pc.max_hp + '</em></div></div>' +
      '<div class="quick">AC ' + pc.ac + ' (' + esc(pc.ac_reason || '') + ') · Prof +' + pc.prof_bonus + '</div>' +
      '<div class="abilities">' + Object.keys(pc.abilities).map((k) => '<span title="' + k + '">' + k + ' ' + (pc.abilities[k].mod >= 0 ? '+' : '') + pc.abilities[k].mod + '</span>').join('') + '</div>' +
      '<div class="skills">' + Object.keys(pc.skills).map((s) => '<span class="' + (pc.proficient.includes(s) ? 'prof' : '') + '">' + esc(s) + ' ' + (skillMod(pc, s) >= 0 ? '+' : '') + skillMod(pc, s) + '</span>').join('') + '</div>' +
      '<div class="tricks">' + pc.tricks.map((t) => '<details><summary>' + esc(t.name) + '</summary><p>' + esc(t.text) + '</p></details>').join('') + '</div>';
    const inv = $('#inventory');
    inv.innerHTML = '';
    if (!v.inventory.length) inv.innerHTML = '<p class="empty">Pockets full of forms.</p>';
    for (const item of v.inventory) {
      const row = document.createElement('div');
      row.className = 'item';
      row.innerHTML = '<div class="name">' + esc(item.name) + ' <span class="qty">×' + item.qty + '</span><small>' + esc(item.description) + '</small></div>';
      for (const use of item.uses) {
        const b = document.createElement('button');
        b.textContent = use.label;
        b.onclick = () => useItem(item.id, use.id);
        row.appendChild(b);
      }
      inv.appendChild(row);
    }
    $('#log').innerHTML = v.log.length ? v.log.map((l) => '<div>' + esc(l) + '</div>').join('') : '<p class="empty">Nothing on record. Yet.</p>';
  }

  // -------------------------------------------------------------- dialogue
  async function openDialogue(npcId) {
    if (S.busy) return;
    setBusy(true);
    try {
      S.talking = npcId;
      S.talkOptions = await api('/api/dialogue?npc=' + encodeURIComponent(npcId));
      renderActions();
    } catch (err) { status(err.message); }
    finally { setBusy(false); }
  }
  function renderTalk(options, npcId) {
    const box = $('#actions');
    box.innerHTML = '';
    const head = document.createElement('div');
    head.className = 'talk-head';
    head.innerHTML = '<strong>' + esc(options.npc.name) + '</strong>' + (options.clammed && options.clam_line ? '<p class="clam">' + esc(options.clam_line) + '</p>' : '');
    box.appendChild(head);
    for (const topic of options.topics) {
      const action = { label: topic.label, skill: topic.skill, modifier: topic.skill ? skillMod(S.view.pc, topic.skill) : null };
      box.appendChild(actionButton(action, () => talk(npcId, topic.id)));
    }
    if (!options.topics.length) { const p = document.createElement('p'); p.className = 'muted'; p.textContent = 'Nothing more to say.'; box.appendChild(p); }
    const back = document.createElement('button');
    back.className = 'action back';
    back.textContent = 'Step back';
    back.onclick = () => { S.talking = null; renderActions(); };
    box.appendChild(back);
  }
  async function talk(npcId, topicId) {
    if (S.busy) return;
    setBusy(true);
    try {
      const r = await api('/api/dialogue?npc=' + encodeURIComponent(npcId) + '&topic=' + encodeURIComponent(topicId));
      S.view = r.view;
      if (r.roll) showDice(r.roll);
      renderTop(); renderPins(); renderSide(); renderHistory();
      playLatestAudio();
      S.talkOptions = r.options;
      renderTalk(r.options, npcId);
      if (r.view.phase === 'epilogue') showEnding(r.view);
    } catch (err) { status(err.message); }
    finally { setBusy(false); }
  }

  // ---------------------------------------------------------------- props
  async function inspectProp(pinId) {
    if (S.busy) return;
    setBusy(true);
    try {
      const r = await api('/api/prop?pin=' + encodeURIComponent(pinId));
      S.view = r.view;
      renderHistory(); renderTop(); renderSide(); renderPins();
    } catch (err) { status(err.message); }
    finally { setBusy(false); }
  }

  // ----------------------------------------------------------------- items
  async function useItem(itemId, useId) {
    if (S.busy) return;
    setBusy(true);
    try {
      const r = await api('/api/item', { item: itemId, use: useId });
      S.view = r.view;
      renderHistory(); renderTop(); renderSide(); renderActions();
    } catch (err) { status(err.message); }
    finally { setBusy(false); }
  }

  // ----------------------------------------------------------------- moves
  async function move(pinId) {
    if (S.busy) return;
    setBusy(true);
    try {
      const r = await api('/api/move', { pin_id: pinId });
      if (r.view) {
        S.view = r.view;
        S.talking = null;
        renderAll();
        playLatestAudio();
      }
      if (!r.ok) status(r.reason || 'Not yet.');
    } catch (err) { status(err.message); }
    finally { setBusy(false); }
  }

  // ----------------------------------------------------------------- turns
  async function act(actionId) {
    await turn({ kind: 'action', action_id: actionId });
  }
  async function freeAct(text, skill) {
    await turn({ kind: 'free', text, skill: skill || null });
  }
  async function readSSE(response, onEvent) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let index;
      while ((index = buffer.indexOf('\n\n')) >= 0) {
        const block = buffer.slice(0, index);
        buffer = buffer.slice(index + 2);
        let event = 'message';
        let data = '';
        for (const line of block.split('\n')) {
          if (line.startsWith('event:')) event = line.slice(6).trim();
          else if (line.startsWith('data:')) data += line.slice(5).trimStart();
        }
        if (data) onEvent(event, JSON.parse(data));
      }
    }
  }
  async function turn(payload) {
    if (S.busy) return;
    const text = payload.kind === 'free' ? (payload.text || '').trim() : '';
    if (payload.kind === 'free' && !text) return;
    setBusy(true);
    S.talking = null;
    const history = $('#history');
    let live = null;
    try {
      const response = await fetch('/api/turn', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
      if (!response.ok) {
        let detail = response.statusText;
        try { detail = (await response.json()).detail || detail; } catch (_) { /* ignore */ }
        throw new Error(detail);
      }
      live = entryEl({ kind: 'narration', text: '', action: null, roll: null });
      live.style.display = 'none';
      let cursor = live;
      history.appendChild(live);
      history.scrollTop = history.scrollHeight;
      await readSSE(response, (event, data) => {
        if (event === 'topic') {
          for (const line of data.lines || []) { const el = entryEl({ kind: 'npc', speaker: line.name, lines: [{ text: line.text, action: line.action || '' }] }); cursor.after(el); cursor = el; }
          history.scrollTop = history.scrollHeight;
        } else if (event === 'lines') {
          for (const line of data.lines || []) { const el = entryEl({ kind: 'npc', speaker: line.name, lines: [{ text: line.text, action: line.action || '' }] }); cursor.after(el); cursor = el; }
          history.scrollTop = history.scrollHeight;
        } else if (event === 'roll') {
          if (data.roll) showDice(data.roll);
          const holder = document.createElement('div');
          holder.className = 'live-head';
          if (data.action && data.action.raw) holder.innerHTML += '<div class="you">' + esc(data.action.raw) + '</div>';
          if (data.roll) holder.innerHTML += rollChip(data.roll);
          const head = document.createElement('div');
          head.className = 'entry narration head';
          head.appendChild(holder);
          live.before(head);
          history.scrollTop = history.scrollHeight;
        } else if (event === 'delta') {
          live.style.display = '';
          live.querySelector('p:last-child').textContent += data.text;
          history.scrollTop = history.scrollHeight;
        } else if (event === 'reset') {
          live.querySelector('p:last-child').textContent = '';
        } else if (event === 'warning') {
          status(data.message);
        } else if (event === 'done') {
          S.view = data.view;
          if (data.view.phase === 'epilogue') { showEnding(data.view); return; }
          S.historyCount = 0;
          history.innerHTML = '';
          renderAll();
          playLatestAudio();
          if (data.source === 'offline') status('GM offline: authored text. Add an API key in Settings for the full voice.');
        }
      });
    } catch (err) {
      if (live) live.remove();
      status(err.message);
    } finally {
      setBusy(false);
    }
  }
  function showDice(roll) {
    const el = $('#dice-popup');
    const vs = roll.vs || 'DC';
    const rolls = roll.rolls && roll.rolls.length > 1 ? 'advantage (' + roll.rolls.join(', ') + ') · ' : '';
    const outcome = roll.hit !== undefined ? '<div class="detail">' + (roll.hit ? 'HIT for ' + roll.damage : 'MISS') + '</div>' : '';
    el.className = 'dice-popup tier-' + roll.tier;
    el.innerHTML = '<div class="d20"><span>' + roll.d20 + '</span></div>' +
      '<div class="detail">' + esc(roll.skill) + ' · ' + rolls + (roll.mod >= 0 ? '+' : '') + roll.mod + ' = <b>' + roll.total + '</b> vs ' + vs + ' ' + roll.dc + '</div>' +
      '<div class="tier">' + esc(roll.label) + '</div>' + outcome;
    clearTimeout(S.diceTimer);
    S.diceTimer = setTimeout(() => el.classList.add('hidden'), 2800);
  }

  // ---------------------------------------------------------------- ending
  function showEnding(view) {
    show('ending-screen');
    const e = view.epilogue || { ending: {}, hq_reply: '' };
    const st = view.stats || {};
    $('#ending-body').innerHTML =
      '<p class="kicker">Form 25-B filed on turn ' + view.turn + '</p>' +
      '<h2>' + esc(e.ending.title || '') + '</h2>' +
      '<p class="ending-text">' + esc(e.ending.text || '') + '</p>' +
      '<pre class="hq">' + esc(e.hq_reply) + '</pre>' +
      '<div class="stats"><span>Nat 20s <b>' + (st.crit_success || 0) + '</b></span><span>Nat 1s <b>' + (st.crit_fail || 0) + '</b></span><span>Cookies eaten <b>' + (st.cookies || 0) + '</b></span><span>Tikkies <b>' + (st.tikkies || 0) + '</b></span><span>Suspicion <b>' + view.suspicion.value + '/10</b></span></div>' +
      '<button id="btn-ending-title" class="primary">Back to title</button>';
    $('#btn-ending-title').onclick = () => { show('title-screen'); bootstrap().catch((err) => status(err.message)); };
  }

  // --------------------------------------------------------------- settings
  function fillSettings(s) {
    $('#set-base-url').value = s.base_url || '';
    $('#set-model').value = s.model || '';
    $('#set-arbiter-model').value = s.arbiter_model || '';
    $('#set-actor-model').value = s.actor_model || '';
    $('#set-actor-base-url').value = s.actor_base_url || '';
    $('#set-actor-api-key').value = '';
    $('#set-actor-api-key').placeholder = s.actor_api_key_set ? 'saved: ' + s.actor_api_key_masked + ' (blank keeps it)' : (s.actor_base_url ? 'needed for that endpoint' : 'blank = narrator key');
    $('#set-actor-temp').value = s.actor_temp;
    $('#set-actor-max-tokens').value = s.actor_max_tokens;
    $('#set-actor-json-mode').checked = !!s.actor_json_mode;
    $('#set-tts-enabled').checked = !!s.tts_enabled;
    $('#set-elevenlabs-key').value = '';
    $('#set-elevenlabs-key').placeholder = s.elevenlabs_api_key_set ? 'saved: ' + s.elevenlabs_api_key_masked + ' (blank keeps it)' : 'sk-...';
    $('#set-elevenlabs-model').value = s.elevenlabs_model || '';
    $('#set-tts-narrator-voice').value = s.tts_narrator_voice || '';
    $('#set-tts-max-chars').value = s.tts_max_chars;
    $('#set-tts-timeout').value = s.tts_timeout;
    $('#set-tts-npc-voices').value = JSON.stringify(s.tts_npc_voices || {});
    $('#set-api-key').value = '';
    $('#set-api-key').placeholder = s.api_key_set ? 'saved: ' + s.api_key_masked + ' (blank keeps it)' : 'sk-...';
    $('#set-narrator-temp').value = s.narrator_temp;
    $('#set-narrator-max-tokens').value = s.narrator_max_tokens;
    $('#set-presence-penalty').value = s.presence_penalty;
    $('#set-frequency-penalty').value = s.frequency_penalty;
    $('#set-history-window').value = s.history_window;
    $('#set-arbiter-temp').value = s.arbiter_temp;
    $('#set-arbiter-json-mode').checked = !!s.arbiter_json_mode;
  }
  async function saveSettings() {
    const body = {
      base_url: $('#set-base-url').value.trim(),
      api_key: $('#set-api-key').value.trim(),
      model: $('#set-model').value.trim(),
      arbiter_model: $('#set-arbiter-model').value.trim(),
      actor_model: $('#set-actor-model').value.trim(),
      actor_base_url: $('#set-actor-base-url').value.trim(),
      actor_api_key: $('#set-actor-api-key').value.trim(),
      actor_temp: parseFloat($('#set-actor-temp').value),
      actor_max_tokens: parseInt($('#set-actor-max-tokens').value, 10),
      actor_json_mode: $('#set-actor-json-mode').checked,
      tts_enabled: $('#set-tts-enabled').checked,
      elevenlabs_api_key: $('#set-elevenlabs-key').value.trim(),
      elevenlabs_model: $('#set-elevenlabs-model').value.trim(),
      tts_narrator_voice: $('#set-tts-narrator-voice').value.trim(),
      tts_max_chars: parseInt($('#set-tts-max-chars').value, 10),
      tts_timeout: parseInt($('#set-tts-timeout').value, 10),
      tts_npc_voices: $('#set-tts-npc-voices').value.trim(),
      narrator_temp: parseFloat($('#set-narrator-temp').value),
      narrator_max_tokens: parseInt($('#set-narrator-max-tokens').value, 10),
      presence_penalty: parseFloat($('#set-presence-penalty').value),
      frequency_penalty: parseFloat($('#set-frequency-penalty').value),
      history_window: parseInt($('#set-history-window').value, 10),
      arbiter_temp: parseFloat($('#set-arbiter-temp').value),
      arbiter_json_mode: $('#set-arbiter-json-mode').checked,
    };
    try {
      const r = await api('/api/settings', body);
      fillSettings(r.settings);
      $('#settings-status').textContent = r.online ? 'GM online: ' + r.settings.model : 'Saved. GM is offline (no key or model).';
      if (r.actor_online) $('#settings-status').textContent += ' · NPC actor: ' + r.settings.actor_model;
      if (r.settings.tts_enabled) $('#settings-status').textContent += r.settings.elevenlabs_api_key_set && r.settings.tts_narrator_voice ? ' · TTS on' : ' · TTS needs a key and a narrator voice';
      bootstrap().catch(() => {});
    } catch (err) { $('#settings-status').textContent = err.message; }
  }

  // ------------------------------------------------------------------ wiring
  $('#btn-new').onclick = () => newGame().catch((err) => status(err.message));
  $('#btn-continue').onclick = () => continueGame().catch((err) => status(err.message));
  $('#btn-settings-title').onclick = () => $('#settings-modal').classList.remove('hidden');
  $('#btn-settings-game').onclick = () => $('#settings-modal').classList.remove('hidden');
  $('#btn-settings-close').onclick = () => $('#settings-modal').classList.add('hidden');
  $('#btn-settings-save').onclick = saveSettings;
  $('#btn-title').onclick = () => { show('title-screen'); bootstrap().catch((err) => status(err.message)); };
  $('#btn-sheet').onclick = () => {
    const pc = S.view.pc;
    $('#sheet-body').innerHTML = $('#pc-panel').innerHTML + '<div class="row"><button id="btn-sheet-close" class="primary">Close</button></div>';
    $('#sheet-modal').classList.remove('hidden');
    $('#btn-sheet-close').onclick = () => $('#sheet-modal').classList.add('hidden');
  };
  $('#free-form').onsubmit = (event) => {
    event.preventDefault();
    const text = $('#free-input').value;
    const skill = $('#skill-select').value || null;
    $('#free-input').value = '';
    $('#skill-select').value = '';
    freeAct(text, skill);
  };
  YuleViewport.initControls();
  const muteBtn = $('#btn-mute');
  function renderMute() {
    if (!muteBtn || !window.YuleAudio) return;
    const muted = YuleAudio.isMuted();
    muteBtn.textContent = muted ? '🔇' : '🔊';
    muteBtn.classList.toggle('muted', muted);
    muteBtn.title = muted ? 'Voice lines off' : 'Voice lines on';
  }
  if (muteBtn) muteBtn.onclick = () => { YuleAudio.setMuted(!YuleAudio.isMuted()); renderMute(); };
  renderMute();
  document.querySelectorAll('.modal').forEach((m) => m.addEventListener('click', (event) => { if (event.target === m) m.classList.add('hidden'); }));
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') document.querySelectorAll('.modal').forEach((m) => m.classList.add('hidden')); });

  bootstrap().catch((err) => status(err.message));
})();
