// tabs, hash routes (#view, #view/filter, #ach/<appid>, #ach/<appid>/<search>), login
import {$, esc, empty} from "./util.js";
import {S, loadCore, need, A} from "./data.js";
import {initAuth} from "./github.js";
import {openGame, closeGame, onGameClose} from "./game.js";
import home from "./views/home.js";
import library from "./views/library.js";
import tiers from "./views/tiers.js";
import series from "./views/series.js";
import hits from "./views/hits.js";
import studios from "./views/studios.js";
import friends from "./views/friends.js";
import ach from "./views/ach.js";
import achsearch from "./views/achsearch.js";
import achstats from "./views/achstats.js";
import wishlist from "./views/wishlist.js";
import suggest from "./views/suggest.js";
import stats from "./views/stats.js";
import genres from "./views/genres.js";
import year from "./views/year.js";
import screens from "./views/screens.js";

const TABS = [["Обзор", [home]], ["Игры", [library, tiers, series, hits, studios, friends]], ["Ачивки", [ach, achsearch, achstats]],
  ["Вишлист", [wishlist, suggest]], ["Статистика", [stats, genres, year]], ["Скриншоты", [screens]]];
const VIEWS = Object.fromEntries(TABS.flatMap(([, v]) => v).map(v => [v.id, v]));
// links from before the tabs were regrouped
const OLD = {shelf: "home", activity: "year", rhythm: "stats", wrapped: "year", achievements: "ach", sagas: "series", buy: "wishlist"};

const main = $("main"), nav = $("#tabs"), sub = $("#views");
const mounted = {};
let cur = null, applied = "", hasFriends = false;

const GAME = /^#ach\/\d+(\/|$)/;
const text = s => { try { return decodeURIComponent(s || ""); } catch { return ""; } };
const tabOf = id => TABS.findIndex(([, v]) => v.some(x => x.id === id));
function drawNav() {
  const t = tabOf(cur.id), list = TABS[t][1].filter(v => v !== friends || hasFriends || S.edit || cur === friends);
  nav.innerHTML = TABS.map(([name, [v]], i) => `<a href="#${v.id}"${i === t ? ' aria-current="true"' : ""}>${name}</a>`).join("");
  sub.innerHTML = list.map(v => `<a href="#${v.id}"${v === cur ? ' aria-current="page"' : ""}>${v.title}</a>`).join("");
  sub.hidden = cur === home;
  [nav, sub].forEach(n => { const a = $("[aria-current]", n); if (a) n.scrollLeft = a.offsetLeft - (n.clientWidth - a.offsetWidth) / 2; });
}

function mount(v) {
  return mounted[v.id] ||= (async () => {
    const el = Object.assign(document.createElement("section"), {className: "view", id: "v-" + v.id});
    el.innerHTML = `<h1 class="sr">${v.title}</h1>${v.html}`;
    el.hidden = v !== cur;
    main.append(el);
    try { await v.init(el); v.draw(); v.ready = true; }
    catch (e) { console.error(e); el.innerHTML = empty("Этот раздел не открылся. Обнови страницу, а если не поможет, загляни в консоль."); }
  })();
}

async function route() {
  const hash = location.hash.slice(1);
  let [id, arg, extra] = hash.split("/");
  id = OLD[id] || id;
  const game = id === "ach" && /^\d+$/.test(arg || "") && A(arg) ? arg : null;
  if (!VIEWS[id]) id = "home";
  if (game && cur) return openGame(game, text(extra));  // over whatever is on screen
  if (!game) closeGame();
  const v = VIEWS[id];
  if (v !== cur) {
    cur = v;
    document.querySelectorAll(".view").forEach(el => el.hidden = el.id !== "v-" + id);
    document.title = v === home ? "Полка bratosabra" : `${v.title}, полка bratosabra`;
    drawNav(); scrollTo(0, 0);
  }
  if (game) openGame(game, text(extra));
  await mount(v);
  // coming back from a game must not reset the filters picked by hand
  if (arg && !game && hash !== applied && v.ready) v.apply?.(text(arg));
  if (!game) applied = hash;
}

// a game card is a history entry, so Back closes it
document.addEventListener("click", e => {
  const a = e.target.closest('a[href^="#ach/"]');
  if (!a || !GAME.test(a.hash) || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault(); history.pushState({game: 1}, "", a.hash); route();
});
onGameClose(() => {
  if (!GAME.test(location.hash)) return;
  if (history.state?.game) history.back(); else { history.replaceState(null, "", "#" + cur.id); applied = cur.id; }
});

await loadCore();
$("#ava").src = S.profile.avatar || "";
$("#who").textContent = S.profile.name || "bratosabra";
const errs = (S.status.errors || []).filter(e => !e.includes("no STEAM_API_KEY"));
$("#foot").innerHTML = `Обновлено ${S.status.updated ? new Date(S.status.updated).toLocaleString("ru", {dateStyle: "long", timeStyle: "short"}) : "неизвестно когда"}. Данные из Steam Web API и публичного профиля, собираются раз в день.${errs.length ? `<br>Последний сбор с ошибками: ${errs.map(esc).join("; ")}` : ""}`;

history.scrollRestoration = "manual";
addEventListener("hashchange", route);
route();
need("data/friends.json", {friends: []}).then(f => { hasFriends = !!f.friends?.length; if (hasFriends) drawNav(); });
// a login changes tiers, marks and buttons in views that are already open
initAuth(() => { drawNav(); Object.values(VIEWS).forEach(v => v.ready && v.draw()); }).then(() => { if (S.edit) { drawNav(); Object.values(VIEWS).forEach(v => v.ready && v.draw()); } });
