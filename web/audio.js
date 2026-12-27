/* Voice lines. Plays whatever pre-baked audio exists under /static/audio and
 * never blocks the game: missing files and blocked autoplay are silent. */
(function () {
  const KEY = 'yule-muted';
  let muted = false;
  try { muted = localStorage.getItem(KEY) === '1'; } catch (_) { /* private mode */ }
  let current = null;
  let unlocked = false;
  const unlock = () => { unlocked = true; document.removeEventListener('pointerdown', unlock); };
  document.addEventListener('pointerdown', unlock);

  function play(url) {
    if (!url || muted) return;
    try {
      if (current) current.pause();
      const player = new Audio(url);
      player.volume = 0.9;
      current = player;
      const started = player.play();
      if (started && started.catch) started.catch(() => { /* autoplay blocked until the first click */ });
    } catch (err) { /* audio is decoration; never let it break a turn */ }
  }
  function setMuted(value) {
    muted = !!value;
    try { localStorage.setItem(KEY, muted ? '1' : '0'); } catch (_) { /* ignore */ }
    if (muted && current) current.pause();
  }
  window.YuleAudio = { play, isMuted: () => muted, setMuted, isUnlocked: () => unlocked };
})();
