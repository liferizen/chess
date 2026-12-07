import os
import secrets
from flask import Flask, jsonify, render_template, request

from db import GameDB
from engine import Board, alg_to_coords, apply_move, coords_to_alg, game_status, in_check, legal_moves, pick_best_move, undo_move
from engine.moves import find_king


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"), static_folder=os.path.join(BASE_DIR, "static"))
db = GameDB(os.path.join(BASE_DIR, "games.db"))

# Active live Board instances kept in memory for fast undo/pos_counts, persisted to sqlite on every move
LIVE_BOARDS = {}

PIECE_WEIGHTS = {"P": 1, "N": 3, "B": 3, "R": 5, "Q": 9, "K": 0}


def _material_diff(grid):
    score = 0
    for r in range(8):
        for c in range(8):
            ch = grid[r][c]
            if not ch:
                continue
            val = PIECE_WEIGHTS[ch.upper()]
            score += val if ch.isupper() else -val
    return score


def _legal_map(board):
    out = {}
    for mv in legal_moves(board):
        src = coords_to_alg(mv[0], mv[1])
        dst = coords_to_alg(mv[2], mv[3])
        out.setdefault(src, []).append({"to": dst, "promo": mv[4]})
    return out


def _serialize_state(gid, meta, board):
    status = game_status(board)
    winner = ""
    if status == "checkmate":
        winner = "b" if board.turn == "w" else "w"
    elif status.startswith(("stalemate", "draw")):
        winner = "draw"

    king_in_check = None
    if status in ("check", "checkmate"):
        kp = find_king(board, board.turn)
        if kp:
            king_in_check = coords_to_alg(*kp)

    if status == "checkmate":
        kind = "win" if winner == meta["player_color"] else "loss"
        profile = db.settle_game(gid, kind)
    elif winner == "draw":
        profile = db.settle_game(gid, "draw")
    else:
        profile = db.get_profile()

    return {
        "game_id": gid,
        "mode": meta["mode"],
        "ai_level": meta["ai_level"],
        "player_color": meta["player_color"],
        "stake": meta["stake"],
        "fen": board.to_fen(),
        "grid": board.grid,
        "turn": board.turn,
        "status": status,
        "winner": winner,
        "king_check": king_in_check,
        "moves": meta["moves"],
        "captured": meta["captured"],
        "material_diff": _material_diff(board.grid),
        "legal": _legal_map(board) if status in ("playing", "check") else {},
        "profile": profile,
        "recent": db.recent_games(8),
    }


def _get_live(gid):
    if gid in LIVE_BOARDS:
        return LIVE_BOARDS[gid]
    saved = db.load_game(gid)
    if not saved:
        return None
    b = Board(saved["fen"])
    meta = {
        "mode": saved["mode"],
        "ai_level": saved["ai_level"],
        "player_color": saved["player_color"],
        "stake": saved["stake"],
        "moves": saved["moves"],
        "captured": saved["captured"],
    }
    LIVE_BOARDS[gid] = (meta, b)
    return meta, b


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/new", methods=["POST"])
def api_new():
    data = request.get_json(silent=True) or {}
    mode = data.get("mode", "ai")
    if mode not in ("ai", "pvp"):
        mode = "ai"
    ai_level = data.get("ai_level", "club")
    if ai_level not in ("casual", "club", "shark"):
        ai_level = "club"
    player_color = data.get("player_color", "w")
    if player_color not in ("w", "b"):
        player_color = "w"
    stake = max(0, min(50000, int(data.get("stake") or 0)))

    prof = db.get_profile()
    if mode == "ai" and stake > prof["bankroll"]:
        stake = prof["bankroll"]

    gid = secrets.token_hex(6)
    board = Board()
    meta = {
        "mode": mode,
        "ai_level": ai_level,
        "player_color": player_color,
        "stake": stake,
        "moves": [],
        "captured": {"w": [], "b": []},
    }
    LIVE_BOARDS[gid] = (meta, board)
    db.save_game(gid, mode, ai_level, player_color, stake, board.to_fen(), meta["moves"], meta["captured"], "playing", "")
    return jsonify(_serialize_state(gid, meta, board))


@app.route("/api/state/<gid>", methods=["GET"])
def api_state(gid):
    pair = _get_live(gid)
    if not pair:
        return jsonify({"error": "game not found"}), 404
    meta, board = pair
    return jsonify(_serialize_state(gid, meta, board))


@app.route("/api/move/<gid>", methods=["POST"])
def api_move(gid):
    pair = _get_live(gid)
    if not pair:
        return jsonify({"error": "game not found"}), 404
    meta, board = pair

    data = request.get_json(silent=True) or {}
    src = str(data.get("from") or "").strip().lower()
    dst = str(data.get("to") or "").strip().lower()
    promo = data.get("promo")
    promo = str(promo).upper() if promo else None

    try:
        sr, sc = alg_to_coords(src)
        tr, tc = alg_to_coords(dst)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400

    mv = (sr, sc, tr, tc, promo)
    try:
        info = apply_move(board, mv)
    except ValueError:
        return jsonify({"error": "illegal move"}), 400

    if info["captured"]:
        cap_by = "w" if info["piece"].isupper() else "b"
        meta["captured"][cap_by].append(info["captured"])

    meta["moves"].append({
        "san": info["san"],
        "from": src,
        "to": dst,
        "piece": info["piece"],
        "captured": info["captured"],
        "castle": info["castle"],
        "en_passant": info["en_passant"],
        "promotion": promo,
    })

    st = game_status(board)
    winner = ("b" if board.turn == "w" else "w") if st == "checkmate" else ("draw" if st.startswith(("stalemate", "draw")) else "")
    db.save_game(gid, meta["mode"], meta["ai_level"], meta["player_color"], meta["stake"], board.to_fen(), meta["moves"], meta["captured"], st, winner)

    payload = _serialize_state(gid, meta, board)
    payload["last_move"] = meta["moves"][-1]
    return jsonify(payload)


@app.route("/api/ai/<gid>", methods=["POST"])
def api_ai(gid):
    pair = _get_live(gid)
    if not pair:
        return jsonify({"error": "game not found"}), 404
    meta, board = pair
    if game_status(board) not in ("playing", "check"):
        return jsonify(_serialize_state(gid, meta, board))

    mv = pick_best_move(board, level=meta["ai_level"])
    if mv is None:
        return jsonify(_serialize_state(gid, meta, board))

    info = apply_move(board, mv)
    if info["captured"]:
        cap_by = "w" if info["piece"].isupper() else "b"
        meta["captured"][cap_by].append(info["captured"])

    meta["moves"].append({
        "san": info["san"],
        "from": coords_to_alg(mv[0], mv[1]),
        "to": coords_to_alg(mv[2], mv[3]),
        "piece": info["piece"],
        "captured": info["captured"],
        "castle": info["castle"],
        "en_passant": info["en_passant"],
        "promotion": mv[4],
    })

    st = game_status(board)
    winner = ("b" if board.turn == "w" else "w") if st == "checkmate" else ("draw" if st.startswith(("stalemate", "draw")) else "")
    db.save_game(gid, meta["mode"], meta["ai_level"], meta["player_color"], meta["stake"], board.to_fen(), meta["moves"], meta["captured"], st, winner)

    payload = _serialize_state(gid, meta, board)
    payload["last_move"] = meta["moves"][-1]
    return jsonify(payload)


@app.route("/api/undo/<gid>", methods=["POST"])
def api_undo(gid):
    pair = _get_live(gid)
    if not pair:
        return jsonify({"error": "game not found"}), 404
    meta, board = pair

    steps = 2 if (meta["mode"] == "ai" and len(board.history) >= 2 and board.turn == meta["player_color"]) else 1
    for _ in range(steps):
        snap = undo_move(board)
        if snap is None:
            break
        if meta["moves"]:
            last = meta["moves"].pop()
            if last.get("captured"):
                cap_by = "w" if last["piece"].isupper() else "b"
                if meta["captured"][cap_by]:
                    meta["captured"][cap_by].pop()

    st = game_status(board)
    db.save_game(gid, meta["mode"], meta["ai_level"], meta["player_color"], meta["stake"], board.to_fen(), meta["moves"], meta["captured"], st, "")
    return jsonify(_serialize_state(gid, meta, board))


@app.route("/api/bankroll/reset", methods=["POST"])
def api_reset_bankroll():
    return jsonify({"profile": db.reset_bankroll()})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050, debug=False)
