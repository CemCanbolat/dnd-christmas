/* Voice lines. Plays pre-baked files and synthesised lines one after another
 * and never blocks the game: missing files and blocked autoplay are silent, and
 * the queue can cut the current line short when newer lines arrive. */
(function () {
  const KEY = 'yule-muted';
  let muted = false;
  try { muted = localStorage.getItem(KEY) === '1'; } catch (_) { /* private mode */ }
  let current = null;
  let finish = null;      // resolves the promise awaiting the current line
  let unlocked = false;
  const unlock = () => { unlocked = true; document.removeEventListener('pointerdown', unlock); };
  document.addEventListener('pointerdown', unlock);

  // Resolves when the line has finished, failed, was stopped, or is muted.
  function play(url) {
    return new Promise((resolve) => {
      if (!url || muted) return resolve();
      try {
        if (current) current.pause();
        const player = new Audio(url);
        player.volume = 0.9;
        current = player;
        const done = () => {
          if (finish !== done) return; // a line that was already stopped ending late
          finish = null;
          if (current === player) current = null;
          resolve();
        };
        finish = done;
        player.onended = done;
        player.onerror = done;
        const started = player.play();
        if (started && started.catch) started.catch(done); // autoplay blocked until the first click
      } catch (err) { resolve(); /* audio is decoration; never let it break a turn */ }
    });
  }
  // Ends the current line now so the queue moves on to what is new.
  function stop() {
    if (current) current.pause();
    if (finish) finish();
  }
  function setMuted(value) {
    muted = !!value;
    try { localStorage.setItem(KEY, muted ? '1' : '0'); } catch (_) { /* ignore */ }
    if (muted) stop();
  }
  window.YuleAudio = { play, stop, isMuted: () => muted, setMuted, isUnlocked: () => unlocked };
})();
