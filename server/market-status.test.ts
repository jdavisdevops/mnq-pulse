import { test } from "node:test";
import assert from "node:assert/strict";
import { marketStatus } from "./market-status";

test("winter date uses CST (UTC-6): 14:45 UTC is 08:45 CT, inside RTH", () => {
  const s = marketStatus(new Date("2026-01-14T14:45:00Z"));
  assert.equal(s.ctTime, "08:45 CT");
  assert.equal(s.isRTH, true);
  assert.equal(s.alertZone, true);
});

test("winter date: 14:15 UTC is 08:15 CT, pre-market", () => {
  const s = marketStatus(new Date("2026-01-14T14:15:00Z"));
  assert.equal(s.isPreMarket, true);
  assert.equal(s.isRTH, false);
});

test("summer date uses CDT (UTC-5): 13:45 UTC is 08:45 CT, inside RTH", () => {
  const s = marketStatus(new Date("2026-07-15T13:45:00Z"));
  assert.equal(s.ctTime, "08:45 CT");
  assert.equal(s.isRTH, true);
});

test("summer date: 20:20 UTC is 15:20 CT, Globex break", () => {
  const s = marketStatus(new Date("2026-07-15T20:20:00Z"));
  assert.equal(s.isGlobexBreak, true);
  assert.equal(s.alertZone, false);
});

test("weekend comes from the CT day: Saturday 02:00 UTC is still Friday in CT", () => {
  const s = marketStatus(new Date("2026-01-17T02:00:00Z"));
  assert.equal(s.ctTime, "20:00 CT");
  assert.equal(s.isWeekend, false);
});

test("Saturday in CT is the weekend", () => {
  const s = marketStatus(new Date("2026-01-17T16:00:00Z"));
  assert.equal(s.isWeekend, true);
  assert.equal(s.isRTH, false);
});
