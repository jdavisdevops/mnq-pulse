const RTH_OPEN = 8 * 60 + 30;
const RTH_CLOSE = 15 * 60;
const PRE_MARKET_START = 8 * 60;
const GLOBEX_BREAK_START = 15 * 60 + 15;
const GLOBEX_BREAK_END = 15 * 60 + 30;

const centralClock = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/Chicago",
  weekday: "short",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

export function centralTime(now: Date): { weekday: string; hour: number; minute: number } {
  const parts = Object.fromEntries(centralClock.formatToParts(now).map(p => [p.type, p.value]));
  return { weekday: parts.weekday, hour: Number(parts.hour), minute: Number(parts.minute) };
}

export function marketStatus(now: Date) {
  const { weekday, hour, minute } = centralTime(now);
  const ctTotalMin = hour * 60 + minute;

  const isWeekend = weekday === "Sat" || weekday === "Sun";

  const isRTH = !isWeekend && ctTotalMin >= RTH_OPEN && ctTotalMin < RTH_CLOSE;
  const isPreMarket = !isWeekend && ctTotalMin >= PRE_MARKET_START && ctTotalMin < RTH_OPEN;
  const isGlobexBreak = !isWeekend && ctTotalMin >= GLOBEX_BREAK_START && ctTotalMin < GLOBEX_BREAK_END;

  const alertZone = isRTH || isPreMarket;

  return {
    isRTH,
    isPreMarket,
    isGlobexBreak,
    isWeekend,
    alertZone,
    ctTime: `${String(hour).padStart(2, "0")}:${String(minute).padStart(2, "0")} CT`,
    message: isWeekend
      ? "Weekend — Markets Closed"
      : isGlobexBreak
      ? "Globex Break (3:15-3:30 CT)"
      : isRTH
      ? "RTH Active — 8:30-15:00 CT"
      : isPreMarket
      ? "Pre-Market — 8:00-8:30 CT"
      : "Extended Hours (Globex)",
  };
}
