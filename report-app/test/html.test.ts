import { describe, expect, it } from "vitest"

import { type Content, Html, html } from "../src/html.ts"

describe("the function that makes HTML", () => {
  it("escapes the five marks in text and in attributes", () => {
    const value = `& < > " '`
    const escaped = "&amp; &lt; &gt; &quot; &#39;"
    expect(html`<p title="${value}">${value}</p>`.text).toBe(`<p title="${escaped}">${escaped}</p>`)
  })

  it("joins a list without commas, also a list in a list", () => {
    expect(html`<ul>${["a", "<", [1, html`<li>`]]}</ul>`.text).toBe("<ul>a&lt;1<li></ul>")
  })

  it("does not escape its own HTML twice", () => {
    expect(html`<p>${html`<b>${"&"}</b>`}</p>`.text).toBe("<p><b>&amp;</b></p>")
  })

  it("shows 0 and an empty text, and nothing for undefined", () => {
    expect(html`[${0}][${""}][${undefined}]`.text).toBe("[0][][]")
  })

  it("trusts only what it made, not an object that looks like it", () => {
    const flag = { text: "<script>" }
    // @ts-expect-error: a flag also has a `text`, and is no HTML
    const content: Content = flag
    expect(html`${content}`.text).not.toContain("<script>")
    expect(html`${new Html("<b>")}`.text).toBe("<b>")
  })
})
