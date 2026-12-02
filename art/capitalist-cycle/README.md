# Capitalist cycle

A five-year MNQ clock. Time runs clockwise around a dark pupil. The ring is woven: amber where the advance is still accelerating, white-gold where it is rolling over, crimson where it is falling, teal where the fall is losing force. Shock days throw short flares off the outside of the ring. A gap at noon is the cut between the first session and the last — June 2021 and November 2026 are not the same moment, so the circle does not pretend they are.

The still is the whole clock, evenly lit. The loop sends one light around the ring, scrolls the weave, and lets the body breathe. Fifteen seconds, then it is back where it started.

## Data

Canonical 1-minute store, read in place and not copied:

`/home/jdavis/hyperion/signals/data/processed/deep_signed_5yr_canonical/mnq_1m_signed_flow_continuous.parquet`

Folded to UTC days. Days with fewer than 180 minutes are dropped (weekends and broken sessions). That leaves **1334 sessions, 2021-06-21 through 2026-11-10**. Close goes from 14135 to 27902.

## Mapping

The clock is a momentum–acceleration quadrant, on a quarterly scale so a regime is a band you can see from across a room, not a hairline.

- 60-session log-price momentum, smoothed over 10 sessions
- 15-session change of that momentum
- Up and accelerating: **expansion**, amber
- Up and decelerating: **peak**, white-gold
- Down and still falling: **contraction**, crimson
- Down but turning: **recovery**, teal

Decisive regimes burn hotter. The first 75 sessions are warmup and stay dark.

| Visual | Market property |
| --- | --- |
| Angle, clockwise from the noon gap | Time |
| Hue | Cycle phase |
| Brightness and thickness of the weave | How decisive the phase is, and session volume |
| Warp of the threads, length of the outer flares | 20-session realized volatility, and the size of the day's log return |
| Noon gap | The seam between the first session and the last |

On the active sessions the clock spends about 49% in expansion, 19% at the peak, 20% in contraction, 12% in recovery. The known stretches land where they should: 2022 is 63% contraction, 2023–2024 is 63% expansion, and the tariff spring of 2025 (March 15–May 15) is 77% contraction.

## Push next

- A second, inner ring on a 10-session clock, so the fast weather sits inside the slow season.
- Drive flare direction from signed volume (`delta` in the same store): demand leans the prominence one way, supply the other.
- Render the same field at 4K and let the noon gap become a year-mark only at contract rolls, using the `contract` column, instead of one cut for the whole history.
