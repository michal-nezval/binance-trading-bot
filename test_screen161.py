import unittest
import score161 as s


class Clock(unittest.TestCase):
    def test_prefix_independence(self):
        early=dict(take=True,immediate=20)
        late=dict(take=True,immediate=25)
        for group in (dict(broad2=early),dict(broad2=early,broad3=late)):
            self.assertIs(s.choose(group,"sequence"),early)
        self.assertIs(s.choose(group,"base"),late)

    def test_rejection(self):
        group=dict(broad2=dict(take=False),broad3=dict(take=True))
        self.assertIs(s.choose(group,"sequence"),group["broad3"])
        self.assertIsNone(s.choose(group,"only2"))
        self.assertIs(s.choose(group,"always2"),group["broad2"])
        group["broad3"]["take"]=False
        self.assertIsNone(s.choose(group,"sequence"))
