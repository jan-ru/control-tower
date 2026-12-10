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
  /** This page load's "N changes since your last visit", `{count, metrics, sha}`, shown on each repositories render. */
  let visit = null;

  const remembered = () => {
    try {
      return localStorage.getItem(SEEN);
    } catch {
      return null; // storage refused (some browsers, for a page opened from disk): nothing remembered
    }
  };

  /** Remember a version, never one older than what is remembered (a stale copy of the index may be shown). */
  const remember = (generatedAt) => {
    const seen = remembered();
    if (seen && seen >= generatedAt) return;
    try {
      localStorage.setItem(SEEN, generatedAt);
    } catch {
      // storage refused: the next visit counts from nothing, as the first one did
    }
  };

  /** The branch's index and GitHub's list change, so they are revalidated; a commit's file never does (`cache`). */
  const getJson = async (url, cache = "no-cache") => {
    const response = await fetch(url, { cache });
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
    const newer = index;
    const hist = fromHistory;
    const seen = remembered();
    const shown = () => location.hash === hash && index === newer;
    try {
      const list = await history();
      const base = ctHistory.chooseBase(list, { since: route.params.get("since"), lastSeen: seen,
        generatedAt: newer.generated_at ?? null, fromHistory: hist });
      if (base.error) {
        if (shown()) main.innerHTML = ctRender.changesNote(base.error, "gap");
        return;
      }
      let older = null;
      let chosen = base;
      let differs = false;
      for (const version of base.candidates ?? [base]) {
        older = await getJson(ctHistory.indexAt(version.sha), "default");
        chosen = version;
        const found = ct.changesView(older, newer);
        if (found.count || Object.keys(found.metrics).length) {
          differs = true;
          break;
        }
      }
      if (!shown()) return;
      const current = hist && list ? ctHistory.versionOf(list, newer.generated_at)?.sha ?? null : null;
      const reason = base.reason === "search" && !differs ? "search-none" : base.reason;
      const tried = base.candidates?.length;
      main.innerHTML = ctRender.changesPage(older, newer, route, { base: { sha: chosen.sha, reason, tried }, current });
    } catch (error) {
      if (shown()) main.innerHTML = ctRender.changesNote(`Could not compare with the earlier index: ${error}`, "gap");
    }
  };

  /** Fill the repositories page's line from this page load's `visit`; false when the page has no slot for it. */
  const showVisit = () => {
    const slot = document.querySelector("#since-visit");
    if (!slot || !visit) return false;
    slot.innerHTML = ctRender.sinceVisit(visit.count, visit.sha, visit.metrics);
    return true;
  };

  /**
   * The repositories page: after its first render, how much changed since the version this browser last showed; then
   * remember this one. Remembered only once the line is shown, so a failed or unseen comparison is tried again. The
   * count is kept for the page load and refills the line each time the page is shown. When GitHub's list answers but
   * no longer reaches back to the remembered version (it lists the last 100), this one is remembered and no line is
   * shown, rather than comparing against a version that cannot be found for ever.
   */
  const noteVisit = async (hash) => {
    const newer = index;
    const generatedAt = newer.generated_at;
    const seen = remembered();
    const current = () => location.hash === hash && index === newer;
    if (visit && fromHistory && showVisit()) {
      remember(generatedAt);
      return;
    }
    if (!fromHistory || !generatedAt || seen === generatedAt || (seen && seen > generatedAt)) return;
    if (!seen) {
      remember(generatedAt);
      return;
    }
    try {
      const list = await history();
      if (!list) return; // GitHub did not answer: keep the memory for next time
      const base = ctHistory.versionOf(list, seen);
      if (!base) {
        if (current()) remember(generatedAt);
        return;
      }
      const view = ct.changesView(await getJson(ctHistory.indexAt(base.sha), "default"), newer);
      if (index !== newer) return;
      visit = { count: view.count, metrics: Object.keys(view.metrics).length, sha: base.sha };
      if (current() && showVisit()) remember(generatedAt);
    } catch (error) {
      console.warn(`changes since the last visit: ${error}`);
    }
  };

  const draw = () => {
    const hash = location.hash;
    const route = ctRender.parseRoute(hash);
    if (!index && route.command !== "about") return;  // the About page needs no index
    try {
      main.innerHTML = ctRender.page(index, route);
    } catch (error) {
      main.textContent = `Could not show this page: ${error}`;
      console.error(error);
    }
    document.title = `${route.arg || route.command} · control-tower`;
    window.scrollTo(0, 0);
    // `#/about/<topic>` scrolls to that paragraph; a topic is lowercase words joined by hyphens, never a selector.
    if (route.command === "about" && /^[a-z]+(-[a-z]+)*$/.test(route.arg)) {
      document.querySelector(`#about-${route.arg}`)?.scrollIntoView();
    }
    if (route.command === "changes") showChanges(route, hash);
    if (route.command === "repos") noteVisit(hash);
  };

  const use = (data, source) => {
    if (!data || typeof data !== "object" || !data.repos) throw new Error("not an index.json: no repos");
    index = data;
    visit = null;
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
