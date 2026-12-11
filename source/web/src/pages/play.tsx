import { useMemo, useRef, useState } from "react"
import { motion } from "motion/react"
import { toast } from "sonner"
import { ArrowRight, Check, ChevronDown, CircleDot, Copy, ExternalLink, Handshake, Medal, Pencil, Play as PlayIcon, Shield, Square, Swords, Ticket, Trophy, Users, Zap } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"
import { CardArt, Dot, Empty, ErrorState, Loading, Panel } from "@/components/cf/kit"
import { useApp } from "@/lib/app-state"
import { SessionStatus } from "@/components/cf/session-status"
import { call } from "@/lib/bridge"
import { copyConfirmed, requireOk } from "@/lib/action-confirmation"
import { ACTIVE, CONFIRM, DRAFT, deckReceipt, editDeck, readDeckValue, type SelectedDeck } from "@/lib/deck-workspace"
import { usePlayLanguage } from "@/lib/play-language"
import { useCall } from "@/lib/use-call"
import type { DeckPicture } from "@/lib/types"
import type { BestDeck } from "@/components/cf/best-decks"
import type { PageKey } from "@/lib/nav"

const modes = [
  ["friendly", "Friendly Battle", "مباراة ودية", "Start from lobby, then open a friendly battle yourself", "ابدأ من القائمة ثم افتح المباراة الودية بنفسك", Handshake],
  ["current", "Current Mode", "الوضع الحالي", "Start from lobby, then open your chosen battle yourself", "ابدأ من القائمة ثم افتح المباراة التي تختارها بنفسك", Zap],
  ["ladder", "Seasonal Trophy Road", "طريق الكؤوس الموسمي", "Trophies", "كؤوس", Trophy],
  ["ranked", "Ranked", "المصنّف", "Medals", "ميداليات", Medal],
  ["classic", "Classic Challenge", "التحدي الكلاسيكي", "Entry fee", "رسوم دخول", Ticket],
  ["grand", "Grand Challenge", "التحدي الكبير", "Entry fee", "رسوم دخول", Shield],
  ["one", "Classic 1v1", "كلاسيكي 1 ضد 1", "Casual", "لعب عادي", Swords],
  ["two", "2v2", "2 ضد 2", "Coming soon", "قريبًا", Users],
  ["training", "Training Camp", "معسكر التدريب", "Practice against a trainer", "تمرّن ضد مدرّب", Shield],
] as const
const MODE = "crownlab-play-mode"
type Pics = { pictures: DeckPicture[]; average_elixir: number | null; copy_url: string | null }

async function act(name: string, ...args: unknown[]) {
  try {
    const result = await call<{ error?: string; ok?: boolean }>(name, ...args)
    requireOk(result, "Action did not complete.")
    return true
  } catch (error) {
    toast.error((error as Error).message)
    return false
  }
}

export default function Play({ go }: { go: (p: PageKey) => void }) {
  const { state, app, refresh } = useApp()
  const { rtl, t } = usePlayLanguage()
  const [expanded, setExpanded] = useState(false)
  const [starting, setStarting] = useState(false)
  const [selectingModel, setSelectingModel] = useState(false)
  const startPending = useRef(false)
  const [legacyActive] = useState(() => readDeckValue<SelectedDeck>(ACTIVE))
  const active = app ? state?.active_deck : legacyActive
  const [chosen, setChosen] = useState(() => localStorage.getItem(MODE))
  const [confirmed, setConfirmed] = useState(() => localStorage.getItem(CONFIRM))
  const backend = state?.decks.find((deck) => deck.index === state.deck_index)
  const deck = active ?? backend
  const cards = deck?.cards ?? []
  const { data, error, loading } = useCall<Pics>("deck_pictures", cards)
  const best = useCall<{ decks: BestDeck[] }>("best_decks", "1v1")
  const ranked = useMemo(() => cards.length === 8 ? best.data?.decks.find((d) => signature(d.cards) === signature(cards)) : undefined, [best.data, cards])
  const availableModes = modes.filter(([key]) => state?.modes.some((entry) => entry.key === key))
  const selectedMode = modes.find(([key]) => key === chosen && availableModes.some(([available]) => available === key))
  const backendMode = modes.find(([key]) => state?.modes.some((entry) => entry.index === state.mode_index && entry.key === key))
  const mode = app ? (selectedMode ?? backendMode ?? availableModes[0] ?? modes[8]) : (modes.find(([key]) => key === chosen) ?? modes[0])
  const [key, en, ar, , , Icon] = mode
  const busy = Boolean(state?.running || state?.analyzing)
  const supported = state?.modes.find((entry) => entry.key === key)
  const runtimeDeck = !active || (active.playable && signature(active.cards) === signature(backend?.cards ?? []))
  const receipt = deckReceipt(state?.account, state?.device, cards)
  const canConfirm = Boolean(app && state?.device && cards.length === 8)
  const isConfirmed = canConfirm && confirmed === receipt
  const selectMode = (next: string) => {
    localStorage.setItem(MODE, next)
    setChosen(next)
    setExpanded(false)
  }
  const selectModel = async (index: number) => {
    if (busy || starting || selectingModel) return
    setSelectingModel(true)
    try {
      const result = await call<{ model?: string; error?: string }>("set_model", index)
      if (result.error || !result.model) throw new Error(result.error || "Model selection was not confirmed.")
      refresh()
    } catch (error) { toast.error((error as Error).message) }
    finally { setSelectingModel(false) }
  }
  const start = async () => {
    if (startPending.current || !app || !supported || !runtimeDeck || !state?.can_start || !isConfirmed) return
    startPending.current = true
    setStarting(true)
    try {
      const result = await call<{ error?: string; code?: string }>("start_play", cards, supported.key)
      if (result.code === "needs_device") go("setup")
      else requireOk(result, "Start request was not confirmed.")
    } catch (e) { toast.error((e as Error).message) }
    finally { startPending.current = false; setStarting(false); refresh() }
  }
  if (app && !state) return <Loading rows={5} />

  return (
    <div dir={rtl ? "rtl" : "ltr"} className="crown-deck-workspace crown-play-workspace space-y-5">
      <SessionStatus />
      <h1 className="text-[22px] font-semibold tracking-[-0.01em]">{t("Play", "اللعب")}</h1>
      <Panel className="gap-2">
        <label htmlFor="play-model" className="text-sm font-medium">{t("AI model", "الموديل")}</label>
        <select id="play-model" className="h-10 w-full max-w-md rounded-md border bg-background px-3 text-sm"
          value={state?.model_index ?? ""} disabled={!app || busy || starting || selectingModel}
          onChange={(event) => void selectModel(Number(event.target.value))}>
          {(state?.models ?? []).filter((model) => model.key === "cr-bot" || model.key === "native").map((model) =>
            <option key={model.key} value={model.index}>{model.name}</option>)}
          {state?.models?.find((model) => model.index === state.model_index && model.key !== "cr-bot" && model.key !== "native") &&
            <option value={state.model_index}>{state.model}</option>}
        </select>
        <p className="text-xs text-muted-foreground">{t("CR-Bot uses Hog 2.6 base cards. Native Brain uses its starter deck in Training Camp only. Confirm the matching deck below before Start.", "CR-Bot يستخدم Hog 2.6 بالبطاقات الأساسية. Native Brain يستخدم ديك البداية في Training Camp فقط. أكّد الديك المطابق قبل البدء.")}</p>
      </Panel>
      <Panel className="crown-play-bar gap-3" >
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex min-w-0 items-center gap-3">
            <span className="rounded-lg bg-primary/10 p-2 text-primary" aria-hidden><Icon className="size-5" /></span>
            <div className="min-w-0">
              <Popover open={expanded && !busy && !starting} onOpenChange={setExpanded}>
                <h2>
                  <PopoverTrigger asChild>
                    <Button type="button" variant="ghost" disabled={busy || starting}
                      className="-ms-2 h-auto max-w-full items-center gap-2 px-2 py-1 text-start text-xl leading-tight font-semibold sm:text-2xl">
                      <span className="min-w-0 whitespace-normal">{t(en, ar)}</span>
                      <ChevronDown aria-hidden className={expanded && !busy ? "rotate-180" : undefined} />
                    </Button>
                  </PopoverTrigger>
                </h2>
                <PopoverContent align="start" dir={rtl ? "rtl" : "ltr"} aria-label={t("Battle mode", "وضع اللعب")}
                  className="w-96 max-w-[var(--radix-popover-content-available-width)] max-h-[var(--radix-popover-content-available-height)] gap-1 overflow-y-auto p-2">
                  {(app ? availableModes : modes).map(([id, name, arabic, short, shortAr, ModeIcon]) =>
                    <button type="button" className="crown-mode-option" key={id} aria-pressed={key === id}
                      disabled={id === "two" || (Boolean(app && state) && !state?.modes.some(entry => entry.key === id))} onClick={() => selectMode(id)}>
                      {key === id ? <Check className="size-4 shrink-0 text-primary" aria-hidden /> : <ModeIcon className="size-4 shrink-0 text-muted-foreground" aria-hidden />}
                      <span className="min-w-0">
                        <span className="block font-medium">{t(name, arabic)}</span>
                        <span className="block text-xs leading-relaxed text-muted-foreground">{app && state && !state.modes.some(entry => entry.key === id) ? t("Not supported in this build", "مش مدعوم في النسخة دي") : t(short, shortAr)}</span>
                      </span>
                    </button>)}
                </PopoverContent>
              </Popover>
              <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[13px] text-muted-foreground">
                <Dot tone={state?.device?.adb_ready ? "good" : app ? "warn" : "idle"} pulse={busy} />
                {state?.device ? <><bdi>{state.device.name || state.device.emulator}{state.device.title ? " · " + state.device.title : ""}</bdi><span>{busy ? t("Session active", "الجلسة شغالة") : state.device.running === false ? t("Stopped", "متوقف") : state.device.adb_ready ? t("Connected", "متصل") : t("Device selected", "الجهاز متحدد")}</span></>
                  : <span>{t("No emulator chosen", "مفيش محاكي متحدد")}</span>}
                {!state?.device && <button type="button" className="crown-link" disabled={busy} onClick={() => go("setup")}>{t("Open setup", "افتح الإعداد")}<ArrowRight className="size-3.5" /></button>}
                {isConfirmed && <span className="crown-chip" data-tone="good"><Check className="size-3" />{t("Deck confirmed", "الديك متأكد")}</span>}
              </div>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {busy ? <Button size="lg" variant="outline" onClick={() => act("stop")}><Square />{t("Stop", "إيقاف")}</Button> : <>
              <Button variant="ghost" disabled={starting || !state?.can_record} title={t("Save a live observation log", "احفظ سجل مراقبة مباشر")} onClick={() => act("record_screen")}><CircleDot />{t("Just record", "سجّل بس")}</Button>
              <Button size="lg" className="crown-cta min-w-36" disabled={starting || !app || !state?.can_start || !supported || !runtimeDeck || !isConfirmed} onClick={start}><PlayIcon className="fill-current" />{starting ? t("Starting…", "جاري التشغيل…") : t("Start", "ابدأ")}</Button>
            </>}
          </div>
        </div>
        <p className="text-sm text-muted-foreground" aria-live="polite">
          {starting ? t("Waiting for Crownlab to confirm startup…", "مستني Crownlab يأكد التشغيل…") : busy ? (state?.status || t("Session running", "الجلسة شغالة"))
            : !runtimeDeck ? t("No compatible live model is selected for this deck.", "مفيش موديل لعب مباشر مناسب للديك ده.")
            : !supported && app ? t("Crownlab has no Start action for this mode yet.", "الوضع ده لسه ملوش زر تشغيل في Crownlab.")
            : app && !state?.can_start ? state?.start_reason || state?.model_problem
            : !app ? t("Open the desktop app to use Play.", "افتح تطبيق الكمبيوتر لاستخدام Play.")
            : !canConfirm ? t("Select a device and a complete deck first.", "اختار جهاز وديك كامل الأول.")
            : !isConfirmed ? t("Confirm this deck before starting.", "أكّد الديك قبل ما تبدأ.") : ""}
        </p>
      </Panel>

      <h2 className="crown-eyebrow">{t("Deck", "الديك")}</h2>
      <Panel className="crown-play-deck gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            {ranked && <span className="crown-rank" title={t("Rank in the simulator tests", "الترتيب في اختبارات المحاكي")}>{t("Sim", "محاكي")} #{ranked.rank}</span>}
            <div className="min-w-0">
              <div className="truncate text-[17px] font-semibold">{deck ? <bdi>{deck.name}</bdi> : t("No deck chosen", "مفيش ديك متختار")}</div>
              {deck && <div className="flex flex-wrap items-baseline gap-x-3 text-[13.5px] text-muted-foreground">
                {ranked?.archetype && <span>{ranked.archetype}</span>}
                {ranked?.tests && <span><b className="text-[15px] font-semibold text-foreground tabular">{Math.round(ranked.tests.winRate * 100)}%</b> {t("in tests", "في الاختبارات")}</span>}
                {!loading && data?.average_elixir != null && <span><b className="text-[15px] font-semibold text-foreground tabular">{data.average_elixir}</b> {t("elixir", "إكسير")}</span>}
              </div>}
            </div>
          </div>
          <Button variant="outline" onClick={() => go("decks")}>{t("Change", "غيّر")}</Button>
        </div>
        {deck ? error ? <ErrorState error={error} /> : loading || !data ? <Loading rows={2} /> :
          <div className="crown-deck-grid" dir="ltr">
            {Array.from({ length: 8 }, (_, index) => {
              const card = data.pictures[index]
              return <motion.div key={index} initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: index * 0.02, duration: 0.16, ease: [0.22, 1, 0.36, 1] }} className="min-w-0">
                <div className="crown-slot crown-play-slot" data-form={card?.variant ?? "base"}>
                  {card ? <CardArt key={card.card} file={card.file} name={card.name} cost={card.cost} variant={card.variant} exact={card.exact}
                    verified={card.verified} art={card.art} fluid size={172} className="mx-auto" /> : <span aria-label={t("Empty", "فاضي")}>+</span>}
                </div>
                {card && <p className="mt-1.5 truncate text-center text-[13px] font-medium" title={card.name}>{card.name}</p>}
              </motion.div>
            })}
          </div> : <Empty title={app ? t("Choose a deck", "اختار ديك") : t("Play runs inside Crownlab", "اللعب متاح جوه Crownlab")}>
            {t("Pick a saved deck in Decks.", "اختار ديك محفوظ من صفحة الديكات.")}
          </Empty>}
        <div className="crown-play-confirm" aria-live="polite">
          <p className="mb-2 flex items-center gap-2 text-[13.5px] text-muted-foreground"><Dot tone={isConfirmed ? "good" : "idle"} />{isConfirmed ? t("You confirmed this deck for this device.", "أكّدت الديك للجهاز ده.") : t("Set the deck in the game and confirm it here.", "ركّب الديك في اللعبة وأكّده هنا.")}</p>
          <div className="flex flex-wrap gap-2">
            <Button variant="ghost" disabled={loading || !data?.copy_url} onClick={async () => {
              try { await copyConfirmed(data?.copy_url, app ? text => call("copy", text) : navigator.clipboard?.writeText.bind(navigator.clipboard), app); toast.success(t("Deck link copied", "رابط الديك اتنسخ")) } catch (e) { toast.error((e as Error).message) }
            }}><Copy />{t("Copy link", "انسخ الرابط")}</Button>
            <Button variant="ghost" disabled={busy || starting || !canConfirm || !data?.copy_url} onClick={() => act("open_game_deck", cards)}><ExternalLink />{t("Open in game", "افتح في اللعبة")}</Button>
            <Button variant="ghost" disabled={!deck} onClick={() => {
              const draft = readDeckValue<{ dirty?: boolean }>(DRAFT)
              if (draft && draft.dirty !== false && !window.confirm(t("Replace the unsaved draft?", "تستبدل المسودة اللي لسه ما اتحفظتش؟"))) return
              editDeck(deck!.name, cards, state?.active_deck?.id)
              go("decks")
            }}><Pencil />{t("Edit cards", "عدّل الكروت")}</Button>
            <Button variant="outline" disabled={busy || starting || !canConfirm || isConfirmed} onClick={() => { localStorage.setItem(CONFIRM, receipt); setConfirmed(receipt) }}>{t("Confirm deck", "أكّد الديك")}</Button>
          </div>
        </div>
      </Panel>

    </div>
  )
}

const signature = (cards: string[]) => cards.map((card) => card.toLowerCase()
  .replace(/[-_:](ev[12]|evo)$/, ":evo").replace(/[-_]hero$/, ":hero").replace(/[-_ ]/g, "")).sort().join(",")
