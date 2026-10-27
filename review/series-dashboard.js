"use strict";
/**
 * The series dashboard: clicking a series shows every episode in one table (status, clarity score,
 * YouTube state and views, what needs attention) above the New video form, with Open and Upload
 * for each row and Update outdated / Refresh YouTube numbers for the whole series.
 */
const seriesBoard = element("section", undefined, "series-board");
seriesBoard.id = "series-board";
seriesBoard.hidden = true;
$("welcome").prepend(seriesBoard);
let seriesBoardId = null, seriesBoardData = null, seriesAttentionOnly = false;

async function openSeries(id) {
  if (state.dirty && !confirm("Discard unsaved changes?")) return;
  state.spaceId = id;
  state.project = null;
  state.doc = null;
  state.dirty = false;
  try { localStorage.removeItem("visualforge.active"); } catch {}
  renderWorkspace();
  await loadSpaces();
  await loadSeriesBoard(id);
}

async function loadSeriesBoard(id, live = false) {
  seriesBoardId = id;
  seriesBoard.hidden = false;
  if (!live) seriesBoard.replaceChildren(element("p", "Loading the series…", "helper"));
  seriesBoardData = await api(`/api/workspaces/${id}/overview${live ? "?live=1" : ""}`);
  renderSeriesBoard();
}

const SCORE_TONE = (v) => v == null ? "" : v >= 85 ? "clear" : v >= 70 ? "good" : v >= 50 ? "work" : "poor";
function renderSeriesBoard() {
  const d = seriesBoardData;
  if (!d) return;
  const head = element("div", undefined, "series-board-head");
  const title = element("div");
  title.append(element("div", "SERIES OVERVIEW", "eyebrow"), element("h2", d.name),
    element("p", `${d.counts.videos} video${d.counts.videos === 1 ? "" : "s"} · ${d.counts.on_youtube} on YouTube · ${d.counts.attention} need${d.counts.attention === 1 ? "s" : ""} attention`, "helper"));
  const tools = element("div", undefined, "series-board-tools");
  const refresh = element("button", d.live ? "YouTube numbers updated" : "Refresh YouTube numbers", "secondary");
  refresh.type = "button";
  refresh.onclick = () => guarded(() => loadSeriesBoard(d.id, true));
  const update = element("button", `Update outdated videos (${d.counts.outdated})`, "secondary");
  update.type = "button";
  update.disabled = !d.counts.outdated;
  update.onclick = () => guarded(async () => {
    if (!confirm(`Re-render the ${d.counts.outdated} videos made before the latest updates? They are queued and made one after another.`)) return;
    await api(`/api/workspaces/${d.id}/update-all`, {});
    message(`${d.counts.outdated} videos queued. Follow them in the queue below.`);
    if (typeof loadQueue === "function") await loadQueue();
  });
  const only = element("label", undefined, "check series-board-filter");
  const box = element("input");
  box.type = "checkbox";
  box.checked = seriesAttentionOnly;
  box.onchange = () => { seriesAttentionOnly = box.checked; renderSeriesBoard(); };
  only.append(box, element("span", "Needs attention only"));
  tools.append(refresh, update, only);
  head.append(title, tools);

  const rows = d.rows.map((r, i) => ({ ...r, number: i + 1 })).filter((r) => !seriesAttentionOnly || r.attention.length);
  const table = element("table", undefined, "series-board-table");
  const header = element("tr");
  for (const label of ["#", "Video", "Status", "Clarity", "YouTube", "Needs attention", ""]) header.append(element("th", label));
  table.append(element("thead"));
  table.firstChild.append(header);
  const body = element("tbody");
  for (const r of rows) {
    const tr = element("tr", undefined, r.attention.length ? "needs" : "");
    const open = element("button", r.title, "text-button series-board-title");
    open.type = "button";
    open.onclick = () => guarded(() => openProject(r.id));
    const yt = element("td");
    if (r.youtube) {
      yt.append(element("span", r.youtube.missing ? "deleted" : r.youtube.privacy, `yt-badge ${r.youtube.missing ? "missing" : r.youtube.privacy}`));
      if (r.youtube.views != null) yt.append(element("span", ` ${r.youtube.views} views`, "helper"));
    } else yt.append(element("span", "not uploaded", "helper"));
    const actions = element("td", undefined, "series-board-actions");
    const view = element("button", "Open", "text-button");
    view.type = "button";
    view.onclick = () => guarded(() => openProject(r.id));
    const upload = element("button", r.youtube ? "On YouTube" : "Upload", "text-button");
    upload.type = "button";
    upload.onclick = () => guarded(async () => {
      await openProject(r.id);
      // Jump to the upload section as soon as the page and its section bar are ready (up to 6 s).
      const label = r.youtube ? "On YouTube" : "Upload to YouTube";
      let tries = 0;
      const timer = setInterval(() => {
        renderPageNav();
        const chip = [...document.querySelectorAll(".page-nav-chip")].find((c) => c.textContent === label);
        if (chip || ++tries > 30) { clearInterval(timer); chip?.click(); }
      }, 200);
    });
    actions.append(view, upload);
    const score = element("td");
    score.append(r.score == null ? element("span", "–", "helper") : element("span", String(r.score), `series-score ${SCORE_TONE(r.score)}`));
    const status = element("td");
    status.append(element("span", r.status, "series-status"));
    const attention = element("td", r.attention.join(" · ") || "—", r.attention.length ? "series-attention" : "helper");
    const cell = element("td");
    cell.append(open);
    tr.append(element("td", String(r.number), "series-board-number"), cell, status, score, yt, attention, actions);
    body.append(tr);
  }
  table.append(body);
  const wrap = element("div", undefined, "series-board-scroll");
  wrap.append(table);
  seriesBoard.replaceChildren(head, rows.length ? wrap : element("p", seriesAttentionOnly ? "Nothing needs attention. Well done!" : "No videos yet. Make the first one below.", "helper"));
}

/** The board shows only while its series is selected and no video is open. */
setInterval(() => {
  const w = state.spaces?.find((x) => x.id === state.spaceId);
  const show = !!w && w.kind === "series" && !state.project && !$("welcome").hidden;
  if (!show) { seriesBoard.hidden = true; return; }
  if (seriesBoardId !== w.id) loadSeriesBoard(w.id).catch((e) => message(e.message));
  else seriesBoard.hidden = false;
}, 800);
