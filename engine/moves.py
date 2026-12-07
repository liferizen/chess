from engine.board import coords_to_alg, piece_color


KNIGHT_OFFS = ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1))
BISHOP_DIRS = ((-1, -1), (-1, 1), (1, -1), (1, 1))
ROOK_DIRS = ((-1, 0), (1, 0), (0, -1), (0, 1))
KING_OFFS = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))


def find_king(board, color):
    target = "K" if color == "w" else "k"
    for r in range(8):
        for c in range(8):
            if board.grid[r][c] == target:
                return r, c
    return None


def is_square_attacked(board, tr, tc, by_color):
    g = board.grid
    pawn_dir = 1 if by_color == "w" else -1
    pawn_ch = "P" if by_color == "w" else "p"
    pr = tr + pawn_dir
    if 0 <= pr < 8:
        for dc in (-1, 1):
            pc = tc + dc
            if 0 <= pc < 8 and g[pr][pc] == pawn_ch:
                return True

    knight_ch = "N" if by_color == "w" else "n"
    for dr, dc in KNIGHT_OFFS:
        nr, nc = tr + dr, tc + dc
        if 0 <= nr < 8 and 0 <= nc < 8 and g[nr][nc] == knight_ch:
            return True

    king_ch = "K" if by_color == "w" else "k"
    for dr, dc in KING_OFFS:
        nr, nc = tr + dr, tc + dc
        if 0 <= nr < 8 and 0 <= nc < 8 and g[nr][nc] == king_ch:
            return True

    diag_chs = ("B", "Q") if by_color == "w" else ("b", "q")
    for dr, dc in BISHOP_DIRS:
        nr, nc = tr + dr, tc + dc
        while 0 <= nr < 8 and 0 <= nc < 8:
            ch = g[nr][nc]
            if ch:
                if ch in diag_chs:
                    return True
                break
            nr += dr
            nc += dc

    orth_chs = ("R", "Q") if by_color == "w" else ("r", "q")
    for dr, dc in ROOK_DIRS:
        nr, nc = tr + dr, tc + dc
        while 0 <= nr < 8 and 0 <= nc < 8:
            ch = g[nr][nc]
            if ch:
                if ch in orth_chs:
                    return True
                break
            nr += dr
            nc += dc

    return False


def in_check(board, color=None):
    col = color or board.turn
    kp = find_king(board, col)
    if not kp:
        return False
    opp = "b" if col == "w" else "w"
    return is_square_attacked(board, kp[0], kp[1], opp)


def _pseudo_moves(board):
    g = board.grid
    turn = board.turn
    opp = "b" if turn == "w" else "w"
    moves = []

    for r in range(8):
        for c in range(8):
            ch = g[r][c]
            if not ch or piece_color(ch) != turn:
                continue
            kind = ch.upper()

            if kind == "P":
                step = -1 if turn == "w" else 1
                start_row = 6 if turn == "w" else 1
                promo_row = 0 if turn == "w" else 7
                nr = r + step
                if 0 <= nr < 8 and g[nr][c] is None:
                    if nr == promo_row:
                        for pr in ("Q", "R", "B", "N"):
                            moves.append((r, c, nr, c, pr))
                    else:
                        moves.append((r, c, nr, c, None))
                        nr2 = r + 2 * step
                        if r == start_row and g[nr2][c] is None:
                            moves.append((r, c, nr2, c, None))
                for dc in (-1, 1):
                    nc = c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        target = g[nr][nc]
                        if target and piece_color(target) == opp:
                            if nr == promo_row:
                                for pr in ("Q", "R", "B", "N"):
                                    moves.append((r, c, nr, nc, pr))
                            else:
                                moves.append((r, c, nr, nc, None))
                        elif board.ep == (nr, nc):
                            moves.append((r, c, nr, nc, None))

            elif kind == "N":
                for dr, dc in KNIGHT_OFFS:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8 and piece_color(g[nr][nc]) != turn:
                        moves.append((r, c, nr, nc, None))

            elif kind in ("B", "R", "Q"):
                dirs = BISHOP_DIRS if kind == "B" else (ROOK_DIRS if kind == "R" else BISHOP_DIRS + ROOK_DIRS)
                for dr, dc in dirs:
                    nr, nc = r + dr, c + dc
                    while 0 <= nr < 8 and 0 <= nc < 8:
                        tcol = piece_color(g[nr][nc])
                        if tcol is None:
                            moves.append((r, c, nr, nc, None))
                        else:
                            if tcol == opp:
                                moves.append((r, c, nr, nc, None))
                            break
                        nr += dr
                        nc += dc

            elif kind == "K":
                for dr, dc in KING_OFFS:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8 and piece_color(g[nr][nc]) != turn:
                        moves.append((r, c, nr, nc, None))

                if turn == "w" and r == 7 and c == 4 and not is_square_attacked(board, 7, 4, "b"):
                    if "K" in board.castling and g[7][5] is None and g[7][6] is None and g[7][7] == "R":
                        if not is_square_attacked(board, 7, 5, "b") and not is_square_attacked(board, 7, 6, "b"):
                            moves.append((7, 4, 7, 6, None))
                    if "Q" in board.castling and g[7][3] is None and g[7][2] is None and g[7][1] is None and g[7][0] == "R":
                        if not is_square_attacked(board, 7, 3, "b") and not is_square_attacked(board, 7, 2, "b"):
                            moves.append((7, 4, 7, 2, None))
                elif turn == "b" and r == 0 and c == 4 and not is_square_attacked(board, 0, 4, "w"):
                    if "k" in board.castling and g[0][5] is None and g[0][6] is None and g[0][7] == "r":
                        if not is_square_attacked(board, 0, 5, "w") and not is_square_attacked(board, 0, 6, "w"):
                            moves.append((0, 4, 0, 6, None))
                    if "q" in board.castling and g[0][3] is None and g[0][2] is None and g[0][1] is None and g[0][0] == "r":
                        if not is_square_attacked(board, 0, 3, "w") and not is_square_attacked(board, 0, 2, "w"):
                            moves.append((0, 4, 0, 2, None))

    return moves


def _apply_raw(board, move):
    sr, sc, tr, tc, promo = move
    g = board.grid
    piece = g[sr][sc]
    captured = g[tr][tc]
    kind = piece.upper()
    turn = board.turn

    snap = {
        "move": move,
        "piece": piece,
        "captured": captured,
        "ep_captured": None,
        "castling": set(board.castling),
        "ep": board.ep,
        "halfmove": board.halfmove,
        "fullmove": board.fullmove,
        "pos_key": None,
    }

    if kind == "P" and board.ep == (tr, tc) and captured is None:
        ep_row = sr
        snap["ep_captured"] = (ep_row, tc, g[ep_row][tc])
        captured = g[ep_row][tc]
        g[ep_row][tc] = None

    g[tr][tc] = (promo.upper() if turn == "w" else promo.lower()) if promo else piece
    g[sr][sc] = None

    if kind == "K" and abs(tc - sc) == 2:
        if tc == 6:
            g[tr][5] = g[tr][7]
            g[tr][7] = None
        else:
            g[tr][3] = g[tr][0]
            g[tr][0] = None

    if kind == "K":
        if turn == "w":
            board.castling.discard("K")
            board.castling.discard("Q")
        else:
            board.castling.discard("k")
            board.castling.discard("q")
    elif kind == "R":
        if (sr, sc) == (7, 7):
            board.castling.discard("K")
        elif (sr, sc) == (7, 0):
            board.castling.discard("Q")
        elif (sr, sc) == (0, 7):
            board.castling.discard("k")
        elif (sr, sc) == (0, 0):
            board.castling.discard("q")

    if (tr, tc) == (7, 7):
        board.castling.discard("K")
    elif (tr, tc) == (7, 0):
        board.castling.discard("Q")
    elif (tr, tc) == (0, 7):
        board.castling.discard("k")
    elif (tr, tc) == (0, 0):
        board.castling.discard("q")

    board.ep = ((sr + tr) // 2, sc) if (kind == "P" and abs(tr - sr) == 2) else None
    board.halfmove = 0 if (kind == "P" or captured is not None) else (board.halfmove + 1)
    if turn == "b":
        board.fullmove += 1
    board.turn = "b" if turn == "w" else "w"
    board.history.append(snap)
    return snap, captured


def undo_move(board):
    if not board.history:
        return None
    snap = board.history.pop()
    if snap["pos_key"]:
        cnt = board.pos_counts.get(snap["pos_key"], 1) - 1
        if cnt <= 0:
            board.pos_counts.pop(snap["pos_key"], None)
        else:
            board.pos_counts[snap["pos_key"]] = cnt

    sr, sc, tr, tc, _ = snap["move"]
    g = board.grid
    piece = snap["piece"]
    g[sr][sc] = piece
    g[tr][tc] = snap["captured"]

    if snap["ep_captured"] is not None:
        er, ec, ep_p = snap["ep_captured"]
        g[er][ec] = ep_p

    if piece.upper() == "K" and abs(tc - sc) == 2:
        if tc == 6:
            g[tr][7] = g[tr][5]
            g[tr][5] = None
        else:
            g[tr][0] = g[tr][3]
            g[tr][3] = None

    board.castling = snap["castling"]
    board.ep = snap["ep"]
    board.halfmove = snap["halfmove"]
    board.fullmove = snap["fullmove"]
    board.turn = piece_color(piece)
    return snap


def legal_moves(board):
    turn = board.turn
    out = []
    for mv in _pseudo_moves(board):
        _apply_raw(board, mv)
        if not in_check(board, turn):
            out.append(mv)
        undo_move(board)
    return out


def _san_for_move(board, move, piece, captured, legal_before):
    sr, sc, tr, tc, promo = move
    kind = piece.upper()
    dst = coords_to_alg(tr, tc)
    if kind == "K" and abs(tc - sc) == 2:
        base = "O-O" if tc == 6 else "O-O-O"
    elif kind == "P":
        cap = "x" if captured else ""
        pref = (coords_to_alg(sr, sc)[0] + "x") if captured else ""
        prom = f"={promo.upper()}" if promo else ""
        base = f"{pref}{dst}{prom}"
    else:
        same_dest = [
            m for m in legal_before
            if m != move and m[2] == tr and m[3] == tc and board.grid[m[0]][m[1]] == piece
        ]
        dis = ""
        if same_dest:
            src_alg = coords_to_alg(sr, sc)
            same_file = any(m[1] == sc for m in same_dest)
            same_rank = any(m[0] == sr for m in same_dest)
            if not same_file:
                dis = src_alg[0]
            elif not same_rank:
                dis = src_alg[1]
            else:
                dis = src_alg
        cap = "x" if captured else ""
        base = f"{kind}{dis}{cap}{dst}"
    return base


def apply_move(board, move):
    before = legal_moves(board)
    if move not in before:
        raise ValueError("illegal move")
    sr, sc, tr, tc, promo = move
    piece = board.grid[sr][sc]
    pre_cap = board.grid[tr][tc]
    if piece.upper() == "P" and board.ep == (tr, tc) and pre_cap is None:
        pre_cap = board.grid[sr][tc]

    san = _san_for_move(board, move, piece, pre_cap, before)
    snap, captured = _apply_raw(board, move)
    pk = board.pos_key()
    snap["pos_key"] = pk
    board.pos_counts[pk] = board.pos_counts.get(pk, 0) + 1

    opp_moves = legal_moves(board)
    opp_check = in_check(board, board.turn)
    if opp_check and not opp_moves:
        san += "#"
    elif opp_check:
        san += "+"

    return {
        "san": san,
        "piece": piece,
        "captured": captured,
        "castle": piece.upper() == "K" and abs(tc - sc) == 2,
        "en_passant": snap["ep_captured"] is not None,
        "promotion": promo,
        "check": opp_check,
    }


def _insufficient_material(board):
    pieces = []
    for r in range(8):
        for c in range(8):
            ch = board.grid[r][c]
            if ch and ch.upper() != "K":
                pieces.append((ch.upper(), (r + c) % 2))
    if not pieces:
        return True
    if len(pieces) == 1 and pieces[0][0] in ("N", "B"):
        return True
    if len(pieces) == 2 and all(p[0] == "B" for p in pieces) and pieces[0][1] == pieces[1][1]:
        return True
    return False


def game_status(board):
    moves = legal_moves(board)
    chk = in_check(board, board.turn)
    if not moves:
        return "checkmate" if chk else "stalemate"
    if board.halfmove >= 100:
        return "draw_50"
    if board.pos_counts.get(board.pos_key(), 0) >= 3:
        return "draw_repetition"
    if _insufficient_material(board):
        return "draw_material"
    return "check" if chk else "playing"
