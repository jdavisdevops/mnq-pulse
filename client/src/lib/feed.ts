import { useCallback, useSyncExternalStore } from "react";
import { useQuery } from "@tanstack/react-query";
import type { InsertNewsItem, InsertCalendarEvent } from "@shared/schema";

export type FeedNews = InsertNewsItem;
export type FeedCalendarEvent = InsertCalendarEvent;

export interface Feed {
  generatedAt: string;
  count: number;
  hasApiKey: boolean;
  errors: string[];
  news: FeedNews[];
  calendar: FeedCalendarEvent[];
}

const READ_KEY = "mnq-pulse:read-ids";
const ALERTED_KEY = "mnq-pulse:alerted-ids";
const MAX_REMEMBERED = 1000;

const listeners = new Set<() => void>();
let cachedRaw: string | null = null;
let cachedSet: ReadonlySet<string> = new Set();

function load(key: string): string[] {
  try {
    const parsed = JSON.parse(localStorage.getItem(key) ?? "[]");
    return Array.isArray(parsed) ? parsed.filter((v): v is string => typeof v === "string") : [];
  } catch {
    return [];
  }
}

function save(key: string, ids: Iterable<string>) {
  localStorage.setItem(key, JSON.stringify(Array.from(ids).slice(-MAX_REMEMBERED)));
  listeners.forEach(l => l());
}

function readSnapshot(): ReadonlySet<string> {
  const raw = localStorage.getItem(READ_KEY);
  if (raw !== cachedRaw) {
    cachedRaw = raw;
    cachedSet = new Set(load(READ_KEY));
  }
  return cachedSet;
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  window.addEventListener("storage", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}

export function useReadIds() {
  const readIds = useSyncExternalStore(subscribe, readSnapshot);
  const markRead = useCallback((id: string) => save(READ_KEY, new Set(load(READ_KEY).concat(id))), []);
  const markAllRead = useCallback((ids: string[]) => save(READ_KEY, new Set(load(READ_KEY).concat(ids))), []);
  return { readIds, markRead, markAllRead };
}

export function takeUnalerted(items: FeedNews[]): FeedNews[] {
  const known = localStorage.getItem(ALERTED_KEY) !== null;
  const alerted = new Set(load(ALERTED_KEY));
  const fresh = items.filter(n => !alerted.has(n.id));
  if (fresh.length > 0) save(ALERTED_KEY, Array.from(alerted).concat(fresh.map(n => n.id)));
  return known ? fresh : [];
}

export function useFeed(pollingIntervalSeconds: number | undefined) {
  return useQuery<Feed>({
    queryKey: ["/api/feed"],
    refetchInterval: (pollingIntervalSeconds ?? 15) * 1000,
    queryFn: async () => {
      const res = await fetch("/api/feed?limit=100");
      if (!res.ok) throw new Error(`${res.status}: ${await res.text()}`);
      return res.json();
    },
  });
}
