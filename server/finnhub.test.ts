import { test } from "node:test";
import assert from "node:assert/strict";
import { fetchEconomicCalendar } from "./routes";

const unexpectedFetch: typeof fetch = async () => {
  throw new Error("fetch must not be called");
};

test("no API key means an empty calendar and no Finnhub call", async () => {
  assert.deepEqual(await fetchEconomicCalendar("", unexpectedFetch), []);
});
