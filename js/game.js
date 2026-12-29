// achievements of one game, grouped by sets (base game, DLC)
import {$, esc, img, wide, store, hrs, date, pctOf, pctTxt, seg, progress, achIcon} from "./util.js";
import {S, M, A, nameOf, need} from "./data.js";

const dlg = $("#ag"), body = $(".agc", dlg);
let cur = null, det = null, show = "all";
const setShow = seg($("#agf"), show, f => { show = f; draw(); });

// a row of data/ach/<id>.json: [api, name, desc, icon, gray icon, pct, unlock time (-1: got, no date), hidden, set]
const card = r => {
  const got = r[6] !== 0, hid = r[7] && !got, ic = got || !r[4] ? r[3] : r[4];
  const src = !ic ? "" : ic.includes("/") ? achIcon(ic) : achIcon(`${cur}/${ic}`);
  const desc = !r[2] ? (hid ? `<small>Скрытая ачивка</small>` : "")
    : hid ? `<button class="spoil" title="Скрытая ачивка, нажми, чтобы прочитать">${esc(r[2])}</button>` : `<small>${esc(r[2])}</small>`;
  return `<li class="ach${got ? "" : " off"}${!got && !r[4] ? " nogray" : ""}">${img(src)}<span class="t"><b>${esc(r[1])}</b>${desc}</span>
    <span class="side">${r[5] != null ? `<span title="Есть у ${r[5]}% игроков">${pctTxt(r[5])}%</span>` : ""}${r[6] > 0 ? `<small>${date(r[6])}</small>` : ""}</span></li>`;
};
const SORT = {order: (a, b) => a.i - b.i, easy: (a, b) => (b.r[5] ?? -1) - (a.r[5] ?? -1), rare: (a, b) => (a.r[5] ?? 101) - (b.r[5] ?? 101),
  date: (a, b) => b.r[6] - a.r[6] || (b.r[5] ?? -1) - (a.r[5] ?? -1)};

function draw() {
  const a = A(cur);
  // before the nightly run has seen a game only the short lists exist
  const rows = det?.a || [...(a.list || []).map(x => [x.api, x.name, "", x.icon, "", x.pct, x.time || -1, 0, 0]),
    ...(a.todo || []).map(x => [x.api, x.name, x.desc, x.icon, "", x.pct, 0, 0, 0])];
  const sets = det?.sets?.length > 1 ? det.sets : [{id: 0, got: a.got, total: a.total}], many = sets.length > 1;
  const q = $("#agq").value.trim().toLowerCase();
  const items = rows.map((r, i) => ({r, i})).filter(({r}) => (show === "all" || (show === "got") === (r[6] !== 0))
    && (!q || `${r[1]} ${r[2]}`.toLowerCase().includes(q)));
  const html = sets.map(s => {
    const part = items.filter(x => !many || (x.r[8] || 0) === s.id).sort(SORT[$("#agsort").value]);
    if (!part.length) return "";
    const list = `<ul class="alist">${part.map(x => card(x.r)).join("")}</ul>`;
    return !many ? list : `<details class="set" open><summary><h3>${esc(s.name || (s.id ? `Набор ${s.id}` : "Основная игра"))}</h3>
      ${s.dlc ? `<span class="chip">DLC</span>` : ""}${progress(s.got / s.total)}<b>${pctOf(s.got, s.total)}</b><small>${s.got} из ${s.total}</small></summary>${list}</details>`;
  }).join("");
  body.innerHTML = (html || `<p class="sub">Ничего не нашлось.</p>`)
    + (det ? "" : `<p class="sub">Пока видны только открытые и три ближайших. Полный список появится после ночного сбора.</p>`);
}

export async function openGame(id, q = "") {
  id = +id;
  const a = A(id), g = S.byId[id];
  if (!a) return false;
  if (cur === id && dlg.open) return true;
  cur = id; show = "all"; setShow(show); $("#agq").value = q;
  $(".agh", dlg).innerHTML = `${img(wide(id, M(id)), "", "art")}<div class="t"><h2>${esc(nameOf(id))}</h2>
    <p>${pctOf(a.got, a.total)} ачивок, ${a.got} из ${a.total}. ${g?.minutes ? `Наиграно ${hrs(g.minutes)} ч.` : "Не запускал."}</p>${progress(a.got / a.total)}
    <p class="links"><a href="https://steamcommunity.com/profiles/${esc(S.profile.steamid || "")}/stats/${id}/achievements/" target="_blank" rel="noopener">Ачивки в Steam</a>
    <a href="${store(id)}" target="_blank" rel="noopener">Магазин</a></p></div>`;
  body.innerHTML = `<p class="sub">Загружаю…</p>`;
  if (!dlg.open) dlg.showModal();
  body.scrollTop = 0;
  const d = await need(`data/ach/${id}.json`, null);
  if (cur === id) { det = d; draw(); }
  return true;
}
export const closeGame = () => dlg.open && dlg.close();
export const onGameClose = cb => dlg.addEventListener("close", () => { cur = null; cb(); });

$("#agq").oninput = $("#agsort").onchange = draw;
dlg.addEventListener("click", e => {
  if (e.target === dlg || e.target.closest(".x")) return dlg.close();
  e.target.closest(".spoil")?.classList.toggle("open");
});
