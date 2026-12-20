import unittest

from regime26 import DAY, context, stamp


class MarketContext(unittest.TestCase):
    day = stamp("2024-04-20")

    def history(self, step):
        return {self.day - i * DAY: 500 - step * i for i in range(1, 211)}

    def test_trend_and_lookahead(self):
        for step, phase in [(1, "bull"), (-1, "bear"), (0, "mixed")]:
            history = self.history(step)
            result = context(self.day, history)
            self.assertEqual(result[0], phase)
            history.update({self.day: 1, self.day + DAY: 1e9})
            self.assertEqual(context(self.day, history), result)

    def test_halving_only_after_completed_day(self):
        history = self.history(1)
        history[self.day] = 500
        self.assertEqual(context(self.day, history)[-1],
                         (self.day - stamp("2020-05-11")) // DAY)
        self.assertEqual(context(self.day + DAY, history)[-1], 1)

    def test_missing_data(self):
        history = self.history(1)
        del history[self.day - DAY]
        self.assertIsNone(context(self.day, history))
        history = self.history(1)
        for i in range(2, 13):
            del history[self.day - i * DAY]
        self.assertIsNone(context(self.day, history))

    def test_gap_not_counted_as_one_day_move(self):
        history = {self.day - i * DAY: 100 if i < 10 else 200 for i in range(1, 211)}
        del history[self.day - 10 * DAY]
        self.assertEqual(context(self.day, history)[3], 0)
