import {$, esc, hrs, count, empty, seg, segHtml, pager, how} from "../util.js";
import {S, seenIt, loadSeries} from "../data.js";
import {loadStudios, info, buyTxt, cover, marks} from "../shelfitem.js";

let data, page, setSeg, f = "all";
const FIT = {all: () => true, own: x => x.list.some(e => e.st === "own"), buy: x => x.list.some(e => e.st === "no" && !e.soon), sale: x => x.list.some(e => e.sale)};

const collect = () => data.series.map(x => {
  const list = x.games.map(e => {
    const mine = e.ids.filter(id => S.byId[id]), min = mine.reduce((v, id) => v + S.byId[id].minutes, 0);
    const st = e.ids.some(seenIt) || min >= 120 ? "yes" : mine.length ? "own" : "no";
    // show the edition with the most hours; not owned: the first one still on sale
    const id = mine.length ? mine.reduce((a, b) => S.byId[b].minutes > S.byId[a].minutes ? b : a)
      : e.ids.find(i => info(i).price || info(i).is_free || info(i).release?.soon) || e.ids[0];
    return {t: e.t, id, min, st, soon: st === "no" && !!info(id).release?.soon, sale: st === "no" && info(id).price?.discount > 0};
  });
  const rest = list.slice(list.findLastIndex(e => e.st === "yes") + 1), own = e => e.st === "own", buy = e => e.st === "no" && !e.soon;
  // what is already on the shelf goes before buying, later parts before older ones
  return {name: x.name, list, next: rest.find(own) || list.find(own) || rest.find(buy) || list.find(buy),
    min: list.reduce((v, e) => v + e.min, 0), yes: list.filter(e => e.st === "yes").length, mine: list.some(e => e.st !== "no")};
}).filter(x => x.mine).sort((a, b) => b.min - a.min);

export default {
  id: "series", title: "Серии",
  html: `<p class="sub" id="sersub"></p>
    <div class="controls">${segHtml("serf", "Фильтр серий", [["all", "Все"], ["own", "Есть что пройти"], ["buy", "Не хватает частей"], ["sale", "Части со скидкой"]])}</div>
    <div id="serbox"></div><button class="btn more" id="sermore" hidden>Показать ещё</button>`,
  async init() {
    [data] = await Promise.all([loadSeries(), loadStudios()]);
    page = pager($("#sermore"), 12, n => {
      const all = collect(), list = all.filter(FIT[f]), full = all.filter(x => x.list.every(e => e.st === "yes" || e.soon)).length;
      $("#sersub").textContent = `${count(all.length, "серия", "серии", "серий")}, целиком пройдено ${full}. Обведена та часть, с которой стоит продолжить.`;
      $("#serbox").innerHTML = list.slice(0, n).map(x => `<article class="ser"><header><h2>${esc(x.name)}</h2><span>сыграно ${x.yes} из ${x.list.length}${x.min >= 6 ? `, ${hrs(x.min)} ч` : ""}</span></header>
        ${x.next ? `<p>Дальше <b>${esc(x.next.t)}</b>, ${esc(x.next.st === "own" ? (x.next.min ? "уже начата" : "уже на полке") : buyTxt(x.next.id))}</p>` : ""}
        <ul class="strip">${x.list.map(e => cover(e, e === x.next)).join("")}</ul></article>`).join("") || empty("Под этот фильтр ничего нет.");
      $("#sermore").hidden = list.length <= n;
    });
    $("#sermore").insertAdjacentHTML("afterend", how(`Пройденной считается игра от двух часов или с местом в тир-листе. Серых обложек нет на полке, цены в регионе ${esc(S.wl.country || "US")}.`));
    setSeg = seg($("#serf"), f, x => { f = x; page.reset(); });
    marks($("#serbox"), () => page.redraw());
  },
  draw() { page.redraw(); },
  apply(x) { if (FIT[x]) { f = x; setSeg(f); page.reset(); } },
};
