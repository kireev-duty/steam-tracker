// search through every achievement of every game; the index is about 1 MB, so it loads with the view
import {$, esc, row, none, count, date, pctTxt, pager, seg, segHtml, empty} from "../util.js";
import {S, M, need, nameOf} from "../data.js";

const MIN = 2;
const flat = s => s.toLowerCase().replaceAll("ё", "е");
let all, page, setSeg, f = "all";

const FIT = {all: () => true, got: x => x.when, left: x => !x.when};
const SORT = {match: (a, b) => b.rank - a.rank || (b.pct ?? -1) - (a.pct ?? -1), easy: (a, b) => (b.pct ?? -1) - (a.pct ?? -1),
  rare: (a, b) => (a.pct ?? 101) - (b.pct ?? 101), date: (a, b) => b.when - a.when};
const words = () => flat($("#sq").value).split(/\s+/).filter(Boolean);

// every word has to be somewhere, the game's name counts too, but at least one belongs to the achievement itself
function find(ws) {
  const q = ws.join(" ");
  return all.filter(x => {
    if (!ws.every(w => x.text.includes(w) || x.gtext.includes(w)) || !ws.some(w => x.text.includes(w))) return false;
    x.rank = x.ntext === q ? 3 : x.ntext.startsWith(q) ? 2 : ws.some(w => x.ntext.includes(w)) ? 1 : 0;
    return true;
  });
}

const line = x => row({id: x.id, m: M(x.id), name: x.name, ach: x.name,
  sub: `${esc(nameOf(x.id))}, ${x.when > 0 ? `открыта ${date(x.when)}` : x.when ? "открыта" : "закрыта"}`,
  sub2: x.hidden && !x.when ? "Скрытая ачивка, описание в карточке игры" : esc(x.desc),
  value: x.pct == null ? "" : `<span title="Есть у ${x.pct}% игроков">${pctTxt(x.pct)}%</span>`, tone: x.when ? "ach" : ""});

export default {
  id: "achsearch", title: "Поиск",
  html: `<p class="sub" id="sqsub">Загружаю список ачивок…</p>
    <div class="controls"><input type="search" id="sq" placeholder="Название или описание" aria-label="Поиск ачивки по всем играм">
      ${segHtml("sqf", "Какие показать", [["all", "Все"], ["got", "Открытые"], ["left", "Закрытые"]])}
      <select id="sqsort" aria-label="Сортировка"><option value="match">По совпадению</option><option value="easy">Сначала частые</option><option value="rare">Сначала редкие</option><option value="date">Недавно открытые</option></select></div>
    <ul class="list duo" id="sqbox"></ul><button class="btn more" id="sqmore" hidden>Показать ещё</button>`,
  async init() {
    const apps = await need("data/ach-search.json", {});
    all = Object.entries(apps).filter(([id]) => S.byId[id]).flatMap(([id, rows]) => rows.map(([name, desc, pct, when, hidden]) => {
      const ntext = flat(name);
      return {id: +id, name, desc, pct, when, hidden, ntext, text: `${ntext} ${flat(desc)}`, gtext: flat(nameOf(id))};
    }));
    page = pager($("#sqmore"), 40, n => {
      if (!all.length) { $("#sqsub").textContent = ""; $("#sqbox").innerHTML = `<li>${empty("Список для поиска ещё не собран: он появится после ближайшего обновления сайта.")}</li>`; return; }
      const ws = words(), ok = ws.join("").length >= MIN;
      const list = ok ? find(ws).filter(FIT[f]).sort(SORT[$("#sqsort").value]) : [];
      $("#sqsub").textContent = !ok ? `${count(all.length, "ачивка", "ачивки", "ачивок")} из всей библиотеки. Можно добавить слово из названия игры, например «убить atomic».`
        : list.length ? `Нашлось: ${count(list.length, "ачивка", "ачивки", "ачивок")} в ${count(new Set(list.map(x => x.id)).size, "игре", "играх", "играх")}.` : "";
      $("#sqbox").innerHTML = list.slice(0, n).map(line).join("") || (ok ? none("Ничего не нашлось. Попробуй одно слово или его начало.") : "");
      $("#sqmore").hidden = list.length <= n;
    });
    let t;
    $("#sq").oninput = () => { clearTimeout(t); t = setTimeout(() => page.reset(), 120); };
    $("#sqsort").onchange = () => page.reset();
    setSeg = seg($("#sqf"), f, x => { f = x; page.reset(); });
  },
  draw() { page.redraw(); },
  apply(q) { $("#sq").value = q; f = "all"; setSeg(f); page.reset(); },
};
