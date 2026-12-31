// The style of every page. The colours and the font are those of front-door/front-door.css.

export const STYLE = `
:root {
  --fg: #1f2328; --muted: #59636e; --line: #d1d9e0; --link: #0969da; --bg: #ffffff; --head: #f6f8fa;
  color-scheme: light dark;
}
@media (prefers-color-scheme: dark) {
  :root { --fg: #f0f6fc; --muted: #9198a1; --line: #3d444d; --link: #4493f8; --bg: #0d1117; --head: #151b23; }
}
*, *::before, *::after { box-sizing: border-box; }
body {
  margin: 0;
  font: 1rem/1.5 system-ui, sans-serif;
  color: var(--fg);
  background: var(--bg);
  overflow-wrap: anywhere;
}
main { max-width: 80rem; margin: 0 auto; padding: 2rem 1rem 3rem; }
h1 { margin: 0; font-size: 1.5rem; line-height: 1.25; }
h2 { margin: 2.5rem 0 .75rem; font-size: 1.125rem; line-height: 1.25; }
h3 { margin: 1.5rem 0 .5rem; font-size: 1rem; }
h4 { margin: 1rem 0 .5rem; font-size: .875rem; }
p { margin: 0 0 .5rem; }
td p { margin: 0; }
a { color: var(--link); text-decoration: none; text-underline-offset: .15em; }
a:hover { text-decoration: underline; }
a:focus-visible, summary:focus-visible, .scroll:focus-visible {
  outline: 2px solid var(--link); outline-offset: 2px; border-radius: 2px;
}
.muted { color: var(--muted); }
.scroll { position: relative; overflow-x: auto; margin: 0 0 .75rem; border: 1px solid var(--line); border-radius: 8px; }
table { width: 100%; border-collapse: collapse; font-size: .875rem; }
/* A long word wraps within a cell. The least widths keep a column readable; then the table scrolls, not the page. */
th, td { min-width: 7rem; padding: .5rem .75rem; text-align: left; vertical-align: top; }
.name { min-width: 10rem; }
.wide { min-width: 16rem; }
tr + tr > *, tbody > tr > * { border-top: 1px solid var(--line); }
table > tbody:first-child > tr:first-child > * { border-top: 0; }
thead th { background: var(--head); color: var(--muted); font-weight: 600; }
tbody th { font-weight: 600; }
.facts th { width: 16rem; color: var(--muted); }
/* On a narrow screen a flag is a block, so that its text is seen without scrolling. */
@media (max-width: 44rem) {
  .stacked, .stacked tbody { display: block; }
  .stacked thead {
    display: block; position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%);
  }
  .stacked tbody tr { display: grid; grid-template-columns: auto minmax(0, 1fr); gap: .25rem .75rem; padding: .75rem; }
  .stacked tbody tr + tr { border-top: 1px solid var(--line); }
  .stacked tbody th, .stacked tbody td { min-width: 0; padding: 0; border: 0; }
  .stacked .wide, .stacked .last { grid-column: 1 / -1; }
  .stacked .last { order: 1; font-size: .75rem; }
  .facts th { width: 40%; }
}
summary { cursor: pointer; margin: 0 0 .5rem; }
`

let policy: string | undefined // the finished text; a Worker may not share a promise between requests

/** The Content-Security-Policy of every answer: nothing but this style, by its hash. */
export const contentPolicy = async (): Promise<string> => {
  if (policy === undefined) {
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(STYLE)))
    policy = `default-src 'none'; style-src 'sha256-${btoa(String.fromCharCode(...hash))}'; img-src data:; ` +
      "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
  }
  return policy
}
