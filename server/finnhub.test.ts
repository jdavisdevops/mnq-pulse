import { test } from "node:test";
import assert from "node:assert/strict";
import { fetchEconomicCalendar, fetchFinnhubNews, NEWS_CATEGORIES, NEWS_TICKERS } from "./routes";

const unexpectedFetch: typeof fetch = async () => {
  throw new Error("fetch must not be called");
};

test("no API key means an empty calendar and no Finnhub call", async () => {
  assert.deepEqual(await fetchEconomicCalendar("", unexpectedFetch), []);
});

test("news fetch requests every configured category and ticker, once each", async () => {
  const requested: string[] = [];
  const recordingFetch: typeof fetch = async (input) => {
    const url = new URL(String(input));
    requested.push(url.searchParams.get("category") ?? url.searchParams.get("symbol") ?? "");
    return new Response("[]", { status: 200 });
  };
  await fetchFinnhubNews("test-key", recordingFetch);
  assert.deepEqual(requested.sort(), [...NEWS_CATEGORIES, ...NEWS_TICKERS].sort());
});
