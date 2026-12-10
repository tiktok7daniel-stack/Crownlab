import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from royale import mumu_setup_service as S

class FakeRuntime:
    def __init__(self,manager):
        self.adb="fixture-adb"
        self.rows=[{"index":"2","name":"Dedicated","is_process_started":True,"is_android_started":True,"adb_port":16002},
                   {"index":"8","name":"Other","is_process_started":True,"is_android_started":True,"adb_port":16008}]
    def instances(self): return self.rows
    def info(self,index): return next(r for r in self.rows if r["index"]==index)
    def launch(self,index): self.info(index)["is_process_started"]=True

class SetupContract(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.manager=Path(tmp.name)/"MuMuManager.exe"
        self.manager.write_bytes(b"fixture only")
        self.app={"mumu_path":str(self.manager),"royale_emulator":"mumu",
                  "mumu_setup_devices":{"account":{"manager":str(self.manager),"index":"2","title":"Dedicated"}}}
        self.runtime=FakeRuntime(self.manager)
        self.factory=lambda p:self.runtime
        self.commands=[]
        self.size="Physical size: 720x1280"
        self.dpi="Physical density: 240"
    def run_adb(self,adb,*args,**kwargs):
        self.commands.append(args)
        if args[0]=="connect":
            self.assertEqual(args[1],"127.0.0.1:16002")
            return "connected"
        self.assertEqual(args[:2],("-s","127.0.0.1:16002"))
        if args[2]=="get-state": return "device"
        cmd=args[3:]
        if cmd==("getprop","sys.boot_completed"): return "1"
        if cmd==("getprop","ro.build.version.release"): return "12"
        if cmd==("getprop","ro.serialno"): return "fixture-serial"
        if cmd==("id","-u"): return "2000"
        if cmd==("wm","size"): return self.size
        if cmd==("wm","density"): return self.dpi
        if cmd[:2]==("wm","size"):
            self.size="Physical size: 720x1280"+("\nOverride size: "+cmd[2] if cmd[2]!="reset" else "")
            return ""
        if cmd[:2]==("wm","density"):
            self.dpi="Physical density: 240"+("\nOverride density: "+cmd[2] if cmd[2]!="reset" else "")
            return ""
        raise AssertionError(cmd)
    def test_inventory_and_identity(self):
        out=S.inventory(self.app,"account",self.factory,lambda p:"fixture version")
        self.assertEqual(len(out["devices"]),2)
        self.assertEqual(out["selected"]["index"],"2")
        self.runtime.rows[0]["name"]="Replacement"
        self.assertIsNone(S.inventory(self.app,"account",self.factory,lambda p:None)["selected"])
    def test_explicit_invalid_path_no_fallback(self):
        with patch.object(S,"find_manager",side_effect=AssertionError("must not fall back")):
            with self.assertRaises(ValueError): S.resolve_manager(str(self.manager.parent/"missing"))
    def test_ready_and_root_shell_identity(self):
        row=S.open_device(self.app,"account",runtime_factory=self.factory,run=self.run_adb)
        self.assertTrue(row["boot_ready"])
        self.assertEqual(row["root_status"],"Non-root shell")
        self.assertEqual(row["android"],"12")
        self.assertTrue(self.commands)
    def test_stopped_selected_device_launch(self):
        self.runtime.rows[0]["is_process_started"]=False
        row=S.open_device(self.app,"account",runtime_factory=self.factory,run=self.run_adb)
        self.assertTrue(row["boot_ready"])
    def test_duplicate_refused(self):
        self.runtime.rows.append(dict(self.runtime.rows[0]))
        with self.assertRaises(ValueError): S.list_rows(self.runtime)
    def test_display_verification(self):
        result=S.apply_display(self.app,"account",1080,1920,270,self.factory,self.run_adb)
        self.assertEqual(result["display"],[1080,1920,270])
        with self.assertRaises(ValueError): S.apply_display(self.app,"account",1920,1080,270,self.factory,self.run_adb)
    def test_missing_pin_no_adb(self):
        self.app["mumu_setup_devices"]={}
        with self.assertRaises(RuntimeError): S.open_device(self.app,"account",runtime_factory=self.factory,run=self.run_adb)
        self.assertEqual(self.commands,[])
    def test_offline_not_ready(self):
        runtime,row=S.dedicated(self.app,"account",self.factory)
        def offline(adb,*args): return "offline"
        self.assertFalse(S.inspect(runtime,row,offline)["boot_ready"])
    def test_failed_display_rolls_back(self):
        def fail_once(adb,*args,**kwargs):
            if args[3:]==("wm","density","270"): raise RuntimeError("fixture failure")
            return self.run_adb(adb,*args,**kwargs)
        with self.assertRaisesRegex(RuntimeError,"restored and verified"):
            S.apply_display(self.app,"account",1080,1920,270,self.factory,fail_once)
        self.assertEqual(S.display_values(self.size,self.dpi)[0],(720,1280,240))

    def test_missing_endpoint_is_not_ready(self):
        self.runtime.rows[0].pop("adb_port")
        runtime,row=S.dedicated(self.app,"account",self.factory)
        state=S.inspect(runtime,row,self.run_adb)
        self.assertFalse(state["boot_ready"])
        self.assertIsNone(state["adb"])
        self.assertEqual(self.commands,[])
    def test_transient_port_change_never_reports_stale_ready(self):
        runtime,row=S.dedicated(self.app,"account",self.factory)
        def changed(adb,*args):
            result=self.run_adb(adb,*args)
            if args[0]=="connect":
                self.runtime.rows[0]["adb_port"]=16003
            return result
        state=S.inspect(runtime,row,changed)
        self.assertFalse(state["boot_ready"])
        self.assertIsNone(state["address"])
        self.assertEqual(self.commands,[("connect","127.0.0.1:16002")])
    def test_reconnect_uses_fresh_port(self):
        runtime,row=S.dedicated(self.app,"account",self.factory)
        self.runtime.rows[0]["adb_port"]=16003
        def moved(adb,*args):
            if args[0]=="connect":
                self.assertEqual(args[1],"127.0.0.1:16003")
                return self.run_adb(adb,"connect","127.0.0.1:16002")
            self.assertEqual(args[:2],("-s","127.0.0.1:16003"))
            return self.run_adb(adb,"-s","127.0.0.1:16002",*args[2:])
        state=S.inspect(runtime,row,moved)
        self.assertTrue(state["boot_ready"])
        self.assertEqual(state["address"],"127.0.0.1:16003")
    def test_replaced_device_not_retried(self):
        runtime,row=S.dedicated(self.app,"account",self.factory)
        self.runtime.rows[0]["name"]="Other"
        with self.assertRaises(S.DeviceIdentityError):
            S.inspect(runtime,row,self.run_adb)
        self.assertEqual(self.commands,[])
