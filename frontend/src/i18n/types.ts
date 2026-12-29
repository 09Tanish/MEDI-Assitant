import type { core, medical, ui } from "./en"

export type Key = keyof typeof core | keyof typeof ui | keyof typeof medical
export type State = "draft" | "translated" | "approved"
export type Translations = Partial<Record<Key, { text: string; state: State }>>
export const draft = (text: string) => ({ text, state: "draft" as const })
