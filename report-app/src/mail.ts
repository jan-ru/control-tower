// Sending a short email to the owner. Only the binding is Cloudflare's; its addresses are settings, never in the code.

export interface Binding {
  send(message: { from: string; to: string; subject: string; text: string }): Promise<unknown>
}

export type Send = (subject: string, text: string) => Promise<void>

export const mailer = (binding: Binding, from: string, to: string): Send => async (subject, text) => {
  await binding.send({ from, to, subject, text })
}
