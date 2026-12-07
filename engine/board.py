START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

FILES = "abcdefgh"
RANKS = "87654321"


def coords_to_alg(r, c):
    return FILES[c] + RANKS[r]


def alg_to_coords(sq):
    if len(sq) != 2 or sq[0] not in FILES or sq[1] not in RANKS:
        raise ValueError(f"bad square: {sq}")
    return RANKS.index(sq[1]), FILES.index(sq[0])


def piece_color(ch):
    if not ch:
        return None
    return "w" if ch.isupper() else "b"


class Board:
    def __init__(self, fen=START_FEN):
        self.grid = [[None] * 8 for _ in range(8)]
        self.turn = "w"
        self.castling = set()
        self.ep = None
        self.halfmove = 0
        self.fullmove = 1
        self.history = []
        self.pos_counts = {}
        self.load_fen(fen)

    def load_fen(self, fen):
        parts = fen.strip().split()
        rows = parts[0].split("/")
        if len(rows) != 8:
            raise ValueError("invalid fen")
        self.grid = [[None] * 8 for _ in range(8)]
        for r, row_s in enumerate(rows):
            c = 0
            for ch in row_s:
                if ch.isdigit():
                    c += int(ch)
                else:
                    self.grid[r][c] = ch
                    c += 1
        self.turn = parts[1] if len(parts) > 1 else "w"
        cr = parts[2] if len(parts) > 2 else "-"
        self.castling = set() if cr == "-" else set(cr)
        ep_s = parts[3] if len(parts) > 3 else "-"
        self.ep = None if ep_s == "-" else alg_to_coords(ep_s)
        self.halfmove = int(parts[4]) if len(parts) > 4 else 0
        self.fullmove = int(parts[5]) if len(parts) > 5 else 1
        self.history = []
        key = self.pos_key()
        self.pos_counts = {key: 1}

    def to_fen(self):
        rows = []
        for r in range(8):
            empty = 0
            out = []
            for c in range(8):
                ch = self.grid[r][c]
                if ch is None:
                    empty += 1
                else:
                    if empty:
                        out.append(str(empty))
                        empty = 0
                    out.append(ch)
            if empty:
                out.append(str(empty))
            rows.append("".join(out))
        cr = "".join(k for k in "KQkq" if k in self.castling) or "-"
        ep_s = coords_to_alg(*self.ep) if self.ep else "-"
        return f"{'/'.join(rows)} {self.turn} {cr} {ep_s} {self.halfmove} {self.fullmove}"

    def pos_key(self):
        rows = []
        for r in range(8):
            rows.append("".join(ch or "." for ch in self.grid[r]))
        cr = "".join(k for k in "KQkq" if k in self.castling) or "-"
        ep_s = coords_to_alg(*self.ep) if self.ep else "-"
        return f"{''.join(rows)} {self.turn} {cr} {ep_s}"

    def clone_light(self):
        b = Board.__new__(Board)
        b.grid = [row[:] for row in self.grid]
        b.turn = self.turn
        b.castling = set(self.castling)
        b.ep = self.ep
        b.halfmove = self.halfmove
        b.fullmove = self.fullmove
        b.history = []
        b.pos_counts = dict(self.pos_counts)
        return b
