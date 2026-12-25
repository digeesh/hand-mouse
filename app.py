"""HandMouse Studio — local camera pointer for Windows."""
import ctypes
from ctypes import wintypes
from collections import deque
import os
import sys
from statistics import median
from time import monotonic
import tkinter as tk
from tkinter import ttk

import cv2
import mediapipe as mp
from PIL import Image, ImageTk, ImageOps
from gestures import GestureEngine, calibration_bounds
from settings import load_settings, save_settings


class WindowsPointer:
    def __init__(self):
        self.api = ctypes.windll.user32
        try:
            self.api.SetProcessDPIAware()
        except AttributeError:
            pass
        self.width = self.api.GetSystemMetrics(0)
        self.height = self.api.GetSystemMetrics(1)
        self.held = False

    def key(self, code):
        return bool(self.api.GetAsyncKeyState(code) & 0x8000)

    def corner(self):
        p = wintypes.POINT()
        self.api.GetCursorPos(ctypes.byref(p))
        return p.x <= 3 and p.y <= 3

    def move(self, point):
        x = max(8, min(self.width-1, round(point[0]*(self.width-1))))
        y = max(0, min(self.height-1, round(point[1]*(self.height-1))))
        self.api.SetCursorPos(x, y)

    def event(self, flag, data=0):
        self.api.mouse_event(flag, 0, 0, data & 0xffffffff, 0)

    def left(self, down):
        if down != self.held:
            self.event(0x0002 if down else 0x0004)
            self.held = down

    def right(self):
        self.event(0x0008)
        self.event(0x0010)

    def scroll(self, ticks):
        self.event(0x0800, ticks*120)


class HandMouse:
    BG = '#0b1020'
    PANEL = '#141a30'
    CARD = '#22243f'
    TEXT = '#f3f2ff'
    MUTED = '#b4bdd7'
    ACCENT = '#a44dff'
    AMBER = '#ffb86b'
    CORNERS = ('top left', 'top right', 'bottom right', 'bottom left')

    def __init__(self, root):
        self.root = root
        root.title('GestureMouse | Hand gesture control')
        root.configure(bg=self.BG)
        root.geometry('1200x780')
        root.minsize(980, 690)
        self.pointer = WindowsPointer()
        self.engine = GestureEngine()
        self.prefs = load_settings()
        self.camera_index = tk.StringVar(value=self.prefs['camera'])
        self.profile = tk.StringVar(value=self.prefs['profile'])
        self.smoothing = tk.DoubleVar(value=self.prefs['smoothing'])
        self.margin = tk.DoubleVar(value=self.prefs['margin'])
        self.adaptive = tk.BooleanVar(value=self.prefs['adaptive'])
        self.dwell = tk.BooleanVar(value=self.prefs['dwell'])
        self.bounds = self.prefs['bounds']
        self.enabled = self.armed = self.closed = False
        self.cap = None
        self.keys = {}
        self.calibration = None
        self.samples = deque(maxlen=20)
        self.last_frame = self.fps = 0.
        self.status = tk.StringVar(value='Preview mode')
        self.gesture = tk.StringVar(value='No hand')
        self.tracking = tk.StringVar(value='● Starting camera')
        self.fps_text = tk.StringVar(value='— FPS')
        self.pinch_text = tk.StringVar(value='—')
        self.cal_text = tk.StringVar(value='Calibrate reach')
        self.hands = mp.solutions.hands.Hands(
            static_image_mode=False, max_num_hands=1,
            min_detection_confidence=.6, min_tracking_confidence=.6)
        self.build_ui()
        root.protocol('WM_DELETE_WINDOW', self.close)
        self.open_camera()
        root.after(15, self.tick)

    def label(self, parent, text, size=10, color=None, **kw):
        return tk.Label(parent, text=text, bg=parent.cget('bg'),
                        fg=color or self.TEXT, font=('Segoe UI', size), **kw)

    def button(self, parent, text, command, **kw):
        return tk.Button(parent, text=text, command=command, bg=self.CARD,
                         fg=self.TEXT, activebackground='#304757', activeforeground=self.TEXT,
                         relief='flat', bd=0, cursor='hand2', padx=9, pady=5, **kw)

    def hand_icon(self, parent, size, color):
        canvas = tk.Canvas(parent, width=size, height=size, bg=parent.cget('bg'),
                           highlightthickness=0)
        outline = [(13,26),(13,10),(14,7),(18,7),(19,10),(19,19),(19,5),
                   (21,3),(24,4),(25,7),(25,19),(25,8),(28,7),(30,9),
                   (30,22),(31,14),(34,13),(36,16),(35,29),(33,36),
                   (28,42),(19,44),(12,41),(8,35),(3,29),(3,26),(6,24),(10,26),(13,29)]
        scale = size/48
        coords = [v*scale for point in outline for v in point]
        canvas.create_line(*coords, fill=color, width=max(2,size/15),
                           smooth=True, splinesteps=16, capstyle='round', joinstyle='round')
        return canvas

    def build_ui(self):
        header = tk.Frame(self.root, bg=self.BG)
        header.pack(fill='x', padx=24, pady=(12, 9))
        self.hand_icon(header, 36, self.ACCENT).pack(side='left')
        self.label(header, ' Gesture', 19, self.TEXT).pack(side='left')
        self.label(header, 'Mouse', 19, self.ACCENT).pack(side='left')
        self.camera_badge = tk.Label(header, textvariable=self.tracking, bg=self.BG,
                                     fg=self.ACCENT, font=('Segoe UI Semibold', 10))
        self.camera_badge.pack(side='right')
        nav = tk.Frame(header, bg=self.BG)
        nav.pack(side='left', padx=35)
        self.nav_buttons = {}
        for page in ('Home', 'About', 'Features', 'Settings'):
            button = self.button(nav, page, lambda p=page: self.show_page(p))
            button.pack(side='left', padx=(0, 7))
            self.nav_buttons[page] = button
        tk.Frame(self.root, bg='#7134bd', height=2).pack(fill='x')
        hero = tk.Frame(self.root, bg=self.BG)
        hero.pack(fill='x', pady=(12, 14))
        title = tk.Frame(hero, bg=self.BG)
        title.pack()
        self.hand_icon(title, 46, '#819bff').pack(side='left', padx=(0, 10))
        for words, color in [('Mouse ', self.TEXT), ('Hand Gesture ', self.ACCENT),
                             ('Control', self.TEXT)]:
            tk.Label(title, text=words, bg=self.BG, fg=color,
                     font=('Segoe UI Semibold', 26)).pack(side='left')
        self.label(hero, 'Control your pointer with your hand and camera', 12, self.MUTED).pack()
        body = tk.Frame(self.root, bg=self.BG)
        body.pack(fill='both', expand=True, padx=24)
        feed = tk.Frame(body, bg=self.PANEL, padx=10, pady=10,
                        highlightbackground='#413575', highlightthickness=1)
        feed.pack(side='left', fill='both', expand=True)
        top = tk.Frame(feed, bg=self.PANEL)
        top.pack(fill='x', pady=(0, 8))
        self.label(top, '▣  Webcam Feed', 12, self.TEXT).pack(side='left')
        tk.Label(top, textvariable=self.fps_text, bg=self.PANEL, fg=self.ACCENT,
                 font=('Segoe UI', 10)).pack(side='right')
        self.preview = tk.Label(feed, bg='#080c18', width=52, height=20,
                                text='Camera preview', fg=self.MUTED)
        self.preview.pack(fill='both', expand=True)
        metrics = tk.Frame(feed, bg=self.PANEL)
        metrics.pack(fill='x', pady=(8, 0))
        for title, variable in [('GESTURE', self.gesture), ('PINCH RATIO', self.pinch_text)]:
            card = tk.Frame(metrics, bg=self.CARD, padx=9, pady=6)
            card.pack(side='left', fill='x', expand=True, padx=3)
            self.label(card, title, 8, self.MUTED).pack(anchor='w')
            tk.Label(card, textvariable=variable, bg=self.CARD, fg=self.ACCENT,
                     font=('Segoe UI Semibold', 10)).pack(anchor='w')
        self.sidebar = tk.Frame(body, bg=self.BG, width=255)
        self.sidebar.pack(side='right', fill='y', padx=(14, 0))
        self.sidebar.pack_propagate(False)
        self.pages = {}
        for page in self.nav_buttons:
            self.pages[page] = tk.Frame(self.sidebar, bg=self.BG)
        home = self.pages['Home']
        action = self.card(home, 'Current Action')
        action_box = tk.Frame(action, bg=self.CARD, padx=10, pady=8)
        action_box.pack(fill='x', pady=(6, 0))
        tk.Label(action_box, textvariable=self.gesture, bg=self.CARD, fg=self.ACCENT,
                 font=('Segoe UI Semibold', 15)).pack(anchor='w')
        tk.Label(action_box, textvariable=self.status, bg=self.CARD, fg=self.MUTED,
                 wraplength=205, justify='left', font=('Segoe UI', 9)).pack(anchor='w')
        self.toggle = self.button(action, 'Enable mouse · F8', self.toggle_mouse)
        self.toggle.configure(bg=self.ACCENT, fg='#ffffff')
        self.toggle.pack(fill='x', pady=(8, 0))
        controls = self.card(home, 'Gesture Controls')
        self.control_lines = []
        for _ in range(5):
            label = self.label(controls, '', 9, self.MUTED)
            label.pack(anchor='w', pady=2)
            self.control_lines.append(label)
        self.refresh_controls()
        tips = self.card(home, 'Tips')
        self.label(tips, 'Keep your hand visible in good light. Esc pauses control.',
                   9, self.MUTED, wraplength=210, justify='left').pack(anchor='w')
        about = self.card(self.pages['About'], 'About GestureMouse')
        self.label(about, 'Camera-based pointer control for Windows. Hand tracking runs locally on your device.',
                   10, self.MUTED, wraplength=210, justify='left').pack(anchor='w')
        features = self.card(self.pages['Features'], 'Studio Features')
        for line in ('Adaptive motion filtering', 'Four-point reach calibration',
                     'Optional dwell clicking', 'Live tracking diagnostics',
                     'Local preference storage', 'Tracking-loss safety'):
            self.label(features, '✦  ' + line, 10, self.MUTED).pack(anchor='w', pady=4)
        panel = self.card(self.pages['Settings'], 'Motion Settings')
        self.label(panel, 'Gesture profile', 9, self.MUTED).pack(anchor='w')
        profile_select = ttk.Combobox(panel, textvariable=self.profile,
                         values=('palm','classic'), state='readonly', width=15)
        profile_select.pack(fill='x', pady=(0, 4))
        profile_select.bind('<<ComboboxSelected>>', self.profile_changed)
        self.add_scale(panel, 'Smoothing', self.smoothing, .1, .88)
        self.add_scale(panel, 'Edge reach', self.margin, .04, .30)
        for text, variable in [('Adaptive response', self.adaptive),
                               ('Dwell click · 1.2 s', self.dwell)]:
            tk.Checkbutton(panel, text=text, variable=variable, command=self.tuning_changed,
                           bg=self.PANEL, fg=self.TEXT, activebackground=self.PANEL,
                           activeforeground=self.TEXT, selectcolor=self.CARD,
                           font=('Segoe UI', 9)).pack(anchor='w')
        self.cal_button = self.button(panel, 'Calibrate reach', self.calibrate)
        self.cal_button.pack(fill='x', pady=(7, 0))
        self.cancel_button = self.button(panel, 'Cancel calibration', self.cancel_calibration)
        tk.Label(panel, textvariable=self.status, bg=self.PANEL, fg=self.MUTED,
                 wraplength=210, justify='left', font=('Segoe UI', 9)).pack(anchor='w', pady=(5, 0))
        self.label(panel, 'Camera source', 9, self.MUTED).pack(anchor='w', pady=(6, 0))
        row = tk.Frame(panel, bg=self.PANEL)
        row.pack(fill='x', pady=(7, 0))
        ttk.Combobox(row, textvariable=self.camera_index, values=('0','1','2','3'),
                     width=3, state='readonly').pack(side='left')
        self.button(row, 'Restart camera', self.open_camera).pack(side='left', padx=5)
        footer = tk.Frame(self.root, bg=self.BG)
        footer.pack(fill='x', padx=24, pady=10)
        self.label(footer, 'GestureMouse  ·  Vision control', 10, self.MUTED).pack(side='left')
        self.label(footer, 'F8  Toggle   ·   Esc  Pause', 10, self.MUTED).pack(side='right')
        self.show_page('Home')

    def card(self, parent, title):
        card = tk.Frame(parent, bg=self.PANEL, padx=12, pady=10,
                        highlightbackground='#413575', highlightthickness=1)
        card.pack(fill='x', pady=(0, 9))
        self.label(card, title, 12, self.ACCENT).pack(anchor='w', pady=(0, 5))
        return card

    def show_page(self, page):
        for name, frame in self.pages.items():
            frame.pack_forget()
            self.nav_buttons[name].configure(bg=self.ACCENT if name == page else self.CARD,
                                             fg='#ffffff' if name == page else self.TEXT)
        self.pages[page].pack(fill='both', expand=True)

    def add_scale(self, parent, title, var, low, high):
        self.label(parent, title, 9, self.MUTED).pack(anchor='w')
        tk.Scale(parent, from_=low, to=high, resolution=.01, orient='horizontal',
                 variable=var, bg=self.PANEL, fg=self.TEXT, highlightthickness=0,
                 troughcolor=self.CARD, length=205, sliderlength=15,
                 command=lambda _: self.tuning_changed()).pack(fill='x')

    def tuning_changed(self):
        self.pointer.left(False)
        self.engine.reset()

    def refresh_controls(self):
        lines = (('Open palm  →  Move', 'Pinch  →  Click', 'Two fingers  →  Right click',
                  'Fist  →  Drag', 'Three fingers  →  Scroll') if self.profile.get() == 'palm'
                 else ('Index finger  →  Move', 'Thumb + index  →  Click / drag',
                       'Thumb + middle  →  Right click', 'Two fingers up  →  Scroll', ''))
        for label, line in zip(self.control_lines, lines):
            label.configure(text=line)

    def profile_changed(self, _=None):
        self.pause()
        if self.calibration is not None:
            self.cancel_calibration()
        self.bounds = None
        self.samples.clear()
        self.refresh_controls()
        self.status.set('Gesture profile changed · calibrate your reach')

    def pause(self):
        self.enabled = self.armed = False
        self.pointer.left(False)
        self.engine.reset()
        self.toggle.configure(text='Enable mouse  ·  F8', bg=self.ACCENT, fg='#ffffff')
        self.status.set('Preview mode · pointer paused')

    def toggle_mouse(self):
        if self.calibration is not None:
            return
        if self.enabled:
            self.pause()
        elif self.cap is not None and self.cap.isOpened():
            self.engine.reset()
            self.enabled = True
            self.armed = False
            self.toggle.configure(text='Pause mouse  ·  F8', bg=self.AMBER, fg=self.BG)
            self.status.set('Show a relaxed hand to arm control')

    def calibrate(self):
        if self.calibration is None:
            self.pause()
            self.calibration = []
            self.samples.clear()
            self.cal_button.configure(text='Capture top left · F9')
            self.cancel_button.pack(fill='x', after=self.cal_button, pady=(3, 0))
            self.status.set('Move your hand to your comfortable top-left reach, then press F9')
            return
        if not self.samples or monotonic()-self.samples[-1][0] > .5:
            self.status.set('Show your hand before capturing')
            return
        recent = [p for t,p in self.samples if monotonic()-t < .5]
        point = tuple(median(p[i] for p in recent) for i in (0,1))
        self.calibration.append(point)
        if len(self.calibration) == 4:
            bounds = calibration_bounds(self.calibration)
            self.calibration = None
            self.cancel_button.pack_forget()
            self.cal_button.configure(text='Calibrate reach')
            if bounds:
                self.bounds = bounds
                self.persist()
                self.status.set('Calibration saved · pointer paused')
            else:
                self.status.set('Reach was too small or reversed · calibrate again')
        else:
            corner = self.CORNERS[len(self.calibration)]
            self.cal_button.configure(text=f'Capture {corner} · F9')
            self.status.set(f'Move your hand to your comfortable {corner} reach, then press F9')

    def cancel_calibration(self):
        self.calibration = None
        self.cancel_button.pack_forget()
        self.cal_button.configure(text='Calibrate reach')
        self.status.set('Calibration canceled · pointer paused')

    def persist(self):
        try:
            save_settings(dict(smoothing=self.smoothing.get(), margin=self.margin.get(),
                               adaptive=self.adaptive.get(), dwell=self.dwell.get(),
                               camera=self.camera_index.get(), bounds=self.bounds,
                               profile=self.profile.get()))
        except OSError as exc:
            self.status.set(f'Settings could not be saved · {exc}')

    def open_camera(self):
        self.pause()
        if self.calibration is not None:
            self.cancel_calibration()
        if self.cap is not None:
            self.cap.release()
        index = int(self.camera_index.get())
        if getattr(self, 'active_camera', index) != index:
            self.bounds = None
        self.active_camera = index
        self.cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            self.cap.release()
            self.cap = cv2.VideoCapture(index)
        if self.cap.isOpened():
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)
        else:
            self.status.set('Camera unavailable · select another source')

    def edge(self, code):
        down = self.pointer.key(code)
        was = self.keys.get(code, False)
        self.keys[code] = down
        return down and not was

    def overlay(self, frame, result):
        h, w = frame.shape[:2]
        m = self.margin.get()
        l,t,r,b = self.bounds or (m,m,1-m,1-m)
        if self.calibration is not None:
            cv2.rectangle(frame, (int(w*l),int(h*t)), (int(w*r),int(h*b)), (220,95,170), 1)
            text = 'CALIBRATE: ' + self.CORNERS[len(self.calibration)].upper() + '  [F9]'
            cv2.putText(frame, text, (12, 25), cv2.FONT_HERSHEY_SIMPLEX, .58, (125,220,85), 2)
        elif result and result.dwell_progress > 0:
            cv2.ellipse(frame, (w-28,28), (16,16), -90, 0,
                        int(360*result.dwell_progress), (125,220,85), 3)

    def tick(self):
        if self.closed:
            return
        try:
            if self.edge(0x77):
                self.toggle_mouse()
            if self.edge(0x1b):
                if self.calibration is not None:
                    self.cancel_calibration()
                else:
                    self.pause()
            if self.edge(0x78) and self.calibration is not None:
                self.calibrate()
            if self.enabled and self.pointer.corner():
                self.pause()
            ok, frame = self.cap.read() if self.cap and self.cap.isOpened() else (False, None)
            if not ok:
                if self.enabled:
                    self.pause()
                self.status.set('Camera unavailable · select another source and restart')
                self.tracking.set('● Camera offline')
                self.fps_text.set('— FPS')
                self.pinch_text.set('—')
                self.gesture.set('No camera')
                self.root.after(200, self.tick)
                return
            now = monotonic()
            if self.last_frame:
                instantaneous = 1/max(.001, now-self.last_frame)
                self.fps = instantaneous if not self.fps else .9*self.fps + .1*instantaneous
            self.last_frame = now
            self.fps_text.set(f'{self.fps:.0f} FPS')
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            rgb.flags.writeable = False
            detection = self.hands.process(rgb)
            landmarks = detection.multi_hand_landmarks
            result = None
            if landmarks:
                hand = landmarks[0]
                points = [(p.x,p.y) for p in hand.landmark]
                self.samples.append((now, points[9] if self.profile.get() == 'palm' else points[8]))
                if self.calibration is None:
                    result = self.engine.update(points, self.smoothing.get(), self.margin.get(),
                                                adaptive=self.adaptive.get(), bounds=self.bounds,
                                                dwell=self.dwell.get() and self.enabled and self.armed,
                                                now=now, profile=self.profile.get())
                    self.gesture.set(result.mode)
                    self.pinch_text.set(f'{result.pinch_ratio:.2f}')
                    if self.enabled:
                        if not self.armed and result.mode == 'Move':
                            self.armed = True
                            self.status.set('Mouse active · Esc pauses control')
                        if self.armed:
                            if result.point is not None:
                                self.pointer.move(result.point)
                            self.pointer.left(result.left_down)
                            if result.right_click:
                                self.pointer.right()
                            if result.dwell_click:
                                self.pointer.left(True)
                                self.pointer.left(False)
                            if result.scroll:
                                self.pointer.scroll(result.scroll)
                else:
                    self.gesture.set('Calibrating')
                    self.pinch_text.set('—')
                self.tracking.set('● Tracking hand')
                style = mp.solutions.drawing_utils
                style.draw_landmarks(frame, hand, mp.solutions.hands.HAND_CONNECTIONS,
                    style.DrawingSpec(color=(60,240,90), thickness=2, circle_radius=3),
                    style.DrawingSpec(color=(60,220,100), thickness=2))
                h, w = frame.shape[:2]
                xs, ys = [p.x*w for p in hand.landmark], [p.y*h for p in hand.landmark]
                cv2.rectangle(frame, (max(0,int(min(xs))-10), max(0,int(min(ys))-10)),
                              (min(w-1,int(max(xs))+10), min(h-1,int(max(ys))+10)), (70,235,90), 2)
            else:
                self.engine.reset()
                self.pointer.left(False)
                if self.enabled and self.armed:
                    self.armed = False
                    self.status.set('Hand lost · show a relaxed hand to rearm')
                self.tracking.set('● Camera ready')
                self.gesture.set('No hand')
                self.pinch_text.set('—')
            self.overlay(frame, result)
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            size = (max(160, min(1600, self.preview.winfo_width())),
                    max(120, min(1000, self.preview.winfo_height())))
            image = ImageOps.contain(image, size)
            photo = ImageTk.PhotoImage(image)
            self.preview.configure(image=photo, width=0, height=0, text='')
            self.preview.image = photo
        except Exception as exc:
            self.pause()
            self.status.set(f'Camera error · {exc}')
            self.tracking.set('● Camera error')
        self.root.after(15, self.tick)

    def close(self):
        self.closed = True
        self.pointer.left(False)
        self.persist()
        if self.cap is not None:
            self.cap.release()
        self.hands.close()
        self.root.destroy()


if __name__ == '__main__':
    if os.name != 'nt':
        raise SystemExit('HandMouse currently supports Windows.')
    if '--self-test' in sys.argv:
        tracker = mp.solutions.hands.Hands(max_num_hands=1)
        tracker.close()
        raise SystemExit(0)
    root = tk.Tk()
    HandMouse(root)
    root.mainloop()
