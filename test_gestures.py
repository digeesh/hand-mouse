import unittest
import tempfile
from pathlib import Path
from gestures import GestureEngine, calibration_bounds, valid_bounds
from settings import load_settings, save_settings


def hand():
    points = [(0.5, 0.7)] * 21
    points[0] = (0.5, 0.9)
    points[9] = (0.5, 0.6)
    points[4] = (0.2, 0.65)
    points[6] = (0.45, 0.5)
    points[8] = (0.45, 0.3)
    points[10] = (0.55, 0.4)
    points[12] = (0.55, 0.5)
    return points


class GestureTests(unittest.TestCase):
    def test_palm_profile(self):
        p = [(0.5,.8)] * 21
        p[0], p[9], p[4] = (.5,.9), (.5,.6), (.1,.65)
        for tip in (8,12,16,20):
            p[tip-2], p[tip] = (.5,.55), (.5,.2)
        e = GestureEngine()
        self.assertEqual(e.update(p, profile='palm', now=1).mode, 'Move')
        p[16] = p[20] = (.5,.75)
        self.assertFalse(e.update(p, profile='palm', now=2).right_click)
        self.assertTrue(e.update(p, profile='palm', now=2.2).right_click)
        self.assertFalse(e.update(p, profile='palm', now=2.4).right_click)
        p[8] = p[12] = (.5,.75)
        e.update(p, profile='palm', now=3)
        self.assertTrue(e.update(p, profile='palm', now=3.2).left_down)
        p[8] = (.8,.2)
        p[4] = p[8]
        self.assertTrue(e.update(p, profile='palm', now=4).left_down)

    def test_move_and_bounds(self):
        p = hand()
        p[8] = (-1, 2)
        result = GestureEngine().update(p)
        self.assertEqual(result.point, (0., 1.))

    def test_left_hold_release_and_tracking_loss(self):
        e = GestureEngine()
        p = hand()
        p[4] = p[8]
        self.assertTrue(e.update(p).left_down)
        self.assertTrue(e.update(p).left_down)
        self.assertFalse(e.update(None).left_down)
        self.assertFalse(e.left)

    def test_right_click_only_on_edge(self):
        e = GestureEngine()
        p = hand()
        p[4] = p[12]
        self.assertTrue(e.update(p).right_click)
        self.assertFalse(e.update(p).right_click)
        e.update(hand())
        self.assertTrue(e.update(p).right_click)

    def test_scroll(self):
        e = GestureEngine()
        p = hand()
        p[12] = (0.55, 0.25)
        self.assertEqual(e.update(p).mode, 'Scroll')
        p[8] = (0.45, 0.15)
        p[12] = (0.55, 0.10)
        self.assertGreater(e.update(p).scroll, 0)

    def test_calibration_and_mapping(self):
        bounds = calibration_bounds([(.2,.2), (.8,.2), (.8,.8), (.2,.8)])
        self.assertTrue(valid_bounds(bounds))
        p = hand()
        p[8] = (.2,.2)
        self.assertEqual(GestureEngine().update(p, bounds=bounds).point, (0.,0.))
        self.assertIsNone(calibration_bounds([(.8,.8),(.2,.8),(.2,.2),(.8,.2)]))
        self.assertFalse(valid_bounds([0,0,float('nan'),1]))

    def test_dwell_fires_once_and_rearms_after_motion(self):
        e = GestureEngine()
        p = hand()
        self.assertFalse(e.update(p, dwell=True, now=10).dwell_click)
        self.assertTrue(e.update(p, dwell=True, now=11.3).dwell_click)
        self.assertFalse(e.update(p, dwell=True, now=12).dwell_click)
        p[8] = (.75,.3)
        e.update(p, dwell=True, now=12.1)
        self.assertTrue(e.update(p, dwell=True, now=13.5).dwell_click)
        self.assertFalse(e.update(None, dwell=True, now=14).dwell_click)

    def test_adaptive_response_and_settings(self):
        p = hand()
        fast, fixed = GestureEngine(), GestureEngine()
        fast.update(p, now=1)
        fixed.update(p, adaptive=False, now=1)
        p[8] = (.75,.3)
        a = fast.update(p, now=1.03).point
        b = fixed.update(p, adaptive=False, now=1.03).point
        self.assertGreater(a[0], b[0])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'settings.json'
            prefs = load_settings(path)
            prefs.update(dwell=True, bounds=[.2,.2,.8,.8])
            save_settings(prefs, path)
            self.assertEqual(load_settings(path), prefs)
            path.write_text('invalid', encoding='utf-8')
            self.assertFalse(load_settings(path)['dwell'])


if __name__ == '__main__':
    unittest.main()
