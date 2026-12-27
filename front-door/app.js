// Fills the front door's figures in, from the files the collector keeps on the history branch (ADR-0048). The links are
// in the HTML and work without this.
"use strict";
(() => {
  const { UNAVAILABLE, releasesUrl, probeUrl, figuresText, collectedText } = globalThis.frontDoor;

  const reads = new Map(); // two entries can need the same file
  const read = (url) => {
    if (!reads.has(url)) reads.set(url, load(url));
    return reads.get(url);
  };
  const load = async (url) => {
    const options = { credentials: "omit", referrerPolicy: "no-referrer", signal: AbortSignal.timeout(10_000) };
    const answer = await fetch(url, options);
    if (!answer.ok) throw new Error(`${url} answered ${answer.status}`);
    const file = await answer.json();
    collectedText([file]); // throws when the file does not say when it was collected
    return file;
  };

  /** Puts an entry's figures in its place, and gives the files they came from. */
  const fill = async (place, now) => {
    const { repo, probe } = place.dataset;
    try {
      const files = await Promise.all([
        read(releasesUrl(repo)),
        ...(probe === undefined ? [] : [read(probeUrl(repo))]),
      ]);
      place.textContent = figuresText(files[0], files[1], now);
      return files;
    } catch (error) {
      console.warn(`${repo}: ${error.message}`);
      place.textContent = UNAVAILABLE;
      return [];
    }
  };

  const main = async () => {
    const places = [...document.querySelectorAll("[data-repo]")];
    const files = await Promise.all(places.map((place) => fill(place, Date.now())));
    document.getElementById("collected").textContent = collectedText(files.flat());
  };
  globalThis.frontDoorReady = main();
})();
