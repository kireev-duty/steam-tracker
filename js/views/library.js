import {$, esc, thumb, store, hrs, ago, num, nGames, pctOf, press, pager, thead, sorter, progress} from "../util.js";
import {S, M, A, NO_LIB, genresOf} from "../data.js";
import {roll} from "../roll.js";

const F0 = {f: "", g: "", a: "", coop: false};
const F = {...F0};
// filters survive a reload; only known fields are read, older versions kept more
try { const s = JSON.parse(localStorage.getItem("lib-f") || "{}"); Object.keys(F0).forEach(k => { if (typeof s[k] === typeof F0[k]) F[k] = s[k]; }); } catch { /* broken value */ }
if (F.f === "all") F.f = "";

const inGenre = (g, x) => genresOf(M(g.appid)).some(([t, w]) => t === x && w >= 0.2);
const fits = g => {
  const a = A(g.appid);
  return (!F.f || (F.f === "never" ? !g.minutes : F.f === "few" ? g.minutes > 0 && g.minutes < 120 : g.minutes >= 120))
    && (!F.g || inGenre(g, F.g)) && (!F.coop || M(g.appid).coop)
    && (!F.a || (F.a === "none" ? !a : a && (F.a === "done" ? a.got === a.total : a.got > 0 && a.got < a.total)));
};
const query = () => $("#q").value.trim().toLowerCase();
const list = () => { const q = query(); return S.games.filter(g => fits(g) && (!q || g.name.toLowerCase().includes(q))); };
const share = g => { const a = A(g.appid); return a ? a.got / a.total : -1; };
const SORT = {hours: (a, b) => b.minutes - a.minutes, recent: (a, b) => b.last_played - a.last_played, name: (a, b) => a.name.localeCompare(b.name),
  ach: (a, b) => share(b) - share(a) || b.minutes - a.minutes, new: (a, b) => (b.first_seen || "").localeCompare(a.first_seen || ""),
  review: (a, b) => (M(b.appid).review ?? -1) - (M(a.appid).review ?? -1)};
const COLS = [["name", "Игра"], ["hours", "Часы", "r"], ["recent", "Запускал", "wide"], ["ach", "Ачивки", "a"], ["review", "Отзывы", "r wide"]];

const line = g => {
  const a = A(g.appid), m = M(g.appid);
  return `<tr><td><a class="g" href="${store(g.appid)}" target="_blank" rel="noopener">${thumb(g.appid, m)}<b>${esc(g.name)}</b></a></td>
    <td class="r play">${g.minutes ? hrs(g.minutes) + " ч" : `<span class="dim">0</span>`}</td>
    <td class="wide dim">${ago(g.last_played)}</td>
    <td class="a">${a ? `<a href="#ach/${g.appid}" title="Открыто ${a.got} из ${a.total}">${progress(a.got / a.total)}<span>${pctOf(a.got, a.total)}</span></a>` : `<span class="dim">нет</span>`}</td>
    <td class="r wide dim">${m.review ? m.review + "%" : ""}</td></tr>`;
};

let page;
const sync = () => { $("#lplayed").value = F.f; $("#lgenre").value = F.g; $("#lach").value = F.a; press($("#lcoop"), F.coop); };
const set = patch => { Object.assign(F, patch); localStorage.setItem("lib-f", JSON.stringify(F)); sync(); page.reset(); };

export default {
  id: "library", title: "Библиотека",
  html: `<div class="controls">
      <input type="search" id="q" placeholder="Найти игру" aria-label="Поиск по библиотеке">
      <select id="lplayed" aria-label="Сколько наиграно"><option value="">Любые часы</option><option value="never">Не запускал</option><option value="few">Меньше 2 часов</option><option value="more">От 2 часов</option></select>
      <select id="lgenre" aria-label="Жанр"><option value="">Все жанры</option></select>
      <select id="lach" aria-label="Ачивки"><option value="">Любые ачивки</option><option value="go">Открыты не все</option><option value="done">Открыты все</option><option value="none">Без ачивок</option></select>
      <button class="btn" id="lcoop" aria-pressed="false">Кооп</button>
      <select id="sort" aria-label="Сортировка"><option value="hours">По часам</option><option value="recent">Недавно запускал</option><option value="name">По названию</option>
        <option value="ach">По ачивкам</option><option value="review">По отзывам</option><option value="new">Новые на полке</option></select>
    </div>
    <div class="controls under"><p class="sub" id="libsub"></p><button class="btn quiet" id="lreset" hidden>Сбросить</button><button class="btn" id="lroll">Во что поиграть?</button></div>
    <div id="rollbox"></div>
    <table class="tbl" id="lib"></table>
    <button class="btn more" id="libmore" hidden>Показать ещё</button>`,
  init() {
    const n = {};
    S.games.forEach(g => genresOf(M(g.appid)).forEach(([x, w]) => { if (w >= 0.2) n[x] = (n[x] || 0) + 1; }));
    $("#lgenre").insertAdjacentHTML("beforeend", Object.entries(n).sort((a, b) => b[1] - a[1]).map(([x, c]) => `<option value="${esc(x)}">${esc(x)} (${c})</option>`).join(""));
    if (!n[F.g]) F.g = "";
    page = pager($("#libmore"), 40, k => {
      if (!S.games.length) { $("#lib").innerHTML = `<tbody><tr><td>${NO_LIB}</td></tr></tbody>`; return; }
      const s = $("#sort").value, l = list().sort(SORT[s]), busy = query() || JSON.stringify(F) !== JSON.stringify(F0);
      $("#lib").innerHTML = thead(COLS, s) + `<tbody>${l.slice(0, k).map(line).join("") || `<tr><td colspan="5" class="dim">Ничего не нашлось. Сбрось фильтры или поищи иначе.</td></tr>`}</tbody>`;
      $("#libmore").hidden = l.length <= k;
      $("#lreset").hidden = !busy;
      $("#libsub").textContent = busy ? `Нашлось ${num(l.length)} из ${num(S.games.length)}` : nGames(S.games.length);
    });
    $("#q").oninput = () => page.reset();
    sorter($("#lib"), $("#sort"), () => page.reset());
    $("#lplayed").onchange = e => set({f: e.target.value});
    $("#lgenre").onchange = e => set({g: e.target.value});
    $("#lach").onchange = e => set({a: e.target.value});
    $("#lcoop").onclick = () => set({coop: !F.coop});
    $("#lreset").onclick = () => { $("#q").value = ""; set(F0); };
    $("#lroll").onclick = () => roll($("#rollbox"), list);
    sync();
  },
  draw() { page.redraw(); },
  apply(f) { if (["never", "few", "more"].includes(f)) { $("#q").value = ""; set({...F0, f}); } },
};
