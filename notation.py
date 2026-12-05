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
    error_kind: str | None = None               # "illegal" eller "ambiguous"
    error_index: int | None = None              # index i tokens
    error_token: str | None = None
    error_ply: int | None = None                # halvdragsnummer (0-baserat)
    candidates: list = field(default_factory=list)  # lagliga drag (SAN) vid fel


# Uppgivet: resultat beror på vems tur det är. Vanligast på blanketter är "uppg".
RESIGN_WORDS = {"uppg", "uppgiv", "uppgivet", "uppgav", "upp", "resign", "resigns", "resigned"}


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


EN_PASSANT = re.compile(r"e\.?\s?p\.?", re.IGNORECASE)


def tokenize(text: str) -> list[str]:
    """Delar upp text i dragtokens. Tar bort dragnummer och en passant-tillägg (e.p., ep)."""
    tokens = []
    for raw in text.replace("\n", " ").split():
        if re.fullmatch(r"\d+\.*", raw):          # "12" eller "12."
            continue
        raw = re.sub(r"^\d+\.+", "", raw)         # "12.e4" -> "e4"
        if EN_PASSANT.fullmatch(raw):             # "e.p." som eget ord
            continue
        raw = re.sub(r"(?<=[1-8+#])e\.?p\.?$", "", raw, flags=re.IGNORECASE)  # "exf3e.p."
        if raw:
            tokens.append(raw)
    return tokens


LONG_MOVE = re.compile(r"^([a-h][1-8])[-x]?([a-h][1-8])(?:=?([QRBN]))?[+#]?$")
PROMOTION = {"Q": chess.QUEEN, "R": chess.ROOK, "B": chess.BISHOP, "N": chess.KNIGHT}


class AmbiguousMove(ValueError):
    def __init__(self, options: list[str]):
        super().__init__("tvetydigt drag")
        self.options = options


def parse_move(board: chess.Board, san: str) -> chess.Move:
    """Tolkar SAN eller lång notation (e4xf3, e2-e4). Kastar ValueError eller AmbiguousMove."""
    m = LONG_MOVE.match(san)
    if m:
        move = chess.Move(chess.parse_square(m.group(1)), chess.parse_square(m.group(2)),
                          PROMOTION.get(m.group(3)))
        if move in board.legal_moves:
            return move
        raise ValueError("olagligt drag")
    try:
        return board.parse_san(san)
    except chess.AmbiguousMoveError:
        raise AmbiguousMove(_ambiguous_options(board, san)) from None


def _ambiguous_options(board: chess.Board, san: str) -> list[str]:
    """Alla lagliga drag som kan avses, skrivna med fullständig ruta (t.ex. Ra1-e1)."""
    letter = san[0] if san and san[0] in "KQRBN" else None
    target = re.search(r"([a-h][1-8])", san.replace("x", ""))
    out = []
    for mv in board.legal_moves:
        piece = board.piece_at(mv.from_square)
        sym = piece.symbol().upper()
        if letter and sym != letter or not letter and sym != "P":
            continue
        if target and chess.square_name(mv.to_square) != target.group(1)[-2:]:
            continue
        out.append(f"{'' if sym == 'P' else sym}{chess.square_name(mv.from_square)}-{chess.square_name(mv.to_square)}")
    return out


def play(text: str, lang: str = "sv", fen: str | None = None) -> ParseResult:
    board = chess.Board(fen) if fen else chess.Board()
    res = ParseResult(board=board.copy())
    for i, tok in enumerate(tokenize(text)):
        low = tok.lower().rstrip(".")
        if low in RESIGN_WORDS:  # den som är vid draget har gett upp
            res.result = "0-1" if board.turn == chess.WHITE else "1-0"
            break
        if low in RESULT_WORDS:
            res.result = RESULT_WORDS[low]
            break
        san = normalize(tok, lang)
        try:
            move = parse_move(board, san)
        except AmbiguousMove as amb:
            res.error_kind = "ambiguous"
            res.error_index = i
            res.error_token = tok
            res.error_ply = len(res.moves)
            res.candidates = amb.options
            break
        except ValueError:
            res.error_kind = "illegal"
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
