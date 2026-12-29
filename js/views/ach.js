import {$, esc, thumb, ago, num, count, plural, pctOf, pager, seg, segHtml, thead, sorter, progress, empty} from "../util.js";
import {S, M, A, NO_LIB} from "../data.js";

const FIT = {all: () => true, go: x => x.a.got && x.a.got < x.a.total, done: x => x.a.got === x.a.total, zero: x => !x.a.got, sets: x => x.sets};
const SORT = {recent: (a, b) => b.last - a.last || b.p - a.p, p: (a, b) => b.p - a.p || b.a.got - a.a.got,
  left: (a, b) => (a.p === 1) - (b.p === 1) || (a.a.total - a.a.got) - (b.a.total - b.a.got) || b.p - a.p,
  rare: (a, b) => a.rare - b.rare, hours: (a, b) => b.g.minutes - a.g.minutes, name: (a, b) => a.g.name.localeCompare(b.g.name)};
const COLS = [["name", "Игра"], ["recent", "Последняя", "wide"], ["left", "Открыто", "r wide"], ["p", "Пройдено", "a"]];
let list, page, setSeg, f = "all";

const line = x => `<tr><td><a class="g" href="#ach/${x.g.appid}">${thumb(x.g.appid, M(x.g.appid))}<b>${esc(x.g.name)}</b>${x.sets ? `<span class="chip" title="Есть отдельные наборы: DLC или обновления">+${count(x.sets, "набор", "набора", "наборов")}</span>` : ""}</a></td>
  <td class="wide dim">${x.last ? ago(x.last) : x.g.minutes ? "" : "не запускал"}</td><td class="r wide dim">${x.a.got} из ${x.a.total}</td>
  <td class="a">${progress(x.p)}<span>${pctOf(x.a.got, x.a.total)}</span></td></tr>`;

export default {
  id: "ach", title: "По играм",
  html: `<p class="sub" id="achsub"></p>
    <div class="controls"><input type="search" id="aq" placeholder="Найти игру" aria-label="Поиск игры"><span id="afbox"></span>
      <select id="asort" aria-label="Сортировка"><option value="recent">Недавно открывал</option><option value="p">По проценту</option><option value="left">Меньше всего осталось</option>
        <option value="rare">Самые редкие</option><option value="hours">По часам</option><option value="name">По названию</option></select></div>
    <table class="tbl rows" id="achlist"></table><button class="btn more" id="achmore" hidden>Показать ещё</button>`,
  init() {
    list = S.games.filter(g => A(g.appid)).map(g => {
      const a = A(g.appid), l = a.list || [];
      return {g, a, p: a.got / a.total, last: Math.max(0, ...l.map(x => x.time || 0)), rare: Math.min(101, ...l.map(x => x.pct ?? 101)), sets: (a.sets || []).filter(s => s.id || s.name).length};
    });
    const begun = list.filter(x => x.a.got || x.g.minutes), got = begun.reduce((s, x) => s + x.a.got, 0), all = begun.reduce((s, x) => s + x.a.total, 0);
    if (list.length) $("#achsub").textContent = `Открыто ${pctOf(got, all)} ачивок в ${num(begun.length)} ${plural(begun.length, "начатой игре", "начатых играх", "начатых играх")}. Нажми на игру, чтобы увидеть их все.`;
    $("#afbox").outerHTML = segHtml("af", "Фильтр", [["all", "Все"], ["go", "В процессе"], ["done", "100%"], ["zero", "Ни одной"], ["sets", "С DLC"]].map(([k, t]) => [k, t, list.filter(FIT[k]).length]));
    page = pager($("#achmore"), 40, n => {
      if (!list.length) { $("#achlist").innerHTML = `<tbody><tr><td>${S.games.length ? "Ачивки собираются после первого среза библиотеки." : NO_LIB}</td></tr></tbody>`; return; }
      const q = $("#aq").value.trim().toLowerCase(), s = $("#asort").value;
      const l = list.filter(x => FIT[f](x) && (!q || x.g.name.toLowerCase().includes(q))).sort(SORT[s]);
      $("#achlist").innerHTML = thead(COLS, s) + `<tbody>${l.slice(0, n).map(line).join("") || `<tr><td colspan="4" class="dim">Такой игры нет.${q ? ` <a href="#achsearch/${encodeURIComponent(q)}">Поискать «${esc(q)}» среди ачивок</a>` : ""}</td></tr>`}</tbody>`;
      $("#achmore").hidden = l.length <= n;
    });
    $("#aq").oninput = () => page.reset();
    sorter($("#achlist"), $("#asort"), () => page.reset());
    setSeg = seg($("#af"), f, x => { f = x; page.reset(); });
  },
  draw() { page.redraw(); },
  apply(x) { if (FIT[x]) { f = x; setSeg(f); $("#aq").value = ""; page.reset(); } },
};
