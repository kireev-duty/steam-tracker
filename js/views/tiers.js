// tier list: rows S..D, the pool of played games below; tap a game to pick its row, or drag it with a mouse
import {$, esc, thumb, count, hrs, empty} from "../util.js";
import {S, M, N, TIERS, NO_LIB} from "../data.js";
import {setNote} from "../github.js";

const pick = $("#tpick");
let root, poolN = 60, sel = null, drag = null, noClick = false;

const tile = g => {
  const tag = S.edit ? "button" : "span";
  return `<${tag} class="ti" data-id="${g.appid}" title="${esc(g.name)}${g.minutes ? `, ${hrs(g.minutes)} ч` : ""}"><span>${esc(g.name)}</span>${thumb(g.appid, M(g.appid)).replace("<img", `<img draggable="false"`)}</${tag}>`;
};

function draw() {
  if (!S.games.length) { $("#tierbox").innerHTML = empty(NO_LIB); return; }
  const by = Object.fromEntries(TIERS.map(t => [t, []]));
  S.games.forEach(g => by[N(g.appid).tier]?.push(g));
  TIERS.forEach(t => by[t].sort((a, b) => (N(a.appid).tier_pos ?? 1e9) - (N(b.appid).tier_pos ?? 1e9)));
  const n = TIERS.reduce((s, t) => s + by[t].length, 0);
  $("#tierbox").innerHTML = TIERS.map(t => `<div class="tier" data-t="${t}"><h2>${t}</h2><div class="tz" data-tier="${t}">${by[t].map(tile).join("")}</div></div>`).join("");
  $("#tiersub").innerHTML = S.edit ? "Нажми на игру и выбери ряд, мышкой можно перетащить. Сохраняется само."
    : `${n ? `Расставлено ${count(n, "игра", "игры", "игр")}` : "Пока пусто"}. <button class="lnk" data-login>Войти и расставить</button>`;
  const q = $("#tq").value.trim().toLowerCase();
  const pool = S.games.filter(g => !TIERS.includes(N(g.appid).tier) && (q ? g.name.toLowerCase().includes(q) : g.minutes > 0));
  $("#pool").innerHTML = pool.slice(0, poolN).map(tile).join("") || `<p class="sub">${q ? "Ничего не нашлось." : "Все наигранные игры расставлены. Остальные ищутся поиском."}</p>`;
  $("#poolmore").hidden = pool.length <= poolN;
  closePick();
}

// positions inside a row are saved for every game in it; the pool clears the tier
const saveZone = z => [...z.querySelectorAll(".ti")].forEach((el, i) => {
  const id = el.dataset.id, t = z.dataset.tier, cur = N(id);
  if (t && (cur.tier !== t || cur.tier_pos !== i)) setNote(id, {tier: t, tier_pos: i});
  else if (!t && cur.tier) setNote(id, {tier: null, tier_pos: null});
});
const placed = (z, from) => { saveZone(z); if (from !== z) saveZone(from); };
const zoneOf = el => el?.closest(".tz") || el?.closest(".tier")?.querySelector(".tz");

function closePick() { sel?.classList.remove("sel"); sel = null; pick.hidden = true; }
function openPick(el) {
  closePick(); sel = el; el.classList.add("sel");
  const t = N(el.dataset.id).tier || "";
  $("small", pick).textContent = S.byId[el.dataset.id].name;
  $("div", pick).innerHTML = TIERS.map(x => `<button data-t="${x}"${x === t ? ' class="cur"' : ""}>${x}</button>`).join("") + (t ? `<button data-t="">Убрать</button>` : "");
  pick.hidden = false;
  const r = el.getBoundingClientRect(), w = pick.offsetWidth;
  pick.style.left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, innerWidth - w - 8)) + scrollX + "px";
  pick.style.top = r.bottom + scrollY + 6 + "px";
  $("button", pick).focus({preventScroll: true});
}

function moveDrag(e) {
  if (!drag) return;
  if (!drag.on) {
    if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 6) return;
    drag.on = true; closePick();
    drag.ghost = drag.el.cloneNode(true); drag.ghost.classList.add("ghost"); drag.ghost.style.width = drag.el.offsetWidth + "px";
    document.body.append(drag.ghost); drag.el.classList.add("drag");
  }
  drag.ghost.style.left = e.clientX - drag.ghost.offsetWidth / 2 + "px";
  drag.ghost.style.top = e.clientY - drag.ghost.offsetHeight / 2 + "px";
  const el = document.elementFromPoint(e.clientX, e.clientY), z = zoneOf(el);
  if (!z || !root.contains(z)) return;
  const over = el.closest(".ti");
  if (over && over !== drag.el) { const r = over.getBoundingClientRect(); z.insertBefore(drag.el, e.clientX < r.left + r.width / 2 ? over : over.nextSibling); }
  else if (!over && drag.el.parentElement !== z) { $("p.sub", z)?.remove(); z.append(drag.el); }
}
function endDrag() {
  if (!drag) return;
  const d = drag; drag = null;
  if (!d.on) return;
  d.ghost.remove(); d.el.classList.remove("drag");
  placed(d.el.parentElement, d.from);
  noClick = true; setTimeout(() => noClick = false);
}

export default {
  id: "tiers", title: "Тир-лист",
  html: `<p class="sub" id="tiersub"></p><div class="tiers" id="tierbox"></div>
    <div id="poolwrap"><div class="controls"><h2>Не расставлены</h2><input type="search" id="tq" placeholder="Найти любую игру" aria-label="Поиск игры для тир-листа"></div>
    <div class="tz" data-tier="" id="pool"></div><button class="btn more" id="poolmore" hidden>Показать ещё</button></div>`,
  init(el) {
    root = el;
    el.addEventListener("pointerdown", e => {
      const t = e.target.closest(".ti");
      if (!S.edit || !t || e.button > 0 || e.pointerType === "touch") return;
      e.preventDefault(); drag = {el: t, x: e.clientX, y: e.clientY, on: false, from: t.parentElement};
    });
    addEventListener("pointermove", moveDrag);
    addEventListener("pointerup", endDrag);
    document.addEventListener("click", e => {
      if (pick.contains(e.target)) return;
      const t = S.edit && !noClick && el.contains(e.target) && e.target.closest(".ti");
      if (t && t !== sel) openPick(t); else closePick();
    });
    pick.addEventListener("click", e => {
      const b = e.target.closest("button");
      if (!b || !sel) return;
      const t = sel, from = t.parentElement, z = b.dataset.t ? $(`.tz[data-tier="${b.dataset.t}"]`) : $("#pool");
      closePick(); t.focus();
      if (z === from) return;
      $("p.sub", z)?.remove(); if (b.dataset.t) z.append(t); else z.prepend(t);
      placed(z, from);
    });
    addEventListener("keydown", e => { if (e.key === "Escape" && sel) { const t = sel; closePick(); t.focus(); } });
    addEventListener("hashchange", closePick);
    // phones fire resize when the address bar hides, so only a width change closes it
    let w = innerWidth;
    addEventListener("resize", () => { if (innerWidth !== w) { w = innerWidth; closePick(); } });
    $("#tq").oninput = () => { poolN = 60; draw(); };
    $("#poolmore").onclick = () => { poolN += 60; draw(); };
  },
  draw,
};
