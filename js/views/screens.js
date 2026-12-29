import {$, esc, date, count, pager, empty} from "../util.js";
import {S, load} from "../data.js";

let all, page;
const lb = $("#lb");

export default {
  id: "screens", title: "Скриншоты",
  html: `<div class="controls"><select id="shotgame" aria-label="Игра"><option value="">Все игры</option></select><p class="sub" id="shotsub"></p></div>
    <div class="shots" id="shotbox"></div><button class="btn more" id="shotmore" hidden>Показать ещё</button>`,
  async init() {
    const [local, shots] = await Promise.all([load("screens/local.json", []), load("data/screenshots.json", [])]);
    all = [...local, ...shots].filter(s => s.src).sort((a, b) => (b.time || 0) - (a.time || 0));
    const names = Object.fromEntries(local.filter(s => s.game).map(s => [s.appid, s.game]));
    const nm = id => S.byId[id]?.name || names[id] || `App ${id}`, n = {};
    all.forEach(s => n[s.appid] = (n[s.appid] || 0) + 1);
    $("#shotgame").insertAdjacentHTML("beforeend", Object.keys(n).sort((a, b) => n[b] - n[a]).map(id => `<option value="${id}">${esc(nm(id))} (${n[id]})</option>`).join(""));
    $("#shotgame").hidden = !all.length;
    page = pager($("#shotmore"), 40, k => {
      const f = $("#shotgame").value, list = all.filter(s => !f || s.appid == f);
      $("#shotsub").textContent = list.length ? count(list.length, "скриншот", "скриншота", "скриншотов") : "";
      $("#shotbox").innerHTML = list.slice(0, k).map(s => { const cap = `${esc(nm(s.appid))}${s.time ? ", " + date(s.time) : ""}`;
        return `<button data-src="${esc(s.src)}" data-cap="${cap}"><img src="${esc(s.thumb || s.src)}" alt="Скриншот: ${cap}" loading="lazy" decoding="async"></button>`; }).join("")
        || empty(`<b>Пока пусто.</b> Steam отдаёт только скриншоты, загруженные в профиль публично. Свои с диска добавляет команда <code>python add_screens.py</code>.`);
      $("#shotmore").hidden = list.length <= k;
    });
    $("#shotgame").onchange = () => page.reset();
    $("#shotbox").addEventListener("click", e => { const b = e.target.closest("button"); if (b) open(b); });
    lb.addEventListener("click", () => lb.close());
    // arrows walk through what is on the page
    lb.addEventListener("keydown", e => {
      const to = e.key === "ArrowRight" ? "nextElementSibling" : e.key === "ArrowLeft" ? "previousElementSibling" : "";
      if (to && cur?.[to]) open(cur[to]);
    });
  },
  draw() { page.redraw(); },
};
let cur;
function open(b) { cur = b; $("img", lb).src = b.dataset.src; $("p", lb).textContent = b.dataset.cap; if (!lb.open) lb.showModal(); }
