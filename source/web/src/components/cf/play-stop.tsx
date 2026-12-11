import { Minus, Plus, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { MAX_GAMES, MIN_GAMES, stepGames, validGames, type StopPreference } from "@/lib/play-stop"

export function PlayStop({value,onChange,disabled,backendLimit,t}: {
  value: StopPreference; onChange:(value:StopPreference)=>void; disabled:boolean;
  backendLimit?:number; t:(en:string,ar:string)=>string
}) {
  const games=value.games
  return <section className="space-y-3 border-t pt-4" aria-label={t("Session stop settings","إعدادات إيقاف الجلسة")}>
    <div className="flex flex-wrap items-center gap-3">
      <span className="text-sm text-muted-foreground">{t("Stop","إيقاف")}</span>
      <div role="group" aria-label={t("Stop mode","وضع الإيقاف")} className="inline-flex max-w-full flex-wrap gap-1 rounded-full bg-muted p-1">
        {(["manual","limited"] as const).map(mode=><button key={mode} type="button" disabled={disabled} aria-pressed={value.mode===mode}
          className={"rounded-full px-3 py-1.5 text-sm font-medium focus-visible:outline focus-visible:outline-ring disabled:opacity-50 "+(value.mode===mode?"bg-background text-foreground shadow-sm":"text-muted-foreground hover:text-foreground")}
          onClick={()=>onChange({...value,mode})}>{mode==="manual"?t("When I stop it","لما أوقفه"):t("After a limit","بعد حد معين")}</button>)}
      </div>
    </div>
    {value.mode==="manual" ? <p className="text-xs text-muted-foreground">{t("Manual Stop is available. The existing session cap still applies"+(validGames(backendLimit)?" ("+backendLimit+" games).":"."),"الإيقاف اليدوي متاح. الحد الداخلي للجلسة لسه ساري"+(validGames(backendLimit)?" ("+backendLimit+" مباراة).":"."))}</p> : <>
      {games!==null && <div className="flex flex-wrap items-center justify-between gap-3 border-y py-3">
        <span className="text-sm font-medium">{t("Games played","عدد المباريات")}</span>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center rounded-full border">
            <Button type="button" variant="ghost" size="icon-sm" className="rounded-full" disabled={disabled||games<=MIN_GAMES} aria-label={t("Decrease games","تقليل المباريات")} onClick={()=>onChange({...value,games:stepGames(games,-1)})}><Minus/></Button>
            <output className="min-w-10 text-center text-sm tabular-nums" aria-label={t("Game limit","حد المباريات")} aria-live="polite">{games}</output>
            <Button type="button" variant="ghost" size="icon-sm" className="rounded-full" disabled={disabled||games>=MAX_GAMES} aria-label={t("Increase games","زيادة المباريات")} onClick={()=>onChange({...value,games:stepGames(games,1)})}><Plus/></Button>
          </div>
          <span className="text-sm text-muted-foreground">{t("games","مباراة")}</span>
          <Button type="button" variant="ghost" size="icon-sm" disabled={disabled} aria-label={t("Remove game limit","حذف حد المباريات")} onClick={()=>onChange({...value,games:null})}><X/></Button>
        </div>
      </div>}
      <Button type="button" variant="outline" className="rounded-full" disabled={disabled||games!==null} onClick={()=>onChange({...value,games:10})}><Plus/>{t("Add a limit","أضف حد")}</Button>
      <p className="text-xs text-muted-foreground">{games===null?t("Add a game limit before starting.","أضف حد المباريات قبل البداية."):t("Games played is the currently supported limit (1–50). Manual Stop remains available.","عدد المباريات هو الحد المدعوم حاليًا (١–٥٠). الإيقاف اليدوي متاح.")}</p>
    </>}
  </section>
}
