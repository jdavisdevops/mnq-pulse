# Event ripples

Two years of MNQ as a river of light, left to right, on black. Public events hit the river as rings. Gold where that session rose, crimson where it fell, pale silver where it barely moved. The left third is a knot: the election, then the tariff spring, rings inside rings. Toward the right the river itself brightens, because the contract is simply worth more. Small silver rings are FOMC days the tape shrugged off. The large ones are the days it did not.

The still is the whole score at rest, every impulse drawn. The loop fires them in order — a ring is born, opens, and is gone — while the current scrolls. Sixteen seconds, and the phase wraps without a cut.

## Data

Same canonical 1-minute store as the cycle piece, read in place:

`/home/jdavis/hyperion/signals/data/processed/deep_signed_5yr_canonical/mnq_1m_signed_flow_continuous.parquet`

UTC sessions with at least 180 minutes, **2024-11-05 through 2026-11-10** (521 sessions). Close goes from 20344 to 27902.

`events.csv` has 34 rows: `date`, `type`, `sentiment`, `label`. Sentiment is the session's own close-to-close return, not a headline. At least +0.8% is `positive`, at least −0.8% is `negative`, otherwise `neutral`. If the calendar day did not trade, the next session is used.

Named dates:

- FOMC decision days (the second day of each meeting) from the Federal Reserve calendar.
- US presidential election (2024-11-06), inauguration (2025-01-20), the DeepSeek session (2025-01-27).
- Tariff dates on the public record: Liberation Day (2025-04-02), the 90-day pause (2025-04-09), the US–China truce (2025-05-12), the trade-court block (2025-05-28), the appeals-court ruling (2025-08-29), and the Supreme Court decision (2026-02-20).

Eight further rows are tape, not headlines. They are the largest remaining sessions with a move of at least 3.5%, and none of them sit within three sessions of a named event. Those are labeled `Risk-on surge` or `Risk-off break`. The field that draws the river is smoothed over 8 sessions so a single day is not a stripe. The event dates are not smoothed.

## Mapping

| Visual | Market property |
| --- | --- |
| Position along the river | Time |
| Luminance of the water | Price level inside this window (value), and volume |
| Warmth versus coolness of the water | Signed volume, buy minus sell. Demand runs warm, supply runs cool |
| Thickness | Volume |
| Torn edge | 10-session realized volatility |
| Slight rise and fall of the centerline | Cumulative log return, capped. It is a drift, not an axis |
| Ring color | Session sentiment |
| Ring size | Absolute return. A 4.5% move saturates |
| Ring shape | FOMC is smaller and round. Geopolitical events are wider ellipses. Sentiment shocks are a soft disk plus one ring |

Of the 17 FOMC days in the window, 10 are neutral, 4 positive, 3 negative. The election session is positive (+2.7%). Liberation Day is negative. The April 9 pause is positive and is the largest ring on the river (+13.7% that session).

## Push next

- Move each ring's center off the river by that day's signed volume, so demand kicks the impulse up and supply kicks it down.
- Mark contract rolls as a third shape — a thin standing wave — so a roll reads as structure rather than as a jump in the water.
- Replace the modular firing with a camera that drifts along the river, each impulse living a few seconds of screen time as the view arrives.
