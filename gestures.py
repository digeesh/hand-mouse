"""Camera-independent gesture recognition, calibration and cursor filtering."""
from dataclasses import dataclass
from math import hypot, isfinite
from time import monotonic


def distance(a, b):
    return hypot(a[0] - b[0], a[1] - b[1])


def valid_bounds(bounds):
    return (isinstance(bounds, (list, tuple)) and len(bounds) == 4
            and all(isinstance(v, (int, float)) and isfinite(v) for v in bounds)
            and 0 <= bounds[0] < bounds[2] <= 1
            and 0 <= bounds[1] < bounds[3] <= 1
            and bounds[2] - bounds[0] >= .18 and bounds[3] - bounds[1] >= .18)


def calibration_bounds(samples):
    """Fit a comfortable axis-aligned region from TL, TR, BR, BL samples."""
    if len(samples) != 4:
        return None
    tl, tr, br, bl = samples
    bounds = ((tl[0]+bl[0])/2, (tl[1]+tr[1])/2,
              (tr[0]+br[0])/2, (br[1]+bl[1])/2)
    if not valid_bounds(bounds):
        return None
    return bounds


@dataclass
class Result:
    mode: str = 'No hand'
    point: tuple | None = None
    left_down: bool = False
    right_click: bool = False
    scroll: int = 0
    pinch_ratio: float = 0.
    dwell_progress: float = 0.
    dwell_click: bool = False


class GestureEngine:
    def __init__(self):
        self.reset()

    def reset(self):
        self.left = False
        self.right = False
        self.scroll_y = None
        self.scroll_remainder = 0.
        self.filtered = None
        self.last_target = None
        self.last_time = None
        self.dwell_anchor = None
        self.dwell_start = None
        self.dwell_fired = False
        self.fist_since = None
        self.right_since = None

    def reset_dwell(self):
        self.dwell_anchor = None
        self.dwell_start = None
        self.dwell_fired = False

    def update(self, points, smoothing=.65, sensitivity=.12, *, adaptive=True,
               bounds=None, dwell=False, now=None, profile='classic'):
        now = monotonic() if now is None else now
        if points is None:
            self.reset()
            return Result()
        scale = max(distance(points[0], points[9]), .025)
        index_pinch = distance(points[4], points[8]) / scale
        middle_pinch = distance(points[4], points[12]) / scale
        pinch = index_pinch < (.42 if self.left else .30)
        pending = ''
        if profile == 'palm':
            # Wrist-relative extension works with either hand and moderate rotation.
            extended = [distance(points[tip], points[0]) >
                        1.12 * distance(points[tip-2], points[0])
                        for tip in (8, 12, 16, 20)]
            fist = not any(extended)
            if fist:
                if self.fist_since is None:
                    self.fist_since = now
            else:
                self.fist_since = None
            drag = fist and now-self.fist_since >= .18
            self.left = pinch or drag
            two_fingers = extended == [True, True, False, False] and not self.left
            if two_fingers:
                if self.right_since is None:
                    self.right_since = now
            else:
                self.right_since = None
            right_now = two_fingers and now-self.right_since >= .15
            scrolling = extended == [True, True, True, False] and not self.left
            if fist and not self.left:
                pending = 'Hold fist'
            elif two_fingers and not right_now:
                pending = 'Hold two fingers'
        else:
            self.fist_since = None
            self.right_since = None
            self.left = pinch
            right_now = middle_pinch < (.42 if self.right else .30) and not self.left
            index_up = points[8][1] < points[6][1]
            middle_up = points[12][1] < points[10][1]
            scrolling = index_up and middle_up and not self.left and not right_now
        right_click = right_now and not self.right
        self.right = right_now
        result = Result(left_down=self.left, right_click=right_click,
                        pinch_ratio=index_pinch)
        result.mode = ('Left drag / click' if self.left else 'Right click' if right_now
                       else 'Scroll' if scrolling else pending or 'Move')
        if scrolling:
            y = (points[8][1] + points[12][1]) / 2
            if self.scroll_y is not None:
                self.scroll_remainder += (self.scroll_y - y) * 32
                ticks = int(self.scroll_remainder)
                self.scroll_remainder -= ticks
                result.scroll = max(-4, min(4, ticks))
            self.scroll_y = y
            self.filtered = self.last_target = self.last_time = None
            self.reset_dwell()
            return result
        self.scroll_y = None
        self.scroll_remainder = 0.
        x, y = points[9] if profile == 'palm' else points[8]
        margin = max(.04, min(.30, sensitivity))
        l, t, r, b = bounds if valid_bounds(bounds) else (margin, margin, 1-margin, 1-margin)
        target = (max(0., min(1., (x-l)/(r-l))), max(0., min(1., (y-t)/(b-t))))
        if self.filtered is None:
            self.filtered = target
        else:
            dt = max(.008, min(.1, now - self.last_time))
            base = max(.12, min(1., 1.-smoothing))
            if adaptive and self.last_target is not None:
                speed = distance(target, self.last_target) / dt
                base = min(.90, base + min(.48, speed * .24))
            # Normalize the filter response to approximately 30 frames per second.
            alpha = 1 - (1-base) ** (dt * 30)
            self.filtered = tuple(a + alpha*(v-a) for a, v in zip(self.filtered, target))
        self.last_target, self.last_time = target, now
        result.point = self.filtered
        if dwell and result.mode == 'Move':
            if self.dwell_anchor is None or distance(self.filtered, self.dwell_anchor) > .018:
                self.dwell_anchor = self.filtered
                self.dwell_start = now
                self.dwell_fired = False
            result.dwell_progress = min(1., max(0., (now-self.dwell_start)/1.2))
            if result.dwell_progress >= 1 and not self.dwell_fired:
                result.dwell_click = True
                self.dwell_fired = True
        else:
            self.reset_dwell()
        return result
