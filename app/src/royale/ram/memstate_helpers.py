"""Pure helpers the host-RAM reader needs, copied from RoyaleMind memory_state.py (no ADB, no device)."""
import json, os, subprocess, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]

class CommandAborted(Exception):
    """Raised when a running search is told to stop."""

def atomic_json(path, data):
    path = Path(path); tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8"); os.replace(tmp, path)

def rows(text):
    return [json.loads(s) for s in text.splitlines() if s.startswith('{')]


def verify_search(report,mode):
    summaries=[r for r in report['rows'] if r.get('kind')=='search_summary' and r.get('mode')==mode]
    if len(summaries)!=1:raise ValueError('Observer search completeness is unavailable. Update the observer helpers from Setup.')
    summary=summaries[0]
    if summary.get('complete') is not True or summary.get('reason')!='complete':
        message='Observer search incomplete ('+mode+': '+str(summary.get('reason','unknown'))+'). No battle identity accepted.'
        if summary.get('reason')=='candidate_limit':message+=' Close and reopen Clash Royale, wait for its main screen, then try again.'
        raise ValueError(message)


PREFLIGHT_START_GRACE_S=1.5   # rooted ADB preflight: adb.exe + su start-up and the summary's trip back
SCAN_BUDGET_S=12.0            # the helper's own search cap (its budget argument), as the lobby preflight uses it
SCAN_BUDGET_MAX_S=20.0        # a PC whose scans keep running out of time gets this much, in steps of SCAN_BUDGET_STEP_S
SCAN_BUDGET_STEP_S=4.0
SEARCH_MODES=('scan','worldscan','statefind','worldstate')
# Device serial -> the helper search budget (s) its searches have grown to. A Reader lives for one game (the automatic
# session builds a new one each time), so without this a slow PC would start every game at 12 s again. This process only;
# numbers keyed by the local device name, never sent anywhere.
_PATIENCE={}
_PROBED=set()   # serials whose adb/su latency was measured already: once per device per process



def search_progress(report,mode):
    """' Searched X of Y MB in Z s.' from a search summary (support diagnostics), '' when it is missing."""
    try:
        summary=next(r for r in report['rows'] if r.get('kind')=='search_summary' and r.get('mode')==mode)
        used,limit=summary.get('scanned_bytes'),summary.get('byte_limit')
        if type(used) is not int or type(limit) is not int:return ''
        planned=summary.get('planned_bytes')   # PC RAM observer: the heap a full pass reads, when known
        if type(planned) is int and 0<planned<=limit and used<=planned and summary.get('reason')!='byte_limit':limit=planned
        text=f' Searched {used//(1024*1024)} of {limit//(1024*1024)} MB'
        if type(report.get('started_ns')) is int and type(report.get('ended_ns')) is int:
            text+=f' in {(report["ended_ns"]-report["started_ns"])/1e9:.1f} s'
        text+='.'
        found,cap,stale=summary.get('candidate_count'),summary.get('candidate_cap'),summary.get('stale_skipped')
        if type(found) is int and type(cap) is int and type(stale) is int:
            text+=f' Live candidates {found} of {cap}, {stale} stale skipped.'   # counts only, no addresses
        return text
    except Exception:
        return ''


# What the player can do when the game's memory was read too slowly to finish the search (a busy or slow PC).
# The app translates it (desktop-ui/src/lib/i18n.ts localizeObserverSearch); change both together.
SLOW_SEARCH_ADVICE=(' Your PC read the game too slowly. Close other heavy programs (browsers, games, screen recorders), '
                    'plug in your laptop, give MuMu 4 or more CPU cores if you play on MuMu, then press Start again.')


def slow_search_advice(error):
    """SLOW_SEARCH_ADVICE for a search that ran out of time, '' for any other failure."""
    return SLOW_SEARCH_ADVICE if '(scan: time_limit)' in str(error) else ''


def split_world_state(report):
    """Keep world discovery rows separate from the state snapshot's own world row."""
    for index,row in enumerate(report['rows']):
        if row.get('kind')=='search_summary' and row.get('mode')=='worldscan':
            return dict(report,rows=report['rows'][:index+1]),dict(report,rows=report['rows'][index+1:])
    return report,dict(report,rows=[])


# Screen vision is no longer a customer observer (2026-12-05): no message names it any more. The old hint text is kept
# only so a message that still carries it (an older log, a stale stop reason) is stripped.
MAC_VISION_HINT=' On Mac, switch Settings -> Advanced -> Observer method to Screen vision to play right now.'

# What Screen vision gets past: it needs no root, observer helpers, memory search or a calibrated game version.
# Display, Android version, RAM and a missing game stop Screen vision too, so those never get the hint.
_VISION_DOES_NOT_FIX=('calibration mismatch','cannot read official client version','installed base apk missing',
                      'not installed','dpi','resolution',' gb ram','android 1','unknown card',
                      'bundle file missing','bundled observer is missing','extract the complete download',
                      'offline','unauthorized','not connected')   # app files and adb stop Screen vision too
_VISION_FIXES=('root','observer','helper','offsets','official game library','libg','in-guest','not calibrated',
               'unsupported official client version','adapter update','memory search','native observation',
               'snapshot crossed')


