const byId = id => document.getElementById(id);
const write = (id, value) => { byId(id).textContent = value; };
const controls = ["club", "month", "game"].map(byId);
const [club, month, game] = controls;
const eventFilter = byId("event-filter");
const canvas = byId("timeline");
const ctx = canvas.getContext("2d");
const whole = new Intl.NumberFormat("en-US");
const shortDate = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
const fullDate = new Intl.DateTimeFormat("en-US", { weekday: "short", month: "long", day: "numeric", year: "numeric", timeZone: "UTC" });
const monthName = new Intl.DateTimeFormat("en-US", { month: "long", timeZone: "UTC" });

let games = [];
let pitches = [];
let domain = [];
let visible = [];
let selected = 0;
let selectedInning = null;
let activeGame;
let listRequest;
let gameRequest;
let retry;
let plot;

function number(value) {
  if (value == null || value === "") return null;
  const result = Number(value);
  return Number.isFinite(result) ? result : null;
}

function price(value) {
  const result = number(value);
  return result != null && result >= 0 && result <= 1 ? result : null;
}

function matchLabel(row) {
  return row.away + " at " + row.home;
}

function formatDate(date, format) {
  const parsed = Date.parse(date + "T00:00:00Z");
  return Number.isFinite(parsed) ? format.format(parsed) : date;
}

function displayMessage(title, detail, action) {
  byId("workspace").hidden = true;
  byId("message").hidden = false;
  write("message-title", title);
  write("message-detail", detail);
  byId("retry").hidden = !action;
  retry = action;
}

async function get(path, params, signal) {
  const query = new URLSearchParams(Object.entries(params).filter(([, value]) => value));
  const response = await fetch(path + "?" + query, { signal, cache: "no-store" });
  if (!response.ok) throw new Error("Request failed (" + response.status + ")");
  return response.json();
}

function selectOptions(select, first, values) {
  select.replaceChildren(new Option(first, ""), ...values.map(([label, value]) => new Option(label, value)));
}

async function loadGames(initial = false) {
  listRequest?.abort();
  gameRequest?.abort();
  const request = new AbortController();
  listRequest = request;
  const previous = game.value;
  game.disabled = true;
  write("filter-status", "");
  displayMessage("Loading games", "Reading the local ClickHouse database.");
  try {
    const result = await get("/api/games", { team: club.value, month: month.value }, request.signal);
    if (request.signal.aborted) return;
    if (!Array.isArray(result.games)) throw new Error("Game list unavailable");
    games = result.games.sort((a, b) => b.date.localeCompare(a.date) || Number(b.first_ms) - Number(a.first_ms));
    byId("indicator").classList.add("connected");
    if (initial) {
      const clubs = [...new Set(games.flatMap(row => [row.away, row.home]))].filter(Boolean).sort();
      const months = [...new Set(games.map(row => Number(row.date.slice(5, 7))))].sort((a, b) => a - b);
      selectOptions(club, "All clubs", clubs.map(value => [value, value]));
      selectOptions(month, "All months", months.map(value => [monthName.format(Date.UTC(2026, value - 1, 1)), value]));
    }
    const count = games.length;
    write("filter-status", whole.format(count) + (count === 1 ? " game" : " games"));
    if (!count) {
      const detail = initial ? "Load the 2026 games into ClickHouse and retry." : "Choose a different club or month.";
      game.replaceChildren(new Option("No games available", ""));
      displayMessage("No games found", detail, initial ? () => loadGames(true) : null);
      return;
    }
    game.replaceChildren(...games.map(row => {
      const date = formatDate(row.date, shortDate);
      const score = row.away_runs == null || row.home_runs == null ? "" : " · " + row.away_runs + " to " + row.home_runs;
      return new Option(date + " · " + matchLabel(row) + score, row.game_pk);
    }));
    const defaultGame = games.find(row => Number(row.paired) > 0) ?? games.find(row => !row.reason) ?? games[0];
    game.value = games.some(row => String(row.game_pk) === previous) ? previous : String(defaultGame.game_pk);
    game.disabled = false;
    loadGame();
  } catch (error) {
    if (request.signal.aborted) return;
    byId("indicator").classList.remove("connected");
    displayMessage("Game list unavailable", "Check that the local explorer and ClickHouse are running. " + error.message + ".", () => loadGames(initial));
  }
}

async function loadGame() {
  const summary = games.find(row => String(row.game_pk) === game.value);
  if (!summary) return;
  gameRequest?.abort();
  const request = new AbortController();
  gameRequest = request;
  displayMessage("Loading pitches", "Fetching " + matchLabel(summary) + " from ClickHouse.");
  try {
    const result = await get("/api/game", { id: game.value }, request.signal);
    if (request.signal.aborted) return;
    if (!Array.isArray(result.pitches)) throw new Error("Pitch data unavailable");
    pitches = result.pitches.sort((a, b) => a.seq - b.seq);
    activeGame = summary;
    const paired = pitches.filter(row => price(row.before) !== null && price(row.after) !== null).length;
    write("game-date", formatDate(summary.date, fullDate));
    write("matchup", matchLabel(summary));
    write("away-code", summary.away);
    write("home-code", summary.home);
    write("away-runs", summary.away_runs ?? "n/a");
    write("home-runs", summary.home_runs ?? "n/a");
    write("chart-title", summary.home + " win contract price");
    write("price-side", summary.home + " contract prices");
    write("paired", whole.format(paired));
    write("pitch-total", "of " + whole.format(pitches.length) + " pitches");
    byId("coverage").max = Math.max(1, pitches.length);
    byId("coverage").value = paired;
    const terms = typeof summary.reason === "string" ? summary.reason.trim() : "";
    if (terms) {
      const reason = terms.replaceAll("_", " ");
      write("data-notice", "No matched market (" + reason + ").");
    } else if (!pitches.length) {
      write("data-notice", "No pitch records are available for this game.");
    } else if (!paired) {
      write("data-notice", "No pitches have a recorded price on both sides of the window.");
    }
    byId("data-notice").hidden = !terms && pitches.length > 0 && paired > 0;
    const elapsed = number(result.ms);
    write("query-time", elapsed === null ? "" : "ClickHouse query · " + elapsed.toLocaleString("en-US", { maximumFractionDigits: 1 }) + " ms");
    byId("message").hidden = true;
    byId("workspace").hidden = false;
    setupInnings();
  } catch (error) {
    if (request.signal.aborted) return;
    displayMessage("Pitches unavailable", "Could not read " + matchLabel(summary) + ". " + error.message + ".", loadGame);
  }
}

function setupInnings() {
  const innings = [...new Set(pitches.map(row => row.inning))];
  const choices = [["All", null], ...innings.map(value => [value, value])];
  const buttons = choices.map(([label, inning]) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.setAttribute("aria-label", inning === null ? "All innings" : "Inning " + inning);
    button.addEventListener("click", () => {
      for (const item of buttons) item.setAttribute("aria-pressed", String(item === button));
      selectedInning = inning;
      filterPitches();
    });
    return button;
  });
  byId("innings").replaceChildren(...buttons);
  visible = [];
  buttons[0].click();
}

function filterPitches() {
  const previous = visible[selected];
  domain = selectedInning === null ? pitches : pitches.filter(row => row.inning === selectedInning);
  const event = eventFilter.value;
  visible = event ? domain.filter(row => row.event === event) : domain;
  const label = visible.length === 1 ? " pitch in view" : " pitches in view";
  write("event-count", whole.format(visible.length) + label);
  const retained = visible.indexOf(previous);
  const withPrices = visible.findIndex(row => price(row.before) !== null && price(row.after) !== null);
  inspect(retained >= 0 ? retained : Math.max(0, withPrices));
}

function clockTime(value) {
  const ms = number(value);
  return ms === null ? null : new Date(ms).toISOString().slice(11, 19) + " UTC";
}

function clockLabel(value, pivot, direction) {
  if (number(pivot) === null) return "No pitch timestamp";
  const stamp = clockTime(value);
  if (!stamp) return "No trade in window";
  const seconds = Math.abs(Number(value) - Number(pivot)) / 1000;
  return stamp + " · " + seconds.toFixed(1) + " s " + direction;
}

function inspect(index) {
  selected = Math.max(0, Math.min(index, visible.length - 1));
  const row = visible[selected];
  const batting = row?.half === "Top" ? activeGame.away : row?.half === "Bottom" ? activeGame.home : null;
  byId("previous").disabled = selected <= 0;
  byId("next").disabled = selected >= visible.length - 1;
  write("pitch-inning", row ? row.half + " " + row.inning : "");
  write("pitch-heading", row ? "Pitch " + row.seq : "No matching pitches");
  const event = row?.event === "home_run" ? "Home run" : row?.event === "strikeout" ? "Strikeout" : "";
  const description = row?.description || "";
  write("pitch-description", event && event.toLowerCase() !== description.toLowerCase()
    ? [event, description].filter(Boolean).join(" · ")
    : description);
  const mph = number(row?.mph);
  const startTime = clockTime(row?.start_ms);
  write("pitch-meta", [row?.pitch_type, mph === null ? null : mph.toFixed(1) + " mph", startTime].filter(Boolean).join(" · "));
  write("pitch-players", [row?.pitcher && row.pitcher + " pitching", row?.batter && row.batter + " batting"].filter(Boolean).join(" · "));
  const before = price(row?.before);
  const after = price(row?.after);
  write("before-price", before === null ? "n/a" : (before * 100).toFixed(1) + "¢");
  write("after-price", after === null ? "n/a" : (after * 100).toFixed(1) + "¢");
  write("before-time", row ? clockLabel(row.before_ms, row.start_ms, "before") : "");
  write("after-time", row ? clockLabel(row.after_ms, row.end_ms, "after") : "");
  const change = before !== null && after !== null && batting
    ? Number(((after - before) * (row.half === "Top" ? -100 : 100)).toFixed(1))
    : null;
  write("delta-label", batting ? batting + " price change (batting)" : "Batting team price change");
  write("delta", change === null ? "n/a" : (change > 0 ? "+" : "") + change.toFixed(1) + "¢");
  draw();
}

function draw() {
  if (!ctx || canvas.clientWidth === 0) return;
  const width = canvas.clientWidth;
  const height = canvas.clientHeight;
  const ratio = Math.min(window.devicePixelRatio || 1, 3);
  canvas.width = Math.round(width * ratio);
  canvas.height = Math.round(height * ratio);
  ctx.scale(ratio, ratio);
  const left = 44;
  const right = width - 20;
  const top = 27;
  const bottom = height - 33;
  const firstSeq = Number(domain[0]?.seq ?? 1);
  const span = Number(domain.at(-1)?.seq ?? firstSeq) - firstSeq + 1;
  const step = (right - left) / span;
  const x = seq => left + (seq - firstSeq + 0.5) * step;
  const y = value => bottom - value * (bottom - top);
  plot = { left, right, top, bottom, step, firstSeq };

  ctx.font = "600 12px Barlow, Arial, sans-serif";
  ctx.textBaseline = "middle";
  let start = 0;
  let shade = false;
  while (start < domain.length) {
    const inning = domain[start].inning;
    let end = start + 1;
    while (end < domain.length && domain[end].inning === inning) end++;
    const bandLeft = x(domain[start].seq) - step / 2;
    const bandWidth = x(domain[end - 1].seq) + step / 2 - bandLeft;
    if (shade) {
      ctx.fillStyle = "#1a202a";
      ctx.fillRect(bandLeft, top, bandWidth, bottom - top);
    }
    if (bandWidth >= 25) {
      ctx.textAlign = "center";
      ctx.fillStyle = "#b0bbc9";
      ctx.fillText("In " + inning, bandLeft + bandWidth / 2, 14);
    }
    shade = !shade;
    start = end;
  }

  ctx.textAlign = "right";
  for (const tick of [0, 25, 50, 75, 100]) {
    const at = Math.round(y(tick / 100)) + 0.5;
    ctx.fillStyle = "#b0bbc9";
    ctx.fillText(tick + "¢", left - 8, at);
    ctx.strokeStyle = tick === 50 ? "#48505b" : "#343d48";
    line(left, at, right, at);
  }

  const inspected = visible[selected];
  if (inspected) {
    const activeX = x(inspected.seq);
    ctx.strokeStyle = "#f2eee6";
    ctx.setLineDash([3, 4]);
    line(activeX, top, activeX, bottom);
    ctx.setLineDash([]);
  }

  const stride = Math.max(1, Math.ceil(span / Math.max(2, Math.floor((right - left) / 67))));
  ctx.textAlign = "center";
  ctx.fillStyle = "#b0bbc9";
  for (let seq = firstSeq; domain.length && seq < firstSeq + span; seq += stride) {
    ctx.fillText(seq, x(seq), bottom + 16);
  }
  let shown = false;
  visible.forEach(row => { shown = marks(row, false) || shown; });
  if (shown) {
    marks(inspected, true);
  } else {
    ctx.fillStyle = "#b0bbc9";
    const notice = inspected ? "No trade prices in this view" : "No matching pitches";
    ctx.fillText(notice, (left + right) / 2, (top + bottom) / 2 - 19, right - left - 12);
  }

  function marks(row, active) {
    const at = x(row.seq);
    const before = price(row.before);
    const after = price(row.after);
    if (before !== null && after !== null) {
      ctx.strokeStyle = active ? "#b0bbc9" : "#48505b";
      line(at, y(before), at, y(after));
    }
    if (after !== null) dot(at, y(after), active ? 4.5 : 2.15, "#ffad43", true);
    if (before !== null) dot(at, y(before), active ? 6 : 2.9, "#6ad6d0", false);
    return before !== null || after !== null;
  }
}

function line(fromX, fromY, toX, toY) {
  ctx.beginPath();
  ctx.moveTo(fromX, fromY);
  ctx.lineTo(toX, toY);
  ctx.stroke();
}

function dot(x, y, size, color, filled) {
  ctx.beginPath();
  ctx.arc(x, y, size, 0, Math.PI * 2);
  if (filled) {
    ctx.fillStyle = color;
    ctx.fill();
  } else {
    ctx.strokeStyle = color;
    ctx.stroke();
  }
}

for (const control of [club, month]) control.addEventListener("change", () => loadGames());
game.addEventListener("change", loadGame);
eventFilter.addEventListener("change", filterPitches);
byId("retry").addEventListener("click", () => retry?.());
byId("previous").addEventListener("click", () => inspect(selected - 1));
byId("next").addEventListener("click", () => inspect(selected + 1));

canvas.addEventListener("click", event => {
  if (!visible.length || !plot) return;
  const box = canvas.getBoundingClientRect();
  const x = event.clientX - box.left - canvas.clientLeft;
  const y = event.clientY - box.top - canvas.clientTop;
  if (x >= plot.left && x <= plot.right && y >= plot.top && y <= plot.bottom) {
    const seq = (x - plot.left) / plot.step + plot.firstSeq - 0.5;
    let closest = 0;
    for (let index = 1; index < visible.length; index++) {
      if (Math.abs(visible[index].seq - seq) < Math.abs(visible[closest].seq - seq)) closest = index;
    }
    inspect(closest);
  }
});

canvas.addEventListener("keydown", event => {
  if (!visible.length) return;
  const index = {
    ArrowLeft: selected - 1, ArrowRight: selected + 1, Home: 0, End: visible.length - 1
  }[event.key];
  if (index === undefined) return;
  event.preventDefault();
  inspect(index);
});

new ResizeObserver(draw).observe(canvas);
document.fonts.ready.then(draw);
loadGames(true);
