"""Crownlab's bounded adapter for the locally supplied RoyaleMind readers.

Attach is instance-specific; a failed/old/mismatched read leaves screen vision in
charge. Vendor autoplay is not allowed to start its own input or matchmaking loop.
"""
from pathlib import Path
import hashlib
import importlib
import threading
import time
import subprocess

from royale import fine_clock
from royale.live_session import SESSION

ROOT = Path(__file__).parent / "royalemind"
PREFIX = "royale.royalemind.live_client."
SERVICE_URL = "https://ai.royalemind.com"
MODULES = ("pc_memory", "mumu_memory", "memory_state", "memory_policy", "memory_play", "autoplay",
           "inguest_reader", "crforge_mask", "access_client", "access_tiers", "window_capture", "pc_window",
           "vision_observer", "vision_hud", "game_build", "tower_types", "fine_clock")


def module(name):
    return importlib.import_module(PREFIX + name)


def capabilities(verify_weights=False):
    path = ROOT / "runtime/frozen/approved.onnx"
    weight = {"path": str(path), "present": path.is_file(), "ready": False,
              "reason": "LarryZero weights are missing"}
    if path.is_file():
        weight["reason"] = "Weight compatibility has not been checked"
        if verify_weights:
            try:
                source = module("model_source")
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                if digest != source.BUNDLED_SHA256:
                    raise ValueError("Bundled weight SHA-256 does not match the supplied release")
                source.check_model(path)
                weight.update(ready=True, reason="", sha256=digest)
            except (ImportError, OSError, ValueError, RuntimeError) as error:
                weight["reason"] = str(error)
    return {"modules": {n: (ROOT / 'live_client' / (n + '.py')).is_file() for n in MODULES},
            "larryzero": weight, "access": {"service_url": SERVICE_URL, "enabled": False,
            "reason": "Local testing; remote access requires explicit configuration and valid activation"},
            "mode": "memory observation with screen fallback", "helpers": [p.name for p in (ROOT / 'runtime/helpers').glob('*') if p.is_file()]}


def access_client(config, credential_path):
    """Explicit opt-in; use vendor authentication unchanged, in a Crownlab credential file."""
    if not config.get("enabled"):
        raise ValueError("Remote access is disabled for this local session")
    if config.get("service_url") != SERVICE_URL:
        raise ValueError("Unexpected access service URL")
    return module("access_client").AccessClient(config=config, credential_path=credential_path)


def open_reader(context, stop):
    kind, index = context[1], context[-1]
    pc = module("pc_memory")
    if kind == "mumu":
        if index is None or str(index) == "":
            raise ValueError("An explicit MuMu instance is required")
        phys = module("mumu_memory").MuMuPhysicalMemory(index=int(index))
    elif kind == "pc":
        if not isinstance(index, int) or index <= 0:
            raise ValueError("An explicit PC VM PID is required")
        phys = pc.CrosvmPhysicalMemory(pid=index)
    else:
        raise ValueError(f"Memory reader unavailable for {kind}; using screen/ADB")
    try:
        reader = pc.PCMemoryReader(phys=phys, owns_phys=True, device=object(), combat_fields=True)
        reader.abort_check = stop.is_set
        reader.verify_build()
        return reader
    except BaseException:
        phys.close()
        raise


class MemoryRuntime:
    def __init__(self, session=SESSION, factory=open_reader, discovery_retry_seconds=3):
        self.session, self.factory = session, factory
        self.discovery_retry_seconds = discovery_retry_seconds
        self.stop_event = threading.Event()
        self.thread = None
        self.latest = None

    def start(self, context):
        self.stop()
        self.latest = None
        if not context:
            return
        stop = self.stop_event = threading.Event()
        generation = self.session.generation
        self.thread = threading.Thread(target=self._run, args=(tuple(context), generation, stop), daemon=True,
                                       name="crownlab-memory")
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        with self.session.lock:
            self.latest = None

    def _clear(self, generation, stop):
        with self.session.lock:
            if self.stop_event is stop and self.session.generation == generation:
                self.latest = None

    def _status(self, generation, stop, **values):
        with self.session.lock:
            if self.session.active and self.session.generation == generation and self.stop_event is stop and not stop.is_set():
                self.session.memory = values

    def _run(self, context, generation, stop):
        reader = None
        try:
            self._status(generation, stop, status="connecting", reason="Verifying selected instance and game build")
            reader = self.factory(context, stop)
            root = None
            enemy_feed = None
            parser = module("memory_policy")
            while not stop.is_set() and self.session.generation == generation:
                if root is None:
                    try:
                        root = reader.discover(deadline=time.monotonic() + 75)["address"]
                        enemy_feed = None
                    except ValueError as error:
                        self._clear(generation, stop)
                        self._status(generation, stop, status="waiting", reason=f"Waiting for a readable battle: {error}"[:400],
                                     version=reader.game_version, pid=reader.pid)
                        stop.wait(self.discovery_retry_seconds)
                        continue
                started = fine_clock.now()
                try:
                    raw = reader.command("state", root, deadline=time.monotonic() + 1)
                except ValueError as error:
                    root = None
                    self._clear(generation, stop)
                    self._status(generation, stop, status="waiting", reason=f"Memory world changed: {error}"[:400])
                    stop.wait(1)
                    continue
                if module("memory_play").raw_full_deck(raw, reader.own) is None:
                    root = None
                    self._clear(generation, stop)
                    self._status(generation, stop, status="waiting", reason="Memory deck or player identity is incomplete; using screen/ADB")
                    stop.wait(1)
                    continue
                try:
                    parsed = parser.parse_snapshot(raw, reader.own, tuple(range(1, 17)), allow_any_deck=True)
                except ValueError as error:
                    self._clear(generation, stop)
                    self._status(generation, stop, status="fallback", reason=f"Memory snapshot rejected: {error}"[:400])
                    stop.wait(.5)
                    continue
                if parsed.get("finalized"):
                    root = None
                    enemy_feed = None
                    self._clear(generation, stop)
                    self._status(generation, stop, status="waiting", reason="Memory world is finalized; waiting for a new battle")
                    stop.wait(1)
                    continue
                try:
                    if enemy_feed is None:
                        enemy_feed = module("enemy_feed").EnemyFeed(parsed["own"], None)
                    enemy_feed.update(parsed)
                    parsed["enemy_seen_cards"] = [card for card in enemy_feed.view.header()["enemy_seen"]
                                                   if isinstance(card, str)]
                except (ValueError, KeyError, TypeError, RuntimeError):
                    enemy_feed = None
                    parsed["enemy_seen_cards"] = []
                if fine_clock.now() - started > .65:
                    self._clear(generation, stop)
                    self._status(generation, stop, status="fallback", reason="Memory read is stale; using screen/ADB")
                    stop.wait(.5)
                    continue
                received = fine_clock.now()
                with self.session.lock:
                    if stop.is_set() or self.session.generation != generation or self.stop_event is not stop:
                        break
                    self.latest = dict(state=parsed, received=received, generation=generation,
                                       device=str(context), timestamp=time.time())
                self._status(generation, stop, status="observing", reason="Read-only; screen model input remains screen-derived",
                             version=reader.game_version, pid=reader.pid, timestamp=time.time())
                stop.wait(.1)
        except (ImportError, OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.SubprocessError) as error:
            self._clear(generation, stop)
            self._status(generation, stop, status="fallback", reason=str(error)[:400])
        finally:
            if reader is not None:
                reader.close()

    def sample(self):
        with self.session.lock:
            item = self.latest
            if (not item or not self.session.active or item['generation'] != self.session.generation
                    or item['device'] != self.session.device
                    or not 0 <= fine_clock.now() - item['received'] <= .65):
                return None
            return item


RUNTIME = MemoryRuntime()


def observation_summary(sample):
    """Small, truthful UI view of a fresh read-only memory sample."""
    if not sample:
        return None
    state = sample["state"]
    cards = module("memory_policy").CARDS
    deck = state["deck"]
    hand = [cards.get(deck[i]["card_id"], (str(deck[i]["card_id"]),))[0]
            for i in state["hand_slots"]]
    enemy = sorted({str(e["name"]) for e in state["entities"]
                    if e.get("owner") != state["own"] and e.get("name")})
    return {"tick": state["tick"], "hand": hand,
            "elixir": round(state["elixir"] / 10000, 2),
            "enemy_units_visible": enemy[:20],
            "enemy_cards_seen": list(state.get("enemy_seen_cards", []))[:8],
            "enemy_hand_known": False,
            "age_ms": round((fine_clock.now() - sample["received"]) * 1000),
            "source": "memory", "device": sample["device"]}


def placement_mask(card_row, form, field, seat):
    """The archive's exact placement model; callers supply its explicit seat frame."""
    return module("crforge_mask").landing_tiles(card_row, form, field, seat)


class MemoryPolicyPreview:
    """Use the real encoder/mask/model for recording previews, with no input driver."""
    def __init__(self):
        ready = capabilities(verify_weights=True)['larryzero']
        if not ready['ready']:
            raise ValueError(ready['reason'])
        self.policy = module('policy_client').LocalPolicy()
        self.encoder = module('memory_policy').Encoder(self.policy.metadata)

    def decide(self, sample, frame_id):
        if not 0 <= fine_clock.now() - sample['received'] <= .65:
            raise ValueError('Memory snapshot is stale')
        observation, mask, details = self.encoder.encode(sample['state'])
        result = self.policy.decide(observation, mask)
        return {**result, 'model': 'LarryZero', 'frame': frame_id, 'device': sample['device'],
                'source': 'memory', 'executed': False, 'details': details}
