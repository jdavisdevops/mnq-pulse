import { test } from "node:test";
import assert from "node:assert/strict";
import { publicSettings } from "./routes";

const KEY = "test-key-0123456789abcdefghijklmnopqrstuv";
const base = {
  id: "default",
  finnhubApiKey: KEY,
  alertSound: true,
  alertHighOnly: false,
  keywords: ["fomc"],
  pollingIntervalSeconds: 60,
};

test("settings response never contains the Finnhub key or any part of it", () => {
  const body = JSON.stringify(publicSettings(base as any));
  assert.ok(!body.includes(KEY.slice(0, 4)));
  assert.ok(!body.includes(KEY.slice(-4)));
  assert.ok(!("finnhubApiKey" in publicSettings(base as any)));
});

test("settings response says whether a key is set", () => {
  assert.equal(publicSettings(base as any).hasApiKey, true);
  assert.equal(publicSettings({ ...base, finnhubApiKey: "" } as any).hasApiKey, false);
});
