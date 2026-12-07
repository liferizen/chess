(() => {
  const FILES = "abcdefgh";
  const RANKS = "87654321";

  let state = null;
  let flipped = false;
  let selectedSq = null;
  let pendingPromo = null;
  let busy = false;
  let dragFrom = null;

  let clocks = { w: 300, b: 300, inc: 0, unlimited: false };
  let clockTimer = null;

  const $ = (id) => document.getElementById(id);

  function fmtClock(sec) {
    if (clocks.unlimited) return "--:--";
    const s = Math.max(0, Math.floor(sec));
    return `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
  }

  function resetClocks() {
    const raw = $("clockSel").value;
    const [base, inc] = raw.split("+").map(Number);
    clocks = { w: base, b: base, inc, unlimited: base === 0 };
    updateClockUi();
    if (clockTimer) clearInterval(clockTimer);
    clockTimer = setInterval(() => {
      if (!state || clocks.unlimited || busy) return;
      if (state.status !== "playing" && state.status !== "check") return;
      const side = state.turn;
      if (clocks[side] > 0) {
        clocks[side] = Math.max(0, clocks[side] - 1);
        updateClockUi();
      }
    }, 1000);
  }

  function updateClockUi() {
    if (!state) return;
    const topColor = flipped ? "w" : "b";
    const botColor = flipped ? "b" : "w";
    $("topClock").textContent = fmtClock(clocks[topColor]);
    $("botClock").textContent = fmtClock(clocks[botColor]);
    $("topPlayerBar").classList.toggle("active-turn", state.turn === topColor && (state.status === "playing" || state.status === "check"));
    $("botPlayerBar").classList.toggle("active-turn", state.turn === botColor && (state.status === "playing" || state.status === "check"));
  }

  function sqToRowCol(sq) {
    return [RANKS.indexOf(sq[1]), FILES.indexOf(sq[0])];
  }

  function rowColToSq(r, c) {
    return FILES[c] + RANKS[r];
  }

  function legalFrom(sq) {
    return (state && state.legal && state.legal[sq]) || [];
  }

  function sqRect(sq) {
    const el = document.querySelector(`[data-sq="${sq}"]`);
    return el ? el.getBoundingClientRect() : null;
  }

  function animateGlide(mv) {
    if (!mv) return;
    const rFrom = sqRect(mv.from);
    const rTo = sqRect(mv.to);
    if (!rFrom || !rTo) return;

    const dstWrap = document.querySelector(`[data-sq="${mv.to}"] .piece-wrap`);
    if (dstWrap) dstWrap.classList.add("hidden-temp");

    const flyer = document.createElement("div");
    flyer.className = "flying-piece";
    flyer.style.left = `${rFrom.left + rFrom.width * 0.09}px`;
    flyer.style.top = `${rFrom.top + rFrom.height * 0.09}px`;
    flyer.style.width = `${rFrom.width * 0.82}px`;
    flyer.style.height = `${rFrom.height * 0.82}px`;
    flyer.innerHTML = window.ChessPieces.renderSvg(mv.piece);
    document.body.appendChild(flyer);

    requestAnimationFrame(() => {
      const dx = rTo.left - rFrom.left;
      const dy = rTo.top - rFrom.top;
      flyer.style.transform = `translate3d(${dx}px, ${dy}px, 0)`;
    });

    if (mv.captured) {
      const burst = document.createElement("div");
      burst.className = "capture-burst";
      burst.style.left = `${rTo.left + rTo.width * 0.15}px`;
      burst.style.top = `${rTo.top + rTo.height * 0.15}px`;
      burst.style.width = `${rTo.width * 0.7}px`;
      burst.style.height = `${rTo.height * 0.7}px`;
      document.body.appendChild(burst);
      setTimeout(() => burst.remove(), 340);
    }

    setTimeout(() => {
      flyer.remove();
      if (dstWrap) dstWrap.classList.remove("hidden-temp");
    }, 215);
  }

  function renderBoard() {
    if (!state) return;
    const gridEl = $("boardGrid");
    const lastMv = state.moves.length ? state.moves[state.moves.length - 1] : null;
    const targets = selectedSq ? legalFrom(selectedSq) : [];
    const targetMap = new Map();
    targets.forEach((m) => targetMap.set(m.to, m));

    const cells = [];
    for (let vr = 0; vr < 8; vr++) {
      for (let vc = 0; vc < 8; vc++) {
        const r = flipped ? 7 - vr : vr;
        const c = flipped ? 7 - vc : vc;
        const sq = rowColToSq(r, c);
        const piece = state.grid[r][c];
        const isLight = (r + c) % 2 === 0;

        let cls = `sq ${isLight ? "light" : "dark"}`;
        if (lastMv && (lastMv.from === sq || lastMv.to === sq)) cls += " last-move";
        if (selectedSq === sq) cls += " selected";
        if (state.king_check === sq) cls += " in-check";

        let inner = "";
        if (vc === 0) inner += `<span class="coord-rank">${RANKS[r]}</span>`;
        if (vr === 7) inner += `<span class="coord-file">${FILES[c]}</span>`;

        if (piece) {
          inner += `<div class="piece-wrap" draggable="true" data-piece="${piece}">${window.ChessPieces.renderSvg(piece)}</div>`;
        }
        if (targetMap.has(sq)) {
          inner += piece ? '<span class="legal-ring"></span>' : '<span class="legal-dot"></span>';
        }

        cells.push(`<div class="${cls}" data-sq="${sq}">${inner}</div>`);
      }
    }
    gridEl.innerHTML = cells.join("");

    gridEl.querySelectorAll(".sq").forEach((sqEl) => {
      const sq = sqEl.dataset.sq;
      sqEl.addEventListener("click", () => onSquareClick(sq));
      sqEl.addEventListener("dragstart", (e) => {
        const [r, c] = sqToRowCol(sq);
        const p = state.grid[r][c];
        if (!p || !canControlPiece(p)) {
          e.preventDefault();
          return;
        }
        dragFrom = sq;
        selectedSq = sq;
        e.dataTransfer.effectAllowed = "move";
        e.dataTransfer.setData("text/plain", sq);
        setTimeout(renderBoard, 0);
      });
      sqEl.addEventListener("dragover", (e) => e.preventDefault());
      sqEl.addEventListener("drop", (e) => {
        e.preventDefault();
        const fromSq = dragFrom || e.dataTransfer.getData("text/plain");
        dragFrom = null;
        if (fromSq && fromSq !== sq) tryMove(fromSq, sq);
      });
    });
  }

  function canControlPiece(ch) {
    if (!state || busy) return false;
    if (state.status !== "playing" && state.status !== "check") return false;
    const col = ch === ch.toUpperCase() ? "w" : "b";
    if (col !== state.turn) return false;
    if (state.mode === "ai" && state.turn !== state.player_color) return false;
    return true;
  }

  function onSquareClick(sq) {
    if (!state || busy) return;
    if (state.status !== "playing" && state.status !== "check") return;
    if (state.mode === "ai" && state.turn !== state.player_color) return;

    if (selectedSq && legalFrom(selectedSq).some((m) => m.to === sq)) {
      tryMove(selectedSq, sq);
      return;
    }

    const [r, c] = sqToRowCol(sq);
    const p = state.grid[r][c];
    if (p && canControlPiece(p)) {
      selectedSq = selectedSq === sq ? null : sq;
    } else {
      selectedSq = null;
    }
    renderBoard();
  }

  function tryMove(fromSq, toSq) {
    const cands = legalFrom(fromSq).filter((m) => m.to === toSq);
    if (!cands.length) {
      selectedSq = null;
      renderBoard();
      return;
    }
    const promos = cands.filter((m) => m.promo);
    if (promos.length > 1) {
      pendingPromo = { from: fromSq, to: toSq };
      showPromoPicker(state.turn);
      return;
    }
    commitMove(fromSq, toSq, cands[0].promo);
  }

  function showPromoPicker(color) {
    const overlay = $("promoOverlay");
    const box = $("promoChoices");
    const list = ["Q", "R", "B", "N"];
    box.innerHTML = list.map((k) => {
      const ch = color === "w" ? k : k.toLowerCase();
      return `<button type="button" class="promo-btn" data-promo="${k}">${window.ChessPieces.renderSvg(ch)}</button>`;
    }).join("");
    overlay.classList.remove("hidden");
    box.querySelectorAll("[data-promo]").forEach((b) => {
      b.onclick = () => {
        overlay.classList.add("hidden");
        const p = b.dataset.promo;
        const req = pendingPromo;
        pendingPromo = null;
        if (req) commitMove(req.from, req.to, p);
      };
    });
  }

  async function commitMove(fromSq, toSq, promo = null) {
    busy = true;
    const prevTurn = state.turn;
    selectedSq = null;
    try {
      const res = await fetch(`/api/move/${state.game_id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ from: fromSq, to: toSq, promo }),
      });
      const data = await res.json();
      if (!res.ok) return;
      if (!clocks.unlimited && clocks.inc) clocks[prevTurn] += clocks.inc;
      applyState(data, data.last_move);

      if (state.mode === "ai" && (state.status === "playing" || state.status === "check") && state.turn !== state.player_color) {
        await runAiTurn();
      }
    } finally {
      busy = false;
    }
  }

  async function runAiTurn() {
    busy = true;
    updateStatusUi("Бот думает...");
    await new Promise((r) => setTimeout(r, 180));
    try {
      const prevTurn = state.turn;
      const res = await fetch(`/api/ai/${state.game_id}`, { method: "POST" });
      const data = await res.json();
      if (!clocks.unlimited && clocks.inc) clocks[prevTurn] += clocks.inc;
      applyState(data, data.last_move);
    } finally {
      busy = false;
    }
  }

  function updateStatusUi(overrideText = null) {
    const el = $("statusBanner");
    el.classList.remove("check");
    if (overrideText) {
      el.textContent = overrideText;
      return;
    }
    const turnTxt = state.turn === "w" ? "Ход белых" : "Ход черных";
    if (state.status === "check") {
      el.textContent = `${turnTxt} (ШАХ)`;
      el.classList.add("check");
    } else if (state.status === "checkmate") {
      el.textContent = state.winner === "w" ? "Мат: победа белых" : "Мат: победа черных";
      el.classList.add("check");
    } else if (state.status.startsWith("stalemate") || state.status.startsWith("draw")) {
      el.textContent = "Ничья";
    } else {
      el.textContent = turnTxt;
    }
  }

  function applyState(nextState, lastMove = null) {
    state = nextState;
    renderBoard();
    if (lastMove) {
      animateGlide(lastMove);
      if (state.status === "checkmate" || state.status.startsWith("draw") || state.status === "stalemate") {
        window.ChessSound.play("finish");
      } else if (state.status === "check") {
        window.ChessSound.play("check");
      } else if (lastMove.captured) {
        window.ChessSound.play("capture");
      } else {
        window.ChessSound.play("move");
      }
    }

    const prof = state.profile || {};
    $("bankrollVal").textContent = `$${Number(prof.bankroll || 0).toLocaleString("en-US")}`;
    $("recordVal").textContent = `${prof.wins || 0} / ${prof.losses || 0} / ${prof.draws || 0}`;
    $("stakeVal").textContent = state.mode === "ai" ? `$${state.stake}` : "$0";

    const topCol = flipped ? "w" : "b";
    const botCol = flipped ? "b" : "w";
    if (state.mode === "ai") {
      $("topName").textContent = topCol === state.player_color ? "Вы" : `AI (${state.ai_level})`;
      $("botName").textContent = botCol === state.player_color ? "Вы" : `AI (${state.ai_level})`;
    } else {
      $("topName").textContent = topCol === "w" ? "Белые" : "Черные";
      $("botName").textContent = botCol === "w" ? "Белые" : "Черные";
    }

    $("topCaptured").innerHTML = (state.captured[topCol] || []).map((p) => window.ChessPieces.renderSvg(p)).join("");
    $("botCaptured").innerHTML = (state.captured[botCol] || []).map((p) => window.ChessPieces.renderSvg(p)).join("");

    const diff = state.material_diff || 0;
    $("matDiff").textContent = diff > 0 ? `+${diff}` : String(diff);
    const pct = Math.max(8, Math.min(92, 50 + diff * 3.5));
    $("evalBar").style.width = `${pct}%`;

    $("plyCount").textContent = `${state.moves.length} ходов`;
    const ml = $("movesList");
    const rows = [];
    for (let i = 0; i < state.moves.length; i += 2) {
      const m1 = state.moves[i];
      const m2 = state.moves[i + 1];
      const latest1 = i === state.moves.length - 1 ? " latest" : "";
      const latest2 = i + 1 === state.moves.length - 1 ? " latest" : "";
      rows.push(`<span class="mv-num">${Math.floor(i / 2) + 1}.</span>`);
      rows.push(`<span class="mv-cell${latest1}">${m1.san}</span>`);
      rows.push(`<span class="mv-cell${latest2}">${m2 ? m2.san : ""}</span>`);
    }
    ml.innerHTML = rows.join("");
    ml.scrollTop = ml.scrollHeight;

    const recEl = $("recentList");
    recEl.innerHTML = (state.recent || []).map((g) => `
      <div class="rec-row" data-gid="${g.id}">
        <span>${g.mode === "ai" ? `AI ${g.ai_level}` : "PvP"} ($${g.stake})</span>
        <span class="mono muted">${g.status}</span>
      </div>`).join("");
    recEl.querySelectorAll("[data-gid]").forEach((row) => {
      row.onclick = async () => {
        const d = await fetch(`/api/state/${row.dataset.gid}`).then((r) => r.json());
        $("finishOverlay").classList.add("hidden");
        flipped = d.mode === "ai" && d.player_color === "b";
        applyState(d);
      };
    });

    updateStatusUi();
    updateClockUi();

    const fin = $("finishOverlay");
    if (state.status === "checkmate" || state.status === "stalemate" || state.status.startsWith("draw")) {
      fin.classList.remove("hidden");
      if (state.status === "checkmate") {
        $("finishTag").textContent = "CHECKMATE";
        $("finishSub").textContent = state.winner === "w" ? "Победа белых" : "Победа черных";
      } else {
        $("finishTag").textContent = "DRAW";
        $("finishSub").textContent = state.status;
      }
      const payEl = $("finishPayout");
      if (state.mode === "ai" && state.stake > 0) {
        payEl.classList.remove("hidden");
        if (state.winner === state.player_color) payEl.textContent = `+$${state.stake}`;
        else if (state.winner === "draw") payEl.textContent = "$0";
        else payEl.textContent = `-$${state.stake}`;
      } else {
        payEl.classList.add("hidden");
      }
    } else {
      fin.classList.add("hidden");
    }
  }

  async function startNewGame() {
    $("finishOverlay").classList.add("hidden");
    $("promoOverlay").classList.add("hidden");
    selectedSq = null;
    const mode = $("modeSel").value;
    const ai_level = $("levelSel").value;
    const player_color = $("colorSel").value;
    const stake = Number($("stakeSel").value || 0);
    flipped = mode === "ai" && player_color === "b";
    resetClocks();

    const res = await fetch("/api/new", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode, ai_level, player_color, stake }),
    });
    const data = await res.json();
    applyState(data);
    if (mode === "ai" && player_color === "b") {
      await runAiTurn();
    }
  }

  $("modeSel").onchange = () => {
    const isAi = $("modeSel").value === "ai";
    $("levelRow").classList.toggle("hidden", !isAi);
    $("colorRow").classList.toggle("hidden", !isAi);
    $("stakeRow").classList.toggle("hidden", !isAi);
  };

  $("newBtn").onclick = startNewGame;
  $("playAgainBtn").onclick = startNewGame;
  $("flipBtn").onclick = () => {
    flipped = !flipped;
    renderBoard();
    updateClockUi();
  };
  $("soundBtn").onclick = () => {
    const on = window.ChessSound.toggle();
    $("soundBtn").textContent = on ? "Звук: ВКЛ" : "Звук: ВЫКЛ";
  };
  $("undoBtn").onclick = async () => {
    if (!state || busy) return;
    const data = await fetch(`/api/undo/${state.game_id}`, { method: "POST" }).then((r) => r.json());
    selectedSq = null;
    applyState(data);
  };
  $("refillBtn").onclick = async () => {
    const d = await fetch("/api/bankroll/reset", { method: "POST" }).then((r) => r.json());
    if (d.profile) {
      $("bankrollVal").textContent = `$${Number(d.profile.bankroll).toLocaleString("en-US")}`;
    }
  };

  startNewGame();
})();
