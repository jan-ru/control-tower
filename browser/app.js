// @ts-check
/**
 * The page's edges: load index.json, follow the location hash, wire the search box (docs/adr/0021-static-browser.md,
 * issue #42), and fetch an earlier index for `#/changes` and the repositories page
 * (docs/adr/0023-changes-between-two-indexes.md). Everything it shows comes from render.js, history.js and ct.js.
 *
 * The index is read from `?index=<url>`, else from the history branch on GitHub; "Open a file" reads a local copy.
 * Only an index from the history branch has earlier versions here, and only its version is remembered, in this
 * browser's local storage, by its `generated_at`. Nothing is sent anywhere.
 */
(() => {
  const { ct, ctHistory, ctRender } = globalThis;
  const main = /** @type {HTMLElement} */ (document.querySelector("main"));
  const status = /** @type {HTMLElement} */ (document.querySelector("#status"));
  const form = /** @type {HTMLFormElement} */ (document.querySelector("#search"));
  const file = /** @type {HTMLInputElement} */ (document.querySelector("#file"));
  /** Where this browser keeps the `generated_at` of the index its repositories page last showed. */
  const SEEN = "control-tower.last-seen";
  /** @type {any} */
  let index = null;
  let fromHistory = false;
  /** @type {Promise<any[] | null> | null} */
  let commits = null;

  const remembered = () => {
    try {
      return localStorage.getItem(SEEN);
    } catch {
      return null; // storage refused (some browsers, for a page opened from disk): nothing remembered
    }
  };

  const remember = (generatedAt) => {
    try {
      localStorage.setItem(SEEN, generatedAt);
    } catch {
      // storage refused: the next visit counts from nothing, as the first one did
    }
  };

  const getJson = async (url) => {
    const response = await fetch(url, { cache: "no-cache" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
  };

  /** GitHub's list of the index's versions, asked for once per page load; null when the API does not answer. */
  const history = () => {
    commits ??= getJson(ctHistory.COMMITS_URL).catch((error) => {
      console.warn(`GitHub's list of the index's versions: ${error}`);
      return null;
    });
    return commits;
  };

  /** `#/changes`: choose the earlier version, download it, compare; only while the route is still shown. */
  const showChanges = async (route, hash) => {
    const shown = () => location.hash === hash;
    try {
      const list = await history();
      const base = ctHistory.chooseBase(list, { since: route.params.get("since"), lastSeen: remembered(),
        generatedAt: index.generated_at ?? null, fromHistory });
      if (base.error) {
        if (shown()) main.innerHTML = ctRender.changesNote(base.error, "gap");
        return;
      }
      let older = null;
      let chosen = base;
      for (const version of base.candidates ?? [base]) {
        older = await getJson(ctHistory.indexAt(version.sha));
        chosen = version;
        const found = ct.changesView(older, index);
        if (base.reason !== "search" || found.repos.length || Object.keys(found.metrics).length) break;
      }
      if (!shown()) return;
      const current = fromHistory && list ? ctHistory.versionOf(list, index.generated_at)?.sha ?? null : null;
      main.innerHTML = ctRender.changesPage(older, index, route,
        { base: { sha: chosen.sha, reason: base.reason }, current });
    } catch (error) {
      if (shown()) main.innerHTML = ctRender.changesNote(`Could not compare with the earlier index: ${error}`, "gap");
    }
  };

  /**
   * The repositories page: after its first render, how much changed since the version this browser last showed; then
   * remember this one. Remembered only once the line is shown, so a failed or unseen comparison is tried again.
   */
  const noteVisit = async (hash) => {
    const generatedAt = index.generated_at;
    const seen = remembered();
    if (!fromHistory || !generatedAt || seen === generatedAt) return;
    if (!seen) {
      remember(generatedAt);
      return;
    }
    try {
      const list = await history();
      const base = list && ctHistory.versionOf(list, seen);
      if (!base) return; // GitHub did not answer, or its list does not reach back: keep the memory for next time
      const count = ct.changesView(await getJson(ctHistory.indexAt(base.sha)), index).count;
      const slot = document.querySelector("#since-visit");
      if (location.hash !== hash || !slot) return;
      slot.innerHTML = ctRender.sinceVisit(count, base.sha);
      remember(generatedAt);
    } catch (error) {
      console.warn(`changes since the last visit: ${error}`);
    }
  };

  const draw = () => {
    if (!index) return;
    const hash = location.hash;
    const route = ctRender.parseRoute(hash);
    try {
      main.innerHTML = ctRender.page(index, route);
    } catch (error) {
      main.textContent = `Could not show this page: ${error}`;
      console.error(error);
    }
    document.title = `${route.arg || route.command} · control-tower`;
    window.scrollTo(0, 0);
    if (route.command === "changes") showChanges(route, hash);
    if (route.command === "repos") noteVisit(hash);
  };

  const use = (data, source) => {
    if (!data || typeof data !== "object" || !data.repos) throw new Error("not an index.json: no repos");
    index = data;
    fromHistory = source === ct.INDEX_URL;
    status.textContent = `index version ${data.version ?? 1}, generated ${data.generated_at ?? "?"}, from ${source}`;
    draw();
  };

  const load = async (url) => {
    status.textContent = `loading ${url} …`;
    try {
      use(await getJson(url), url);
    } catch (error) {
      status.textContent = `could not load ${url}: ${error}. Open a local index.json instead.`;
    }
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = String(new FormData(form).get("q") ?? "").trim();
    if (!text || !index) return;
    let named = false;
    try {
      ct.resolve(index, text);
      named = true;
    } catch (error) {
      if (!(error instanceof ct.NotFound)) throw error;
    }
    location.hash = ctRender.href(named ? "show" : "find", text);
  });

  file.addEventListener("change", async () => {
    const chosen = file.files?.[0];
    if (!chosen) return;
    try {
      use(JSON.parse(await chosen.text()), chosen.name);
    } catch (error) {
      status.textContent = `could not read ${chosen.name}: ${error}`;
    }
  });

  window.addEventListener("hashchange", draw);
  load(new URLSearchParams(location.search).get("index") || ct.INDEX_URL);
})();
