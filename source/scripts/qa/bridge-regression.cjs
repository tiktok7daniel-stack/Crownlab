// Real compiled bridge.ts with a synthetic Qt transport; never launches Crownlab.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const root = path.resolve(__dirname, "../..");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "crownlab-qa-"));
const nativeTimer = global.setTimeout;
const signal = () => ({ connect(fn) { this.fn = fn; } });
const answered = signal(), pushed = signal();
let rid;
global.window = {
  qt: { webChannelTransport: {} },
  QWebChannel: function (_, cb) {
    cb({ objects: { cf: { answered, pushed, request(id) { rid = id; } } } });
  }
};
const pause = ms => new Promise(resolve => nativeTimer(resolve, ms));
async function run() {
  // Invoke a local compiler only; do not download dependencies.
  const compiler = path.join(root, "web/node_modules/typescript/bin/tsc");
  const args = ["--target", "ES2022", "--module", "commonjs", "--outDir", tmp,
    path.join(root, "web/src/lib/bridge.ts")];
  if (fs.existsSync(compiler)) execFileSync(process.execPath, [compiler, ...args], {stdio:"inherit"});
  else execFileSync("tsc", args, {stdio:"inherit", shell: process.platform === "win32"});
  const bridge = require(path.join(tmp, "bridge.js"));
  let failures = 0;
  async function check(name, fn) {
    try { await fn(); console.log("PASS", name); }
    catch (e) { failures++; console.error("FAIL", name, e.message); }
  }
  await check("valid reply resolves", async () => {
    const p = bridge.call("info");
    await pause(0);
    answered.fn(rid, JSON.stringify({data: {version: "fixture"}}));
    assert.deepEqual(await p, {version: "fixture"});
  });
  await check("malformed reply rejects without escaping signal callback", async () => {
    const p = bridge.call("info").then(() => "resolved", () => "rejected");
    await pause(0);
    let thrown = false;
    try { answered.fn(rid, "{"); } catch { thrown = true; }
    assert.equal(thrown, false);
    assert.equal(await Promise.race([p, pause(75).then(() => "pending")]), "rejected");
  });
  await check("missing reply has a bounded timeout", async () => {
    // Accelerate application timers; watchdog itself uses original timer.
    global.setTimeout = window.setTimeout = (fn, ms, ...args) =>
      nativeTimer(fn, Math.min(ms, 25), ...args);
    try {
      const p = bridge.call("info").then(() => "resolved", () => "rejected");
      assert.equal(await Promise.race([p, pause(150).then(() => "pending")]), "rejected");
    } finally { global.setTimeout = nativeTimer; delete window.setTimeout; }
  });
  process.exitCode = failures ? 1 : 0;
}
run().catch(e => { console.error(e); process.exitCode = 1; })
  .finally(() => fs.rmSync(tmp, {recursive:true, force:true}));
