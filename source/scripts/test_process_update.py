"""Run a real process restart and signed UI transaction in an isolated CI fixture.

No installed user application, game, emulator, or remote executable is run.
The child is a locally authored fixture. A failed child is stopped before
rollback. This verifies the process/health contract, not production activation.
"""
import json
import secrets
import subprocess
import sys
import time
from pathlib import Path
from signed_ui_update import rehearse_signed_restart

def child_health(active, *, fail=False, timeout=10):
    root=Path(active).parent
    ack=root/"health.json"
    if ack.exists():
        ack.unlink()
    token=secrets.token_hex(16)
    script=root/"health_child.py"
    script.write_text(
        "import json,sys,time\n"
        "from pathlib import Path\n"
        "root,ack,token,fail=sys.argv[1:]\n"
        "if fail=='1': sys.exit(7)\n"
        "if not (Path(root)/'index.html').is_file(): sys.exit(8)\n"
        "p=Path(ack); tmp=p.with_suffix('.tmp')\n"
        "tmp.write_text(json.dumps({'token':token,'ready':True}),encoding='utf-8'); tmp.replace(p)\n"
        "time.sleep(30)\n", encoding="utf-8")
    proc=subprocess.Popen([sys.executable,"-I",str(script),str(active),str(ack),token,"1" if fail else "0"],
                          cwd=str(root),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        until=time.monotonic()+timeout
        while time.monotonic()<until:
            if proc.poll() is not None:
                return False
            if ack.is_file():
                try:
                    row=json.loads(ack.read_text(encoding="utf-8"))
                    if row=={"token":token,"ready":True} and proc.poll() is None:
                        return True
                except (OSError,ValueError):
                    pass
            time.sleep(.05)
        return False
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)

def exercise(old,bundle,pub,installed,target,*,fail=False):
    return rehearse_signed_restart(old,bundle,pub,installed,target,
                                    lambda active:child_health(active,fail=fail))
