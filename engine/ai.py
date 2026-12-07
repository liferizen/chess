import random

from engine.board import piece_color
from engine.moves import _apply_raw, in_check, legal_moves, undo_move


PIECE_VAL = {"P": 100, "N": 320, "B": 330, "R": 500, "Q": 900, "K": 20000}

PAWN_PST = [
    [0,  0,  0,  0,  0,  0,  0,  0],
    [50, 50, 50, 50, 50, 50, 50, 50],
    [10, 10, 20, 30, 30, 20, 10, 10],
    [5,  5, 10, 27, 27, 10,  5,  5],
    [0,  0,  0, 24, 24,  0,  0,  0],
    [5, -5,-10,  0,  0,-10, -5,  5],
    [5, 10, 10,-22,-22, 10, 10,  5],
    [0,  0,  0,  0,  0,  0,  0,  0],
]

KNIGHT_PST = [
    [-50,-40,-30,-30,-30,-30,-40,-50],
    [-40,-20,  0,  0,  0,  0,-20,-40],
    [-30,  0, 10, 15, 15, 10,  0,-30],
    [-30,  5, 15, 20, 20, 15,  5,-30],
    [-30,  0, 15, 20, 20, 15,  0,-30],
    [-30,  5, 10, 15, 15, 10,  5,-30],
    [-40,-20,  0,  5,  5,  0,-20,-40],
    [-50,-40,-30,-30,-30,-30,-40,-50],
]

BISHOP_PST = [
    [-20,-10,-10,-10,-10,-10,-10,-20],
    [-10,  0,  0,  0,  0,  0,  0,-10],
    [-10,  0,  5, 10, 10,  5,  0,-10],
    [-10,  5,  5, 10, 10,  5,  5,-10],
    [-10,  0, 10, 10, 10, 10,  0,-10],
    [-10, 10, 10, 10, 10, 10, 10,-10],
    [-10,  5,  0,  0,  0,  0,  5,-10],
    [-20,-10,-10,-10,-10,-10,-10,-20],
]

ROOK_PST = [
    [0,  0,  0,  0,  0,  0,  0,  0],
    [5, 10, 10, 10, 10, 10, 10,  5],
    [-5, 0,  0,  0,  0,  0,  0, -5],
    [-5, 0,  0,  0,  0,  0,  0, -5],
    [-5, 0,  0,  0,  0,  0,  0, -5],
    [-5, 0,  0,  0,  0,  0,  0, -5],
    [-5, 0,  0,  0,  0,  0,  0, -5],
    [0,  0,  0,  5,  5,  0,  0,  0],
]

QUEEN_PST = [
    [-20,-10,-10, -5, -5,-10,-10,-20],
    [-10,  0,  0,  0,  0,  0,  0,-10],
    [-10,  0,  5,  5,  5,  5,  0,-10],
    [-5,   0,  5,  5,  5,  5,  0, -5],
    [0,    0,  5,  5,  5,  5,  0, -5],
    [-10,  5,  5,  5,  5,  5,  0,-10],
    [-10,  0,  5,  0,  0,  0,  0,-10],
    [-20,-10,-10, -5, -5,-10,-10,-20],
]

KING_PST = [
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-30,-40,-40,-50,-50,-40,-40,-30],
    [-20,-30,-30,-40,-40,-30,-30,-20],
    [-10,-20,-20,-20,-20,-20,-20,-10],
    [20,  20,  0,  0,  0,  0, 20, 20],
    [20,  30, 10,  0,  0, 10, 30, 20],
]

PST = {"P": PAWN_PST, "N": KNIGHT_PST, "B": BISHOP_PST, "R": ROOK_PST, "Q": QUEEN_PST, "K": KING_PST}


def evaluate(board):
    score = 0
    g = board.grid
    for r in range(8):
        for c in range(8):
            ch = g[r][c]
            if not ch:
                continue
            kind = ch.upper()
            base = PIECE_VAL[kind]
            if piece_color(ch) == "w":
                score += base + PST[kind][r][c]
            else:
                score -= base + PST[kind][7 - r][c]
    return score if board.turn == "w" else -score


def _order_moves(board, moves):
    g = board.grid
    scored = []
    for mv in moves:
        sr, sc, tr, tc, promo = mv
        s = 0
        victim = g[tr][tc]
        attacker = g[sr][sc]
        if victim:
            s += 10 * PIECE_VAL[victim.upper()] - PIECE_VAL[attacker.upper()]
        if promo:
            s += PIECE_VAL[promo.upper()]
        scored.append((s, mv))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [m for _, m in scored]


def _quiesce(board, alpha, beta, qdepth=2):
    stand = evaluate(board)
    if stand >= beta:
        return beta
    if stand > alpha:
        alpha = stand
    if qdepth <= 0:
        return alpha

    g = board.grid
    caps = [m for m in legal_moves(board) if g[m[2]][m[3]] is not None or m[4] is not None]
    for mv in _order_moves(board, caps):
        _apply_raw(board, mv)
        score = -_quiesce(board, -beta, -alpha, qdepth - 1)
        undo_move(board)
        if score >= beta:
            return beta
        if score > alpha:
            alpha = score
    return alpha


def _negamax(board, depth, alpha, beta, use_q=True):
    moves = legal_moves(board)
    if not moves:
        if in_check(board, board.turn):
            return -90000 - depth
        return 0
    if depth <= 0:
        return _quiesce(board, alpha, beta) if use_q else evaluate(board)

    best = -1000000
    for mv in _order_moves(board, moves):
        _apply_raw(board, mv)
        val = -_negamax(board, depth - 1, -beta, -alpha, use_q)
        undo_move(board)
        if val > best:
            best = val
        if val > alpha:
            alpha = val
        if alpha >= beta:
            break
    return best


def pick_best_move(board, level="club"):
    b = board.clone_light()
    moves = _order_moves(b, legal_moves(b))
    if not moves:
        return None

    depth = {"casual": 2, "club": 3, "shark": 3}.get(level, 3)
    use_q = level != "casual"

    if level == "casual" and random.random() < 0.18 and len(moves) > 1:
        return random.choice(moves[: min(4, len(moves))])

    best_score = -1000000
    best_move = moves[0]
    alpha = -1000000
    beta = 1000000

    for mv in moves:
        _apply_raw(b, mv)
        val = -_negamax(b, depth - 1, -beta, -alpha, use_q)
        undo_move(b)
        if val > best_score:
            best_score = val
            best_move = mv
        if val > alpha:
            alpha = val

    return best_move
