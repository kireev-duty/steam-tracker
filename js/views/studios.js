import {$, esc, hrs, count, dayMonth, empty, pager, how} from "../util.js";
import {S, M, playedAny, loadSeries} from "../data.js";
import {loadStudios, info, cover, marks} from "../shelfitem.js";

const TEST = /\b(demo|playtest|PTS|test server|public test)\b|- Test$/i;
const REST = 8;           // missing games shown before "show all"
const open = new Set();   // studios unfolded by hand
let data, page;

// the whole catalogue: your games by hours, then the missing ones, announced and newest first
function catalogue(x) {
  const devs = new Set(x.devs), ids = new Set(x.games);
  const mine = S.games.filter(g => (ids.has(g.appid) || (M(g.appid).devs || []).some(d => devs.has(d))) && !TEST.test(g.name)).sort((a, b) => b.minutes - a.minutes);
  const rest = x.games.filter(id => !S.byId[id] && !TEST.test(info(id).name));
  return {mine, list: [...mine.map(g => ({t: g.name, id: g.appid, min: g.minutes, st: playedAny(g.appid) ? "yes" : "own"})),
    ...rest.map(id => ({t: info(id).name, id, min: 0, st: playedAny(id) ? "yes" : "no"}))]};
}

export default {
  id: "studios", title: "Студии",
  html: `<p class="sub" id="stdsub"></p><div id="stdbox"></div><button class="btn more" id="stdmore" hidden>Показать ещё</button>`,
  async init() {
    [data] = await Promise.all([loadStudios(), loadSeries()]);
    const list = data.studios || [];
    if (list.length) {
      $("#stdsub").textContent = `${count(list.length, "любимая студия", "любимые студии", "любимых студий")} и все их игры в Steam. Сначала твои, серым то, чего нет на полке.`;
      $("#stdmore").insertAdjacentHTML("afterend", how(`Студии выбраны по часам и тир-листу. Другие издания твоих игр не показаны. Обновляется по понедельникам, последний раз ${dayMonth(data.updated)}.`));
    }
    page = pager($("#stdmore"), 8, n => {
      $("#stdbox").innerHTML = list.slice(0, n).map((x, i) => {
        const {mine, list: all} = catalogue(x), cut = mine.length + REST, fold = !open.has(i) && all.length > cut + 3;
        return `<article class="ser"><header><h2>${esc(x.name)}</h2><span>${mine.length} из ${count(all.length, "игры", "игр", "игр")} на полке, ${hrs(mine.reduce((v, g) => v + g.minutes, 0))} ч</span></header>
          <ul class="strip">${(fold ? all.slice(0, cut) : all).map(e => cover(e)).join("")}</ul>
          ${fold ? `<button class="btn more" data-open="${i}" data-from="${cut}">Показать все игры студии, ещё ${all.length - cut}</button>` : ""}</article>`;
      }).join("") || empty("Студии появятся после ближайшего сбора.");
      $("#stdmore").hidden = list.length <= n;
    });
    $("#stdbox").addEventListener("click", e => {
      const b = e.target.closest("[data-open]");
      if (!b) return;
      const i = +b.dataset.open;
      open.add(i); page.redraw();
      $("#stdbox").children[i].querySelectorAll(".strip li")[b.dataset.from].querySelector("a").focus({preventScroll: true});
    });
    marks($("#stdbox"), () => page.redraw());
  },
  draw() { page.redraw(); },
};
