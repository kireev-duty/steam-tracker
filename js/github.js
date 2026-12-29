// owner mode: a fine-grained GitHub token kept in this browser, edits go to the repo as commits
import {$, toast} from "./util.js";
import {S} from "./data.js";

const API = "https://api.github.com/repos/kireev-duty/steam-tracker";
let token = localStorage.getItem("st-token") || "";
const gh = (path, opt = {}) => fetch(API + path, {cache: "no-store", ...opt,
  headers: {Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}});
const decode = b => JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(b.replace(/\s/g, "")), c => c.charCodeAt(0))));
const encode = str => { const u = new TextEncoder().encode(str); let r = ""; for (let i = 0; i < u.length; i += 0x8000) r += String.fromCharCode(...u.subarray(i, i + 0x8000)); return btoa(r); };

async function readFile(file, ref) {
  const r = await gh(`/contents/${file}?ref=${ref}`);
  if (r.status === 404) return {sha: null, data: null};
  if (!r.ok) throw new Error(r.status === 401 ? "токен не подходит" : `GitHub ${r.status}`);
  const j = await r.json();
  return {sha: j.sha, data: decode(j.content)};
}
// read-modify-write of a JSON file in main; retried when someone committed in between
export async function editJson(file, change, message, text = x => JSON.stringify(x, null, 2) + "\n") {
  for (let attempt = 0; ; attempt++) {
    const {sha, data} = await readFile(file, "main");
    const next = change(data);
    const r = await gh(`/contents/${file}`, {method: "PUT", body: JSON.stringify({branch: "main", message, content: encode(text(next)), ...(sha && {sha})})});
    if (r.ok) return next;
    if ((r.status === 409 || r.status === 422) && attempt < 2) continue;
    throw new Error(r.status === 403 || r.status === 404 ? "у токена нет записи в репо" : `GitHub ${r.status}`);
  }
}

// ---------- notes.json ----------
// edits pile up for a moment, then go out as one commit; one game per line, like the hand-written file
const notesText = n => "{\n" + Object.keys(n).sort((a, b) => a - b).map(k => `  "${k}": ${JSON.stringify(n[k])}`).join(",\n") + "\n}\n";
const pending = new Set();
let saveT, saving = false;
const replaceNotes = fresh => { Object.keys(S.notes).forEach(k => delete S.notes[k]); Object.assign(S.notes, fresh); };
const applyTo = (fresh, ids) => ids.forEach(id => { if (S.notes[id]) fresh[id] = S.notes[id]; else delete fresh[id]; });

export function setNote(id, patch) {
  id = String(id);
  const n = {...S.notes[id], ...patch};
  Object.keys(n).forEach(k => n[k] == null && delete n[k]);
  if (Object.keys(n).length) S.notes[id] = n; else delete S.notes[id];
  pending.add(id); clearTimeout(saveT); saveT = setTimeout(flush, 2500);
}
async function flush() {
  if (saving) { saveT = setTimeout(flush, 1000); return; }
  if (!pending.size || !token) return;
  saving = true;
  const ids = [...pending]; pending.clear();
  try {
    const fresh = await editJson("notes.json", d => { d ||= {}; applyTo(d, ids); return d; },
      `notes: ${ids.length} ${ids.length === 1 ? "game" : "games"}`, notesText);
    applyTo(fresh, [...pending]); replaceNotes(fresh);  // edits made while saving stay
    toast("Сохранено");
  } catch (e) {
    ids.forEach(id => pending.add(id));
    toast(`Не сохранилось: ${e.message}. Повторю при следующей правке.`, true);
  }
  saving = false;
}
addEventListener("beforeunload", e => { if (pending.size || saving) { flush(); e.preventDefault(); } });

// ---------- manual collector run ----------
// workflow_dispatch, wait for it, then read the fresh file from the data branch:
// the Pages copy lags behind by the deploy and the CDN cache
export async function runCollect(only, file, before, say) {
  const t0 = new Date(Date.now() - 60e3).toISOString().slice(0, 19) + "Z", started = Date.now();
  say("Запускаю…");
  const r = await gh("/actions/workflows/collect.yml/dispatches", {method: "POST", body: JSON.stringify({ref: "main", inputs: {only}})});
  if (r.status === 403 || r.status === 404) throw new Error("Токену нужно право Actions: Read and write (настройки токена на GitHub).");
  if (!r.ok) throw new Error(`Не запустилось: GitHub ${r.status}`);
  let id = r.status === 200 ? (await r.json().catch(() => ({}))).workflow_run_id : null;
  for (;;) {
    await new Promise(ok => setTimeout(ok, 10e3));
    if (Date.now() - started > 20 * 60e3) throw new Error("Сбор идёт дольше 20 минут, загляни в Actions.");
    if (!id) {  // an older API answers 204 without the run id: take the newest manual run since the click
      const l = await gh(`/actions/runs?event=workflow_dispatch&per_page=1&created=${encodeURIComponent(">=" + t0)}`).then(x => x.json());
      id = l.workflow_runs?.[0]?.id; say("Жду очередь…"); continue;
    }
    const run = await gh(`/actions/runs/${id}`).then(x => x.json());
    say(run.status === "in_progress" ? `Собираю… ${Math.round((Date.now() - started) / 60e3)} мин` : run.status === "completed" ? "Готово" : "В очереди…");
    if (run.status !== "completed") continue;
    if (run.conclusion !== "success") throw new Error(`Сбор не удался (${run.conclusion}), подробности в Actions.`);
    const {data} = await readFile(file, "data");
    if (!data) throw new Error("Сбор прошёл, но файла нет: проверь лог в Actions.");
    if (before && (data.at || data.updated) === before) throw new Error("Сбор прошёл, но файл не изменился: проверь лог в Actions.");
    return data;
  }
}

// ---------- login ----------
const setEdit = on => { S.edit = on; document.body.classList.toggle("edit", on); $("#login").textContent = on ? "Выйти" : "Войти"; };
const forget = () => { token = ""; localStorage.removeItem("st-token"); setEdit(false); };
const freshNotes = async () => replaceNotes((await readFile("notes.json", "main")).data || {});
const askToken = () => { $("#autherr").textContent = ""; $("#tok").value = ""; $("#auth").showModal(); };

export async function initAuth(onChange) {
  $("#login").onclick = () => {
    if (!S.edit) return askToken();
    if (pending.size && !confirm("Есть несохранённые правки. Всё равно выйти?")) return;
    forget(); onChange();
  };
  document.addEventListener("click", e => { if (e.target.closest("[data-login]")) askToken(); });
  $("#authno").onclick = () => $("#auth").close();
  $("#authf").addEventListener("submit", async e => {
    e.preventDefault();
    const t = $("#tok").value.trim(), err = $("#autherr"), ok = $("#authok");
    if (!t) { err.textContent = "Вставь токен."; return; }
    ok.disabled = true; err.textContent = "Проверяю…";
    try {
      token = t;
      const r = await gh("");
      if (!r.ok) throw new Error(r.status === 401 ? "GitHub не принял токен." : "Токен не видит репозиторий steam-tracker.");
      if (!(await r.json()).permissions?.push) throw new Error("У токена нет права записи: нужно Contents: Read and write.");
      await freshNotes();
      localStorage.setItem("st-token", t); setEdit(true); $("#auth").close(); onChange(); toast("Можно править");
    } catch (x) { token = ""; err.textContent = x.message; }
    ok.disabled = false;
  });
  if (!token) return;
  // the deployed notes lag behind the last edit, so take them straight from the repo
  try { await freshNotes(); setEdit(true); }
  catch (e) {
    if (e.message.includes("токен")) { forget(); toast("Токен больше не работает, войди заново.", true); }
    else { setEdit(true); toast("Не достал свежий тир-лист с GitHub, показываю последнюю выкладку.", true); }
  }
}
