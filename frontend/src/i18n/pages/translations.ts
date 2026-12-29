// Translations of page texts: language -> area -> key. Empty: nobody has translated them yet. Never fill this by machine for
// medical text; an approved entry names a person in the review records.
import type { Lang } from "@/lib/i18n"
import type { State } from "@/i18n/types"

export const PAGE_TRANSLATIONS: Partial<Record<Lang, Record<string, Record<string, { text: string; state: State }>>>> = {}
