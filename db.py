from contextlib import closing
import json
import os
import sqlite3
import time


class GameDB:
    def __init__(self, path):
        self.path = path
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with closing(sqlite3.connect(path)) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    bankroll INTEGER NOT NULL DEFAULT 10000,
                    wins INTEGER NOT NULL DEFAULT 0,
                    losses INTEGER NOT NULL DEFAULT 0,
                    draws INTEGER NOT NULL DEFAULT 0
                );
                INSERT OR IGNORE INTO profile (id, bankroll, wins, losses, draws)
                VALUES (1, 10000, 0, 0, 0);

                CREATE TABLE IF NOT EXISTS games (
                    id TEXT PRIMARY KEY,
                    mode TEXT NOT NULL,
                    ai_level TEXT NOT NULL,
                    player_color TEXT NOT NULL,
                    stake INTEGER NOT NULL DEFAULT 0,
                    fen TEXT NOT NULL,
                    moves_json TEXT NOT NULL,
                    captured_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    winner TEXT NOT NULL DEFAULT '',
                    settled INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );
                """
            )
            conn.commit()

    def get_profile(self):
        with closing(sqlite3.connect(self.path)) as conn:
            r = conn.execute("SELECT bankroll, wins, losses, draws FROM profile WHERE id = 1").fetchone()
        return {"bankroll": r[0], "wins": r[1], "losses": r[2], "draws": r[3]}

    def save_game(self, gid, mode, ai_level, player_color, stake, fen, moves, captured, status, winner=""):
        now = int(time.time())
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute(
                """
                INSERT INTO games (id, mode, ai_level, player_color, stake, fen, moves_json, captured_json, status, winner, settled, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    fen = excluded.fen,
                    moves_json = excluded.moves_json,
                    captured_json = excluded.captured_json,
                    status = excluded.status,
                    winner = excluded.winner,
                    updated_at = excluded.updated_at
                """,
                (
                    gid,
                    mode,
                    ai_level,
                    player_color,
                    stake,
                    fen,
                    json.dumps(moves),
                    json.dumps(captured),
                    status,
                    winner,
                    now,
                    now,
                ),
            )
            conn.commit()

    def load_game(self, gid):
        with closing(sqlite3.connect(self.path)) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute("SELECT * FROM games WHERE id = ?", (gid,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["moves"] = json.loads(d.pop("moves_json"))
        d["captured"] = json.loads(d.pop("captured_json"))
        return d

    def settle_game(self, gid, result_kind):
        # result_kind: 'win', 'loss', 'draw'
        with closing(sqlite3.connect(self.path)) as conn:
            row = conn.execute("SELECT stake, settled, mode FROM games WHERE id = ?", (gid,)).fetchone()
            if not row or row[1]:
                return self.get_profile()
            stake, _, mode = row
            if mode != "ai" or stake <= 0:
                conn.execute("UPDATE games SET settled = 1 WHERE id = ?", (gid,))
                conn.commit()
                return self.get_profile()

            if result_kind == "win":
                conn.execute("UPDATE profile SET bankroll = bankroll + ?, wins = wins + 1 WHERE id = 1", (stake,))
            elif result_kind == "loss":
                conn.execute("UPDATE profile SET bankroll = MAX(0, bankroll - ?), losses = losses + 1 WHERE id = 1", (stake,))
            else:
                conn.execute("UPDATE profile SET draws = draws + 1 WHERE id = 1")
            conn.execute("UPDATE games SET settled = 1 WHERE id = ?", (gid,))
            conn.commit()
        return self.get_profile()

    def reset_bankroll(self):
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute("UPDATE profile SET bankroll = 10000 WHERE id = 1")
            conn.commit()
        return self.get_profile()

    def recent_games(self, limit=12):
        with closing(sqlite3.connect(self.path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, mode, ai_level, stake, status, winner, updated_at FROM games ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]
