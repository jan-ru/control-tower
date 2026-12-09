// @ts-check
/**
 * The page's edges: load index.json, follow the location hash, wire the search box
 * (docs/adr/0021-static-browser.md, issue #42). Everything it shows comes from render.js and ct.js.
 *
 * The index is read from `?index=<url>`, else from the history branch on GitHub; "Open a file" reads a local copy.
 */
(() => {
  const { ct, ctRender } = globalThis;
  const main = /** @type {HTMLElement} */ (document.querySelector("main"));
  const status = /** @type {HTMLElement} */ (document.querySelector("#status"));
  const form = /** @type {HTMLFormElement} */ (document.querySelector("#search"));
  const file = /** @type {HTMLInputElement} */ (document.querySelector("#file"));
  /** @type {any} */
  let index = null;

  const draw = () => {
    if (!index) return;
    const route = ctRender.parseRoute(location.hash);
    try {
      main.innerHTML = ctRender.page(index, route);
    } catch (error) {
      main.textContent = `Could not show this page: ${error}`;
      console.error(error);
    }
    document.title = `${route.arg || route.command} · control-tower`;
    window.scrollTo(0, 0);
  };

  const use = (data, source) => {
    if (!data || typeof data !== "object" || !data.repos) throw new Error("not an index.json: no repos");
    index = data;
    status.textContent = `index version ${data.version ?? 1}, generated ${data.generated_at ?? "?"}, from ${source}`;
    draw();
  };

  const load = async (url) => {
    status.textContent = `loading ${url} …`;
    try {
      const response = await fetch(url, { cache: "no-cache" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      use(await response.json(), url);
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
