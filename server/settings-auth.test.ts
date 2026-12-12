import { test } from "node:test";
import assert from "node:assert/strict";
import express from "express";
import type { AddressInfo } from "node:net";
import { registerRoutes, SETTINGS_TOKEN_HEADER } from "./routes";
import { storage } from "./storage";

const TOKEN = "write-token-for-tests";

async function withServer(run: (base: string) => Promise<void>) {
  const app = express();
  app.use(express.json());
  await registerRoutes(null as never, app);
  const server = app.listen(0);
  try {
    await run(`http://127.0.0.1:${(server.address() as AddressInfo).port}`);
  } finally {
    server.close();
  }
}

function post(base: string, body: object, token?: string) {
  return fetch(`${base}/api/settings`, {
    method: "POST",
    headers: { "content-type": "application/json", ...(token ? { [SETTINGS_TOKEN_HEADER]: token } : {}) },
    body: JSON.stringify(body),
  });
}

test("unauthenticated settings write is refused and changes nothing", async () => {
  process.env.SETTINGS_WRITE_TOKEN = TOKEN;
  const before = await storage.getSettings();
  await withServer(async base => {
    assert.equal((await post(base, { alertSound: !before.alertSound, finnhubApiKey: "attacker" })).status, 401);
    assert.equal((await post(base, { alertSound: !before.alertSound }, "wrong")).status, 401);
  });
  assert.deepEqual(await storage.getSettings(), before);
});

test("settings write fails closed when no token is configured", async () => {
  delete process.env.SETTINGS_WRITE_TOKEN;
  const before = await storage.getSettings();
  await withServer(async base => {
    assert.equal((await post(base, { alertSound: !before.alertSound })).status, 401);
    assert.equal((await post(base, { alertSound: !before.alertSound }, "")).status, 401);
  });
  assert.deepEqual(await storage.getSettings(), before);
});

test("settings write with the right token is accepted and GET never returns the key", async () => {
  process.env.SETTINGS_WRITE_TOKEN = TOKEN;
  const before = await storage.getSettings();
  await withServer(async base => {
    const res = await post(base, { alertHighOnly: !before.alertHighOnly, finnhubApiKey: "k-1234567890" }, TOKEN);
    assert.equal(res.status, 200);
    const read = await (await fetch(`${base}/api/settings`)).text();
    assert.ok(!read.includes("k-1234567890"));
    assert.equal(JSON.parse(read).alertHighOnly, !before.alertHighOnly);
  });
  await storage.updateSettings(before);
});
