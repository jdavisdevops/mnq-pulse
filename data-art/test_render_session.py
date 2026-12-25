from datetime import datetime, timedelta
from unittest import TestCase

from render_session import complete_days, return_curve


class SessionTest(TestCase):
    def test_only_complete_weekdays_with_valid_prices_and_volumes(self):
        def day(start):
            return [(start + timedelta(minutes=i), 2, 1, 100.0) for i in range(960)]

        friday, saturday, monday, tuesday = [
            day(datetime(2025, 5, date)) for date in (2, 3, 5, 6)
        ]
        tuesday[42] = (*tuesday[42][:3], None)
        sessions, invalid = complete_days(monday[1:] + friday + saturday + tuesday)
        self.assertEqual(list(sessions), [friday[0][0].date()])
        self.assertEqual(len(next(iter(sessions.values()))), 960)
        self.assertEqual(invalid, 1)

    def test_return_curve_uses_original_cohort_and_excludes_early_matches(self):
        near = [(3, 100.0)] * 960
        near[510:525] = [(3, 101.0)] * 15
        never = [(3, 100.0)] * 960
        never[510:] = [(3, 101.0)] * 450
        curve = return_curve([near, never])
        self.assertEqual(curve[14:16], [0, 1])
        self.assertEqual(curve[-1], 1)
