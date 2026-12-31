// The one way to make HTML: whatever is put into the template is escaped, except what the template itself made.

export type Content = string | number | Html | undefined | ReadonlyArray<Content>

/** Text that is HTML already. Only `html` and the style, which is a constant, make one. */
export class Html {
  /** Sets the type apart from any other object with a `text`, such as a flag. */
  declare private readonly made: true
  readonly text: string

  constructor(text: string) {
    this.text = text
  }
}

const ENTITIES: Readonly<Record<string, string>> = {
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}

const rendered = (content: Content): string => {
  if (content === undefined) return ""
  if (content instanceof Html) return content.text
  if (Array.isArray(content)) return content.map(rendered).join("")
  return String(content).replace(/[&<>"']/g, (mark) => ENTITIES[mark]!)
}

/** The values are escaped for text and for an attribute in quotes; `undefined` gives nothing. */
export const html = (strings: TemplateStringsArray, ...values: ReadonlyArray<Content>): Html =>
  new Html(strings.map((text, index) => index === 0 ? text : rendered(values[index - 1]) + text).join(""))
