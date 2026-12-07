window.ChessSound = (() => {
  let ctx = null;
  let enabled = true;

  function ensureCtx() {
    if (!ctx) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (AC) ctx = new AC();
    }
    if (ctx && ctx.state === "suspended") ctx.resume();
    return ctx;
  }

  function tone(freq, dur, type = "triangle", gainVal = 0.08, delay = 0) {
    if (!enabled) return;
    const ac = ensureCtx();
    if (!ac) return;
    const t = ac.currentTime + delay;
    const osc = ac.createOscillator();
    const gain = ac.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, t);
    gain.gain.setValueAtTime(gainVal, t);
    gain.gain.exponentialRampToValueAtTime(0.001, t + dur);
    osc.connect(gain);
    gain.connect(ac.destination);
    osc.start(t);
    osc.stop(t + dur);
  }

  function play(kind) {
    if (kind === "move") {
      tone(190, 0.07, "triangle", 0.09);
    } else if (kind === "capture") {
      tone(290, 0.06, "sawtooth", 0.07);
      tone(150, 0.09, "triangle", 0.08, 0.03);
    } else if (kind === "check") {
      tone(520, 0.11, "sine", 0.08);
      tone(740, 0.14, "sine", 0.07, 0.06);
    } else if (kind === "finish") {
      tone(392, 0.12, "triangle", 0.09);
      tone(523, 0.12, "triangle", 0.09, 0.09);
      tone(659, 0.22, "triangle", 0.10, 0.18);
    }
  }

  function toggle() {
    enabled = !enabled;
    return enabled;
  }

  return { play, toggle };
})();
