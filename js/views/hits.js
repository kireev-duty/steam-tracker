import {$, esc, row, none, num, ago, playtime, press, pager, seg, segHtml, how} from "../util.js";
import {S, M, N, genresOf, genreFit, playedAny, loadSeries} from "../data.js";
import {doneBtn, nopeBtn, marks} from "../shelfitem.js";

const PCT = 85, CNT = 10000;
let page, f = "all", ru = false;
const weight = m => Math.pow(m.review / 100, 3) * (0.3 + genreFit(m) * 4);
const hits = () => S.games.map(g => ({g, m: M(g.appid)}))
  .filter(({g, m}) => g.minutes < 120 && m.single && m.review >= PCT && m.reviews >= CNT && !N(g.appid).nope && !playedAny(g.appid))
  .sort((a, b) => weight(b.m) - weight(a.m));

export default {
  id: "hits", title: "Пропущенные хиты",
  html: `<p class="sub" id="hitsub"></p>
    <div class="controls">${segHtml("hitf", "Фильтр", [["all", "Все"], ["never", "Не запускал"], ["few", "Бросил до 2 часов"]])}<button class="btn" aria-pressed="false" id="hitru">Есть русский</button></div>
    <ul class="list duo" id="hitbox"></ul><button class="btn more" id="hitmore" hidden>Показать ещё</button>
    ${how(`Хит — одиночная игра от ${PCT}% положительных отзывов и ${num(CNT)} обзоров. Выше те, что ближе к твоим любимым жанрам. Часы вне Steam трекер не видит.`)}`,
  async init() {
    await loadSeries();
    page = pager($("#hitmore"), 20, n => {
      const all = hits(), idle = all.filter(x => !x.g.minutes).length;
      $("#hitsub").textContent = `Лежат на полке, все хвалят, а ты прошёл мимо: ${idle} не запускал, ${all.length - idle} бросил.`;
      const list = all.filter(({g, m}) => (f === "all" || (f === "never" ? !g.minutes : g.minutes)) && (!ru || m.ru));
      $("#hitbox").innerHTML = list.slice(0, n).map(({g, m}) => row({id: g.appid, m, name: g.name, value: m.review + "%",
        sub: [g.minutes ? `${playtime(g.minutes)}, ${ago(g.last_played)}` : "не запускал", ...genresOf(m).slice(0, 2).map(x => esc(x[0].toLowerCase())), m.ru ? "" : "без русского"].filter(Boolean).join(", "),
        extra: doneBtn(g.appid) + nopeBtn(g.appid)})).join("") || none("Под эти фильтры ничего нет.");
      $("#hitmore").hidden = list.length <= n;
    });
    seg($("#hitf"), f, x => { f = x; page.reset(); });
    $("#hitru").onclick = e => { ru = !ru; press(e.currentTarget, ru); page.reset(); };
    marks($("#hitbox"), () => page.redraw());
  },
  draw() { page.redraw(); },
};
