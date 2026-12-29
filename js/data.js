// everything the views read: JSON files, lookups, genre maths
export async function load(path, def) {
  try { const r = await fetch(`${path}?v=${Date.now() / 6e5 | 0}`); return r.ok ? await r.json() : def; }
  catch { return def; }
}
// files only one or two views need are fetched when such a view opens
const files = {};
export const need = (path, def) => files[path] ||= load(path, def);

export const S = {edit: false};
const GENRE = {};
export const TITLES = {};

export async function loadCore() {
  const [profile, lib, meta, ach, wl, status, notes, genres] = await Promise.all([
    load("data/profile.json", {}), load("data/library.json", null), load("data/meta.json", {}), load("data/achievements.json", {}),
    load("data/wishlist.json", {items: []}), load("data/status.json", {}), load("notes.json", {}), load("genres.json", {genres: {}})]);
  const games = lib?.games || [];
  Object.assign(S, {profile, lib, meta, ach, wl, status, notes, games, byId: Object.fromEntries(games.map(g => [g.appid, g]))});
  Object.entries(genres.genres || {}).forEach(([g, d]) => { TITLES[g] = d.title; d.tags.forEach(t => GENRE[t] = g); });
}

const EMPTY = {};
export const M = id => S.meta[id] || EMPTY;   // store data
export const N = id => S.notes[id] || EMPTY;  // tier, "not interested", "played elsewhere"
export const A = id => S.ach[id]?.total ? S.ach[id] : null;
export const nameOf = id => S.byId[id]?.name || `App ${id}`;
export const TIERS = ["S", "A", "B", "C", "D"];
const once = fn => { let v; return () => v ??= fn(); };

export const NO_LIB = `<b>Библиотеки пока нет.</b> Её отдаёт только Steam Web API: добавь ключ в секрет <code>STEAM_API_KEY</code> репозитория и запусти workflow «collect». Если ключ уже есть, открой в Steam «Приватность → Игровая информация: открытая».`;

// every dated unlock: {name, time, pct, icon, appid}
export const unlocks = once(() => Object.entries(S.ach).flatMap(([id, a]) => (a.list || []).filter(x => x.time).map(x => ({...x, appid: +id}))));

// a game's genres with weights summing to 1: earlier Steam tags (more votes) weigh more
export function genresOf(m) {
  const w = {};
  (m.tags || []).forEach((t, i) => { const g = GENRE[t]; if (g) w[g] = (w[g] || 0) + 1 / (i + 1); });
  const s = Object.values(w).reduce((a, b) => a + b, 0);
  return Object.entries(w).map(([g, v]) => [g, v / s]).sort((a, b) => b[1] - a[1]);
}
// playtime split across genres: [genre, minutes, share], biggest first
export function dnaOf(list) {
  const h = {};
  list.forEach(g => { if (g.minutes) genresOf(M(g.appid)).forEach(([t, w]) => h[t] = (h[t] || 0) + g.minutes * w); });
  const total = Object.values(h).reduce((a, b) => a + b, 0) || 1;
  return Object.entries(h).sort((a, b) => b[1] - a[1]).map(([t, m]) => [t, m, m / total]);
}
export const dnaShare = once(() => Object.fromEntries(dnaOf(S.games).map(([g, , p]) => [g, p])));
export const genreFit = m => genresOf(m).reduce((s, [g, w]) => s + w * (dnaShare()[g] || 0), 0);

// ---------- what to buy first: tag affinity from your hours x discount x reviews ----------
// store features that say nothing about taste
const SKIP = new Set(["Бесплатная игра", "Для нескольких игроков", "Одиночная игра", "Для одного игрока", "Кооператив", "Инди", "Ранний доступ",
  "Казуальная игра", "Отличный саундтрек", "Атмосфера", "Сюжет", "Классика", "Популярная", "Сетевой кооператив", "Мультиплеер", "PvP", "PvE"]);
const affinity = once(() => {
  const by = {}; let total = 0;
  S.games.forEach(g => (M(g.appid).tags || []).slice(0, 5).forEach((t, i) => {
    if (SKIP.has(t)) return;
    const w = g.minutes / (i + 1); by[t] = (by[t] || 0) + w; total += w;
  }));
  return {by, total: total || 1};
});
const taste = i => (i.tags || []).filter(t => !SKIP.has(t));
export const wishScore = i => !i.price?.final ? -1
  : taste(i).reduce((s, t) => s + (affinity().by[t] || 0), 0) / affinity().total * (1 + (i.price.discount || 0) / 100) * ((i.review || 70) / 100);
// "roguelike, as Hades": the played game sharing most tags, hours break ties
export function wishWhy(i) {
  const ts = taste(i), by = affinity().by;
  const like = S.games.filter(g => g.minutes >= 120)
    .map(g => ({g, o: (M(g.appid).tags || []).filter(t => ts.includes(t)).length + Math.log10(g.minutes) / 10}))
    .reduce((a, b) => !a || b.o > a.o ? b : a, null);
  if (!like || like.o < 2) return [...ts].sort((a, b) => (by[b] || 0) - (by[a] || 0)).slice(0, 2).join(", ").toLowerCase();
  const shared = ts.filter(t => (M(like.g.appid).tags || []).includes(t)).slice(0, 2);
  return `${shared.join(", ").toLowerCase()}, как ${like.g.name}`;
}

// ---------- played or not ----------
// editions of one game share an entry in series.json, so playing the remake counts for the original;
// a tier or the "played elsewhere" mark counts too
export const seenIt = id => (S.byId[id]?.minutes || 0) >= 120 || !!N(id).tier || !!N(id).done;
let entryOf = null;
export async function loadSeries() {
  const s = await need("series.json", {series: []});
  if (!entryOf) { entryOf = {}; s.series.forEach(x => x.games.forEach(e => e.ids.forEach(id => entryOf[id] = e))); }
  return s;
}
export const playedAny = id => (entryOf?.[id]?.ids || [id]).some(seenIt);
