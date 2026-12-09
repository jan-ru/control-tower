// @ts-check
/**
 * Which earlier version of the index `#/changes` compares with (docs/adr/0023-changes-between-two-indexes.md).
 *
 * Pure: GitHub's list of the commits that changed index.json on the history branch in, a version out. app.js does the
 * fetching and remembers the version last shown. A classic script; sets `globalThis.ctHistory`.
 */
(() => {
  const REPO = "jan-ru/control-tower";
  /** The most commits one request lists; a list this long may not reach back to the version looked for. */
  const PER_PAGE = 100;
  /** The commits that changed index.json on `history`, newest first. GitHub answers 60 an hour without a token. */
  const COMMITS_URL = `https://api.github.com/repos/${REPO}/commits?sha=history&path=index.json&per_page=${PER_PAGE}`;
  /** How many earlier versions the page downloads, newest first, looking for one that differs (each is over 2 MB). */
  const SEARCH_LIMIT = 3;

  const DATE = /^\d{4}-\d{2}-\d{2}$/;
  const SHA = /^[0-9a-f]{4,40}$/i;
  const FULL_SHA = /^[0-9a-f]{40}$/i;

  const NOT_HISTORY = "This index was not read from the history branch, so it has no earlier version here: "
    + "name one as #/changes?since=<commit or date>.";
  const NO_LIST = "GitHub's API did not list the earlier versions of the index (it answers 60 requests an hour "
    + "without a token). Try again later, or name one as #/changes?since=<full commit>.";
  const NO_EARLIER = "There is no earlier version of the index to compare with.";

  /** The index as committed at `sha`; a commit's file never changes, so app.js fetches it with the default cache. */
  const indexAt = (sha) => `https://raw.githubusercontent.com/${REPO}/${sha}/index.json`;
  const commitUrl = (sha) => `https://github.com/${REPO}/commit/${sha}`;

  /** GitHub's commits as versions, `{sha, date}`, newest first. */
  const versions = (commits) => commits.map((c) => ({ sha: c.sha, date: c.commit.committer.date }));

  /**
   * The version holding an index generated at `generatedAt`: the oldest commit dated at or after it, since a run
   * generates the index and then commits it. null when no commit is, or when the one found is the last of a full
   * page, which may not reach back far enough.
   */
  const versionOf = (commits, generatedAt) => {
    const all = versions(commits);
    const at = all.findLastIndex((v) => v.date >= generatedAt);
    if (at < 0 || (at === all.length - 1 && all.length >= PER_PAGE)) return null;
    return all[at];
  };

  /**
   * The version to compare the shown index with (ADR-0023 point 3). `commits` is GitHub's list, or null when the API
   * did not answer. `since` (a commit, or a date: the last version on or before it) when given; else the version last
   * shown, `lastSeen` (its generated_at), when it is older than this one; else up to SEARCH_LIMIT earlier versions,
   * newest first, for app.js to try in turn. `fromHistory` is false for an index from `?index=` or a chosen file.
   */
  const chooseBase = (commits, { since = null, lastSeen = null, generatedAt = null, fromHistory = true } = {}) => {
    if (since && !DATE.test(since) && !SHA.test(since)) {
      return { error: `?since= takes a commit or a date (YYYY-MM-DD), not "${since}".` };
    }
    if (!since && !fromHistory) return { error: NOT_HISTORY };
    if (commits === null) {
      return since && FULL_SHA.test(since) ? { reason: "since", sha: since.toLowerCase(), date: null }
        : { error: NO_LIST };
    }
    const all = versions(commits);
    if (since) {
      const day = DATE.test(since);
      const found = day ? all.find((v) => v.date.slice(0, 10) <= since)
        : all.find((v) => v.sha.startsWith(since.toLowerCase()));
      return found ? { reason: "since", ...found }
        : { error: `No version of the index ${day ? "on or before" : "at commit"} ${since}.` };
    }
    if (lastSeen && generatedAt && lastSeen < generatedAt) {
      const seen = versionOf(commits, lastSeen);
      if (seen) return { reason: "last-seen", ...seen };
    }
    const earlier = all.filter((v) => generatedAt !== null && v.date < generatedAt).slice(0, SEARCH_LIMIT);
    return earlier.length ? { reason: "search", candidates: earlier } : { error: NO_EARLIER };
  };

  globalThis.ctHistory = { COMMITS_URL, PER_PAGE, SEARCH_LIMIT, indexAt, commitUrl, versionOf, chooseBase };
})();
