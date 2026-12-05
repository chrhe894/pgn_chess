"""Webbtjänst: bräde och genomspelning av partier.

Lokalt:   uvicorn app.main:app --reload
"""

import json
from pathlib import Path

import chess
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from notation import play

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ROOT / "examples"
STATIC = ROOT / "static"

app = FastAPI(title="PGN Chess")

# Engelska pjäsbokstäver -> svenska, för visning
EN_TO_SV = {"K": "K", "Q": "D", "R": "T", "B": "L", "N": "S"}


def to_swedish(san: str) -> str:
    """Gör om engelsk SAN till svenska pjäsbokstäver (t.ex. Nf3 -> Sf3, e8=Q -> e8=D)."""
    out = []
    for i, ch in enumerate(san):
        if ch in EN_TO_SV and (i == 0 or san[i - 1] == "="):
            out.append(EN_TO_SV[ch])
        else:
            out.append(ch)
    return "".join(out)


def build_game(text: str, lang: str) -> dict:
    res = play(text, lang)
    board = chess.Board()
    fens = [board.fen()]
    squares = [None]
    sans, sans_sv = [], []
    for mv in res.moves:
        sans.append(board.san(mv))
        sans_sv.append(to_swedish(sans[-1]))
        board.push(mv)
        fens.append(board.fen())
        squares.append([chess.square_name(mv.from_square), chess.square_name(mv.to_square)])
    error = None
    if res.error_index is not None:
        error = {
            "token": res.error_token,
            "ply": res.error_ply,
            "candidates": [to_swedish(c) for c in res.candidates],
        }
    return {
        "fens": fens,
        "lastMove": squares,
        "san": sans,
        "sanSv": sans_sv,
        "result": res.result,
        "error": error,
    }


def load_catalog() -> list[dict]:
    path = EXAMPLES / "games.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


@app.get("/api/games")
def list_games():
    return [{"id": g["id"], "headers": g["headers"]} for g in load_catalog()]


@app.get("/api/games/{game_id}")
def get_game(game_id: str):
    for g in load_catalog():
        if g["id"] == game_id:
            text = (EXAMPLES / g["file"]).read_text(encoding="utf-8")
            data = build_game(text, "sv")
            data["id"] = game_id
            data["headers"] = g["headers"]
            data["source"] = text
            return data
    raise HTTPException(404, "Partiet finns inte")


class ParseRequest(BaseModel):
    text: str = Field(max_length=20000)
    lang: str = Field(default="sv", pattern="^(sv|en)$")


@app.post("/api/parse")
def parse(req: ParseRequest):
    return build_game(req.text, req.lang)


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
