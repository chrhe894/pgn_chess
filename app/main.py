"""Webbtjänst: bräde och genomspelning av partier.

Lokalt:   uvicorn app.main:app --reload
"""

import json
import logging
import os
import secrets
import time
from collections import defaultdict, deque
from pathlib import Path

import chess
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import images, ocr, storage
from notation import play

log = logging.getLogger("pgn_chess")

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
            "kind": res.error_kind,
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


_upload_log: dict[str, deque] = defaultdict(deque)
UPLOADS_PER_HOUR = int(os.environ.get("UPLOADS_PER_HOUR", "10"))


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for")
    return fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "?")


def _rate_limit(ip: str):
    now = time.time()
    q = _upload_log[ip]
    while q and now - q[0] > 3600:
        q.popleft()
    if len(q) >= UPLOADS_PER_HOUR:
        raise HTTPException(429, "För många uppladdningar. Försök igen om en stund.")
    q.append(now)


@app.get("/api/upload/status")
def upload_status():
    """Talar om för gränssnittet om uppladdning är påslagen."""
    return {
        "enabled": bool(os.environ.get("ACCESS_CODE")) and ocr.configured(),
        "storage": storage.enabled(),
    }


@app.post("/api/upload")
def upload(
    request: Request,
    files: list[UploadFile] = File(...),
    lang: str = Form("sv"),
    x_access_code: str = Header(default=""),
):
    access = os.environ.get("ACCESS_CODE", "")
    if not access or not ocr.configured():
        raise HTTPException(503, "Uppladdning är inte påslagen på servern.")
    if not secrets.compare_digest(x_access_code.encode(), access.encode()):
        raise HTTPException(401, "Fel åtkomstkod.")
    if lang not in ("sv", "en"):
        raise HTTPException(422, "Ogiltigt språk.")
    if not 1 <= len(files) <= images.MAX_FILES:
        raise HTTPException(422, f"Ladda upp 1–{images.MAX_FILES} bilder.")
    _rate_limit(_client_ip(request))

    try:
        prepared = [images.prepare(f.file.read(images.MAX_BYTES + 1), f.filename or "bild")
                    for f in files]
    except images.ImageError as e:
        raise HTTPException(422, str(e)) from None

    urls = [storage.save(p) for p in prepared]
    try:
        raw = ocr.transcribe(prepared)
    except Exception:
        log.exception("OpenAI-tolkning misslyckades")
        raise HTTPException(502, "Tolkningen misslyckades. Försök igen om en stund.") from None

    text = ocr.moves_to_text(raw["moves"])
    data = build_game(text, lang)
    data["headers"] = ocr.pgn_headers(raw["headers"])
    data["source"] = text
    data["notes"] = raw.get("notes")
    data["resultText"] = raw["headers"].get("result_text")
    data["cells"] = raw["moves"]
    data["imageUrls"] = [u for u in urls if u]
    return data


@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
