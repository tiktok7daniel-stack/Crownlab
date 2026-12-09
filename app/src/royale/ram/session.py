"""Link the host-RAM reader to a running Clash Royale on MuMu.

HostRamSession: one attach to the MuMu VM's RAM (read-only, no ADB, no injection, no writes).
GameMemoryLink: a watcher thread that attaches when the MuMu VM and Clash Royale are running, and
detaches when they stop. Nothing here changes game state.
"""
import threading
import time

from .mumu_memory import MuMuPhysicalMemory, current_mumu_vm_pid, mumu_vm_running
from .pc_memory import PCMemoryReader


class HostRamSession:
    def __init__(self, index=None, *, early_deployments=False, combat_fields=False):
        self.index = index
        self.phys = MuMuPhysicalMemory(index=index)
        try:
            self.reader = PCMemoryReader(early_deployments=early_deployments, combat_fields=combat_fields,
                                         device=None, phys=self.phys, owns_phys=True)
        except BaseException:
            self.phys.close()
            raise

    def build(self):
        return self.reader.verify_build()

    def preflight(self):
        return self.reader.preflight()

    def discover(self, deadline=None):
        """Find the current battle (both kings, world, state). Returns the raw snapshot dict."""
        return self.reader.discover(deadline=deadline)

    def state(self, root, deadline=None):
        """Read one state snapshot for a battle root address."""
        return self.reader.command('state', root, deadline=deadline)

    def still_attached(self):
        """True while the VM the reader attached to is still the running one."""
        return current_mumu_vm_pid(self.index) == self.reader.phys.host_pid

    def close(self):
        self.reader.close()


class GameMemoryLink:
    """Attach to the game's RAM when it starts, detach when it stops, retry in between."""

    def __init__(self, index=None, logger=None, poll_s=2.0, **reader_kw):
        self.index = index
        self.logger = logger
        self.poll_s = poll_s
        self.reader_kw = reader_kw
        self.session = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = None

    def _log(self, msg):
        if self.logger is not None:
            self.logger.info(msg)

    def start(self):
        self._thread = threading.Thread(target=self._run, name='game-memory-link', daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
        self._detach()

    def _detach(self):
        with self._lock:
            session, self.session = self.session, None
        if session is not None:
            session.close()
            self._log('memory link: detached')

    def _attach(self):
        session = HostRamSession(self.index, **self.reader_kw)
        try:
            session.build()
        except BaseException:
            session.close()
            raise
        with self._lock:
            self.session = session
        self._log('memory link: attached to Clash Royale in MuMu')

    def ready(self):
        with self._lock:
            return self.session is not None

    def _run(self):
        while not self._stop.is_set():
            try:
                if self.session is None:
                    if mumu_vm_running():
                        self._attach()
                elif not self.session.still_attached():
                    self._detach()
            except Exception as exc:
                self._log(f'memory link: {exc}')
                self._detach()
            self._stop.wait(self.poll_s)
