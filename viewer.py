"""Enkelt schackbräde för att spela igenom ett parti (svensk eller engelsk notation).

Kör:  python viewer.py [fil.txt|fil.pgn]
"""

import sys
import tkinter as tk
from tkinter import filedialog, ttk

import chess
import chess.pgn

from notation import play

LIGHT, DARK = "#f0d9b5", "#b58863"
HILITE = "#f7ec74"
SQ = 72
GLYPH = {"K": "♚", "Q": "♛", "R": "♜", "B": "♝", "N": "♞", "P": "♟"}
FONT = ("Segoe UI Symbol", int(SQ * 0.7))


class Viewer(tk.Tk):
    def __init__(self, path: str | None = None):
        super().__init__()
        self.title("PGN Chess – genomspelning")
        self.flipped = False
        self.moves: list[chess.Move] = []
        self.sans: list[str] = []
        self.result = "*"
        self.ply = 0
        self.headers: dict[str, str] = {}

        left = ttk.Frame(self)
        left.grid(row=0, column=0, padx=8, pady=8)
        self.canvas = tk.Canvas(left, width=SQ * 8 + 24, height=SQ * 8 + 24,
                                highlightthickness=0)
        self.canvas.pack()

        nav = ttk.Frame(left)
        nav.pack(pady=6)
        for text, cmd in [("⏮", self.first), ("◀", self.prev), ("▶", self.next),
                          ("⏭", self.last), ("Vänd", self.flip)]:
            ttk.Button(nav, text=text, width=6, command=cmd).pack(side="left", padx=2)
        self.status = ttk.Label(left, text="", wraplength=SQ * 8)
        self.status.pack()

        right = ttk.Frame(self)
        right.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=8)
        top = ttk.Frame(right)
        top.pack(fill="x")
        ttk.Label(top, text="Notation:").pack(side="left")
        self.lang = tk.StringVar(value="sv")
        ttk.Radiobutton(top, text="Svenska (S L T D K)", variable=self.lang,
                        value="sv").pack(side="left", padx=4)
        ttk.Radiobutton(top, text="Engelska (N B R Q K)", variable=self.lang,
                        value="en").pack(side="left")

        self.text = tk.Text(right, width=44, height=12, wrap="word")
        self.text.pack(fill="x", pady=4)
        btns = ttk.Frame(right)
        btns.pack(fill="x")
        ttk.Button(btns, text="Läs in drag", command=self.load_text).pack(side="left")
        ttk.Button(btns, text="Öppna fil…", command=self.open_file).pack(side="left", padx=4)
        ttk.Button(btns, text="Spara PGN…", command=self.save_pgn).pack(side="left")

        self.listbox = tk.Listbox(right, width=30, height=20, font=("Consolas", 11),
                                  exportselection=False)
        self.listbox.pack(fill="both", expand=True, pady=(8, 0))
        self.listbox.bind("<<ListboxSelect>>", self.on_select)

        self.bind("<Left>", lambda e: self.prev())
        self.bind("<Right>", lambda e: self.next())
        self.bind("<Home>", lambda e: self.first())
        self.bind("<End>", lambda e: self.last())

        if path:
            self.read_path(path)
        self.draw()

    # ---------- laddning ----------
    def open_file(self):
        path = filedialog.askopenfilename(
            filetypes=[("Partier", "*.pgn *.txt"), ("Alla filer", "*.*")])
        if path:
            self.read_path(path)

    def read_path(self, path: str):
        with open(path, encoding="utf-8") as f:
            content = f.read()
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        if path.lower().endswith(".pgn"):
            self.load_pgn(content)
        else:
            self.load_text()

    def load_pgn(self, content: str):
        import io
        game = chess.pgn.read_game(io.StringIO(content))
        if game is None:
            self.status.config(text="Ingen PGN hittades.")
            return
        self.headers = dict(game.headers)
        board = game.board()
        self.moves, self.sans = [], []
        for mv in game.mainline_moves():
            self.sans.append(board.san(mv))
            self.moves.append(mv)
            board.push(mv)
        self.result = game.headers.get("Result", "*")
        self.error = None
        self.last()
        self.fill_list()

    def load_text(self):
        res = play(self.text.get("1.0", "end"), self.lang.get())
        self.moves, self.sans, self.result = res.moves, res.sans, res.result
        self.error = res
        self.fill_list()
        self.last() if res.error_index is None else self.go(len(self.moves))

    # ---------- navigering ----------
    def go(self, ply: int):
        self.ply = max(0, min(ply, len(self.moves)))
        self.draw()

    def first(self): self.go(0)
    def prev(self): self.go(self.ply - 1)
    def next(self): self.go(self.ply + 1)
    def last(self): self.go(len(self.moves))
    def flip(self):
        self.flipped = not self.flipped
        self.draw()

    def on_select(self, _):
        sel = self.listbox.curselection()
        if sel:
            self.go(sel[0] + 1)

    # ---------- visning ----------
    def fill_list(self):
        self.listbox.delete(0, "end")
        for i, san in enumerate(self.sans):
            num = f"{i // 2 + 1}." if i % 2 == 0 else "   "
            self.listbox.insert("end", f"{num:<4}{san}")

    def board_at(self, ply: int) -> chess.Board:
        b = chess.Board()
        for mv in self.moves[:ply]:
            b.push(mv)
        return b

    def draw(self):
        c = self.canvas
        c.delete("all")
        board = self.board_at(self.ply)
        last = self.moves[self.ply - 1] if self.ply else None
        off = 12
        for sq in chess.SQUARES:
            f, r = chess.square_file(sq), chess.square_rank(sq)
            x = (7 - f if self.flipped else f) * SQ + off
            y = (r if self.flipped else 7 - r) * SQ + off
            color = LIGHT if (f + r) % 2 else DARK
            if last and sq in (last.from_square, last.to_square):
                color = HILITE
            c.create_rectangle(x, y, x + SQ, y + SQ, fill=color, outline="")
            piece = board.piece_at(sq)
            if piece:
                self.draw_piece(x + SQ / 2, y + SQ / 2, piece)
        for i in range(8):
            fl = "hgfedcba"[i] if self.flipped else "abcdefgh"[i]
            rk = str(i + 1) if self.flipped else str(8 - i)
            c.create_text(off + i * SQ + SQ / 2, off + 8 * SQ + 8, text=fl)
            c.create_text(6, off + i * SQ + SQ / 2, text=rk)
        self.update_status(board)
        self.listbox.selection_clear(0, "end")
        if self.ply:
            self.listbox.selection_set(self.ply - 1)
            self.listbox.see(self.ply - 1)

    def draw_piece(self, cx, cy, piece):
        g = GLYPH[piece.symbol().upper()]
        white = piece.color == chess.WHITE
        if white:
            for dx, dy in [(-1, -1), (1, -1), (-1, 1), (1, 1), (0, -2), (0, 2), (-2, 0), (2, 0)]:
                self.canvas.create_text(cx + dx, cy + dy, text=g, font=FONT, fill="black")
        self.canvas.create_text(cx, cy, text=g, font=FONT,
                                fill="white" if white else "black")

    def update_status(self, board: chess.Board):
        if self.ply == 0:
            msg = f"Startställning. {len(self.moves)} halvdrag."
        else:
            n = (self.ply + 1) // 2
            dots = "." if self.ply % 2 else "..."
            msg = f"Drag {n}{dots} {self.sans[self.ply - 1]}"
        if self.ply == len(self.moves):
            if board.is_checkmate():
                msg += "  Schackmatt."
            elif board.is_stalemate():
                msg += "  Patt."
            if self.result != "*":
                msg += f"  Resultat: {self.result}"
            err = getattr(self, "error", None)
            if err is not None and err.error_index is not None:
                msg += (f"\n\nKan inte tolka '{err.error_token}' som drag "
                        f"{len(self.moves) // 2 + 1}{'.' if len(self.moves) % 2 == 0 else '...'}\n"
                        f"Lagliga drag: {' '.join(err.candidates)}")
        self.status.config(text=msg)

    # ---------- export ----------
    def save_pgn(self):
        path = filedialog.asksaveasfilename(defaultextension=".pgn",
                                            filetypes=[("PGN", "*.pgn")])
        if not path:
            return
        game = chess.pgn.Game()
        for k, v in self.headers.items():
            game.headers[k] = v
        node = game
        for mv in self.moves:
            node = node.add_variation(mv)
        game.headers["Result"] = self.result
        with open(path, "w", encoding="utf-8") as f:
            print(game, file=f, end="\n\n")


if __name__ == "__main__":
    Viewer(sys.argv[1] if len(sys.argv) > 1 else None).mainloop()
