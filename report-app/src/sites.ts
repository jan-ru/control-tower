// The sites whose requests are counted by name. Bots also ask for addresses that do not exist, and for other ports.

/** The addresses under jrmuller.nl that jan-ru/infra serves. A new site is added here. */
export const SITES: ReadonlyArray<string> = [
  "jrmuller.nl", "www.jrmuller.nl", "glossary.jrmuller.nl", "report.jrmuller.nl", "intake.jrmuller.nl",
  "cap-docs.jrmuller.nl", "finance-docs.jrmuller.nl", "control-docs.jrmuller.nl"
]

/** The one row for every address that is not a site. What a bot made up is neither stored nor shown. */
export const OTHER = "other addresses"

/** The site that an address, with or without a port, belongs to. */
export const siteOf = (host: string, sites: ReadonlyArray<string>): string => {
  const name = host.toLowerCase().replace(/:\d+$/, "")
  return sites.includes(name) ? name : OTHER
}
