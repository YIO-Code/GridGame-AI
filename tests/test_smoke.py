import csv
import gzip
import os
import unittest

from main import ROOT, START, build, batch, period, game


class Smoke(unittest.TestCase):
    def test_loop(self):
        self.assertFalse(period([("A", 0)]*2, "A"))
        self.assertEqual(period([("A", 0)]*3, "A"), 1)
        self.assertEqual(period([("A", 0), ("B", 1)]*3, "A"), 2)

    def test_archives(self):
        for agent, start in START.items():
            with self.subTest(agent=agent):
                build(agent)
                with gzip.open(ROOT / f"results/{agent}.csv.gz", "rt") as f:
                    ref = list(csv.reader(f))[1:11]
                for row, expected in zip(batch(agent, range(start, start+10), ROOT / "models"), ref):
                    self.assertEqual(list(map(str, row[:len(expected)])), expected)

    def test_manual(self):
        os.environ.update(SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        import pygame as pg
        pg.init()
        pg.event.post(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))
        game.play()
