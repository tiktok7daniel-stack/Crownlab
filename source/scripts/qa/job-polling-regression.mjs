import assert from "node:assert/strict";
import test from "node:test";
import { JobPolling } from "../../web/src/lib/job-polling.ts";

const view = (id, seq, events = [], status = "running") => ({id, seq, status, events});
function deferred() {
  let resolve, reject;
  const promise = new Promise((ok, fail) => { resolve = ok; reject = fail; });
  return {promise, resolve, reject};
}

test("QA-007: 100 concurrent poll attempts collapse to one; rejection permits recovery", async () => {
  const controller = new JobPolling();
  await controller.start(async () => view("qa", 0));
  const slow = deferred();
  let requests = 0;
  const request = () => { requests++; return slow.promise; };
  const first = controller.poll(request);
  await Promise.all(Array.from({length: 100}, (_, i) => controller.poll(request, i % 2 === 0)));
  assert.equal(requests, 1);
  slow.reject(new Error("synthetic disconnect"));
  await first;
  assert.match(controller.getSnapshot().error.message, /disconnect/);
  await controller.poll(async () => view("qa", 1, [{seq: 1}]));
  assert.equal(controller.getSnapshot().error, null);
  assert.equal(controller.getSnapshot().job.seq, 1);
});
test("QA-007: replaced job is not overwritten by late old reply", async () => {
  const controller = new JobPolling();
  await controller.start(async () => view("old", 5));
  const slow = deferred();
  const first = controller.poll(() => slow.promise);
  await controller.start(async () => view("new", 0));
  slow.resolve(view("old", 99));
  await first;
  assert.equal(controller.getSnapshot().job.id, "new");
  assert.equal(controller.getSnapshot().job.seq, 0);
});
test("QA-007: stale sequence is ignored and retained event history is bounded", async () => {
  const controller = new JobPolling();
  await controller.start(async () => view("qa", 350, Array.from({length: 350}, (_, i) => ({seq: i + 1}))));
  assert.equal(controller.getSnapshot().log.length, 300);
  await controller.poll(async () => view("qa", 349));
  assert.equal(controller.getSnapshot().job.seq, 350);
  await controller.poll(async () => view("qa", 351, [{seq: 350}, {seq: 351}, {seq: 351}]));
  assert.equal(controller.getSnapshot().log.length, 300);
  assert.equal(controller.getSnapshot().log.at(-1).seq, 351);
  assert.equal(new Set(controller.getSnapshot().log.map(e => e.seq)).size, 300);
});
