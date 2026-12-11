// Crownlab's desktop interface uses English and a left-to-right layout.
// Keep the existing call shape while old bilingual labels are migrated.
const english = { rtl: false, t: (en: string, _legacyTranslation?: string) => en }
export function usePlayLanguage() {
  return english
}
