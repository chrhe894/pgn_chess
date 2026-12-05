"use strict";

const $ = (id) => document.getElementById(id);
const state = { game: null, ply: 0, flipped: false, lang: "sv" };

// ---------- API ----------
async function api(path, options) {
  const res = await fetch(path, options);
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

async function init() {
  const games = await api("/api/games");
  const sel = $("game-select");
  sel.innerHTML = "";
  for (const g of games) {
    const h = g.headers;
    const opt = document.createElement("option");
    opt.value = g.id;
    opt.textContent = `${h.White} – ${h.Black} (${h.Date || "?"})`;
    sel.append(opt);
  }
  sel.onchange = () => loadGame(sel.value);
  if (games.length) await loadGame(games[0].id);
}

async function loadGame(id) {
  setGame(await api(`/api/games/${id}`));
  $("source").value = state.game.source || "";
}

async function parseText() {
  const lang = document.querySelector("input[name=lang]:checked").value;
  const data = await api("/api/parse", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: $("source").value, lang }),
  });
  // Behåll uppgifterna (namn, datum m.m.) när bara dragen rättas
  data.headers = { ...(state.game ? state.game.headers : {}) };
  setGame(data, { keepOriginals: true });
}

const LOW_CONFIDENCE = 0.7;

function setGame(game, { keepOriginals = false } = {}) {
  state.game = game;
  state.ply = game.san.length;
  // Celler som modellen var osäker på, som halvdragsnummer (1 = vits första drag)
  state.low = new Set();
  for (const c of game.cells || []) {
    if (c.confidence < LOW_CONFIDENCE || !c.text) {
      state.low.add((c.number - 1) * 2 + (c.color === "white" ? 1 : 2));
    }
  }
  $("notes").textContent = game.notes || "";
  game.headers = game.headers || {};
  fillMeta();
  if (!keepOriginals) clearOriginals();
  renderMoves();
  render();
}

function fillMeta() {
  const h = state.game.headers;
  for (const el of document.querySelectorAll("#meta-form [data-h]")) {
    el.value = h[el.dataset.h] || "";
  }
}

function onMetaInput(e) {
  const el = e.target.closest("[data-h]");
  if (!el || !state.game) return;
  const v = el.value.trim();
  if (v) state.game.headers[el.dataset.h] = v;
  else delete state.game.headers[el.dataset.h];
  renderPlayers();
}

function buildPgn() {
  const g = state.game;
  const tags = { Event: "?", Site: "?", Date: "????.??.??", Round: "?", White: "?", Black: "?", ...g.headers };
  tags.Result = g.headers.Result || g.result || "*";
  let out = "";
  for (const [k, v] of Object.entries(tags)) out += `[${k} "${String(v).replace(/\\/g, "").replace(/"/g, "'")}"]\n`;
  const parts = [];
  g.san.forEach((s, i) => parts.push(i % 2 === 0 ? `${i / 2 + 1}. ${s}` : s));
  return { pgn: out + "\n" + parts.join(" ") + " " + tags.Result + "\n", tags };
}

function fileName(tags, ext) {
  return `${(tags.White + "-" + tags.Black).replace(/[^\w-]+/g, "_")}.${ext}`;
}

function saveFile(name, text, type) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}

// Varnar om partiet har ett drag som inte gick att tolka
function exportOk() {
  const g = state.game;
  if (!g || !g.san.length) return false;
  if (g.error) {
    return confirm(`Partiet innehåller ett drag som inte kunde tolkas ("${g.error.token}").\n` +
      `Exporten tar med dragen fram till och med drag ${g.san.length}. Fortsätta?`);
  }
  return true;
}

function clearOriginals() {
  for (const img of $("originals").querySelectorAll("img")) URL.revokeObjectURL(img.src);
  $("originals").innerHTML = "";
}

async function initUpload() {
  try {
    const status = await api("/api/upload/status");
    if (!status.enabled) {
      $("upload-disabled").hidden = false;
      for (const el of $("upload-form").querySelectorAll("input, select, button")) el.disabled = true;
    }
  } catch { /* lämna formuläret som det är */ }
  $("upload-code").value = localStorage.getItem("accessCode") || "";
}

async function uploadFiles(ev) {
  ev.preventDefault();
  const files = [...$("upload-files").files];
  if (!files.length) return;
  const btn = $("btn-upload");
  const status = $("status");
  btn.disabled = true;
  btn.textContent = "Läser av…";
  status.classList.remove("error");
  status.textContent = "Bilderna skickas och tolkas. Det kan ta en halv minut.";
  try {
    const form = new FormData();
    for (const f of files) form.append("files", f);
    form.append("lang", $("upload-lang").value);
    const code = $("upload-code").value;
    const res = await fetch("/api/upload", { method: "POST", body: form, headers: { "X-Access-Code": code } });
    if (!res.ok) {
      let detail = `${res.status} ${res.statusText}`;
      try { detail = (await res.json()).detail || detail; } catch { /* ingen JSON */ }
      throw new Error(typeof detail === "string" ? detail : "Ogiltig förfrågan.");
    }
    localStorage.setItem("accessCode", code);
    const data = await res.json();
    $("source").value = data.source;
    setGame(data);
    for (const f of files) {
      const img = document.createElement("img");
      img.src = URL.createObjectURL(f);
      img.alt = f.name;
      img.onclick = () => window.open(img.src, "_blank");
      $("originals").append(img);
    }
  } catch (e) {
    status.classList.add("error");
    status.textContent = e.message;
  } finally {
    btn.disabled = false;
    btn.textContent = "Läs av protokollet";
  }
}

// ---------- Rendering ----------
function parseFen(fen) {
  const rows = fen.split(" ")[0].split("/");
  const grid = [];
  for (const row of rows) {
    const cells = [];
    for (const ch of row) {
      if (/\d/.test(ch)) for (let i = 0; i < +ch; i++) cells.push(null);
      else cells.push((ch === ch.toUpperCase() ? "w" : "b") + ch.toUpperCase());
    }
    grid.push(cells);
  }
  return grid; // grid[0] = rank 8
}

function render() {
  const g = state.game;
  if (!g) return;
  const grid = parseFen(g.fens[state.ply]);
  const last = g.lastMove[state.ply];
  const board = $("board");
  board.innerHTML = "";
  for (let r = 0; r < 8; r++) {
    for (let f = 0; f < 8; f++) {
      const rank = state.flipped ? r : 7 - r; // 0-based rank (0 = rank 1)
      const file = state.flipped ? 7 - f : f;
      const name = "abcdefgh"[file] + (rank + 1);
      const div = document.createElement("div");
      div.className = "sq" + ((file + rank) % 2 === 0 ? " dark" : "") +
        (last && last.includes(name) ? " hl" : "");
      const piece = grid[7 - rank][file];
      if (piece) {
        const img = document.createElement("img");
        img.src = `/static/pieces/${piece}.svg`;
        img.alt = piece;
        div.append(img);
      }
      if (f === 0) div.insertAdjacentHTML("beforeend", `<span class="coord rank">${rank + 1}</span>`);
      if (r === 7) div.insertAdjacentHTML("beforeend", `<span class="coord file">${"abcdefgh"[file]}</span>`);
      board.append(div);
    }
  }
  renderPlayers();
  renderStatus();
  for (const el of document.querySelectorAll("#moves .mv")) {
    el.classList.toggle("cur", +el.dataset.ply === state.ply);
  }
  const cur = document.querySelector("#moves .mv.cur");
  if (cur) cur.scrollIntoView({ block: "nearest" });
}

function renderPlayers() {
  const h = state.game.headers || {};
  const mk = (color) => {
    const name = h[color === "w" ? "White" : "Black"] || (color === "w" ? "Vit" : "Svart");
    const elo = h[color === "w" ? "WhiteElo" : "BlackElo"];
    return `<span class="dot ${color}"></span>${escapeHtml(name)}` +
      (elo ? ` <span class="elo">(${escapeHtml(elo)})</span>` : "");
  };
  $("top-player").innerHTML = mk(state.flipped ? "w" : "b");
  $("bottom-player").innerHTML = mk(state.flipped ? "b" : "w");
}

function renderMoves() {
  const g = state.game;
  const sans = state.lang === "sv" ? g.sanSv : g.san;
  const ol = $("moves");
  ol.innerHTML = "";
  for (let i = 0; i < sans.length; i += 2) {
    const li = document.createElement("li");
    li.innerHTML = `<span class="num">${i / 2 + 1}.</span>`;
    for (const j of [i, i + 1]) {
      const span = document.createElement("span");
      if (j < sans.length) {
        span.className = "mv" + (state.low && state.low.has(j + 1) ? " low" : "");
        span.dataset.ply = j + 1;
        span.textContent = sans[j];
        span.onclick = () => go(j + 1);
      }
      li.append(span);
    }
    ol.append(li);
  }
}

function renderStatus() {
  const g = state.game;
  const el = $("status");
  el.classList.remove("error");
  let msg;
  if (state.ply === 0) msg = "Startställning";
  else {
    const n = Math.ceil(state.ply / 2);
    const sans = state.lang === "sv" ? g.sanSv : g.san;
    msg = `Drag ${n}${state.ply % 2 ? "." : "..."} ${sans[state.ply - 1]}`;
  }
  if (state.ply === g.san.length) {
    if (g.result && g.result !== "*") msg += `   Resultat: ${g.result}`;
    if (g.error) {
      const n = Math.floor(g.san.length / 2) + 1;
      const dots = g.san.length % 2 === 0 ? "." : "...";
      if (g.error.kind === "ambiguous") {
        msg += `\n\nTvetydigt drag "${g.error.token}" som drag ${n}${dots}\n` +
          `Flera pjäser kan gå dit. Skriv vilken, till exempel: ${g.error.candidates.join("  eller  ")}`;
      } else {
        msg += `\n\nKan inte tolka "${g.error.token}" som drag ${n}${dots}\n` +
          `Lagliga drag: ${g.error.candidates.join(" ")}`;
      }
      el.classList.add("error");
    }
  }
  el.textContent = msg;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ---------- Navigering ----------
function go(ply) {
  if (!state.game) return;
  state.ply = Math.max(0, Math.min(ply, state.game.san.length));
  render();
}

function downloadPgn() {
  if (!exportOk()) return;
  const { pgn, tags } = buildPgn();
  saveFile(fileName(tags, "pgn"), pgn, "application/x-chess-pgn");
}

async function copyPgn() {
  if (!exportOk()) return;
  const btn = $("btn-copy");
  try {
    await navigator.clipboard.writeText(buildPgn().pgn);
    btn.textContent = "Kopierat ✓";
  } catch {
    btn.textContent = "Kunde inte kopiera";
  }
  setTimeout(() => { btn.textContent = "Kopiera PGN"; }, 2000);
}

function downloadText() {
  const g = state.game;
  if (!g) return;
  saveFile(fileName(buildPgn().tags, "txt"), $("source").value || g.san.join(" "), "text/plain");
}

// ---------- Händelser ----------
$("btn-first").onclick = () => go(0);
$("btn-prev").onclick = () => go(state.ply - 1);
$("btn-next").onclick = () => go(state.ply + 1);
$("btn-last").onclick = () => go(Infinity);
$("btn-flip").onclick = () => { state.flipped = !state.flipped; render(); };
$("btn-pgn").onclick = downloadPgn;
$("btn-copy").onclick = copyPgn;
$("btn-txt").onclick = downloadText;
$("meta-form").addEventListener("input", onMetaInput);
$("upload-form").onsubmit = uploadFiles;
$("btn-load").onclick = () => parseText().catch((e) => { $("status").textContent = e.message; });
$("display-lang").onchange = (e) => { state.lang = e.target.value; renderMoves(); render(); };

document.addEventListener("keydown", (e) => {
  if (e.target.matches("textarea, select, input")) return;
  if (e.key === "ArrowLeft") go(state.ply - 1);
  else if (e.key === "ArrowRight") go(state.ply + 1);
  else if (e.key === "Home") go(0);
  else if (e.key === "End") go(Infinity);
  else if (e.key.toLowerCase() === "f") { state.flipped = !state.flipped; render(); }
});

initUpload();
init().catch((e) => { $("status").textContent = "Kunde inte läsa partier: " + e.message; });
