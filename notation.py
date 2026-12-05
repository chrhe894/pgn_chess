"""Läser dragtext på svenska eller engelska och spelar upp den med python-chess."""

import re
from dataclasses import dataclass, field

import chess

# Svenska pjäsbokstäver -> engelska (SAN)
SV_TO_EN = {"K": "K", "D": "Q", "T": "R", "L": "B", "S": "N"}

RESULT_WORDS = {
    "remi": "1/2-1/2",
    "½-½": "1/2-1/2",
    "1/2-1/2": "1/2-1/2",
    "uppgivet": None,  # resultat beror på vems tur det är
    "1-0": "1-0",
    "0-1": "0-1",
    "*": "*",
}


@dataclass
class ParseResult:
    board: chess.Board
    moves: list = field(default_factory=list)   # chess.Move
    sans: list = field(default_factory=list)    # engelska SAN
    result: str = "*"
    error_index: int | None = None              # index i tokens
    error_token: str | None = None
    error_ply: int | None = None                # halvdragsnummer (0-baserat)
    candidates: list = field(default_factory=list)  # lagliga drag (SAN) vid fel


def normalize(token: str, lang: str = "sv") -> str:
    """Gör om en handskriven dragtoken till SAN som python-chess förstår."""
    t = token.strip()
    t = re.sub(r"[!?]+", "", t)            # anmärkningar
    t = t.replace("0-0-0", "O-O-O").replace("0-0", "O-O")
    t = t.replace("o-o-o", "O-O-O").replace("o-o", "O-O")
    t = t.replace(":", "x").replace("×", "x").replace("–", "-")
    if t.startswith("O-O"):
        return t
    # Ta-d1 -> Tad1, Tb1-d1 -> Tb1d1
    t = re.sub(r"^([KDTLSQRBN][a-h]?[1-8]?)-([a-h][1-8])", r"\1\2", t)
    # Promotering: d1-D, d1D, d1=D, d1(D) -> d1=D
    t = re.sub(r"^([a-h]x?[a-h]?[18])-?=?\(?([DTLSQRBN])\)?$",
               lambda mo: mo.group(1) + "=" + mo.group(2), t)
    t = re.sub(r"=([DTLSQRBN])", lambda mo: "=" + _piece(mo.group(1), lang), t)
    if t and t[0] in "KDTLSQRBN":
        t = _piece(t[0], lang) + t[1:]
    return t


def _piece(letter: str, lang: str) -> str:
    if lang == "en":
        return letter
    return SV_TO_EN.get(letter, letter)


def tokenize(text: str) -> list[str]:
    """Delar upp text i dragtokens. Tar bort dragnummer."""
    tokens = []
    for raw in text.replace("\n", " ").split():
        if re.fullmatch(r"\d+\.*", raw):          # "12" eller "12."
            continue
        raw = re.sub(r"^\d+\.+", "", raw)         # "12.e4" -> "e4"
        if raw:
            tokens.append(raw)
    return tokens


def play(text: str, lang: str = "sv", fen: str | None = None) -> ParseResult:
    board = chess.Board(fen) if fen else chess.Board()
    res = ParseResult(board=board.copy())
    for i, tok in enumerate(tokenize(text)):
        low = tok.lower()
        if low in RESULT_WORDS:
            r = RESULT_WORDS[low]
            if r is None:  # uppgivet: den som är vid draget förlorar
                r = "0-1" if board.turn == chess.WHITE else "1-0"
            res.result = r
            break
        san = normalize(tok, lang)
        try:
            move = board.parse_san(san)
        except ValueError:
            res.error_index = i
            res.error_token = tok
            res.error_ply = len(res.moves)
            res.candidates = sorted(board.san(m) for m in board.legal_moves)
            break
        res.sans.append(board.san(move))
        res.moves.append(move)
        board.push(move)
    if res.result == "*" and board.is_checkmate():
        res.result = "0-1" if board.turn == chess.WHITE else "1-0"
    res.board = board
    return res
