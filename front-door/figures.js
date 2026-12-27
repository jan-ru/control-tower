// The front door's figures as text (docs/adr/0048-one-front-door.md). No DOM and no network, so Node can test it.
// A file that is not as expected throws; app.js then says that the entry's figures are not available.
"use strict";
(() => {
  const HISTORY = "https://raw.githubusercontent.com/jan-ru/control-tower/history";
  const OUT_OF_DATE_MS = 3 * 24 * 60 * 60 * 1000;
  const UNAVAILABLE = "Figures not available";
  const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

  const time = (text) => {
    const at = typeof text === "string" ? Date.parse(text) : NaN;
    if (Number.isNaN(at)) throw new Error(`not a time: ${text}`);
    return at;
  };
  const day = (text) => DAY.format(time(text));
  const newest = (entries, key) => entries.reduce((a, b) => (time(b[key]) > time(a[key]) ? b : a));

  // An empty string has a length of 0 too, and must not read as "none".
  const list = (value) => {
    if (!Array.isArray(value)) throw new Error(`not a list: ${JSON.stringify(value)}`);
    return value;
  };

  // The collector lists a newer release that has no metrics.json apart, in `missing_metrics`.
  const releaseText = (file) => {
    const releases = [...list(file.releases), ...list(file.missing_metrics ?? [])];
    if (releases.length === 0) return "No release yet";
    const { tag, published_at: published } = newest(releases, "published_at");
    if (typeof tag !== "string" || tag === "") throw new Error("a release without a tag");
    return `Latest release ${tag}, ${day(published)}`;
  };

  // The collector runs once a day, so a result is a day's, never "now".
  const checkText = (probe, now) => {
    const runs = probe === undefined ? [] : list(probe.runs);
    if (runs.length === 0) return "Daily check: not measured";
    const { at, outcome } = newest(runs, "at");
    if (now - time(at) > OUT_OF_DATE_MS) return `Last checked on ${day(at)}, out of date`;
    if (outcome === "ok") return `Up on ${day(at)}`;
    if (outcome === "incident") return `Problem found on ${day(at)}`;
    throw new Error(`an unknown outcome: ${outcome}`);
  };

  const earliest = (files) => files.reduce((a, b) => (time(b.checked_at) < time(a.checked_at) ? b : a));

  globalThis.frontDoor = {
    UNAVAILABLE,
    releasesUrl: (repo) => `${HISTORY}/${repo}/releases.json`,
    probeUrl: (repo) => `${HISTORY}/${repo}/probe.json`,
    /** An entry's line. `probe` is undefined for an app without a daily check. */
    figuresText: (releases, probe, now) => `${releaseText(releases)} · ${checkText(probe, now)}`,
    /** The oldest collection among the files read, so no figure is older than the page says. */
    collectedText: (files) => (files.length === 0 ? "" : `Figures collected on ${day(earliest(files).checked_at)}.`),
  };
})();
