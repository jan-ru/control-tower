// @ts-check
/**
 * The views of scripts/ct.py, for the browser (docs/adr/0021-static-browser.md, issue #42).
 *
 * A port of ct.py's reading, resolving and view functions, and nothing else: each function here has the name and
 * the answer of its Python original, so `ct show … --json` and the browser show the same thing.
 * scripts/test_browser.py runs both over the same index and compares their JSON.
 *
 * Pure: no DOM, no fetch. A classic script, not a module, so that the page works when opened from disk (browsers
 * refuse modules from file://); it sets `globalThis.ct`, which Node and the page both read.
 */
(() => {
  const DEFAULT_LIMIT = 100;
  const INDEX_URL = "https://raw.githubusercontent.com/jan-ru/control-tower/history/index.json";

  /** A reference that matches nothing; `candidates` are near matches. */
  class NotFound extends Error {
    /** @param {string} message @param {string[]} [candidates] */
    constructor(message, candidates = []) {
      super(message);
      this.candidates = [...candidates];
    }
  }

  // --- reading an entry ----------------------------------------------------------------------------------------------

  /** Whether `path` lies in the directory or file `unit` (`.` is the whole repository). */
  const within = (path, unit) => unit === "." || path === unit || path.startsWith(unit.replace(/\/+$/, "") + "/");

  /** Python's str.partition: [before, separator, after]. */
  const partition = (text, sep) => {
    const at = text.indexOf(sep);
    return at < 0 ? [text, "", ""] : [text.slice(0, at), sep, text.slice(at + sep.length)];
  };

  /** A citation as a test id: a pytest `[case]` suffix names a case of the same test (as index.normalize). */
  const normalize = (citation) => {
    const [file, , rest] = partition(citation, "::");
    return rest ? [file, ...rest.split("::").map((n) => n.split("[", 1)[0])].join("::") : file;
  };

  const testsCache = new WeakMap();

  /** Every test of a repository, cited or not, with the statements citing it (index version 1 or 2). */
  const tests = (entry) => {
    const known = testsCache.get(entry);
    if (known) return known;
    /** @type {Map<string, object[]>} */
    const cited = new Map();
    for (const spec of entry.specs ?? []) {
      for (const statement of spec.statements) {
        for (const test of statement.tests) {
          const id = normalize(test);
          if (!cited.has(id)) cited.set(id, []);
          cited.get(id)?.push({ spec: spec.path, line: statement.line, text: statement.text });
        }
      }
    }
    const listed = new Set((entry.tests ?? []).map((t) => t.id));
    for (const [file, rows] of Object.entries(entry.uncited_tests ?? {})) {
      for (const names of rows) listed.add(`${file}::${names}`);
    }
    for (const id of cited.keys()) listed.add(id);
    const rows = [...listed].sort(compare).map((id) => ({ id, cited: cited.has(id), cited_by: cited.get(id) ?? [] }));
    testsCache.set(entry, rows);
    return rows;
  };

  /** Python's string order (by code point), which localeCompare is not. */
  const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

  /** The path of a feature's home; a workspace's is the repository root, where its manifest is. */
  const homePath = (feature) => (["module", "package"].includes(feature.home.kind) ? feature.home.path : ".");

  /** The features at home in `unit`, and those that own a module in it but live higher up. */
  const featuresIn = (entry, unit) => {
    const features = entry.features ?? [];
    const homed = features.filter((f) => within(homePath(f), unit));
    const owning = new Set((entry.modules ?? []).filter((m) => within(m.path, unit)).flatMap((m) => m.features));
    const ids = new Set(homed.map((f) => f.id));
    return [homed, features.filter((f) => owning.has(f.id) && !ids.has(f.id))];
  };

  const specsOf = (entry, featureIds) => {
    const wanted = new Set(featureIds);
    return (entry.specs ?? []).filter((s) => s.features.some((f) => wanted.has(f)));
  };

  /**
   * The decision records a feature names, as the index lists them; a path it does not list has no title or status.
   * null when the index has not read them: an absent key is "not read", not "none" (ADR-0022).
   */
  const adrsOf = (entry, feature) => {
    if (feature.adrs === undefined || feature.adrs === null) return null;
    const known = new Map((entry.adrs ?? []).map((r) => [r.path, r]));
    return feature.adrs.map((p) => known.get(p) ?? { path: p, title: null, status: null });
  };

  /** The features that name the decision record at `path`. */
  const namedBy = (entry, path) => (entry.features ?? []).filter((f) => (f.adrs ?? []).includes(path));

  /** A long list as `{total, items}`, cut to `limit` items (0 for all). */
  const page = (items, limit) => ({ total: items.length, items: limit ? items.slice(0, limit) : [...items] });

  // --- resolving a reference -----------------------------------------------------------------------------------------

  /** The full name of a repository from its full or short name. */
  const repoOf = (index, name) => {
    const repos = Object.keys(index.repos);
    if (repos.includes(name)) return name;
    const short = repos.filter((r) => r.slice(r.indexOf("/") + 1) === name);
    if (short.length === 1) return short[0];
    throw new NotFound(short.length ? `'${name}' names several repositories` : `no repository '${name}'`,
      short.length ? short : [...repos].sort(compare));
  };

  /** A reference as [repository, separator, rest]: the separator is `/`, `#` or empty. */
  const split = (index, ref) => {
    const full = Object.keys(index.repos).sort((a, b) => b.length - a.length);
    for (const name of full) {
      if (ref === name || ref.startsWith(name + "/") || ref.startsWith(name + "#")) {
        return [name, ref.slice(name.length, name.length + 1), ref.slice(name.length + 1)];
      }
    }
    const cuts = [ref.indexOf("/"), ref.indexOf("#")].filter((i) => i >= 0);
    const cut = cuts.length ? Math.min(...cuts) : ref.length;
    return [repoOf(index, ref.slice(0, cut)), ref.slice(cut, cut + 1), ref.slice(cut + 1)];
  };

  /** What a reference names: `{kind, repo, ...}` with the matching part of the index. */
  const resolve = (index, ref) => {
    const [repo, sep, raw] = split(index, ref);
    const entry = index.repos[repo];
    const rest = raw.replace(/^\/+|\/+$/g, "");
    if (sep === "#") {
      const found = (entry.features ?? []).filter((f) => f.id === rest);
      if (!found.length) {
        throw new NotFound(`no feature '${rest}' in ${repo}`,
          (entry.features ?? []).filter((f) => f.id.includes(rest)).map((f) => f.id));
      }
      return { kind: "feature", repo, feature: found[0] };
    }
    if (!rest || rest === ".") return { kind: "repo", repo };
    if (rest.includes("::")) return testsTarget(entry, repo, rest);
    for (const pkg of entry.packages ?? []) {
      if (rest === pkg.path || rest === pkg.name) return { kind: "package", repo, path: pkg.path, package: pkg };
    }
    for (const module of entry.modules ?? []) {
      if (module.path === rest) return { kind: "module", repo, path: rest, module };
    }
    for (const spec of entry.specs ?? []) {
      if (spec.path === rest) return { kind: "spec", repo, path: rest, spec };
    }
    for (const found of entry.adrs ?? []) {
      if (found.path === rest) return { kind: "adr", repo, path: rest, adr: found };
    }
    const all = tests(entry);
    if (all.some((t) => partition(t.id, "::")[0] === rest)) return testsTarget(entry, repo, rest);
    if ((entry.modules ?? []).some((m) => within(m.path, rest)) || all.some((t) => within(partition(t.id, "::")[0], rest))) {
      return { kind: "directory", repo, path: rest };
    }
    const names = [...(entry.packages ?? []).map((p) => p.path), ...(entry.modules ?? []).map((m) => m.path)];
    throw new NotFound(`nothing at '${rest}' in ${repo}`, names.filter((n) => n.includes(rest)).slice(0, 10));
  };

  /** A test id, or a prefix of one (a file, a class, a `describe`), as one test or the tests under it. */
  const testsTarget = (entry, repo, rest) => {
    const found = tests(entry).filter((t) => t.id === rest || t.id.startsWith(rest + "::"));
    if (!found.length) {
      throw new NotFound(`no test '${rest}' in ${repo}`,
        tests(entry).filter((t) => t.id.includes(rest)).map((t) => t.id).slice(0, 10));
    }
    if (found.length === 1 && found[0].id === rest) return { kind: "test", repo, test: found[0] };
    return { kind: "tests", repo, path: rest, tests: found };
  };

  // --- views: pure functions from the index to a JSON-ready object ---------------------------------------------------

  const featureRow = (f) => ({ id: f.id, name: f.name, spec: f.spec, home: f.home });

  const reposView = (index) => ({
    kind: "repos",
    generated_at: index.generated_at ?? null,
    metrics: index.metrics ?? {},
    repos: Object.entries(index.repos).map(([repo, e]) => ({
      repo, checked_at: e.checked_at ?? null, commit: e.commit ?? null, error: e.error ?? null,
      registry: e.registry ?? null, metrics: e.metrics ?? {},
    })),
  });

  const keep = (rows, uncited) => (uncited ? rows.filter((t) => !t.cited) : [...rows]);

  /** What `ct show` gives for a resolved reference; the flags add specs, tests and modules. */
  const showView = (index, target, { specs = false, withTests = false, modules = false, uncited = false,
    limit = DEFAULT_LIMIT } = {}) => {
    const entry = index.repos[target.repo];
    const kind = target.kind;
    /** @type {Record<string, any>} */
    let out = { kind, repo: target.repo };
    const unit = kind === "repo" ? "." : target.path ?? null;
    let featureIds = [];
    let unitTests = [];
    let unitModules = [];
    if (kind === "repo") {
      for (const k of ["branch", "commit", "checked_at", "error", "registry", "check_errors", "metrics", "workspaces"]) {
        out[k] = entry[k] ?? null;
      }
      out.packages = (entry.packages ?? []).map((p) => ({ path: p.path, name: p.name }));
    }
    if (kind === "package") {
      Object.assign(out, { path: unit, name: target.package.name, manifest: target.package.manifest,
        workspace: target.package.workspace });
    }
    if (kind === "directory") out.path = unit;
    if (["repo", "package", "directory"].includes(kind)) {
      const [homed, touching] = featuresIn(entry, unit);
      out.features = homed.map(featureRow);
      out.also_owned_by = touching.map(featureRow);
      featureIds = homed.map((f) => f.id);
      unitTests = tests(entry).filter((t) => within(partition(t.id, "::")[0], unit));
      unitModules = (entry.modules ?? []).filter((m) => within(m.path, unit));
      out.counts = { modules: unitModules.length, tests: unitTests.length,
        tests_cited: unitTests.filter((t) => t.cited).length };
    } else if (kind === "module") {
      Object.assign(out, { path: unit, package: target.module.package });
      const owners = (entry.features ?? []).filter((f) => target.module.features.includes(f.id));
      out.features = owners.map(featureRow);
      featureIds = owners.map((f) => f.id);
    } else if (kind === "feature") {
      const feature = target.feature;
      out = { ...out, ...featureRow(feature), files: feature.files, adrs: adrsOf(entry, feature) };
      featureIds = [feature.id];
      unitModules = (entry.modules ?? []).filter((m) => m.features.includes(feature.id));
      const cited = new Set(specsOf(entry, featureIds).flatMap((s) => s.statements.flatMap((st) => st.tests))
        .map(normalize));
      unitTests = tests(entry).filter((t) => cited.has(t.id));
      out.counts = { modules: unitModules.length, tests_cited: unitTests.length };
    } else if (kind === "adr") {
      return { ...out, ...target.adr, features: namedBy(entry, target.path).map(featureRow) };
    } else if (kind === "spec") {
      return { ...out, ...target.spec };
    } else if (kind === "test") {
      return { ...out, ...target.test };
    } else {
      return { ...out, path: unit, tests: page(keep(target.tests, uncited), limit) };
    }
    if (specs) out.specs = specsOf(entry, featureIds);
    if (withTests || uncited) out.tests = page(keep(unitTests, uncited), limit);
    if (modules) out.modules = page(unitModules, limit);
    return out;
  };

  const reposNamed = (index, repo) => (repo ? [repoOf(index, repo)] : Object.keys(index.repos));

  const featuresView = (index, repo, { withoutSpec = false, withSpec = false } = {}) => ({
    kind: "features",
    features: reposNamed(index, repo).flatMap((r) => (index.repos[r].features ?? [])
      .filter((f) => !(withoutSpec && f.spec) && !(withSpec && !f.spec))
      .map((f) => ({ repo: r, ...featureRow(f) }))),
  });

  /** What the browser shows red: features without a spec, statements without a test, the per-repository counts. */
  const gapsView = (index, repo) => {
    const entries = reposNamed(index, repo).map((r) => [r, index.repos[r]]);
    return {
      kind: "gaps",
      features_without_spec: entries.flatMap(([r, e]) => (e.features ?? []).filter((f) => !f.spec)
        .map((f) => ({ repo: r, ...featureRow(f) }))),
      statements_untested: entries.flatMap(([r, e]) => (e.specs ?? []).flatMap((s) => s.statements
        .filter((st) => !st.tests.length)
        .map((st) => ({ repo: r, spec: s.path, line: st.line, text: st.text, tests: st.tests })))),
      repos_without_registry: entries.filter(([, e]) => e.registry === false).map(([r]) => r),
      check_errors: Object.fromEntries(entries.filter(([, e]) => e.check_errors?.length)
        .map(([r, e]) => [r, e.check_errors])),
      tests_uncited: Object.fromEntries(entries.map(([r, e]) => [r, e.metrics?.tests_uncited ?? 0])),
    };
  };

  /** Features, statements, modules and tests whose id, name, text or path holds `text`, case ignored. */
  const findView = (index, text, repo, { limit = DEFAULT_LIMIT } = {}) => {
    const needle = text.toLowerCase();
    const has = (value) => value.toLowerCase().includes(needle);
    const hits = { features: [], statements: [], modules: [], tests: [] };
    for (const r of reposNamed(index, repo)) {
      const entry = index.repos[r];
      hits.features.push(...(entry.features ?? []).filter((f) => has(f.id) || has(f.name))
        .map((f) => ({ repo: r, ...featureRow(f) })));
      hits.statements.push(...(entry.specs ?? []).flatMap((s) => s.statements.filter((st) => has(st.text))
        .map((st) => ({ repo: r, spec: s.path, line: st.line, text: st.text, tests: st.tests }))));
      hits.modules.push(...(entry.modules ?? []).filter((m) => has(m.path)).map((m) => ({ repo: r, path: m.path })));
      hits.tests.push(...tests(entry).filter((t) => has(t.id)).map((t) => ({ repo: r, id: t.id, cited: t.cited })));
    }
    return { kind: "find", text, features: page(hits.features, limit), statements: page(hits.statements, limit),
      modules: page(hits.modules, limit), tests: page(hits.tests, limit) };
  };

  /**
   * Each repository's decision records with their status and the features naming them (ADR-0022). `status` keeps the
   * records whose status starts with it, case ignored; `unnamed` keeps those no feature names.
   */
  const adrsView = (index, repo, { status = null, unnamed = false } = {}) => {
    const rows = [];
    const unread = [];
    for (const r of reposNamed(index, repo)) {
      const entry = index.repos[r];
      if (entry.adrs === undefined || entry.adrs === null) {
        unread.push(r);
        continue;
      }
      for (const found of entry.adrs) {
        const names = namedBy(entry, found.path).map((f) => f.id);
        if (status && !(found.status ?? "").toLowerCase().startsWith(status.toLowerCase())) continue;
        if (unnamed && names.length) continue;
        rows.push({ repo: r, ...found, features: names });
      }
    }
    return { kind: "adrs", adrs: rows, repos_not_read: unread };
  };

  /** A statement without the citations at its end, for a person to read. */
  const statementText = (statement) => {
    let words = statement.text;
    for (const cited of [...statement.tests, "untested"]) words = words.replaceAll(`\`${cited}\``, "");
    return words.trim().replace(/[\s,]+$/, ""); // the commas between citations go with them
  };

  globalThis.ct = {
    DEFAULT_LIMIT, INDEX_URL, NotFound, within, normalize, tests, homePath, featuresIn, specsOf, adrsOf, namedBy, page,
    repoOf, split, resolve, reposView, showView, featuresView, gapsView, findView, adrsView, statementText,
  };
})();
