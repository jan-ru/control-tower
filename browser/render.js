// @ts-check
/**
 * The views of ct.js as HTML, and the routes that ask for them (docs/adr/0021-static-browser.md, issue #42), and the
 * changes between two indexes (docs/adr/0023-changes-between-two-indexes.md).
 *
 * Pure: a route string in, an HTML string out, so Node can test it without a DOM. Every text from the index is
 * escaped: spec statements, names and paths are written in other repositories. A classic script; sets
 * `globalThis.ctRender`.
 */
(() => {
  const { ct, ctHistory } = globalThis;

  const escape = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const short = (repo) => repo.slice(repo.indexOf("/") + 1);

  // --- about -------------------------------------------------------------------------------------------------------

  /** A label that links to the paragraph of the About page that explains it. */
  const explained = (topic, label) =>
    `<a class="explained" href="#/about/${topic}" title="What does this mean?">${label}</a>`;

  /** `#/about`: what a feature, a spec, a statement and a test are, and what each red or grey label means. */
  const aboutPage = () => `<h1>About</h1>
<p>Every repository read here lists its <em>features</em> in <code>features.toml</code>
(<a href="https://github.com/jan-ru/control-tower/blob/main/docs/specs/feature-registry.md" target="_blank"
rel="noopener">the format</a>). This page explains the words and labels the other pages use.</p>
<section id="about-feature"><h2>Feature</h2>
<p>An entry in <code>features.toml</code> that <strong>owns files</strong>: an id, a name, the globs of the files it
owns, and optionally the path of <strong>one spec</strong>. It answers <em>which area does this file belong to?</em>
Every tracked file belongs to at least one feature, unless an <code>ignore</code> glob in
<code>features.toml</code> matches it (documentation, usually); a file may belong to several.</p>
<pre>[[feature]]
id = "collector"
name = "The daily collection into the history branch"
spec = "docs/specs/collector.md"
code = ["scripts/collect.py", "scripts/test_collect.py", "sources.toml"]</pre></section>
<section id="about-statement"><h2>Spec and statement</h2>
<p>A <strong>spec</strong> describes what a feature does now. Its <strong>statements</strong> are its top-level
bullets under <code>## Behaviour</code> (in a spec without that section, every top-level bullet): one claim each,
ending in the ids of the tests that prove it. A statement answers <em>what does this area promise, and which test
would catch it breaking?</em></p>
<pre>- An unknown \`kind\` in \`sources.toml\` stops the run before it starts (exit 2).
  \`scripts/test_collect.py::Main::test_an_unknown_kind_stops_the_run_before_it_starts\`</pre></section>
<section id="about-relation"><h2>How they relate</h2>
<p>A feature has no spec or one; several features may share a spec. A spec has one statement or more (a spec with
none fails the check). A statement cites one test or more. So a repository has at least as many statements as
specs, but not necessarily as many as features: a feature without a spec has none.</p>
<pre>feature ──(0 or 1)──▶ spec ──(1 or more)──▶ statements ──(1 or more each)──▶ tests</pre></section>
<section id="about-no-spec"><h2><span class="gap">no spec</span></h2>
<p>A feature without a spec: nothing says what it does. Shown in red, and listed on the Gaps page.</p></section>
<section id="about-first-cut"><h2><span class="none">first cut</span></h2>
<p>A feature that owns a whole package or tree and says <code>first_cut = true</code>. It has no spec by design: its
parts get specs as they are split out into features of their own
(<a href="https://github.com/jan-ru/control-tower/blob/main/docs/adr/0024-first-cut-features.md" target="_blank"
rel="noopener">ADR-0024</a>). Not a gap, so not red.</p></section>
<section id="about-untested"><h2><span class="gap">untested</span></h2>
<p>A statement that cites no test: a promise nothing checks. Shown in red, and listed on the Gaps page.
"<em>n</em>/<em>m</em> statements tested" means <em>n</em> of the <em>m</em> statements each cite a test that would
fail if the statement stopped being true.</p></section>
<section id="about-uncited"><h2>Uncited test</h2>
<p>A test that no statement cites: it proves something no spec states. Counted per repository, not marked red; a
test can be worth keeping without a statement.</p></section>
<section id="about-loop"><h2>The quality loop</h2>
<p>These pages are one part of a loop with three circuits, which differ in how fast they turn and in what they
change (<a href="https://github.com/jan-ru/control-tower/blob/main/docs/adr/0028-the-quality-loop.md" target="_blank"
rel="noopener">ADR-0028</a>):</p>
<ol><li><strong>The gate</strong>, on every pull request: the tests and the feature check must pass, and each
repository's ruleset makes them required. It <em>prevents</em> new gaps.</li>
<li><strong>The measurement</strong>, daily: each repository publishes <code>metrics.json</code>, control-tower
collects them into one index, and these pages show the gaps and what changed. A gap picked here is fixed in a pull
request, through the gate again. It <em>corrects</em> existing gaps.</li>
<li><strong>The rules</strong>, when a measurement is wrong or the gate too weak: an ADR or a ruleset changes what
counts (a first cut is not a gap; a cited test must run in CI). It <em>changes what quality means</em>.</li></ol>
<pre>   ┌───────────── RULES: ADRs · features.toml format · rulesets ◀────────────┐
   │                                                                         │
   ▼                                                                    (3) change
┌─────────────┐  PR   ┌─────────────┐ merge ┌─────────────┐ daily ┌─────────────┐  a rule
│ CHANGE      │──────▶│ GATE (CI)   │──────▶│ PUBLISH     │──────▶│ MEASURE     │    │
│ code, specs │       │ tests, spec │       │ metrics.json│       │ control-    │    │
│ tests       │       │ citations,  │       │ per repo    │       │ tower index │    │
└─────────────┘       │ required    │       └─────────────┘       └──────┬──────┘    │
   ▲     ▲            │ checks      │                                    │           │
   │     │            └──────┬──────┘                                    ▼           │
   │     └── (1) red: fix ───┘                                    ┌─────────────┐    │
   │                                                              │ SEE         │    │
   └─────────────── (2) pick the next gap ◀───────────────────────│ browser, ct │────┘
                                                                  │ gaps, trend │
                                                                  └─────────────┘</pre></section>`;

  // --- routes ------------------------------------------------------------------------------------------------------

  /**
   * A location hash as a route: `#/show/<ref>`, `#/features/<repo>`, `#/gaps/<repo>`, `#/adrs/<repo>`, `#/find/<text>`,
   * `#/changes/<repo>`, `#/about/<topic>`, or the repositories (`#/` or nothing). Query parameters after `?` are the CLI's flags.
   */
  const parseRoute = (hash) => {
    const [path, query = ""] = hash.replace(/^#\/?/, "").split("?", 2);
    const slash = path.indexOf("/");
    const command = slash < 0 ? path : path.slice(0, slash);
    const arg = slash < 0 ? "" : decodeURIComponent(path.slice(slash + 1));
    return { command: command || "repos", arg, params: new URLSearchParams(query) };
  };

  /** The hash of a route; `arg` is encoded whole, so a reference's `#` and `/` survive. */
  const href = (command, arg = "", params = {}) => {
    const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null)
      .map(([k, v]) => [k, String(v)])).toString();
    return `#/${command}${arg ? "/" + encodeURIComponent(arg) : ""}${query ? "?" + query : ""}`;
  };

  const link = (command, arg, label, params = {}) => `<a href="${escape(href(command, arg, params))}">${escape(label)}</a>`;
  const show = (ref, label = ref, params = {}) => link("show", ref, label, params);

  /** The view a route asks for; throws ct.NotFound. */
  const viewFor = (index, route) => {
    const { command, arg, params } = route;
    const limit = params.has("limit") ? Number(params.get("limit")) : ct.DEFAULT_LIMIT;
    switch (command) {
      case "show":
        return ct.showView(index, ct.resolve(index, arg), { specs: true, withTests: true, modules: true,
          uncited: params.get("uncited") === "1", limit });
      case "features":
        return ct.featuresView(index, arg || null, { withoutSpec: params.get("spec") === "without",
          withSpec: params.get("spec") === "with" });
      case "gaps":
        return ct.gapsView(index, arg || null);
      case "adrs":
        return ct.adrsView(index, arg || null, { status: params.get("status") || null,
          unnamed: params.get("unnamed") === "1" });
      case "find":
        return ct.findView(index, arg, params.get("repo") || null, { limit });
      default:
        return ct.reposView(index);
    }
  };

  // --- pieces ------------------------------------------------------------------------------------------------------

  const github = (index, repo, path, line) => {
    const entry = index.repos[repo] ?? {};
    const at = entry.commit ?? entry.branch ?? "HEAD";
    const url = `https://github.com/${repo}/blob/${at}/${path.split("::")[0]}${line ? `#L${line}` : ""}`;
    // GitHub answers 404, not "sign in", for a private repository to anyone not signed in with access.
    const label = entry.private === true
      ? `title="A private repository: GitHub shows 404 unless you are signed in with access">GitHub (private)`
      : `>GitHub`;
    return `<a class="gh" href="${escape(url)}" target="_blank" rel="noopener" ${label}</a>`;
  };

  const metricsLine = (m) => !m || !Object.keys(m).length ? "no metrics" :
    `${m.features ?? 0} features (<span class="${m.features_without_spec ? "gap" : ""}">${m.features_without_spec ?? 0}` +
    ` without spec</span>), ${m.statements_citing_tests ?? 0}/${m.statements ?? 0} statements tested, ` +
    `${m.tests_cited ?? 0}/${m.tests ?? 0} tests cited` +
    (m.adrs === undefined ? "" : `, ${escape(m.adrs)} decisions (${escape(m.adrs_unnamed ?? 0)} named by no feature)`) +
    (m.loc === undefined ? "" : `, ${escape(m.loc)} lines of code`);

  /** A feature's spec, else "no spec" in red; a first cut has none by design and is not a gap (ADR-0024). */
  const specCell = (repo, f) => f.spec ? show(`${repo}/${f.spec}`, f.spec)
    : f.first_cut ? explained("first-cut", '<span class="none">first cut</span>')
    : explained("no-spec", '<span class="gap">no spec</span>');

  const featureTable = (rows, repoOf) => !rows.length ? "<p class=\"none\">(none)</p>" :
    `<table><tr><th>Feature</th><th>Name</th><th>Home</th><th>Spec</th></tr>${rows.map((f) => {
      const repo = repoOf(f);
      return `<tr class="${f.spec || f.first_cut ? "" : "missing"}"><td>${show(`${repo}#${f.id}`, `${short(repo)}#${f.id}`)}</td>` +
        `<td>${escape(f.name)}</td><td>${escape(f.home.kind)} ${escape(f.home.path)}</td>` +
        `<td>${specCell(repo, f)}</td></tr>`;
    }).join("")}</table>`;

  const statementItem = (index, repo, spec, st) => {
    const tests = st.tests.length ? `<ul class="cites">${st.tests.map((t) =>
      `<li>${show(`${repo}/${ct.normalize(t)}`, t)}</li>`).join("")}</ul>` :
      explained("untested", '<span class="gap">untested</span>');
    return `<li class="${st.tests.length ? "" : "missing"}"><span class="line">:${escape(st.line)}</span> ` +
      `${escape(ct.statementText(st))} ${github(index, repo, spec, st.line)}${tests}</li>`;
  };

  const specBlock = (index, repo, spec) =>
    `<section class="spec"><h3>${show(`${repo}/${spec.path}`, spec.path)} ${github(index, repo, spec.path)}</h3>` +
    `<p>features: ${spec.features.map((f) => show(`${repo}#${f}`, f)).join(", ")}</p>` +
    `<ol class="statements">${spec.statements.map((st) => statementItem(index, repo, spec.path, st)).join("")}</ol>` +
    `</section>`;

  /** A decision record: a link to its page, its status, and its file on GitHub at the indexed commit (ADR-0022). */
  const adrItem = (index, repo, a) => a.title === null && a.status === null
    ? `<li>${escape(a.path)} <span class="none">(not in the index)</span></li>`  // a feature names it; no page to show
    : `<li>${show(`${repo}/${a.path}`, a.title || a.path)} ` +
      `<span class="line">${escape(a.status || "no status")}</span> ${github(index, repo, a.path)}</li>`;

  /** A feature's records; null when the index has not read them, which is not the same as none. */
  const adrList = (index, repo, records) => records === null || records === undefined
    ? '<p class="none">decisions not read</p>'
    : !records.length ? '<p class="none">(none)</p>'
      : `<ul class="list">${records.map((a) => adrItem(index, repo, a)).join("")}</ul>`;

  const testItem = (repo, t, prefix = "") =>
    `<li class="${t.cited ? "" : "missing"}"><span class="mark">${t.cited ? "cited" : "uncited"}</span> ` +
    `${show(`${repo}/${t.id}`, prefix + t.id)}</li>`;

  /** A paged list, with links to show all of it and, for tests, to switch between all and uncited. */
  const paged = (title, list, item, route, { toggle = false } = {}) => {
    if (!list) return "";
    const more = list.total - list.items.length;
    const params = Object.fromEntries(route.params);
    const all = more ? ` · ${link(route.command, route.arg, `show all ${list.total}`, { ...params, limit: 0 })}` : "";
    const uncited = route.params.get("uncited") === "1";
    const flip = toggle ? ` · ${link(route.command, route.arg, uncited ? "all tests" : "only uncited",
      { ...params, uncited: uncited ? undefined : 1 })}` : "";
    return `<section><h2>${escape(title)} (${list.total})</h2><p class="nav">${list.items.length} shown${all}${flip}</p>` +
      `<ul class="list">${list.items.map(item).join("")}</ul></section>`;
  };

  const breadcrumbs = (repo, path) => {
    const parts = path ? path.split("/") : [];
    const crumbs = [show(repo, short(repo))];
    parts.forEach((part, i) => crumbs.push(i === parts.length - 1 ? escape(part)
      : show(`${repo}/${parts.slice(0, i + 1).join("/")}`, part)));
    return crumbs.join(" / ");
  };

  // --- pages -------------------------------------------------------------------------------------------------------

  const reposPage = (view) =>
    `<h1>Repositories</h1><p>Index generated ${escape(view.generated_at)}: ${metricsLine(view.metrics)}</p>` +
    `<p id="since-visit" class="nav"></p>` +   // app.js fills it once the earlier index is in (ADR-0023 point 4)
    `<table><tr><th>Repository</th><th>Commit</th><th>Read</th><th>Features</th><th>Statements tested</th>` +
    `<th>Tests cited</th><th>Decisions</th><th></th></tr>${view.repos.map((r) => {
      const m = r.metrics ?? {};
      const decisions = m.adrs === undefined ? '<span class="none">not read</span>'
        : link("adrs", r.repo, `${m.adrs} (${m.adrs_unnamed ?? 0} named by no feature)`);
      const state = r.error ? `<td colspan="4" class="gap">error: ${escape(r.error)}</td>` :
        `<td>${m.features ?? 0} <span class="${m.features_without_spec ? "gap" : ""}">(${m.features_without_spec ?? 0}` +
        ` without spec)</span></td><td class="${m.statements_untested ? "gap" : ""}">` +
        `${m.statements_citing_tests ?? 0}/${m.statements ?? 0}</td><td>${m.tests_cited ?? 0}/${m.tests ?? 0}</td>` +
        `<td>${decisions}</td>`;
      return `<tr><td>${show(r.repo, short(r.repo))}${r.registry === false ? ' <span class="gap">no features.toml</span>' : ""}</td>` +
        `<td><code>${escape((r.commit ?? "").slice(0, 7))}</code></td><td>${escape(r.checked_at ?? "never")}</td>` +
        `${state}<td>${link("features", r.repo, "features")} · ${link("gaps", r.repo, "gaps")}</td></tr>`;
    }).join("")}</table>`;

  const unitPage = (index, view, route) => {
    const { kind, repo } = view;
    const title = kind === "feature" ? `${breadcrumbs(repo, "")}#${escape(view.id)}` : breadcrumbs(repo, view.path);
    const facts = [];
    if (kind === "repo") {
      facts.push(`${escape(view.branch)} @ <code>${escape((view.commit ?? "").slice(0, 7))}</code>, read ` +
        `${escape(view.checked_at)}`, metricsLine(view.metrics));
      if (view.error) facts.push(`<span class="gap">error: ${escape(view.error)}</span>`);
      facts.push(...(view.workspaces ?? []).map((w) =>
        `workspace ${escape(w.kind)} (${escape(w.manifest)}): ${w.members.length} members`));
      facts.push(...(view.check_errors ?? []).map((e) => `<span class="gap">check error: ${escape(e)}</span>`));
    }
    if (kind === "package") facts.push(`package ${escape(view.name)}, ${escape(view.manifest)}, workspace ${escape(view.workspace)}`);
    if (kind === "module") facts.push(`package ${view.package ? show(`${repo}/${view.package}`, view.package) : "(none)"} ` +
      github(index, repo, view.path));
    if (kind === "feature") facts.push(`${escape(view.name)}`, `spec ${specCell(repo, view)}`,
      `home ${escape(view.home.kind)} ${view.home.kind === "repo" ? show(repo, ".") : show(`${repo}/${view.home.path}`, view.home.path)}`,
      `${escape(view.files)} files`);
    if (view.counts) facts.push(Object.entries(view.counts).map(([k, v]) => `${v} ${k.replace("_", " ")}`).join(", "));
    const packages = kind === "repo" && view.packages.length ? `<section><h2>Packages (${view.packages.length})</h2>` +
      `<ul class="list">${view.packages.map((p) => `<li>${show(`${repo}/${p.path}`, p.path)} (${escape(p.name)})</li>`)
        .join("")}</ul></section>` : "";
    const features = kind === "feature" ? "" : `<section><h2>Features</h2>${featureTable(view.features, () => repo)}</section>` +
      (view.also_owned_by?.length ? `<section><h2>Also owned by (features homed higher up)</h2>` +
        `${featureTable(view.also_owned_by, () => repo)}</section>` : "");
    const specs = view.specs?.length ? `<section><h2>Specs</h2>${view.specs.map((s) => specBlock(index, repo, s)).join("")}` +
      `</section>` : "";
    const decisions = kind === "feature" ? `<section><h2>Decisions</h2>${adrList(index, repo, view.adrs)}</section>` : "";
    return `<h1>${escape(kind)} ${title}</h1><ul class="facts">${facts.map((f) => `<li>${f}</li>`).join("")}</ul>` +
      packages + features + decisions + specs +
      paged("Tests", view.tests, (t) => testItem(repo, t), route, { toggle: true }) +
      paged("Modules", view.modules, (m) => `<li>${show(`${repo}/${m.path}`, m.path)}</li>`, route);
  };

  const testPage = (index, view) =>
    `<h1>test ${breadcrumbs(view.repo, view.id.split("::")[0])}</h1><p><code>${escape(view.id)}</code> ` +
    `${github(index, view.repo, view.id)}</p><p class="${view.cited ? "" : "gap"}">${view.cited ? "cited by:" :
      "no spec cites this test"}</p><ul class="list">${view.cited_by.map((c) =>
      `<li>${show(`${view.repo}/${c.spec}`, `${c.spec}:${c.line}`)} ${escape(ct.statementText({ ...c, tests: [view.id] }))}` +
      `</li>`).join("")}</ul>`;

  const specPage = (index, view) => `<h1>spec ${breadcrumbs(view.repo, view.path)}</h1>` +
    specBlock(index, view.repo, view);

  const testsPage = (view, route) => `<h1>tests under ${breadcrumbs(view.repo, view.path.split("::")[0])}</h1>` +
    `<p><code>${escape(view.path)}</code></p>` + paged("Tests", view.tests, (t) => testItem(view.repo, t), route, { toggle: true });

  const featuresPage = (view, route) => {
    const repo = route.arg;
    const filter = (spec, label) => link("features", repo, label, spec ? { spec } : {});
    return `<h1>Features${repo ? ` in ${show(repo, short(repo))}` : ""}</h1>` +
      `<p class="nav">${filter(null, "all")} · ${filter("with", "with a spec")} · ${filter("without", "without a spec")}` +
      ` (${view.features.length})</p>${featureTable(view.features, (f) => f.repo)}`;
  };

  const untestedItem = (index, s) => `<li>${show(`${s.repo}/${s.spec}`, `${short(s.repo)}/${s.spec}:${s.line}`)} ` +
    `${escape(ct.statementText(s))} ${github(index, s.repo, s.spec, s.line)}</li>`;

  const gapsPage = (index, view, route) => {
    const repo = route.arg;
    const uncited = Object.entries(view.tests_uncited);
    return `<h1>Gaps${repo ? ` in ${show(repo, short(repo))}` : ""}</h1>` +
      `<section><h2>Features without a spec (${view.features_without_spec.length})</h2>` +
      `${featureTable(view.features_without_spec, (f) => f.repo)}</section>` +
      `<section><h2>Statements without a test (${view.statements_untested.length})</h2><ul class="list">` +
      `${view.statements_untested.map((s) => untestedItem(index, s)).join("")}</ul></section>` +
      `<section><h2>Tests no spec cites</h2><table><tr><th>Repository</th><th>Uncited</th></tr>${uncited.map(([r, n]) =>
        `<tr><td>${show(r, short(r), { uncited: 1 })}</td><td>${escape(n)}</td></tr>`).join("")}</table></section>` +
      (view.repos_without_registry.length ? `<section><h2>No features.toml</h2><ul class="list">` +
        `${view.repos_without_registry.map((r) => `<li>${show(r, short(r))}</li>`).join("")}</ul></section>` : "") +
      (Object.keys(view.check_errors).length ? `<section><h2>Check errors</h2>${Object.entries(view.check_errors)
        .map(([r, errors]) => `<h3>${show(r, short(r))}</h3><ul class="list">${errors.map((e) =>
          `<li class="gap">${escape(e)}</li>`).join("")}</ul>`).join("")}</section>` : "");
  };

  /** The decisions page's sort keys. An empty value sorts last in either direction; ties keep the index's order. */
  const ADR_SORTS = { record: (a) => `${a.repo}/${a.path}`, status: (a) => a.status || "", date: (a) => a.date || "",
    features: (a) => a.features.join(", ") };
  const compare = (x, y) => (x < y ? -1 : x > y ? 1 : 0);

  const sortAdrs = (rows, key, desc) => {
    if (!ADR_SORTS[key]) return rows;
    const value = ADR_SORTS[key];
    return [...rows].sort((x, y) => {
      const a = value(x), b = value(y);
      if (!a !== !b) return a ? -1 : 1;
      return compare(a, b) * (desc ? -1 : 1);
    });
  };

  /**
   * A repository's decision records, or every repository's, with their status and the features naming each. The
   * columns sort (`?sort=record|status|date|features`, `&desc=1`): an order of the page, not one of `ct`'s flags.
   */
  const adrsPage = (index, view, route) => {
    const repo = route.arg;
    const params = route.params;
    const state = { unnamed: params.get("unnamed") === "1" ? 1 : undefined, status: params.get("status") || undefined,
      sort: ADR_SORTS[params.get("sort")] ? params.get("sort") : undefined,
      desc: params.get("desc") === "1" ? 1 : undefined };
    const to = (changes, label) => link("adrs", repo, label, { ...state, ...changes });
    const features = (a) => a.features.length ? a.features.map((f) => show(`${a.repo}#${f}`, f)).join(", ")
      : '<span class="none">no feature</span>';
    const counts = {};
    for (const a of ct.adrsView(index, repo || null, { unnamed: state.unnamed === 1 }).adrs) {
      const word = (a.status || "").split(/\s/)[0];
      if (word) counts[word] = (counts[word] ?? 0) + 1;
    }
    const statuses = Object.keys(counts).sort().map((word) => {
      const label = `${word} (${counts[word]})`;
      return state.status?.toLowerCase() === word.toLowerCase() ? `<b>${escape(label)}</b>`
        : to({ status: word.toLowerCase() }, label);
    });
    const head = (key, label) => {
      const on = state.sort === key;
      return `<th>${to({ sort: key, desc: on && !state.desc ? 1 : undefined },
        `${label}${on ? (state.desc ? " ▼" : " ▲") : ""}`)}</th>`;
    };
    const rows = sortAdrs(view.adrs, state.sort, state.desc === 1);
    return `<h1>Decisions${repo ? ` in ${show(repo, short(repo))}` : ""} (${view.adrs.length})</h1>` +
      `<p class="nav">${to({ unnamed: undefined }, "all")} · ${to({ unnamed: 1 }, "named by no feature")}</p>` +
      `<p class="nav">${[to({ status: undefined }, "any status"), ...statuses].join(" · ")}</p>` +
      (!rows.length ? '<p class="none">(none)</p>' :
        `<table><tr>${head("record", "Record")}${head("status", "Status")}${head("date", "Date")}` +
        `${head("features", "Features")}</tr>${rows.map((a) =>
          `<tr><td>${show(`${a.repo}/${a.path}`, `${short(a.repo)}/${a.path}`)} ${github(index, a.repo, a.path)}` +
          `<br>${escape(a.title)}</td><td>${escape(a.status || "no status")}</td><td class="nowrap">${escape(a.date)}</td>` +
          `<td>${features(a)}</td></tr>`).join("")}</table>`) +
      (view.repos_not_read.length ? `<p class="none">not read: ${view.repos_not_read.map((r) => show(r, short(r)))
        .join(", ")}</p>` : "");
  };

  /** One decision record: its status, its file on GitHub, the records it supersedes or that replaced it, its features. */
  const adrPage = (index, view) => {
    const { repo } = view;
    const records = (paths) => paths.map((p) => show(`${repo}/${p}`, p)).join(", ");
    const facts = [escape(view.title || "(no title)"), `status ${escape(view.status || "none")}`,
      `date ${escape(view.date || "none")}`, github(index, repo, view.path)];
    if (view.supersedes.length) facts.push(`supersedes ${records(view.supersedes)}`);
    if (view.superseded_by.length) facts.push(`superseded by ${records(view.superseded_by)}`);
    return `<h1>decision ${breadcrumbs(repo, view.path)}</h1>` +
      `<ul class="facts">${facts.map((f) => `<li>${f}</li>`).join("")}</ul>` +
      `<section><h2>Features naming it</h2>${featureTable(view.features, () => repo)}</section>`;
  };

  const findPage = (index, view, route) => `<h1>Find “${escape(view.text)}”</h1>` +
    paged("Features", view.features, (f) => `<li>${show(`${f.repo}#${f.id}`, `${short(f.repo)}#${f.id}`)} ` +
      `${escape(f.name)} ${f.spec ? "" : specCell(f.repo, f)}</li>`, route) +
    paged("Statements", view.statements, (s) => untestedItem(index, s), route) +
    paged("Modules", view.modules, (m) => `<li>${show(`${m.repo}/${m.path}`, `${short(m.repo)}/${m.path}`)}</li>`, route) +
    paged("Tests", view.tests, (t) => testItem(t.repo, t, `${short(t.repo)}/`), route);

  const notFoundPage = (index, error, route) => `<h1>Nothing found</h1><p class="gap">${escape(error.message)}</p>` +
    (error.candidates.length ? `<p>Did you mean:</p><ul class="list">${error.candidates.map((c) =>
      `<li>${route.command === "show" ? show(nearRef(index, route.arg, c), c) : escape(c)}</li>`).join("")}</ul>` : "");

  /** A near match as a reference: a repository by its name, anything else after its repository. */
  const nearRef = (index, ref, candidate) => {
    if (candidate in index.repos) return candidate;
    const [repo, sep] = ct.split(index, ref);
    return `${repo}${sep === "#" ? "#" : "/"}${candidate}`;
  };

  // --- changes between two indexes (ADR-0023) ----------------------------------------------------------------------

  const REASONS = { since: "the version asked for", "last-seen": "the version you last saw",
    search: "the newest earlier version that differs",
    "search-none": `the oldest of the last ${ctHistory.SEARCH_LIMIT} earlier versions; none of them differs` };

  /** Why the earlier version was chosen; a search that tried fewer versions than its limit says how many it tried. */
  const reasonText = ({ reason, tried = ctHistory.SEARCH_LIMIT }) => {
    if (reason !== "search-none") return REASONS[reason] ?? reason;
    return tried === 1 ? "the only earlier version, which does not differ"
      : `the oldest of the last ${tried} earlier versions; none of them differs`;
  };

  const code7 = (sha) => `<code>${escape((sha ?? "none").slice(0, 7))}</code>`;

  /** A version of the index: its commit, linked on GitHub, and when it was generated; the shown one may have none. */
  const versionLabel = (sha, generatedAt) => (sha ? `version ${code7(sha)} <a class="gh" ` +
    `href="${escape(ctHistory.commitUrl(sha))}" target="_blank" rel="noopener">GitHub</a>` : "the index shown") +
    `, generated ${escape(generatedAt)}`;

  const metricItems = (metrics) => Object.entries(metrics).map(([k, [o, n]]) =>
    `${escape(k)}: ${escape(JSON.stringify(o))} → ${escape(JSON.stringify(n))}`);

  /**
   * A repository's changes as list items. What the shown index has links to its page; what only the earlier one had
   * is plain text with a link to its file on GitHub at the earlier index's commit.
   */
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

  /** The spec paths a repository has in an index. */
  const specPaths = (index, repo) => new Set((index.repos[repo]?.specs ?? []).map((spec) => spec.path));

  /**
   * Statements as list items, those of a spec the other index lacks folded under one line per spec: a new spec's
   * hundred statements are one line to open, not a hundred to scroll (ADR-0023). A spec on both sides stays listed.
   */
  const folded = (statements, otherSide, item, summary) => {
    const lone = new Map();
    const kept = [];
    for (const x of statements) {
      if (otherSide.has(x.spec)) kept.push(item(x));
      else lone.set(x.spec, [...(lone.get(x.spec) ?? []), x]);
    }
    return [...[...lone].map(([path, xs]) => `<details><summary>${summary(path, xs.length)}</summary>` +
      `${list(xs.map(item))}</details>`), ...kept];
  };

  /** One repository's changes counted by kind, kinds with none left out; a repository added or removed has none. */
  const changeCounts = (r) => {
    const kinds = [
      ["features", r.features, [["added", "added"], ["removed", "removed"], ["spec_gained", "gained a spec"],
        ["spec_lost", "lost a spec"]]],
      ["statements", r.statements, [["added", "added"], ["removed", "removed"], ["now_tested", "now tested"],
        ["now_untested", "now untested"]]],
      ["decisions", r.adrs, [["added", "added"], ["removed", "removed"], ["status", "changed status"]]],
      ["metrics", { changed: Object.keys(r.metrics) }, [["changed", "changed"]]]];
    const parts = kinds.map(([name, part, labels]) => [name, part ? labels.filter(([key]) => part[key].length)
      .map(([key, label]) => `${part[key].length} ${label}`) : []])
      .filter(([, counts]) => counts.length).map(([name, counts]) => `${name}: ${counts.join(", ")}`);
    return parts.length ? `<p class="nav">${escape(parts.join(" · "))}</p>` : "";
  };

  const changeItems = (older, newer, r) => {
    const { repo, features: f, statements: s, adrs: a } = r;
    const said = (x) => escape(ct.statementText(x));
    const at = (x) => show(`${repo}/${x.spec}`, `${x.spec}:${x.line}`);
    const feature = (x) => show(`${repo}#${x.id}`, x.id);
    const record = (x) => show(`${repo}/${x.path}`, x.title || x.path);
    const items = r.commit ? [`commit ${code7(r.commit[0])} → ${code7(r.commit[1])}`] : [];
    if (f) {
      items.push(...f.added.map((x) => `added feature ${feature(x)} ${escape(x.name)}`),
        ...f.removed.map((x) => `removed feature ${escape(x.id)} ${escape(x.name)}`),
        ...f.spec_gained.map((x) => `${feature(x)} gained its spec ${show(`${repo}/${x.spec}`, x.spec)}`),
        ...f.spec_lost.map((x) => `${feature(x)} <span class="gap">lost its spec</span> ${escape(x.spec)} ` +
          github(older, repo, x.spec)));
    }
    if (s) {
      const added = (x) => `added statement ${at(x)} ${said(x)} ${github(newer, repo, x.spec, x.line)}`;
      const removed = (x) => `removed statement ${escape(`${x.spec}:${x.line}`)} ${said(x)} ` +
        github(older, repo, x.spec, x.line);
      items.push(...folded(s.added, specPaths(older, repo), added, (path, n) =>
          `new spec ${show(`${repo}/${path}`, path)}: ${plural(n, "statement")} added`),
        ...folded(s.removed, specPaths(newer, repo), removed, (path, n) =>
          `removed spec ${escape(path)}: ${plural(n, "statement")} removed`),
        ...s.now_tested.map((x) => `now tested ${at(x)} ${said(x)}`),
        ...s.now_untested.map((x) => `<span class="gap">now untested</span> ${at(x)} ${said(x)}`));
    }
    if (a) {
      items.push(...a.added.map((x) => `added decision ${record(x)} <span class="line">` +
          `${escape(x.status || "no status")}</span>`),
        ...a.removed.map((x) => `removed decision ${escape(x.title || x.path)} ${github(older, repo, x.path)}`),
        ...a.status.map((x) => `decision ${record(x)}: ${escape(x.old || "no status")} → ` +
          `${escape(x.new || "no status")}`));
    }
    items.push(...metricItems(r.metrics));
    const unread = [["features", f], ["statements", s], ["decisions", a]].filter(([, part]) => !part).map(([n]) => n);
    if (r.status === "changed" && unread.length) {
      items.push(`<span class="none">not compared, not read in one of the two: ${unread.join(", ")}</span>`);
    }
    return items;
  };

  const list = (items) => `<ul class="list">${items.map((i) => `<li>${i}</li>`).join("")}</ul>`;

  /**
   * What changed from an earlier index to the one shown (ADR-0023): both versions named and linked, then each
   * repository with a change, then the index's own metrics. `meta` is `{base: {sha, reason}, current}` from app.js.
   */
  const changesPage = (older, newer, route, meta) => {
    let view;
    try {
      view = ct.changesView(older, newer, route.arg || null);
    } catch (error) {
      if (error instanceof ct.NotFound) return notFoundPage(newer, error, route);
      throw error;
    }
    const sections = view.repos.map((r) => `<section><h2>${r.status === "removed" ? escape(r.repo) : show(r.repo)} ` +
      `<span class="line">${escape(r.status)}</span></h2>${changeCounts(r)}` +
      `${list(changeItems(older, newer, r))}</section>`);
    const metrics = metricItems(view.metrics);
    const reason = reasonText(meta.base);
    return `<h1>Changes${route.arg ? ` in ${escape(route.arg)}` : ""}</h1>` +
      `<p>From ${versionLabel(meta.base.sha, view.old.generated_at)} (${escape(reason)}) to ` +
      `${versionLabel(meta.current, view.new.generated_at)}: ${view.count} change${view.count === 1 ? "" : "s"}.</p>` +
      (sections.length || metrics.length ? "" : '<p class="none">Nothing changed.</p>') + sections.join("") +
      (metrics.length ? `<section><h2>The index's metrics</h2>${list(metrics)}</section>` : "");
  };

  /** The changes page while the earlier index loads, or when it cannot be found or read. */
  const changesNote = (text, cls = "none") => `<h1>Changes</h1><p class="${escape(cls)}">${escape(text)}</p>`;

  /**
   * The repositories page's line: how much changed since the version this browser last showed (ADR-0023 point 4).
   * `metrics` counts the index's own metrics that changed, which `count` leaves out: when only they moved, the line
   * says so, as the changes page does; when nothing moved, there is no line.
   */
  const sinceVisit = (count, sha, metrics = 0) => {
    if (!count && !metrics) return "";
    const text = count ? `${count} change${count === 1 ? "" : "s"}` : "the index's metrics changed";
    return link("changes", "", `${text} since your last visit`, { since: sha });
  };

  /** The HTML of a route over an index. */
  const page = (index, route) => {
    if (route.command === "about") return aboutPage();
    if (route.command === "changes") return changesNote("Loading the earlier version of the index …");
    let view;
    try {
      view = viewFor(index, route);
    } catch (error) {
      if (error instanceof ct.NotFound) return notFoundPage(index, error, route);
      throw error;
    }
    switch (view.kind) {
      case "repos": return reposPage(view);
      case "features": return featuresPage(view, route);
      case "gaps": return gapsPage(index, view, route);
      case "adrs": return adrsPage(index, view, route);
      case "adr": return adrPage(index, view);
      case "find": return findPage(index, view, route);
      case "test": return testPage(index, view);
      case "tests": return testsPage(view, route);
      case "spec": return specPage(index, view);
      default: return unitPage(index, view, route);
    }
  };

  globalThis.ctRender = { escape, parseRoute, href, viewFor, page, changesPage, changesNote, sinceVisit };
})();
