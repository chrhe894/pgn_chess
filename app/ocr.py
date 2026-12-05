"""Tolkning av handskrivna partiblanketter med OpenAI (bildförståelse)."""

import base64
import json
import os
import re

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["headers", "moves", "notes"],
    "properties": {
        "headers": {
            "type": "object",
            "additionalProperties": False,
            "required": ["white", "black", "white_elo", "black_elo", "date", "event",
                         "round", "board", "opening", "result_text"],
            "properties": {k: {"type": ["string", "null"]} for k in
                           ["white", "black", "white_elo", "black_elo", "date", "event",
                            "round", "board", "opening", "result_text"]},
        },
        "moves": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["number", "color", "text", "confidence"],
                "properties": {
                    "number": {"type": "integer"},
                    "color": {"type": "string", "enum": ["white", "black"]},
                    "text": {"type": ["string", "null"]},
                    "confidence": {"type": "number"},
                },
            },
        },
        "notes": {"type": ["string", "null"]},
    },
}

PROMPT = """Du läser av en handskriven schackblankett (partiprotokoll), oftast på svenska.
Bilderna är de olika sidorna (fram- och baksida) av samma parti, i ordning.

Regler:
- Skriv varje drag exakt som det står i cellen. Rätta INTE felaktiga eller omöjliga drag. Ett senare steg kontrollerar dragen mot schackreglerna.
- Svenska pjäsbokstäver: K kung, D dam, T torn, L löpare, S springare. Bönder har ingen bokstav. Behåll bokstäverna som de står.
- Behåll tecken som x, +, #, 0-0 eller O-O, 0-0-0, = eller bindestreck vid promotering (till exempel d1-D) och Ta-d1. Ta bort anmärkningar som !, ? och ?! från draget (de hör inte till draget).
- Skribenter blandar ofta ihop liknande tecken (g/q, 1/l, 4/y, a/o/e/c, f/t, S/5). Välj det som är mest rimligt som schackdrag, men sänk confidence när du är osäker.
- Ge ett objekt per ifylld cell med blankettens tryckta dragnummer, färg (vit eller svart), text och confidence mellan 0 och 1.
- Hoppa över tomma celler. Om en cell innehåller ett ord som Remi, uppg (uppgivet) eller ½, skriv ordet som text, exakt som det står.
- Om en cell inte går att läsa alls, sätt text till null och confidence 0.
- Läs av uppgifter i huvudet på blanketten (spelare, rating, datum, event/turnering, rond, bord, spelöppning, resultat) till headers. Använd null för det som saknas. Datum skrivs som det står.
- Text i marginaler och i anmärkningsfältet är inga drag. Sammanfatta den kort i notes."""


def configured() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY"))


def _data_url(jpeg: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()


def transcribe(images: list[bytes]) -> dict:
    """Skickar bilderna till OpenAI och returnerar dict enligt SCHEMA."""
    from openai import OpenAI

    client = OpenAI(timeout=120)
    content = [{"type": "input_text", "text": PROMPT}]
    for img in images:
        content.append({"type": "input_image", "image_url": _data_url(img), "detail": "high"})
    resp = client.responses.create(
        model=os.environ.get("OPENAI_MODEL", "gpt-5.4"),
        input=[{"role": "user", "content": content}],
        text={"format": {"type": "json_schema", "name": "scoresheet",
                         "schema": SCHEMA, "strict": True}},
    )
    return json.loads(resp.output_text)


def moves_to_text(moves: list[dict]) -> str:
    """Bygger dragtext i ordning. Saknade drag blir '??', så att tolkningen stannar där."""
    cells = {}
    for m in moves:
        if not 1 <= m["number"] <= 300:
            continue
        color = 0 if m["color"] == "white" else 1
        txt = (m.get("text") or "").replace(" ", "")
        cells[(m["number"], color)] = txt or "??"
    if not cells:
        return ""
    last = max(cells)
    parts = []
    for num in range(1, last[0] + 1):
        for color in (0, 1):
            if (num, color) > last:
                break
            parts.append(cells.get((num, color), "??"))
    # numrera i texten för läsbarhet
    out = []
    for i, p in enumerate(parts):
        out.append(f"{i // 2 + 1}. {p}" if i % 2 == 0 else p)
    return " ".join(out)


def pgn_headers(raw: dict) -> dict:
    """Översätter modellens rubriker till PGN-taggar."""
    h = raw or {}
    out = {}
    if h.get("white"):
        out["White"] = h["white"]
    if h.get("black"):
        out["Black"] = h["black"]
    if h.get("white_elo") and re.fullmatch(r"\d{3,4}", h["white_elo"].strip()):
        out["WhiteElo"] = h["white_elo"].strip()
    if h.get("black_elo") and re.fullmatch(r"\d{3,4}", h["black_elo"].strip()):
        out["BlackElo"] = h["black_elo"].strip()
    if h.get("event"):
        out["Event"] = h["event"]
    if h.get("round"):
        out["Round"] = h["round"]
    if h.get("board"):
        out["Board"] = h["board"]
    if h.get("opening"):
        out["Opening"] = h["opening"]
    out["Date"] = _pgn_date(h.get("date"))
    return out


def _pgn_date(text: str | None) -> str:
    """'8/12 1991' eller '10.12.1989' -> '1991.12.08'. Okänt -> '????.??.??'."""
    if not text:
        return "????.??.??"
    m = re.search(r"(\d{1,2})\s*[/.\-]\s*(\d{1,2})\D+(\d{4})", text)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), m.group(3)
        if 1 <= d <= 31 and 1 <= mo <= 12:
            return f"{y}.{mo:02d}.{d:02d}"
    return "????.??.??"
