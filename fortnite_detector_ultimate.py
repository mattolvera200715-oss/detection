import argparse
from collections import deque
import ctypes
import math
import queue
import random
import sys
import threading
import time
import json
from pathlib import Path

import cv2
import dxcam
import numpy as np
from pynput import keyboard
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
    QGroupBox,
    QFrame,
    QScrollArea,
    QTabWidget,
    QSizePolicy,
)
import torch
from ultralytics import YOLO

from overlay import StatusOverlay
from screen_overlay import TransparentOverlay


class HumanMouseController:
    """Ultra-realistic mouse movement with Bezier curves and human imperfections"""

    def __init__(self, tracker=None):
        self.tracker = tracker
        self.last_move_time = 0
        self.move_delay = 0.0015  # Optimized for speed while maintaining naturalness
        self.fatigue_factor = 0.0  # Simulates hand fatigue
        self.last_fatigue_update = time.time()
        self.movement_pattern = random.choice(['smooth', 'jittery', 'confident', 'snappy'])
        self.pattern_change_time = time.time()
        self.micro_pauses = deque(maxlen=50)
        self.session_start = time.time()
        self.movement_history = deque(maxlen=30)  # Track recent movements for pattern variation
        self.acceleration_profile = random.uniform(0.8, 1.2)  # Unique acceleration curve

    def _send_relative(self, dx: int, dy: int):
        """Send relative mouse movement (works in-game)."""
        class MOUSEINPUT(ctypes.Structure):
            _fields_ = (
                ("dx", ctypes.c_long),
                ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
            )
        class INPUT(ctypes.Structure):
            _fields_ = (("type", ctypes.c_ulong), ("mi", MOUSEINPUT))
        mi = MOUSEINPUT(dx, dy, 0, 0x0001, 0, None)  # MOUSEEVENTF_MOVE
        inp = INPUT(0, mi)
        ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))

    def left_click(self):
        """Simulate a quick left mouse click using SendInput."""
        MOUSEEVENTF_LEFTDOWN = 0x0002
        MOUSEEVENTF_LEFTUP = 0x0004
        class MOUSEINPUT(ctypes.Structure):
            _fields_ = (
                ("dx", ctypes.c_long),
                ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
            )
        class INPUT(ctypes.Structure):
            _fields_ = (("type", ctypes.c_ulong), ("mi", MOUSEINPUT))
        down = INPUT(0, MOUSEINPUT(0,0,0,MOUSEEVENTF_LEFTDOWN,0,None))
        up = INPUT(0, MOUSEINPUT(0,0,0,MOUSEEVENTF_LEFTUP,0,None))
        ctypes.windll.user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(down))
        ctypes.windll.user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(up))

    def step_towards(self, target_x: int, target_y: int):
        """Smooth relative step toward target for in-game tracking (PID-like)."""
        # Rate limiting with mouse_speed consideration
        speed_mult = self.tracker.mouse_speed if self.tracker else 1.0
        now = time.time()
        if now - self.last_move_time < max(0.0005, self.move_delay / max(0.5, speed_mult)):
            return
        # Gains and clamps from tracker
        base_gain = (self.tracker.mouse_gain if self.tracker else 0.18) * speed_mult
        step_max = int(self.tracker.mouse_step_max if self.tracker else 12)
        if self.tracker and getattr(self.tracker, 'extra_smooth', False):
            base_gain *= 0.85
            step_max = max(6, int(step_max * 0.75))
        # Current cursor
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
        pt = POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        cur_x, cur_y = pt.x, pt.y
        # Error
        err_x = target_x - cur_x
        err_y = target_y - cur_y
        dist2 = err_x * err_x + err_y * err_y
        if dist2 <= 1:
            return
        # Gains and clamps
        base_gain = 0.18 * speed_mult
        if self.tracker and getattr(self.tracker, 'extra_smooth', False):
            base_gain *= 0.8
        # Compute deltas
        dx = int(max(-step_max, min(step_max, err_x * base_gain)))
        dy = int(max(-step_max, min(step_max, err_y * base_gain)))
        # Ensure minimal step when far
        if dx == 0 and abs(err_x) > 2:
            dx = 1 if err_x > 0 else -1
        if dy == 0 and abs(err_y) > 2:
            dy = 1 if err_y > 0 else -1
        self._send_relative(dx, dy)
        self.last_move_time = now

    def _bezier_curve(self, start, end, control_points=2):
        """Generate smooth Bezier curve with optimized point distribution"""
        distance = math.sqrt((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2)
        # Optimized for speed: fewer points for short distances, more for precision on long moves
        num_points = max(6, min(18, int(distance / 12)))  # Faster response
        t = np.linspace(0, 1, num_points)

        points = [start]
        for _ in range(control_points):
            # Random control points creating natural arc
            progress = random.uniform(0.3, 0.7)
            mid_x = (
                start[0]
                + (end[0] - start[0]) * progress
                + random.uniform(-distance / 4, distance / 4)
            )
            mid_y = (
                start[1]
                + (end[1] - start[1]) * progress
                + random.uniform(-distance / 4, distance / 4)
            )
            points.append((mid_x, mid_y))
        points.append(end)

        n = len(points) - 1
        curve_points = []
        for t_val in t:
            x = sum(
                self._binomial(n, i) * (1 - t_val) ** (n - i) * t_val**i * points[i][0]
                for i in range(n + 1)
            )
            y = sum(
                self._binomial(n, i) * (1 - t_val) ** (n - i) * t_val**i * points[i][1]
                for i in range(n + 1)
            )
            curve_points.append((int(x), int(y)))

        return curve_points

    def _binomial(self, n, k):
        if k > n - k:
            k = n - k
        result = 1
        for i in range(k):
            result = result * (n - i) // (i + 1)
        return result

    def _ease_out_expo(self, t):
        """Exponential easing for natural deceleration"""
        return 1 - math.pow(2, -10 * t) if t < 1 else 1

    def _update_fatigue(self):
        """Simulate hand fatigue over time"""
        current_time = time.time()
        if current_time - self.last_fatigue_update > 30:  # Update every 30s
            self.fatigue_factor = min(0.3, self.fatigue_factor + random.uniform(0.01, 0.03))
            self.last_fatigue_update = current_time
        
        # Change movement pattern occasionally for undetectability
        if current_time - self.pattern_change_time > random.uniform(45, 90):
            self.movement_pattern = random.choice(['smooth', 'jittery', 'confident', 'cautious'])
            self.pattern_change_time = current_time

    def move_to(self, target_x, target_y):
        """Move mouse with ultra-realistic human behavior"""
        current_time = time.time()
        
        # Adaptive micro-pauses - less frequent for better responsiveness
        if random.random() < 0.04:  # 4% chance - more responsive
            pause_duration = random.uniform(0.02, 0.08)  # Shorter pauses
            self.micro_pauses.append(pause_duration)
            time.sleep(pause_duration)
        
        # Apply speed multiplier from settings with tighter randomization
        speed_mult = self.tracker.mouse_speed if self.tracker else 1.0
        speed_variance = random.uniform(0.92, 1.08)  # Tighter ±8% variance for consistency
        adjusted_delay = (self.move_delay / speed_mult) * speed_variance
        
        if current_time - self.last_move_time < adjusted_delay:
            return

        # Get current position
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        point = POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
        start_x, start_y = point.x, point.y

        distance = math.sqrt((target_x - start_x) ** 2 + (target_y - start_y) ** 2)
        if distance < 1:
            return

        # Update fatigue and patterns
        self._update_fatigue()
        
        # Track movement for pattern analysis
        self.movement_history.append((distance, current_time))

        # Generate curve with pattern-based variations
        if self.movement_pattern == 'jittery':
            num_control = 3
        elif self.movement_pattern == 'cautious':
            num_control = 4
        elif self.movement_pattern == 'snappy':
            num_control = 1  # Direct, fast movements
        else:
            num_control = 2
        
        curve_points = self._bezier_curve((start_x, start_y), (target_x, target_y), num_control)

        # Variable overshoot based on pattern and distance
        overshoot_chance = 0.15 if self.movement_pattern == 'confident' else 0.08
        if distance > 120 and random.random() < overshoot_chance:
            overshoot_dist = random.uniform(1, 3)
            angle = math.atan2(target_y - start_y, target_x - start_x)
            overshoot_x = target_x + int(overshoot_dist * math.cos(angle))
            overshoot_y = target_y + int(overshoot_dist * math.sin(angle))
            curve_points.append((overshoot_x, overshoot_y))
            curve_points.append((target_x, target_y))

        # Move along curve with optimized timing and pattern variations
        total_points = len(curve_points)
        for i, (x, y) in enumerate(curve_points):
            t = i / total_points
            
            # Pattern-based timing with speed optimization
            if self.movement_pattern == 'jittery':
                base_delay = self.move_delay * random.uniform(0.6, 1.3)
            elif self.movement_pattern == 'cautious':
                base_delay = self.move_delay * 1.0
            elif self.movement_pattern == 'confident':
                base_delay = self.move_delay * 0.65
            elif self.movement_pattern == 'snappy':
                base_delay = self.move_delay * 0.5  # Very fast
            else:  # smooth
                base_delay = self.move_delay * 0.8

            # Optimized acceleration curve for faster response
            if t < 0.2:  # Very fast start
                delay = base_delay * random.uniform(0.4, 0.6)
            elif t > 0.85:  # Quick precision finish
                delay = base_delay * random.uniform(0.8, 1.0)
            else:
                delay = base_delay * random.uniform(0.6, 0.8)

            # Reduced jitter for smoother tracking
            jitter_magnitude = max(0, int(0.5 + self.fatigue_factor * random.uniform(0.3, 0.8)))
            jitter_x = x + random.randint(-jitter_magnitude, jitter_magnitude)
            jitter_y = y + random.randint(-jitter_magnitude, jitter_magnitude)

            # Move cursor (relative for in-game, absolute otherwise)
            if self.tracker and getattr(self.tracker, 'relative_mouse', False):
                # Maintain a running current position to compute deltas
                if i == 0:
                    cur_x, cur_y = start_x, start_y
                dx = int(jitter_x - (cur_x if i > 0 else start_x))
                dy = int(jitter_y - (cur_y if i > 0 else start_y))
                self._send_relative(dx, dy)
                cur_x, cur_y = jitter_x, jitter_y
            else:
                ctypes.windll.user32.SetCursorPos(jitter_x, jitter_y)
            
            # Tighter variance for more consistent speed
            sleep_variance = random.uniform(-0.15, 0.15)
            actual_delay = max(0.0001, delay * (1 + sleep_variance))
            time.sleep(actual_delay)

        self.last_move_time = time.time()


class ControlHUD(QWidget):
    def __init__(self, tracker):
        super().__init__()
        self.tracker = tracker
        self.setWindowTitle("Fortnite Detector Ultimate")
        self.setWindowFlags(Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setup_ui()

        self.timer = QTimer()
        self.timer.timeout.connect(self.update_display)
        self.timer.start(50)
        
        # Make draggable
        self.drag_pos = None

    def setup_ui(self):
        main_container = QVBoxLayout()
        main_container.setContentsMargins(0, 0, 0, 0)
        
        # Create outer container for title bar (non-scrolling)
        outer_widget = QWidget()
        outer_widget.setStyleSheet("""
            QWidget {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 rgba(25, 25, 45, 250),
                    stop:0.5 rgba(18, 18, 32, 245),
                    stop:1 rgba(12, 12, 22, 250));
                border-radius: 15px;
                border: 3px solid qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 rgba(0, 212, 255, 180),
                    stop:1 rgba(100, 100, 255, 120));
            }
            QGroupBox {
                border: 2px solid rgba(0, 212, 255, 100);
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 10px;
                font-weight: bold;
                color: #00d4ff;
                background: transparent;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
            }
            QScrollArea {
                background: transparent;
                border: none;
            }
            QScrollBar:vertical {
                background: rgba(30, 30, 50, 200);
                width: 12px;
                border-radius: 6px;
                margin: 0px;
            }
            QScrollBar::handle:vertical {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(0, 212, 255, 200),
                    stop:1 rgba(100, 100, 255, 200));
                border-radius: 6px;
                min-height: 30px;
            }
            QScrollBar::handle:vertical:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(0, 255, 255, 255),
                    stop:1 rgba(150, 150, 255, 255));
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: none;
            }
        """)
        outer_layout = QVBoxLayout(outer_widget)
        outer_layout.setSpacing(0)
        outer_layout.setContentsMargins(18, 18, 18, 18)

        # Premium Title bar with glow effect
        title_bar = QHBoxLayout()
        title_container = QWidget()
        title_container.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 rgba(0, 212, 255, 40),
                stop:0.5 rgba(100, 100, 255, 60),
                stop:1 rgba(0, 212, 255, 40));
            border-radius: 8px;
            border: 1px solid rgba(0, 212, 255, 120);
            padding: 5px;
        """)
        title_layout = QHBoxLayout(title_container)
        title_layout.setContentsMargins(8, 4, 8, 4)
        
        title = QLabel("🎯 FORTNITE DETECTOR ◈ ULTIMATE")
        title.setFont(QFont("Segoe UI", 13, QFont.Bold))
        title.setStyleSheet("color: #00ffff; background: transparent; border: none; text-shadow: 0 0 10px rgba(0, 255, 255, 100);")
        title_layout.addWidget(title)
        title_layout.addStretch()
        
        # Minimize button
        min_btn = QPushButton("−")
        min_btn.setFixedSize(28, 28)
        min_btn.setFont(QFont("Arial", 16, QFont.Bold))
        min_btn.clicked.connect(self.showMinimized)
        min_btn.setStyleSheet("""
            QPushButton {
                background: rgba(100, 100, 255, 80);
                color: white;
                border: 1px solid rgba(100, 100, 255, 150);
                border-radius: 14px;
            }
            QPushButton:hover {
                background: rgba(120, 120, 255, 120);
            }
        """)
        title_layout.addWidget(min_btn)
        
        close_btn = QPushButton("×")
        close_btn.setFixedSize(28, 28)
        close_btn.setFont(QFont("Arial", 18, QFont.Bold))
        close_btn.clicked.connect(lambda: setattr(self.tracker, "running", False))
        close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 68, 68, 80);
                color: white;
                border: 1px solid rgba(255, 68, 68, 150);
                border-radius: 14px;
            }
            QPushButton:hover {
                background: rgba(255, 88, 88, 120);
            }
        """)
        title_layout.addWidget(close_btn)
        
        outer_layout.addWidget(title_container)

        # Create scrollable area for all content
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # Create scrollable content widget
        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent; border: none;")
        scroll_content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        layout = QVBoxLayout(scroll_content)
        layout.setSpacing(10)
        layout.setContentsMargins(0, 10, 0, 10)

        # Tabbed pages for better usability
        tabs = QTabWidget()
        tabs.setTabPosition(QTabWidget.North)
        tabs.setMovable(False)
        tabs.setStyleSheet("""
            QTabWidget::pane { border: 1px solid rgba(0,212,255,120); border-radius: 6px; }
            QTabBar::tab { background: rgba(30,30,50,180); color: white; padding: 6px 10px; border: 1px solid rgba(0,212,255,80); border-top-left-radius: 6px; border-top-right-radius: 6px; }
            QTabBar::tab:selected { background: rgba(0,212,255,120); color: black; }
        """)
        layout.addWidget(tabs)

        # Create tab containers
        main_tab = QWidget(); main_tab_layout = QVBoxLayout(main_tab); main_tab_layout.setSpacing(8)
        perf_tab = QWidget(); perf_tab_layout = QVBoxLayout(perf_tab); perf_tab_layout.setSpacing(8)
        sens_tab = QWidget(); sens_tab_layout = QVBoxLayout(sens_tab); sens_tab_layout.setSpacing(8)
        ctrl_tab = QWidget(); ctrl_tab_layout = QVBoxLayout(ctrl_tab); ctrl_tab_layout.setSpacing(8)

        tabs.addTab(main_tab, "Main")
        tabs.addTab(perf_tab, "Performance")
        tabs.addTab(sens_tab, "Sensitivity")
        tabs.addTab(ctrl_tab, "Controls")

        # Enhanced status with indicator
        status_container = QWidget()
        status_container.setStyleSheet("""
            background: rgba(0, 20, 40, 150);
            border-radius: 6px;
            border: 1px solid rgba(0, 212, 255, 80);
            padding: 6px;
        """)
        status_layout = QHBoxLayout(status_container)
        status_layout.setContentsMargins(10, 5, 10, 5)
        
        self.status_indicator = QLabel("●")
        self.status_indicator.setFont(QFont("Arial", 14, QFont.Bold))
        self.status_indicator.setStyleSheet("color: #00ff88; background: transparent; border: none;")
        status_layout.addWidget(self.status_indicator)
        
        self.status_label = QLabel("SYSTEM ACTIVE")
        self.status_label.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self.status_label.setStyleSheet("color: #00ff88; background: transparent; border: none;")
        status_layout.addWidget(self.status_label)
        status_layout.addStretch()
        
        main_tab_layout.addWidget(status_container)

        self.power_btn = QPushButton("Turn OFF [K]")
        self.power_btn.setFont(QFont("Segoe UI", 9, QFont.Bold))
        self.power_btn.clicked.connect(self.toggle_power)
        self.power_btn.setStyleSheet(
            """
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #ff9800, stop:1 #ff6f00);
                color: white;
                padding: 10px;
                border-radius: 6px;
                border: 1px solid rgba(255, 152, 0, 150);
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #ffaa00, stop:1 #ff8800);
            }
        """
        )
        main_tab_layout.addWidget(self.power_btn)

        # Performance & Accuracy Section (NEW)
        perf_group = QGroupBox("⚡ Performance & Accuracy")
        perf_group.setFont(QFont("Segoe UI", 9, QFont.Bold))
        perf_layout = QVBoxLayout()
        perf_layout.setSpacing(8)
        
        # Performance Mode dropdown
        perf_mode_row = QHBoxLayout()
        perf_mode_label = QLabel("Mode:")
        perf_mode_label.setFixedWidth(80)
        perf_mode_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        perf_mode_row.addWidget(perf_mode_label)
        
        self.perf_mode_combo = QComboBox()
        self.perf_mode_combo.addItems(["Balanced", "Speed", "Accuracy", "Ultra"])
        self.perf_mode_combo.currentTextChanged.connect(self.on_perf_mode_changed)
        self.perf_mode_combo.setStyleSheet("""
            QComboBox {
                background: rgba(40, 40, 60, 200);
                color: white;
                border: 1px solid rgba(0, 212, 255, 120);
                border-radius: 4px;
                padding: 5px;
                font-size: 8pt;
            }
            QComboBox::drop-down {
                border: none;
            }
            QComboBox::down-arrow {
                image: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 5px solid #00d4ff;
                margin-right: 5px;
            }
            QComboBox QAbstractItemView {
                background: rgba(30, 30, 50, 250);
                color: white;
                selection-background-color: rgba(0, 212, 255, 100);
                border: 1px solid rgba(0, 212, 255, 150);
            }
        """)
        perf_mode_row.addWidget(self.perf_mode_combo)
        perf_layout.addLayout(perf_mode_row)
        perf_desc1 = QLabel("Pick a preset: Speed (faster), Balanced, Accuracy (precise), Ultra (max sensitivity).")
        perf_desc1.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        perf_layout.addWidget(perf_desc1)
        
        # Max targets slider
        mt_row = QHBoxLayout()
        mt_label = QLabel("Max Targets:")
        mt_label.setFixedWidth(80)
        mt_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        mt_row.addWidget(mt_label)
        self.mt_slider = QSlider(Qt.Horizontal)
        self.mt_slider.setMinimum(10)
        self.mt_slider.setMaximum(100)
        self.mt_slider.setValue(int(self.tracker.max_targets))
        self.mt_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'max_targets', int(v)))
        # style set after conf slider exists; keep default here
        mt_row.addWidget(self.mt_slider)
        self.mt_value = QLabel(str(self.tracker.max_targets))
        self.mt_value.setFixedWidth(45)
        self.mt_value.setAlignment(Qt.AlignRight)
        self.mt_value.setStyleSheet("color: #00ff88; background: transparent; border: none; font-size: 8pt; font-weight: bold;")
        mt_row.addWidget(self.mt_value)
        perf_layout.addLayout(mt_row)
        mt_desc = QLabel("Upper limit on detections per frame (higher can add CPU).")
        mt_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        perf_layout.addWidget(mt_desc)
        
        # Min box area slider
        mba_row = QHBoxLayout()
        mba_label = QLabel("Min Area:")
        mba_label.setFixedWidth(80)
        mba_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        mba_row.addWidget(mba_label)
        self.mba_slider = QSlider(Qt.Horizontal)
        self.mba_slider.setMinimum(200)
        self.mba_slider.setMaximum(20000)
        self.mba_slider.setValue(int(self.tracker.min_box_area))
        self.mba_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'min_box_area', int(v)))
        # keep default style for early slider
        mba_row.addWidget(self.mba_slider)
        self.mba_value = QLabel(str(self.tracker.min_box_area))
        self.mba_value.setFixedWidth(60)
        self.mba_value.setAlignment(Qt.AlignRight)
        self.mba_value.setStyleSheet("color: #00ff88; background: transparent; border: none; font-size: 8pt; font-weight: bold;")
        mba_row.addWidget(self.mba_value)
        perf_layout.addLayout(mba_row)
        mba_desc = QLabel("Drop tiny boxes below this pixel area.")
        mba_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        perf_layout.addWidget(mba_desc)
        
        # Stride slider
        ds_row = QHBoxLayout()
        ds_label = QLabel("Stride:")
        ds_label.setFixedWidth(80)
        ds_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        ds_row.addWidget(ds_label)
        self.ds_slider = QSlider(Qt.Horizontal)
        self.ds_slider.setMinimum(1)
        self.ds_slider.setMaximum(3)
        self.ds_slider.setValue(int(self.tracker.detection_stride))
        self.ds_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'detection_stride', int(v)))
        # keep default style for early slider
        ds_row.addWidget(self.ds_slider)
        self.ds_value = QLabel(str(self.tracker.detection_stride))
        self.ds_value.setFixedWidth(45)
        self.ds_value.setAlignment(Qt.AlignRight)
        self.ds_value.setStyleSheet("color: #00ff88; background: transparent; border: none; font-size: 8pt; font-weight: bold;")
        ds_row.addWidget(self.ds_value)
        perf_layout.addLayout(ds_row)
        ds_desc = QLabel("Process every Nth frame to reduce CPU load.")
        ds_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        perf_layout.addWidget(ds_desc)
        
        # CPU threads slider
        ct_row = QHBoxLayout()
        ct_label = QLabel("CPU Threads:")
        ct_label.setFixedWidth(80)
        ct_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        ct_row.addWidget(ct_label)
        self.ct_slider = QSlider(Qt.Horizontal)
        self.ct_slider.setMinimum(1)
        self.ct_slider.setMaximum(8)
        self.ct_slider.setValue(int(self.tracker.cpu_threads))
        def _apply_threads(v):
            self.tracker.cpu_threads = int(v)
            try:
                import torch as _torch, cv2 as _cv2
                _torch.set_num_threads(int(v))
                _cv2.setNumThreads(int(v))
            except Exception:
                pass
        self.ct_slider.valueChanged.connect(_apply_threads)
        # keep default style for early slider
        ct_row.addWidget(self.ct_slider)
        self.ct_value = QLabel(str(self.tracker.cpu_threads))
        self.ct_value.setFixedWidth(45)
        self.ct_value.setAlignment(Qt.AlignRight)
        self.ct_value.setStyleSheet("color: #00ff88; background: transparent; border: none; font-size: 8pt; font-weight: bold;")
        ct_row.addWidget(self.ct_value)
        perf_layout.addLayout(ct_row)
        ct_desc = QLabel("Limit CPU worker threads for lower CPU usage.")
        ct_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        perf_layout.addWidget(ct_desc)
        
        # Confidence slider
        conf_row = QHBoxLayout()
        conf_label = QLabel("Confidence:")
        conf_label.setFixedWidth(80)
        conf_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        conf_row.addWidget(conf_label)
        
        self.conf_slider = QSlider(Qt.Horizontal)
        self.conf_slider.setMinimum(10)
        self.conf_slider.setMaximum(90)
        self.conf_slider.setValue(15)  # Optimized default
        self.conf_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'confidence_threshold', v / 100.0))
        self.conf_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                border: 1px solid rgba(255, 255, 255, 50);
                height: 8px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 rgba(255, 50, 50, 100),
                    stop:0.5 rgba(255, 200, 0, 100),
                    stop:1 rgba(50, 255, 50, 100));
                border-radius: 4px;
            }
            QSlider::handle:horizontal {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #ffffff, stop:1 #cccccc);
                border: 2px solid rgba(0, 212, 255, 250);
                width: 16px;
                margin: -5px 0;
                border-radius: 8px;
            }
            QSlider::handle:horizontal:hover {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #00ffff, stop:1 #00cccc);
                border: 2px solid rgba(255, 255, 255, 255);
            }
        """)
        conf_row.addWidget(self.conf_slider)
        
        self.conf_value = QLabel("15%")
        conf_desc = QLabel("Minimum detection confidence. Lower = more detections, higher = stricter.")
        conf_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        self.conf_value.setFixedWidth(45)
        self.conf_value.setAlignment(Qt.AlignRight)
        self.conf_value.setStyleSheet("color: #00ff88; background: transparent; border: none; font-size: 8pt; font-weight: bold;")
        conf_row.addWidget(self.conf_value)
        perf_layout.addLayout(conf_row)
        perf_layout.addWidget(conf_desc)
        
        # IOU slider
        iou_row = QHBoxLayout()
        iou_label = QLabel("IOU:")
        iou_label.setFixedWidth(80)
        iou_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        iou_row.addWidget(iou_label)
        
        self.iou_slider = QSlider(Qt.Horizontal)
        self.iou_slider.setMinimum(20)
        self.iou_slider.setMaximum(70)
        self.iou_slider.setValue(38)  # Optimized default
        self.iou_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'iou_threshold', v / 100.0))
        self.iou_slider.setStyleSheet(self.conf_slider.styleSheet())
        iou_row.addWidget(self.iou_slider)
        
        self.iou_value = QLabel("38%")
        iou_desc = QLabel("IoU for NMS. Higher merges overlapping boxes more; lower keeps more boxes.")
        iou_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        self.iou_value.setFixedWidth(45)
        self.iou_value.setAlignment(Qt.AlignRight)
        self.iou_value.setStyleSheet("color: #00ff88; background: transparent; border: none; font-size: 8pt; font-weight: bold;")
        iou_row.addWidget(self.iou_value)
        perf_layout.addLayout(iou_row)
        perf_layout.addWidget(iou_desc)
        
        perf_group.setLayout(perf_layout)
        perf_tab_layout.addWidget(perf_group)
        
        # Sensitivity Section
        sens_group = QGroupBox("⚙️ Sensitivity Settings")
        sens_group.setFont(QFont("Segoe UI", 9, QFont.Bold))
        sens_layout = QVBoxLayout()
        sens_layout.setSpacing(8)
        
        # Mouse speed slider
        speed_row = QHBoxLayout()
        speed_label = QLabel("Speed:")
        speed_label.setFixedWidth(80)
        speed_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        speed_row.addWidget(speed_label)
        
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setMinimum(1)
        self.speed_slider.setMaximum(100)
        self.speed_slider.setValue(50)
        self.speed_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'mouse_speed', v / 50.0))
        self.speed_slider.setStyleSheet(self.conf_slider.styleSheet())
        speed_row.addWidget(self.speed_slider)
        
        self.speed_value = QLabel("1.0x")
        speed_desc = QLabel("Mouse speed multiplier for following targets. Lower = steadier, higher = faster.")
        speed_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        self.speed_value.setFixedWidth(45)
        self.speed_value.setAlignment(Qt.AlignRight)
        self.speed_value.setStyleSheet("color: #00ff88; background: transparent; border: none; font-size: 8pt; font-weight: bold;")
        speed_row.addWidget(self.speed_value)
        sens_layout.addLayout(speed_row)
        sens_layout.addWidget(speed_desc)
        
        # Smoothing slider
        smooth_row = QHBoxLayout()
        smooth_label = QLabel("Smoothing:")
        smooth_label.setFixedWidth(80)
        smooth_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        smooth_row.addWidget(smooth_label)
        
        self.smoothing_slider = QSlider(Qt.Horizontal)
        self.smoothing_slider.setMinimum(0)
        self.smoothing_slider.setMaximum(100)
        self.smoothing_slider.setValue(50)
        self.smoothing_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'smoothing_amount', v / 100.0))
        self.smoothing_slider.setStyleSheet(self.conf_slider.styleSheet())
        smooth_row.addWidget(self.smoothing_slider)
        
        self.smooth_value = QLabel("50%")
        smooth_desc = QLabel("Target smoothing. Higher = less jitter but slower to react.")
        smooth_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        self.smooth_value.setFixedWidth(45)
        self.smooth_value.setAlignment(Qt.AlignRight)
        self.smooth_value.setStyleSheet("color: #00ff88; background: transparent; border: none; font-size: 8pt; font-weight: bold;")
        smooth_row.addWidget(self.smooth_value)
        sens_layout.addLayout(smooth_row)
        sens_layout.addWidget(smooth_desc)
        
        # Aim offset slider
        offset_row = QHBoxLayout()
        offset_label = QLabel("Aim Offset:")
        offset_label.setFixedWidth(80)
        offset_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        offset_row.addWidget(offset_label)
        
        self.offset_slider = QSlider(Qt.Horizontal)
        self.offset_slider.setMinimum(0)
        self.offset_slider.setMaximum(100)
        self.offset_slider.setValue(50)
        self.offset_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'aim_offset', (v - 50) / 100.0))
        self.offset_slider.setStyleSheet(self.conf_slider.styleSheet())
        offset_row.addWidget(self.offset_slider)
        
        self.offset_value = QLabel("0%")
        offset_desc = QLabel("Aim offset (vertical). Negative aims lower, positive aims higher.")
        offset_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        self.offset_value.setFixedWidth(45)
        self.offset_value.setAlignment(Qt.AlignRight)
        self.offset_value.setStyleSheet("color: #00ff88; background: transparent; border: none; font-size: 8pt; font-weight: bold;")
        offset_row.addWidget(self.offset_value)
        sens_layout.addLayout(offset_row)
        sens_layout.addWidget(offset_desc)

        # POV Radius slider
        pov_row = QHBoxLayout()
        pov_label = QLabel("POV Radius:")
        pov_label.setFixedWidth(80)
        pov_label.setStyleSheet("color: #ffffff; background: transparent; border: none; font-size: 8pt;")
        pov_row.addWidget(pov_label)

        self.pov_slider = QSlider(Qt.Horizontal)
        self.pov_slider.setMinimum(10)  # 10% of min(screen)
        self.pov_slider.setMaximum(90)  # 90% of min(screen)
        self.pov_slider.setValue(35)
        self.pov_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'pov_radius_pct', v / 100.0))
        self.pov_slider.setStyleSheet(self.conf_slider.styleSheet())
        pov_row.addWidget(self.pov_slider)

        self.pov_value = QLabel("35%")
        self.pov_value.setFixedWidth(45)
        self.pov_value.setAlignment(Qt.AlignRight)
        self.pov_value.setStyleSheet("color: #ff6666; background: transparent; border: none; font-size: 8pt; font-weight: bold;")
        pov_row.addWidget(self.pov_value)
        sens_layout.addLayout(pov_row)
        pov_desc = QLabel("POV detection circle. Only targets inside are detected/tracked.")
        pov_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        sens_layout.addWidget(pov_desc)
        
        sens_group.setLayout(sens_layout)
        sens_tab_layout.addWidget(sens_group)
        
        # Control buttons
        controls_group = QGroupBox("🎮 Controls")
        controls_group.setFont(QFont("Segoe UI", 9, QFont.Bold))
        controls_layout = QVBoxLayout()
        controls_layout.setSpacing(6)
        
        self.mouse_btn = QPushButton("▶ Mouse Tracking: OFF [U]")
        self.mouse_btn.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.mouse_btn.clicked.connect(self.toggle_mouse)
        self.mouse_btn.setStyleSheet(
            """
            QPushButton {
                background: rgba(96, 125, 139, 200);
                color: white;
                padding: 8px;
                border-radius: 5px;
                border: 1px solid rgba(96, 125, 139, 150);
            }
            QPushButton:hover {
                background: rgba(120, 145, 159, 220);
            }
        """
        )
        controls_layout.addWidget(self.mouse_btn)
        mouse_desc = QLabel("Toggle mouse following. Must be ON to move the cursor towards targets.")
        mouse_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        controls_layout.addWidget(mouse_desc)

        # Self-exclude toggle
        self.exclude_btn = QPushButton("🚫 Self-Exclude: ON [O]")
        self.exclude_btn.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.exclude_btn.clicked.connect(self.toggle_exclude)
        self.exclude_btn.setStyleSheet(
            """
            QPushButton {
                background: rgba(63, 81, 181, 200);
                color: white;
                padding: 8px;
                border-radius: 5px;
                border: 1px solid rgba(63, 81, 181, 150);
            }
            QPushButton:hover {
                background: rgba(83, 101, 201, 220);
            }
        """
        )
        controls_layout.addWidget(self.exclude_btn)
        exclude_desc = QLabel("Avoid tracking your own character in the player zone.")
        exclude_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        controls_layout.addWidget(exclude_desc)

        self.headshot_btn = QPushButton("🎯 Headshot Mode: OFF [H]")
        self.headshot_btn.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.headshot_btn.clicked.connect(self.toggle_headshot)
        self.headshot_btn.setStyleSheet(
            """
            QPushButton {
                background: rgba(156, 39, 176, 200);
                color: white;
                padding: 8px;
                border-radius: 5px;
                border: 1px solid rgba(156, 39, 176, 150);
            }
            QPushButton:hover {
                background: rgba(176, 59, 196, 220);
            }
        """
        )
        controls_layout.addWidget(self.headshot_btn)
        head_desc = QLabel("Aim at head area (upper box). Turn off for center-of-mass.")
        head_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        controls_layout.addWidget(head_desc)

        # Model and Range controls
        row = QHBoxLayout()
        self.model_btn = QPushButton("🔄 Model: AUTO [8/9/0]")
        self.model_btn.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.model_btn.clicked.connect(self.cycle_model)
        self.model_btn.setStyleSheet("""
            QPushButton {
                background: rgba(33, 150, 243, 200);
                color: white;
                padding: 8px;
                border-radius: 5px;
                border: 1px solid rgba(33, 150, 243, 150);
            }
            QPushButton:hover {
                background: rgba(53, 170, 255, 220);
            }
        """)
        row.addWidget(self.model_btn)
        self.range_btn = QPushButton("🔭 Long Range: OFF [6]")
        self.range_btn.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.range_btn.clicked.connect(self.toggle_range)
        self.range_btn.setStyleSheet(self.model_btn.styleSheet())
        row.addWidget(self.range_btn)
        controls_layout.addLayout(row)
        mr_desc = QLabel("Cycle models or enable Long Range for distant targets.")
        mr_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        controls_layout.addWidget(mr_desc)

        # Additional controls
        extra_row = QHBoxLayout()
        self.game_cursor_btn = QPushButton("🎮 In-Game Tracking: ON [G]")
        self.game_cursor_btn.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.game_cursor_btn.clicked.connect(self.toggle_relative)
        self.game_cursor_btn.setStyleSheet(self.model_btn.styleSheet())
        extra_row.addWidget(self.game_cursor_btn)
        self.auto_shoot_btn = QPushButton("🔫 Auto Shoot: OFF [J]")
        self.auto_shoot_btn.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.auto_shoot_btn.clicked.connect(self.toggle_auto_shoot)
        self.auto_shoot_btn.setStyleSheet(self.model_btn.styleSheet())
        extra_row.addWidget(self.auto_shoot_btn)
        self.ensemble_btn = QPushButton("🧬 Ensemble: OFF [7]")
        self.ensemble_btn.setFont(QFont("Segoe UI", 8, QFont.Bold))
        self.ensemble_btn.clicked.connect(self.toggle_ensemble)
        self.ensemble_btn.setStyleSheet(self.model_btn.styleSheet())
        extra_row.addWidget(self.ensemble_btn)
        controls_layout.addLayout(extra_row)
        extra_desc = QLabel("In-Game Tracking uses relative movement. Auto Shoot fires when stable. Ensemble fuses multiple models.")
        extra_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        controls_layout.addWidget(extra_desc)

        # Advanced options
        advanced_group = QGroupBox("⚡ Advanced Options")
        advanced_group.setFont(QFont("Segoe UI", 9, QFont.Bold))
        advanced_layout = QVBoxLayout()
        advanced_layout.setSpacing(8)
        
        self.stealth_check = QCheckBox("🥷 Stealth Mode [L]")
        self.stealth_check.setFont(QFont("Segoe UI", 8))
        self.stealth_check.stateChanged.connect(self.toggle_stealth)
        self.stealth_check.setStyleSheet("""
            QCheckBox {
                color: #ffffff;
                background: transparent;
                spacing: 8px;
            }
            QCheckBox::indicator {
                width: 18px;
                height: 18px;
                border-radius: 4px;
                border: 2px solid rgba(0, 212, 255, 150);
                background: rgba(50, 50, 70, 150);
            }
            QCheckBox::indicator:checked {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 #00d4ff, stop:1 #0088cc);
                border: 2px solid #00d4ff;
            }
        """)
        advanced_layout.addWidget(self.stealth_check)

        self.smooth_check = QCheckBox("🌊 Extra Smoothing [P]")
        self.smooth_check.setFont(QFont("Segoe UI", 8))
        self.smooth_check.setChecked(True)
        self.smooth_check.stateChanged.connect(self.toggle_smooth)
        self.smooth_check.setStyleSheet(self.stealth_check.styleSheet())
        advanced_layout.addWidget(self.smooth_check)
        adv_desc = QLabel("Stealth adds small variability for naturalness. Extra Smoothing stabilizes far targets.")
        adv_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        advanced_layout.addWidget(adv_desc)
        
        advanced_group.setLayout(advanced_layout)
        ctrl_tab_layout.addWidget(advanced_group)

        # Self-Exclude tuning
        sx_group = QGroupBox("🚫 Self-Exclude Tuning")
        sx_group.setFont(QFont("Segoe UI", 9, QFont.Bold))
        sx_layout = QVBoxLayout()
        # Anchor IoU slider
        sx_iou_row = QHBoxLayout()
        sx_iou_label = QLabel("Anchor IoU:"); sx_iou_label.setFixedWidth(90)
        sx_iou_label.setStyleSheet("color: #ffffff; font-size: 8pt;")
        sx_iou_row.addWidget(sx_iou_label)
        self.sx_iou_slider = QSlider(Qt.Horizontal)
        self.sx_iou_slider.setMinimum(30); self.sx_iou_slider.setMaximum(70)
        self.sx_iou_slider.setValue(int(self.tracker.self_exclude_iou * 100))
        self.sx_iou_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'self_exclude_iou', v/100.0))
        self.sx_iou_slider.setStyleSheet(self.conf_slider.styleSheet())
        sx_iou_row.addWidget(self.sx_iou_slider)
        self.sx_iou_value = QLabel(f"{int(self.tracker.self_exclude_iou*100)}%")
        self.sx_iou_value.setFixedWidth(45); self.sx_iou_value.setAlignment(Qt.AlignRight)
        self.sx_iou_value.setStyleSheet("color: #ff6666; font-size: 8pt; font-weight: bold;")
        sx_iou_row.addWidget(self.sx_iou_value)
        sx_layout.addLayout(sx_iou_row)
        sx_iou_desc = QLabel("Higher = ignore more overlap with your player. Lower = less aggressive.")
        sx_iou_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        sx_layout.addWidget(sx_iou_desc)
        # Weapon zone slider
        wz_row = QHBoxLayout()
        wz_label = QLabel("Weapon Zone:"); wz_label.setFixedWidth(90)
        wz_label.setStyleSheet("color: #ffffff; font-size: 8pt;")
        wz_row.addWidget(wz_label)
        self.wz_slider = QSlider(Qt.Horizontal)
        self.wz_slider.setMinimum(20); self.wz_slider.setMaximum(80)
        self.wz_slider.setValue(int(self.tracker.self_weapon_zone * 100))
        self.wz_slider.valueChanged.connect(lambda v: setattr(self.tracker, 'self_weapon_zone', v/100.0))
        self.wz_slider.setStyleSheet(self.conf_slider.styleSheet())
        wz_row.addWidget(self.wz_slider)
        self.wz_value = QLabel(f"{int(self.tracker.self_weapon_zone*100)}%")
        self.wz_value.setFixedWidth(45); self.wz_value.setAlignment(Qt.AlignRight)
        self.wz_value.setStyleSheet("color: #ff6666; font-size: 8pt; font-weight: bold;")
        wz_row.addWidget(self.wz_value)
        sx_layout.addLayout(wz_row)
        wz_desc = QLabel("Right-side width of your player box treated as weapon area to ignore.")
        wz_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        sx_layout.addWidget(wz_desc)
        sx_group.setLayout(sx_layout)
        ctrl_tab_layout.addWidget(sx_group)

        # Aiming & Fire tuning
        aim_group = QGroupBox("🎯 Aiming & Fire")
        aim_group.setFont(QFont("Segoe UI", 9, QFont.Bold))
        aim_layout = QVBoxLayout()
        # Shoot cooldown
        sc_row = QHBoxLayout()
        sc_label = QLabel("Shoot CD:"); sc_label.setFixedWidth(90)
        sc_label.setStyleSheet("color:#ffffff; font-size:8pt;")
        sc_row.addWidget(sc_label)
        self.sc_slider = QSlider(Qt.Horizontal)
        self.sc_slider.setMinimum(10); self.sc_slider.setMaximum(100)
        self.sc_slider.setValue(int(self.tracker.shoot_cooldown*100))
        self.sc_slider.valueChanged.connect(lambda v: setattr(self.tracker,'shoot_cooldown', v/100.0))
        self.sc_slider.setStyleSheet(self.conf_slider.styleSheet())
        sc_row.addWidget(self.sc_slider)
        self.sc_value = QLabel(f"{int(self.tracker.shoot_cooldown*100)}ms")
        self.sc_value.setFixedWidth(60); self.sc_value.setAlignment(Qt.AlignRight)
        self.sc_value.setStyleSheet("color:#ffcc66; font-size:8pt; font-weight:bold;")
        sc_row.addWidget(self.sc_value)
        aim_layout.addLayout(sc_row)
        sc_desc = QLabel("Auto-shoot cooldown (0.10–1.00s).")
        sc_desc.setStyleSheet("color:#bbbbbb; font-size:8pt;")
        aim_layout.addWidget(sc_desc)
        # Stability frames
        st_row = QHBoxLayout()
        st_label = QLabel("Stability:"); st_label.setFixedWidth(90)
        st_label.setStyleSheet("color:#ffffff; font-size:8pt;")
        st_row.addWidget(st_label)
        self.st_slider = QSlider(Qt.Horizontal)
        self.st_slider.setMinimum(1); self.st_slider.setMaximum(6)
        self.st_slider.setValue(int(self.tracker.required_stability))
        self.st_slider.valueChanged.connect(lambda v: setattr(self.tracker,'required_stability', int(v)))
        self.st_slider.setStyleSheet(self.conf_slider.styleSheet())
        st_row.addWidget(self.st_slider)
        self.st_value = QLabel(str(self.tracker.required_stability))
        self.st_value.setFixedWidth(45); self.st_value.setAlignment(Qt.AlignRight)
        self.st_value.setStyleSheet("color:#ffcc66; font-size:8pt; font-weight:bold;")
        st_row.addWidget(self.st_value)
        aim_layout.addLayout(st_row)
        st_desc = QLabel("Frames target must remain stable before auto-shoot.")
        st_desc.setStyleSheet("color:#bbbbbb; font-size:8pt;")
        aim_layout.addWidget(st_desc)
        # Mouse step max
        sm_row = QHBoxLayout()
        sm_label = QLabel("Step Max:"); sm_label.setFixedWidth(90)
        sm_label.setStyleSheet("color:#ffffff; font-size:8pt;")
        sm_row.addWidget(sm_label)
        self.sm_slider = QSlider(Qt.Horizontal)
        self.sm_slider.setMinimum(4); self.sm_slider.setMaximum(20)
        self.sm_slider.setValue(int(self.tracker.mouse_step_max))
        self.sm_slider.valueChanged.connect(lambda v: setattr(self.tracker,'mouse_step_max', int(v)))
        self.sm_slider.setStyleSheet(self.conf_slider.styleSheet())
        sm_row.addWidget(self.sm_slider)
        self.sm_value = QLabel(str(self.tracker.mouse_step_max))
        self.sm_value.setFixedWidth(45); self.sm_value.setAlignment(Qt.AlignRight)
        self.sm_value.setStyleSheet("color:#ffcc66; font-size:8pt; font-weight:bold;")
        sm_row.addWidget(self.sm_value)
        aim_layout.addLayout(sm_row)
        sm_desc = QLabel("Max relative pixels per step in in-game tracking.")
        sm_desc.setStyleSheet("color:#bbbbbb; font-size:8pt;")
        aim_layout.addWidget(sm_desc)
        # Mouse gain
        mg_row = QHBoxLayout()
        mg_label = QLabel("Gain:"); mg_label.setFixedWidth(90)
        mg_label.setStyleSheet("color:#ffffff; font-size:8pt;")
        mg_row.addWidget(mg_label)
        self.mg_slider = QSlider(Qt.Horizontal)
        self.mg_slider.setMinimum(5); self.mg_slider.setMaximum(40)
        self.mg_slider.setValue(int(self.tracker.mouse_gain*100))
        self.mg_slider.valueChanged.connect(lambda v: setattr(self.tracker,'mouse_gain', v/100.0))
        self.mg_slider.setStyleSheet(self.conf_slider.styleSheet())
        mg_row.addWidget(self.mg_slider)
        self.mg_value = QLabel(f"{self.tracker.mouse_gain:.2f}")
        self.mg_value.setFixedWidth(45); self.mg_value.setAlignment(Qt.AlignRight)
        self.mg_value.setStyleSheet("color:#ffcc66; font-size:8pt; font-weight:bold;")
        mg_row.addWidget(self.mg_value)
        aim_layout.addLayout(mg_row)
        mg_desc = QLabel("Proportional gain for relative tracking (higher = more aggressive).")
        mg_desc.setStyleSheet("color:#bbbbbb; font-size:8pt;")
        aim_layout.addWidget(mg_desc)
        aim_group.setLayout(aim_layout)
        ctrl_tab_layout.addWidget(aim_group)

        # Stats section
        stats_label = QLabel("📊 Statistics")
        stats_label.setFont(QFont("Segoe UI", 9, QFont.Bold))
        stats_label.setStyleSheet("color: #aaccff; background: transparent; border: none; margin-top: 8px;")
        main_tab_layout.addWidget(stats_label)
        
        self.stats_label = QLabel("FPS: 0 | Targets: 0")
        self.stats_label.setFont(QFont("Segoe UI", 9))
        self.stats_label.setAlignment(Qt.AlignCenter)
        self.stats_label.setStyleSheet("color: #ffffff; background: transparent; border: none;")
        main_tab_layout.addWidget(self.stats_label)

        self.perf_label = QLabel("Inf: 0ms | Loop: 0ms")
        self.perf_label.setFont(QFont("Segoe UI", 7))
        self.perf_label.setAlignment(Qt.AlignCenter)
        self.perf_label.setStyleSheet("color: #aaaaaa; background: transparent; border: none;")
        main_tab_layout.addWidget(self.perf_label)

        # Presets group (3 profiles)
        preset_group = QGroupBox("⭐ Presets")
        preset_group.setFont(QFont("Segoe UI", 9, QFont.Bold))
        preset_layout = QVBoxLayout()
        for idx in [1,2,3]:
            row = QHBoxLayout()
            row.addWidget(QLabel(f"Profile {idx}"))
            load_btn = QPushButton("Load")
            save_btn = QPushButton("Save")
            load_btn.clicked.connect(lambda _, i=idx: self.load_profile(i))
            save_btn.clicked.connect(lambda _, i=idx: self.save_profile(i))
            row.addWidget(load_btn); row.addWidget(save_btn)
            preset_layout.addLayout(row)
        preset_desc = QLabel("Save your current settings or load them later. Profiles are stored in profiles.json.")
        preset_desc.setStyleSheet("color: #bbbbbb; font-size: 8pt;")
        preset_layout.addWidget(preset_desc)
        preset_group.setLayout(preset_layout)
        main_tab_layout.addWidget(preset_group)

        controls_group.setLayout(controls_layout)
        ctrl_tab_layout.addWidget(controls_group)
        
        # Set scroll content and add to scroll area
        scroll_area.setWidget(scroll_content)
        outer_layout.addWidget(scroll_area)
        
        main_container.addWidget(outer_widget)
        self.setLayout(main_container)
        self.setFixedSize(560, 600)

    def toggle_power(self):
        self.tracker.detection_active = not self.tracker.detection_active

    def toggle_mouse(self):
        self.tracker.mouse_tracking = not self.tracker.mouse_tracking

    def toggle_exclude(self):
        self.tracker.self_exclude = not self.tracker.self_exclude

    def toggle_headshot(self):
        self.tracker.headshot_mode = not self.tracker.headshot_mode

    def toggle_range(self):
        self.tracker.long_range = not self.tracker.long_range

    def cycle_model(self):
        self.tracker.cycle_model()

    def toggle_relative(self):
        self.tracker.relative_mouse = not self.tracker.relative_mouse

    def toggle_auto_shoot(self):
        self.tracker.auto_shoot = not self.tracker.auto_shoot

    def toggle_ensemble(self):
        self.tracker.ensemble = not self.tracker.ensemble

    def toggle_stealth(self, state):
        self.tracker.stealth_mode = state == Qt.Checked

    def toggle_smooth(self, state):
        self.tracker.extra_smooth = state == Qt.Checked
    
    def on_perf_mode_changed(self, mode):
        """Handle performance mode changes with optimized presets"""
        if mode == "Speed":
            self.conf_slider.setValue(20)
            self.iou_slider.setValue(45)
            self.speed_slider.setValue(75)  # Faster
        elif mode == "Accuracy":
            self.conf_slider.setValue(12)
            self.iou_slider.setValue(32)
            self.speed_slider.setValue(35)  # More precise
        elif mode == "Ultra":
            self.conf_slider.setValue(8)  # Maximum sensitivity
            self.iou_slider.setValue(28)
            self.speed_slider.setValue(25)  # Maximum precision
        else:  # Balanced
            self.conf_slider.setValue(15)
            self.iou_slider.setValue(38)
            self.speed_slider.setValue(50)
    
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()
    
    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self.drag_pos is not None:
            self.move(event.globalPos() - self.drag_pos)
            event.accept()

    def save_profile(self, idx: int):
        self.tracker.save_profile(idx)

    def load_profile(self, idx: int):
        if self.tracker.load_profile(idx):
            self.sync_ui_with_tracker()

    def sync_ui_with_tracker(self):
        # sliders
        try:
            self.conf_slider.setValue(int(self.tracker.confidence_threshold * 100))
            self.iou_slider.setValue(int(self.tracker.iou_threshold * 100))
            self.speed_slider.setValue(int(self.tracker.mouse_speed * 50))
            self.smoothing_slider.setValue(int(self.tracker.smoothing_amount * 100))
            self.offset_slider.setValue(min(100, max(0, int(self.tracker.aim_offset * 100 + 50))))
            self.pov_slider.setValue(int(self.tracker.pov_radius_pct * 100))
            # checkboxes
            self.stealth_check.setChecked(self.tracker.stealth_mode)
            self.smooth_check.setChecked(self.tracker.extra_smooth)
            # self-exclude tuning
            self.sx_iou_slider.setValue(int(self.tracker.self_exclude_iou*100))
            self.wz_slider.setValue(int(self.tracker.self_weapon_zone*100))
            # aim & fire tuning
            self.sc_slider.setValue(int(self.tracker.shoot_cooldown*100))
            self.st_slider.setValue(int(self.tracker.required_stability))
            self.sm_slider.setValue(int(self.tracker.mouse_step_max))
            self.mg_slider.setValue(int(self.tracker.mouse_gain*100))
        except Exception:
            pass

    def update_display(self):
        if self.tracker.detection_active:
            self.status_label.setText("SYSTEM ACTIVE")
            self.status_label.setStyleSheet("color: #00ff88; background: transparent; border: none;")
            self.status_indicator.setStyleSheet("color: #00ff88; background: transparent; border: none;")
            self.power_btn.setText("⏸ Turn OFF [K]")
        else:
            self.status_label.setText("SYSTEM PAUSED")
            self.status_label.setStyleSheet("color: #ff8844; background: transparent; border: none;")
            self.status_indicator.setStyleSheet("color: #ff8844; background: transparent; border: none;")
            self.power_btn.setText("▶ Turn ON [K]")

        if self.tracker.mouse_tracking:
            self.mouse_btn.setText("⏸ Mouse Tracking: ON [U]")
            self.mouse_btn.setStyleSheet(
                """
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #4CAF50, stop:1 #388E3C);
                    color: white;
                    padding: 8px;
                    border-radius: 5px;
                    border: 1px solid rgba(76, 175, 80, 150);
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #66BB6A, stop:1 #4CAF50);
                }
            """
            )
        else:
            self.mouse_btn.setText("▶ Mouse Tracking: OFF [U]")
            self.mouse_btn.setStyleSheet(
                """
                QPushButton {
                    background: rgba(96, 125, 139, 200);
                    color: white;
                    padding: 8px;
                    border-radius: 5px;
                    border: 1px solid rgba(96, 125, 139, 150);
                }
                QPushButton:hover {
                    background: rgba(120, 145, 159, 220);
                }
            """
            )

        if self.tracker.headshot_mode:
            self.headshot_btn.setText("🎯 Headshot Mode: ON [H]")
            self.headshot_btn.setStyleSheet(
                """
                QPushButton {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #E91E63, stop:1 #C2185B);
                    color: white;
                    padding: 8px;
                    border-radius: 5px;
                    border: 1px solid rgba(233, 30, 99, 150);
                }
                QPushButton:hover {
                    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                        stop:0 #F06292, stop:1 #E91E63);
                }
            """
            )
        else:
            self.headshot_btn.setText("🎯 Headshot Mode: OFF [H]")
            self.headshot_btn.setStyleSheet(
                """
                QPushButton {
                    background: rgba(156, 39, 176, 200);
                    color: white;
                    padding: 8px;
                    border-radius: 5px;
                    border: 1px solid rgba(156, 39, 176, 150);
                }
                QPushButton:hover {
                    background: rgba(176, 59, 196, 220);
                }
            """
            )

    def update_stats(self, fps, targets, inf_time, loop_time):
        self.stats_label.setText(f"FPS: {fps:.0f} | Targets: {targets}")
        self.perf_label.setText(f"Inf: {inf_time:.1f}ms | Loop: {loop_time:.1f}ms")
        
        # Update slider value labels
        speed_val = self.speed_slider.value() / 50.0
        self.speed_value.setText(f"{speed_val:.1f}x")
        
        smooth_val = self.smoothing_slider.value()
        self.smooth_value.setText(f"{smooth_val}%")
        
        offset_val = self.offset_slider.value() - 50
        self.offset_value.setText(f"{offset_val:+d}%")
        
        # Update confidence and IOU values
        conf_val = self.conf_slider.value()
        self.conf_value.setText(f"{conf_val}%")
        
        iou_val = self.iou_slider.value()
        self.iou_value.setText(f"{iou_val}%")

        # Update POV value
        pov_val = self.pov_slider.value()
        self.pov_value.setText(f"{pov_val}%")
        
        # Update tuning values
        try:
            self.sx_iou_value.setText(f"{int(self.tracker.self_exclude_iou*100)}%")
            self.wz_value.setText(f"{int(self.tracker.self_weapon_zone*100)}%")
            self.sc_value.setText(f"{int(self.tracker.shoot_cooldown*100)}ms")
            self.st_value.setText(str(int(self.tracker.required_stability)))
            self.sm_value.setText(str(int(self.tracker.mouse_step_max)))
            self.mg_value.setText(f"{self.tracker.mouse_gain:.2f}")
            self.mt_value.setText(str(int(self.tracker.max_targets)))
            self.mba_value.setText(str(int(self.tracker.min_box_area)))
            self.ds_value.setText(str(int(self.tracker.detection_stride)))
            self.ct_value.setText(str(int(self.tracker.cpu_threads)))
        except Exception:
            pass
        # Update model/range buttons
        current_model = getattr(self.tracker, "model_tag", "AUTO")
        self.model_btn.setText(f"🔄 Model: {current_model} [8/9/0]")
        self.range_btn.setText(
            f"🔭 Long Range: {'ON' if getattr(self.tracker, 'long_range', False) else 'OFF'} [6]"
        )
        # Update extra buttons
        self.game_cursor_btn.setText(
            f"🎮 In-Game Tracking: {'ON' if getattr(self.tracker, 'relative_mouse', False) else 'OFF'} [G]"
        )
        self.auto_shoot_btn.setText(
            f"🔫 Auto Shoot: {'ON' if getattr(self.tracker, 'auto_shoot', False) else 'OFF'} [J]"
        )
        self.ensemble_btn.setText(
            f"🧬 Ensemble: {'ON' if getattr(self.tracker, 'ensemble', False) else 'OFF'} [7]"
        )
        # Update self-exclude button label/color
        if self.tracker.self_exclude:
            self.exclude_btn.setText("🚫 Self-Exclude: ON [O]")
            self.exclude_btn.setStyleSheet(
                """
                QPushButton {
                    background: rgba(63, 81, 181, 200);
                    color: white;
                    padding: 8px;
                    border-radius: 5px;
                    border: 1px solid rgba(63, 81, 181, 150);
                }
                QPushButton:hover {
                    background: rgba(83, 101, 201, 220);
                }
                """
            )
        else:
            self.exclude_btn.setText("🚫 Self-Exclude: OFF [O]")
            self.exclude_btn.setStyleSheet(
                """
                QPushButton {
                    background: rgba(96, 125, 139, 200);
                    color: white;
                    padding: 8px;
                    border-radius: 5px;
                    border: 1px solid rgba(96, 125, 139, 150);
                }
                QPushButton:hover {
                    background: rgba(120, 145, 159, 220);
                }
                """
            )


class FortniteTracker:
    def __init__(self, initial_model: str | None = None):
        self.app = QApplication(sys.argv)
        self.running = True
        self.detection_active = True
        self.mouse_tracking = False
        self.headshot_mode = False
        self.stealth_mode = True
        self.extra_smooth = False  # default to more responsive tracking
        self.self_exclude = True
        self.long_range = False
        # Self-exclude tuning
        self.self_exclude_iou = 0.50  # IoU threshold vs anchor to ignore (0.3-0.7)
        self.self_weapon_zone = 0.60   # Right-side fraction of anchor treated as weapon zone (0.2-0.8)
        self.relative_mouse = True  # In-game tracking: send relative movement
        self.auto_shoot = False
        self.last_shot_time = 0.0
        self.shoot_cooldown = 0.35  # seconds (prevent rapid fire)
        self.target_stability = 0
        self.required_stability = 2
        self.last_target_box_for_shoot = None
        
        # Mouse input mode (merge of mouse_tracker features)
        self.mode_hold = False          # False=TOGGLE, True=HOLD
        self.focus_guard = True         # Only active when focused (noop placeholder)
        self.tracking_latch = True     # Used in TOGGLE mode
        self.rmb_held = False
        self.lalt_held = False
        
        # Mouse controller tuning
        self.mouse_step_max = 12
        self.mouse_gain = 0.18

        # Ensemble/Models
        self.ensemble = False
        self.models_cache: dict[str, YOLO] = {}
        
        # Sensitivity settings
        self.mouse_speed = 1.0
        self.smoothing_amount = 0.5
        self.aim_offset = 0.0
        
        # Performance & Accuracy settings (optimized defaults)
        self.confidence_threshold = 0.15  # Lower for better detection of distant targets
        self.iou_threshold = 0.38  # Optimized for accuracy
        self.max_targets = 35       # Max detections per frame
        self.min_box_area = 1200    # Filter tiny boxes (px^2)
        self.detection_stride = 1   # Process every Nth frame
        self.cpu_threads = 1        # Torch/OpenCV threads
        
        # POV filter (fraction of min(screen) radius)
        self.pov_radius_pct = 0.35

        # Tracking/persistence state
        self.tracks = []  # [{'box': (x1,y1,x2,y2), 'misses': int, 'age': int}]
        self.last_boxes: list[tuple[int,int,int,int]] = []
        self.last_aim: tuple[int, int] | None = None
        
        # Self-exclusion anchor (estimated player box)
        self.player_anchor_box: tuple[int,int,int,int] | None = None
        self.player_anchor_misses: int = 0
        
        # Anti-detection features
        self.detection_intervals = deque(maxlen=100)
        self.last_detection_time = time.time()
        self.human_reaction_times = deque(maxlen=50)
        self.last_missing_count = 0

        self.frame_times = deque(maxlen=30)
        self.inference_times = deque(maxlen=30)

        # Multi-threading with optimized queue sizes
        self.frame_queue = queue.Queue(maxsize=1)  # Reduced for lower latency
        self.result_queue = queue.Queue(maxsize=1)  # Single result for fastest updates
        self.inference_thread = None
        self.inference_running = False

        # Overlays
        self.status = StatusOverlay("Initializing...")
        self.status.start()
        self.overlay = TransparentOverlay()
        self.overlay.show()
        self.hud = ControlHUD(self)
        self.hud.show()

        self.mouse_controller = HumanMouseController(self)

        # Load model with preference for user's old best by default, but allow override
        print("Loading model...")
        from pathlib import Path

        def _choose_default() -> str:
            # Prefer old best first, then combined, then onnx/engine
            for p in [
                "best_new.pt",
                "best_ultimate.pt",
                "best_ultimate.engine",
                "best_ultimate.onnx",
            ]:
                if Path(p).exists():
                    return p
            return "yolo11n.pt"

        model_path = (
            initial_model if (initial_model and Path(initial_model).exists()) else _choose_default()
        )
        print(f"Using model: {model_path}")
        self._load_model(model_path)
        if self.is_pt:
            self.model.to("cuda")
            self.model.model.eval()
            self.model.fuse()

        # Create CUDA stream for async operations (PT only)
        self.cuda_stream = torch.cuda.Stream() if self.is_pt else None

        print("Initializing capture...")
        self.camera = dxcam.create(output_color="RGB")
        self.camera.start(target_fps=144, video_mode=True)
        time.sleep(0.2)

        # Warmup with optimized settings
        dummy = np.zeros((320, 320, 3), dtype=np.uint8)
        if self.is_pt:
            with torch.amp.autocast("cuda"), torch.no_grad():
                self.model(dummy, conf=0.15, verbose=False, device="cuda")
        else:
            self.model(dummy, conf=0.15, verbose=False, device="cuda")

        self.prev_boxes = deque(maxlen=3)  # Optimized balance of smoothing and responsiveness
        self.target_history = deque(maxlen=15)  # Better target tracking

        # Start inference thread
        self.start_inference_thread()

        self.setup_hotkeys()

        print("Ready!")
        self.status.update_text(
            "READY  [K]=Detect  [U]=Track  [O]=Self-Exclude  [6]=Range  [H]=Head  [L]=Stealth  [5]=Smooth  [G]=In-Game  [7]=Ensemble  [8/9/0]=Model"
        )

    def setup_hotkeys(self):
        def on_press(key):
            # Track modifier holds
            if key == keyboard.Key.alt_l:
                self.lalt_held = True
            try:
                if hasattr(key, "char") and key.char is not None:
                    c = key.char.lower()
                    if c == "k":  # Detect
                        self.detection_active = not self.detection_active
                        print(f"Detection: {'ON' if self.detection_active else 'OFF'}")
                    elif c == "u":
                        self.mouse_tracking = not self.mouse_tracking
                        print(f"Mouse Tracking: {'ON' if self.mouse_tracking else 'OFF'}")
                    elif c == "o":
                        self.self_exclude = not self.self_exclude
                        print(f"Self-Exclude: {'ON' if self.self_exclude else 'OFF'}")
                    elif c == "h":
                        self.headshot_mode = not self.headshot_mode
                        print(f"Headshot Mode: {'ON' if self.headshot_mode else 'OFF'}")
                    elif c == "l":
                        self.stealth_mode = not self.stealth_mode
                        print(f"Stealth Mode: {'ON' if self.stealth_mode else 'OFF'}")
                    elif c == "5":
                        self.extra_smooth = not self.extra_smooth
                        print(f"Extra Smooth: {'ON' if self.extra_smooth else 'OFF'}")
                    elif c == "6":
                        self.long_range = not self.long_range
                        print(f"Long Range: {'ON' if self.long_range else 'OFF'}")
                    elif c == "g":
                        self.relative_mouse = not self.relative_mouse
                        print(f"In-Game Tracking: {'ON' if self.relative_mouse else 'OFF'}")
                    elif c == "j":
                        self.auto_shoot = not self.auto_shoot
                        print(f"Auto Shoot: {'ON' if self.auto_shoot else 'OFF'}")
                    elif c == "7":
                        self.ensemble = not self.ensemble
                        print(f"Ensemble: {'ON' if self.ensemble else 'OFF'}")
                    elif c == "8":
                        from pathlib import Path
                        if Path("best_new.pt").exists():
                            print("Switching to best_new.pt")
                            self.reload_model("best_new.pt")
                    elif c == "9":
                        from pathlib import Path
                        if Path("best_ultimate.pt").exists():
                            print("Switching to best_ultimate.pt")
                            self.reload_model("best_ultimate.pt")
                    elif c == "0":
                        from pathlib import Path
                        if Path("best_ultimate.engine").exists():
                            print("Switching to best_ultimate.engine")
                            self.reload_model("best_ultimate.engine")
                        elif Path("best_ultimate.onnx").exists():
                            print("Switching to best_ultimate.onnx")
                            self.reload_model("best_ultimate.onnx")
            except AttributeError:
                pass

            # Function keys and latch/mode toggles
            try:
                if key == keyboard.Key.f1 and not self.mode_hold:
                    self.tracking_latch = not self.tracking_latch
                    print(f"Latch: {'ON' if self.tracking_latch else 'OFF'}")
                elif key == keyboard.Key.f2:
                    self.mode_hold = not self.mode_hold
                    print(f"Mode: {'HOLD' if self.mode_hold else 'TOGGLE'}")
                elif key == keyboard.Key.f3:
                    self.focus_guard = not self.focus_guard
                    print(f"Focus-Guard: {'ON' if self.focus_guard else 'OFF'}")
                elif key == keyboard.Key.f4:
                    try:
                        self.overlay.set_low_cpu(not self.overlay.low_cpu)
                        print(f"Display/CPU Mode: {'LOW' if self.overlay.low_cpu else 'HIGH'}")
                    except Exception:
                        pass
            except Exception:
                pass

        def on_release(key):
            if key == keyboard.Key.alt_l:
                self.lalt_held = False

        # Optional keyboard library fallback
        try:
            import keyboard as kb  # type: ignore

            for key_name, action in [
                ("k", lambda: (setattr(self, "detection_active", not self.detection_active), print(f"Detection: {'ON' if self.detection_active else 'OFF'}"))),
                ("u", lambda: (setattr(self, "mouse_tracking", not self.mouse_tracking), print(f"Mouse Tracking: {'ON' if self.mouse_tracking else 'OFF'}"))),
                ("o", lambda: (setattr(self, "self_exclude", not self.self_exclude), print(f"Self-Exclude: {'ON' if self.self_exclude else 'OFF'}"))),
                ("h", lambda: (setattr(self, "headshot_mode", not self.headshot_mode), print(f"Headshot: {'ON' if self.headshot_mode else 'OFF'}"))),
                ("l", lambda: (setattr(self, "stealth_mode", not self.stealth_mode), print(f"Stealth: {'ON' if self.stealth_mode else 'OFF'}"))),
                ("5", lambda: (setattr(self, "extra_smooth", not self.extra_smooth), print(f"Smooth: {'ON' if self.extra_smooth else 'OFF'}"))),
                ("6", lambda: (setattr(self, "long_range", not self.long_range), print(f"Long Range: {'ON' if self.long_range else 'OFF'}"))),
                ("g", lambda: (setattr(self, "relative_mouse", not self.relative_mouse), print(f"In-Game Tracking: {'ON' if self.relative_mouse else 'OFF'}"))),
                ("j", lambda: (setattr(self, "auto_shoot", not self.auto_shoot), print(f"Auto Shoot: {'ON' if self.auto_shoot else 'OFF'}"))),
                ("7", lambda: (setattr(self, "ensemble", not self.ensemble), print(f"Ensemble: {'ON' if self.ensemble else 'OFF'}"))),
                (
                    "8",
                    lambda: (
                        (print("Switching to best_new.pt"), self.reload_model("best_new.pt"))
                        if __import__("pathlib").Path("best_new.pt").exists()
                        else None
                    ),
                ),
                (
                    "9",
                    lambda: (
                        (
                            print("Switching to best_ultimate.pt"),
                            self.reload_model("best_ultimate.pt"),
                        )
                        if __import__("pathlib").Path("best_ultimate.pt").exists()
                        else None
                    ),
                ),
                (
                    "0",
                    lambda: (
                        (
                            print("Switching to best_ultimate.engine"),
                            self.reload_model("best_ultimate.engine"),
                        )
                        if __import__("pathlib").Path("best_ultimate.engine").exists()
                        else (
                            (
                                print("Switching to best_ultimate.onnx"),
                                self.reload_model("best_ultimate.onnx"),
                            )
                            if __import__("pathlib").Path("best_ultimate.onnx").exists()
                            else None
                        )
                    ),
                ),
            ]:
                kb.add_hotkey(key_name, action)
        except Exception:
            pass

        self.listener = keyboard.Listener(on_press=on_press, on_release=on_release)
        self.listener.start()

        # Mouse right-button hold detection
        try:
            from pynput import mouse as _mouse
            def _on_click(x, y, button, pressed):
                try:
                    if button == _mouse.Button.right:
                        self.rmb_held = bool(pressed)
                except Exception:
                    pass
            self.mouse_listener = _mouse.Listener(on_click=_on_click)
            self.mouse_listener.start()
        except Exception:
            self.mouse_listener = None

    # Presets API
    def get_settings_dict(self) -> dict:
        return dict(
            confidence_threshold=self.confidence_threshold,
            iou_threshold=self.iou_threshold,
            mouse_speed=self.mouse_speed,
            smoothing_amount=self.smoothing_amount,
            aim_offset=self.aim_offset,
            pov_radius_pct=self.pov_radius_pct,
            stealth_mode=self.stealth_mode,
            extra_smooth=self.extra_smooth,
            self_exclude=self.self_exclude,
            headshot_mode=self.headshot_mode,
            long_range=self.long_range,
            relative_mouse=self.relative_mouse,
            auto_shoot=self.auto_shoot,
            ensemble=self.ensemble,
            # tuning
            self_exclude_iou=self.self_exclude_iou,
            self_weapon_zone=self.self_weapon_zone,
            shoot_cooldown=self.shoot_cooldown,
            required_stability=self.required_stability,
            mouse_step_max=self.mouse_step_max,
            mouse_gain=self.mouse_gain,
        )

    def apply_settings_dict(self, d: dict):
        def get(k, default):
            return d.get(k, default)
        self.confidence_threshold = float(get('confidence_threshold', self.confidence_threshold))
        self.iou_threshold = float(get('iou_threshold', self.iou_threshold))
        self.mouse_speed = float(get('mouse_speed', self.mouse_speed))
        self.smoothing_amount = float(get('smoothing_amount', self.smoothing_amount))
        self.aim_offset = float(get('aim_offset', self.aim_offset))
        self.pov_radius_pct = float(get('pov_radius_pct', self.pov_radius_pct))
        self.stealth_mode = bool(get('stealth_mode', self.stealth_mode))
        self.extra_smooth = bool(get('extra_smooth', self.extra_smooth))
        self.self_exclude = bool(get('self_exclude', self.self_exclude))
        self.headshot_mode = bool(get('headshot_mode', self.headshot_mode))
        self.long_range = bool(get('long_range', self.long_range))
        self.relative_mouse = bool(get('relative_mouse', self.relative_mouse))
        self.auto_shoot = bool(get('auto_shoot', self.auto_shoot))
        self.ensemble = bool(get('ensemble', self.ensemble))
        # tuning
        self.self_exclude_iou = float(get('self_exclude_iou', self.self_exclude_iou))
        self.self_weapon_zone = float(get('self_weapon_zone', self.self_weapon_zone))
        self.shoot_cooldown = float(get('shoot_cooldown', self.shoot_cooldown))
        self.required_stability = int(get('required_stability', self.required_stability))
        self.mouse_step_max = int(get('mouse_step_max', self.mouse_step_max))
        self.mouse_gain = float(get('mouse_gain', self.mouse_gain))
        # Sync HUD sliders/switches
        if hasattr(self, 'hud') and self.hud:
            try:
                self.hud.sync_ui_with_tracker()
            except Exception:
                pass

    def save_profile(self, slot: int):
        try:
            path = Path('profiles.json')
            data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            data[str(slot)] = self.get_settings_dict()
            path.write_text(json.dumps(data, indent=2), encoding='utf-8')
            print(f"Saved Profile {slot}.")
        except Exception as e:
            print(f"Failed to save profile {slot}: {e}")

    def load_profile(self, slot: int):
        try:
            path = Path('profiles.json')
            if not path.exists():
                print("No profiles.json found.")
                return False
            data = json.loads(path.read_text(encoding='utf-8'))
            if str(slot) not in data:
                print(f"Profile {slot} not found.")
                return False
            self.apply_settings_dict(data[str(slot)])
            print(f"Loaded Profile {slot}.")
            return True
        except Exception as e:
            print(f"Failed to load profile {slot}: {e}")
            return False

    def start_inference_thread(self):
        """Separate thread for GPU inference"""

        def inference_worker():
            while self.inference_running:
                try:
                    frame = self.frame_queue.get(timeout=0.1)
                    boxes = self.detect(frame)
                    try:
                        self.result_queue.put_nowait(boxes)
                    except queue.Full:
                        pass
                except queue.Empty:
                    continue

        self.inference_running = True
        self.inference_thread = threading.Thread(target=inference_worker, daemon=True)
        self.inference_thread.start()

    def stop_inference_thread(self):
        self.inference_running = False
        if self.inference_thread:
            self.inference_thread.join(timeout=1.0)
            self.inference_thread = None

    def _load_model(self, path: str):
        # Load a model file/engine and configure PT/non-PT flags
        self.model = YOLO(path)
        try:
            import torch.nn as nn  # type: ignore

            self.is_pt = isinstance(getattr(self.model, "model", None), nn.Module)
        except Exception:
            self.is_pt = False
        if self.is_pt:
            self.model.to("cuda")
            self.model.model.eval()
            self.model.fuse()
        # Warmup
        dummy = np.zeros((320, 320, 3), dtype=np.uint8)
        if self.is_pt:
            with torch.amp.autocast("cuda"), torch.no_grad():
                self.model(dummy, conf=0.18, verbose=False, device="cuda")
        else:
            self.model(dummy, conf=0.18, verbose=False, device="cuda")
        # CUDA stream if PT
        self.cuda_stream = torch.cuda.Stream() if self.is_pt else None
        # Label current model tag
        from pathlib import Path as _P

        self.model_tag = _P(path).name
        # Build available model list and index
        from pathlib import Path

        preferred = [
            "best_new.pt",
            "best_ultimate.pt",
            "best_ultimate.engine",
            "best_ultimate.onnx",
            "runs/detect/combined_25e2/weights/best.pt",
            "runs/detect/combined_25e/weights/best.pt",
        ]
        self.available_models = [p for p in preferred if Path(p).exists()]
        if path in self.available_models:
            self.model_index = self.available_models.index(path)
        elif self.available_models:
            self.model_index = 0
        else:
            self.model_index = -1

    def reload_model(self, path: str):
        # Safely reload model by stopping thread and restarting
        self.stop_inference_thread()
        self._load_model(path)
        self.start_inference_thread()

    def cycle_model(self):
        if not getattr(self, "available_models", None):
            return
        current_path = getattr(self, "model_tag", None)
        # Stop thread before switching
        self.stop_inference_thread()
        tried = 0
        loaded = False
        while tried < len(self.available_models):
            self.model_index = (self.model_index + 1) % len(self.available_models)
            next_path = self.available_models[self.model_index]
            print(f"Switching to {next_path}")
            try:
                self._load_model(next_path)
                loaded = True
                break
            except Exception as e:
                print(f"Failed to load {next_path}: {e}")
                tried += 1
                continue
        if not loaded and current_path:
            # Restore previous model
            try:
                self._load_model(current_path)
            except Exception:
                pass
        # Restart thread
        self.start_inference_thread()

    def _ensure_model_cached(self, path: str) -> YOLO | None:
        if path in self.models_cache:
            return self.models_cache[path]
        try:
            m = YOLO(path)
            try:
                import torch.nn as nn  # type: ignore
                is_pt = isinstance(getattr(m, "model", None), nn.Module)
                if is_pt:
                    m.to("cuda")
                    m.model.eval()
                    m.fuse()
            except Exception:
                pass
            self.models_cache[path] = m
            return m
        except Exception as e:
            try:
                print(f"Skipping model {path}: {e}")
            except Exception:
                pass
            return None

    def _wbf_merge(self, boxes_with_scores, iou_thr=0.55):
        # boxes_with_scores: list of (x1,y1,x2,y2,score)
        boxes_with_scores = sorted(boxes_with_scores, key=lambda x: x[4], reverse=True)
        merged = []
        used = [False] * len(boxes_with_scores)
        for i, b in enumerate(boxes_with_scores):
            if used[i]:
                continue
            cluster = [i]
            x1,y1,x2,y2,s = b
            for j in range(i+1, len(boxes_with_scores)):
                if used[j]:
                    continue
                bx1,by1,bx2,by2,bs = boxes_with_scores[j]
                # IoU
                inter_x1 = max(x1, bx1)
                inter_y1 = max(y1, by1)
                inter_x2 = min(x2, bx2)
                inter_y2 = min(y2, by2)
                inter = max(0, inter_x2 - inter_x1) * max(0, inter_y2 - inter_y1)
                a1 = max(0, x2 - x1) * max(0, y2 - y1)
                a2 = max(0, bx2 - bx1) * max(0, by2 - by1)
                iou = inter / (a1 + a2 - inter + 1e-6)
                if iou >= iou_thr:
                    cluster.append(j)
            # weighted average by score
            tot = sum(boxes_with_scores[k][4] for k in cluster)
            wx1 = sum(boxes_with_scores[k][0]*boxes_with_scores[k][4] for k in cluster)/tot
            wy1 = sum(boxes_with_scores[k][1]*boxes_with_scores[k][4] for k in cluster)/tot
            wx2 = sum(boxes_with_scores[k][2]*boxes_with_scores[k][4] for k in cluster)/tot
            wy2 = sum(boxes_with_scores[k][3]*boxes_with_scores[k][4] for k in cluster)/tot
            merged.append((int(wx1), int(wy1), int(wx2), int(wy2)))
            for k in cluster:
                used[k] = True
        return merged

    def detect(self, frame):
        """Optimized detection with adaptive scaling and precision (single or ensemble)."""
        h, w = frame.shape[:2]

        # Optimized resolution scaling for speed and accuracy balance
        avg_time = np.mean(self.inference_times) if len(self.inference_times) > 5 else 14
        base_scale = 0.58 if not self.stealth_mode else 0.52
        if avg_time > 20:  # Faster threshold
            base_scale -= 0.04
        elif avg_time > 14:
            base_scale -= 0.01
        scale = min(0.68, base_scale + (0.10 if getattr(self, "long_range", False) else 0.0))

        small = cv2.resize(
            frame, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_LINEAR
        )  # Faster

        # Optimized confidence with dynamic adjustment for better accuracy
        base_conf = getattr(self, 'confidence_threshold', 0.15)
        recent_counts = [len(x) for x in list(self.prev_boxes)[-2:]] if self.prev_boxes else []
        
        # Reduce confidence in long range mode or when few recent detections
        if getattr(self, "long_range", False):
            dyn_conf = max(0.08, base_conf - 0.05)  # More aggressive for long range
        elif not recent_counts or sum(recent_counts) < 2:
            dyn_conf = max(0.10, base_conf - 0.02)
        else:
            dyn_conf = base_conf

        # POV-aware tuning: smaller POV => lower conf (more sensitive) and higher IOU (precision)
        pov = float(getattr(self, 'pov_radius_pct', 0.0) or 0.0)
        pov_iou_adj = 0.0
        base_max = int(getattr(self, 'max_targets', 35))
        max_det_val = base_max if not getattr(self, "long_range", False) else min(50, base_max + 15)
        if pov <= 0.25:
            dyn_conf = max(0.06, dyn_conf - 0.05)
            pov_iou_adj = 0.05
            max_det_val = min(max_det_val, 30)
        elif pov <= 0.45:
            dyn_conf = max(0.08, dyn_conf - 0.02)
            pov_iou_adj = 0.02
            max_det_val = min(max_det_val, 32)
        elif pov >= 0.85:
            dyn_conf = min(0.60, dyn_conf + 0.05)
            pov_iou_adj = -0.02
        elif pov >= 0.65:
            dyn_conf = min(0.60, dyn_conf + 0.02)
            pov_iou_adj = 0.0
        t0 = time.time()
        # Run single or ensemble inference
        models_to_run: list[YOLO]
        if self.ensemble and getattr(self, 'available_models', None):
            models_maybe = [self._ensure_model_cached(p) for p in self.available_models]
            models_to_run = [m for m in models_maybe if m is not None]
            if not models_to_run:
                models_to_run = [self.model]
        else:
            models_to_run = [self.model]

        results = []
        for m in models_to_run:
            # Optimized IOU threshold for better precision (POV-aware)
            user_iou = getattr(self, 'iou_threshold', 0.38)
            iou_val = user_iou + (0.04 if getattr(self, "long_range", False) else 0.0) + pov_iou_adj
            iou_val = min(0.70, max(0.25, iou_val))
            try:
                if self.is_pt:
                    with torch.amp.autocast("cuda"), torch.no_grad():
                        res = m(
                            small,
                            conf=dyn_conf,
                            iou=iou_val,
                            max_det=max_det_val,
                            verbose=False,
                            device="cuda",
                        )
                else:
                    res = m(
                        small,
                        conf=dyn_conf,
                        iou=iou_val,
                        max_det=max_det_val,
                        verbose=False,
                        device="cuda",
                    )
                results.extend(res)
            except Exception as e:
                try:
                    print(f"Model failed in ensemble, skipping: {getattr(m,'_weights', 'unknown')} ({e})")
                except Exception:
                    pass
                continue

        inf_time = (time.time() - t0) * 1000
        self.inference_times.append(inf_time)

        # Legacy zone region used ONLY to estimate player anchor
        ex_x = (w * 0.30, w * 0.56)
        ex_y = (h * 0.50, h * 0.95)

        boxes = []
        boxes_scored = []
        for r in results:
            if r.boxes is not None and len(r.boxes) > 0:
                xyxy = r.boxes.xyxy.cpu().numpy()
                confs = r.boxes.conf.cpu().numpy() if getattr(r.boxes, 'conf', None) is not None else [0.5]*len(xyxy)
                for (x1, y1, x2, y2), conf in zip(xyxy, confs):
                    box = (int(x1 / scale), int(y1 / scale), int(x2 / scale), int(y2 / scale))
                    # Min area filter
                    bw = box[2]-box[0]; bh = box[3]-box[1]
                    if (bw*bh) < int(getattr(self, 'min_box_area', 1200)):
                        continue
                    boxes_scored.append((*box, float(conf)))

        # Update player anchor from big boxes in region
        if self.self_exclude:
            candidates = []
            for (x1,y1,x2,y2,sc) in boxes_scored:
                cx = (x1+x2)//2; cy=(y1+y2)//2
                bw = x2-x1; bh = y2-y1; area=bw*bh
                in_zone = ex_x[0] <= cx <= ex_x[1] and ex_y[0] <= cy <= ex_y[1]
                if in_zone and (bw > 0.18*w and bh > 0.35*h or area > 14000):
                    candidates.append(((x1,y1,x2,y2), area))
            if candidates:
                cand_box = max(candidates, key=lambda t: t[1])[0]
                if self.player_anchor_box is None:
                    self.player_anchor_box = cand_box
                else:
                    px1,py1,px2,py2 = self.player_anchor_box
                    nx1,ny1,nx2,ny2 = cand_box
                    wgt = 0.85
                    self.player_anchor_box = (
                        int(wgt*px1 + (1-wgt)*nx1),
                        int(wgt*py1 + (1-wgt)*ny1),
                        int(wgt*px2 + (1-wgt)*nx2),
                        int(wgt*py2 + (1-wgt)*ny2),
                    )
                self.player_anchor_misses = 0
            else:
                self.player_anchor_misses += 1
                if self.player_anchor_misses > 20:
                    self.player_anchor_box = None

        # POV filter: keep only boxes whose center is inside radius
        try:
            radius_px = int(min(w, h) * float(self.pov_radius_pct))
        except Exception:
            radius_px = 0
        if radius_px > 0:
            cx0 = w // 2
            cy0 = h // 2
            filtered_scored = []
            r2 = radius_px * radius_px
            for b in boxes_scored:
                bx = (b[0] + b[2]) // 2
                by = (b[1] + b[3]) // 2
                if (bx - cx0) ** 2 + (by - cy0) ** 2 <= r2:
                    filtered_scored.append(b)
            boxes_scored = filtered_scored

        # Anchor-based self-exclusion: drop boxes highly overlapping your anchor
        if self.self_exclude and self.player_anchor_box is not None:
            ax1,ay1,ax2,ay2 = self.player_anchor_box
            aw = max(1, ax2-ax1); ah = max(1, ay2-ay1); aarea = aw*ah
            # define weapon zone (right side of anchor)
            wz_frac = float(getattr(self, 'self_weapon_zone', 0.6))
            wz_x1 = ax1 + int(aw*(1.0 - min(max(wz_frac,0.2),0.8)))
            wz_y1 = ay1 + int(ah*0.25)
            wz_x2 = ax2
            wz_y2 = ay2
            filtered_scored = []
            for b in boxes_scored:
                bx1,by1,bx2,by2,sc = b
                bw = bx2-bx1; bh = by2-by1; barea = max(1,bw*bh)
                iou_to_anchor = self._iou((bx1,by1,bx2,by2), self.player_anchor_box)
                # ignore if highly overlapping anchor and big enough (likely yourself)
                if iou_to_anchor > float(getattr(self,'self_exclude_iou',0.5)) and barea > 0.35*aarea:
                    continue
                # weapon-like: small vs anchor, elongated, and center inside right-side weapon zone
                cx = (bx1+bx2)//2; cy=(by1+by2)//2
                aspect = (bw/max(1,bh)) if bw>=bh else (bh/max(1,bw))
                center_in_wz = (cx >= wz_x1 and cx <= wz_x2 and cy >= wz_y1 and cy <= wz_y2)
                if center_in_wz and barea < 0.30*aarea and aspect > 1.8:
                    continue
                filtered_scored.append(b)
            boxes_scored = filtered_scored

        # If ensemble is ON and we have multiple models, merge; else drop scores
        if self.ensemble:
            boxes = self._wbf_merge(boxes_scored, iou_thr=0.55)
        else:
            boxes = [(x1,y1,x2,y2) for (x1,y1,x2,y2,_) in boxes_scored]

        return boxes

    def _iou(self, a, b):
        ax1, ay1, ax2, ay2 = a
        bx1, by1, bx2, by2 = b
        inter_x1 = max(ax1, bx1)
        inter_y1 = max(ay1, by1)
        inter_x2 = min(ax2, bx2)
        inter_y2 = min(ay2, by2)
        inter_w = max(0, inter_x2 - inter_x1)
        inter_h = max(0, inter_y2 - inter_y1)
        inter = inter_w * inter_h
        area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
        area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
        union = area_a + area_b - inter + 1e-6
        return inter / union

    def _center_distance(self, a, b):
        ax = (a[0] + a[2]) * 0.5
        ay = (a[1] + a[3]) * 0.5
        bx = (b[0] + b[2]) * 0.5
        by = (b[1] + b[3]) * 0.5
        dx = ax - bx
        dy = ay - by
        return (dx * dx + dy * dy) ** 0.5

    def smooth_boxes(self, boxes):
        """Robust per-frame smoothing with simple association and short persistence.
        - Matches current boxes to previous by IoU, then center distance
        - Applies EMA based on size and user smoothing
        - If no detections, keep last for 1 frame to reduce flicker
        """
        if not boxes:
            return self.last_boxes if self.last_boxes else []

        if not self.last_boxes:
            self.last_boxes = boxes
            return boxes

        prev = self.last_boxes[:]
        used_prev = [False] * len(prev)
        smoothed: list[tuple[int,int,int,int]] = []

        for b in boxes:
            # Find best match in prev
            best_idx = -1
            best_score = -1e9
            for i, pb in enumerate(prev):
                if used_prev[i]:
                    continue
                iou = self._iou(b, pb)
                dist = self._center_distance(b, pb)
                score = (iou * 3.0) - (dist / 200.0)
                if score > best_score:
                    best_score = score
                    best_idx = i
            if best_idx >= 0:
                pb = prev[best_idx]
                used_prev[best_idx] = True
                area = (b[2] - b[0]) * (b[3] - b[1])
                base = self.smoothing_amount
                if self.extra_smooth:
                    if area < 2000:
                        w = 0.72 + (1 - 0.72) * (1 - base)
                    elif area < 5000:
                        w = 0.82 + (1 - 0.82) * (1 - base)
                    else:
                        w = 0.90 + (1 - 0.90) * (1 - base)
                else:
                    if area < 2000:
                        w = 0.82 + (1 - 0.82) * (1 - base)
                    elif area < 5000:
                        w = 0.90 + (1 - 0.90) * (1 - base)
                    else:
                        w = 0.95 + (1 - 0.95) * (1 - base)
                smoothed.append(tuple(int(w * nb + (1 - w) * pbv) for nb, pbv in zip(b, pb)))
            else:
                smoothed.append(b)

        self.last_boxes = smoothed
        return smoothed

    def prioritize_target(self, boxes):
        """Smart target selection"""
        if not boxes:
            return None

        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        point = POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
        mouse_x, mouse_y = point.x, point.y

        best_target = None
        best_score = -999999

        # Anchor-based exclusion during selection
        for box in boxes:
            x1, y1, x2, y2 = box
            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2

            if self.self_exclude and self.player_anchor_box is not None:
                ax1,ay1,ax2,ay2 = self.player_anchor_box
                aw = max(1, ax2-ax1); ah = max(1, ay2-ay1); aarea = aw*ah
                iou_to_anchor = self._iou(box, self.player_anchor_box)
                if iou_to_anchor > float(getattr(self,'self_exclude_iou',0.5)) and (x2-x1)*(y2-y1) > 0.35*aarea:
                    continue
                # weapon zone in selection too
                wz_frac = float(getattr(self,'self_weapon_zone',0.6))
                wz_x1 = ax1 + int(aw*(1.0 - min(max(wz_frac,0.2),0.8)))
                wz_y1 = ay1 + int(ah*0.25)
                wz_x2 = ax2
                wz_y2 = ay2
                cx = (x1+x2)//2; cy=(y1+y2)//2
                bw = x2-x1; bh = y2-y1; barea=bw*bh
                aspect = (bw/max(1,bh)) if bw>=bh else (bh/max(1,bw))
                center_in_wz = (cx >= wz_x1 and cx <= wz_x2 and cy >= wz_y1 and cy <= wz_y2)
                if center_in_wz and barea < 0.30*aarea and aspect > 1.8:
                    continue

            dist = math.sqrt((cx - mouse_x) ** 2 + (cy - mouse_y) ** 2)
            size = (x2 - x1) * (y2 - y1)

            # Heavily prioritize closer targets, modest size influence, slight stickiness
            stick = 0.0
            if self.target_history:
                try:
                    px1, py1, px2, py2 = self.target_history[-1]
                    pcx = (px1 + px2) // 2
                    pcy = (py1 + py2) // 2
                    pd = math.sqrt((cx - pcx) ** 2 + (cy - pcy) ** 2)
                    stick = max(0.0, 1.0 - (pd / 300.0))  # up to +1 near previous
                except Exception:
                    stick = 0.0
            score = -(dist / 12) + (size / 15000) + stick

            if score > best_score:
                best_score = score
                best_target = box

        return best_target

    def get_aim_point(self, box):
        x1, y1, x2, y2 = box
        cx = (x1 + x2) // 2
        
        box_height = y2 - y1
        offset = int(box_height * self.aim_offset)

        if self.headshot_mode:
            cy = int(y1 + (y2 - y1) * 0.25) + offset
        else:
            if getattr(self, "long_range", False):
                cy = int(y1 + (y2 - y1) * 0.45) + offset  # center-of-mass for distant accuracy
            else:
                cy = (y1 + y2) // 2 + offset

        return cx, cy

    def move_mouse(self, boxes):
        if not boxes or not self.is_tracking_active():
            return
        
        # Optimized reaction time simulation - faster but still natural
        current_time = time.time()
        time_since_last = current_time - self.last_detection_time
        
        # Reduced minimum delay for faster response (100-250ms)
        if time_since_last < 0.08:  # Faster minimum
            return
        
        # Less frequent delays for better responsiveness
        if random.random() < 0.15:  # 15% chance instead of 30%
            reaction_delay = random.uniform(0.08, 0.20)  # Shorter delays
            time.sleep(reaction_delay)
            self.human_reaction_times.append(reaction_delay)

        target = self.prioritize_target(boxes)
        if target:
            aim_x, aim_y = self.get_aim_point(target)

            # Update stability for auto-shoot
            stable = False
            if getattr(self, 'last_target_box_for_shoot', None) is not None:
                try:
                    iou_val = self._iou(target, self.last_target_box_for_shoot)
                    dist_val = self._center_distance(target, self.last_target_box_for_shoot)
                    stable = (iou_val > 0.30 and dist_val < 60)
                except Exception:
                    stable = False
            self.target_stability = (self.target_stability + 1) if stable else 1
            self.last_target_box_for_shoot = target

            # Smooth aim point to reduce choppiness
            if self.last_aim is not None:
                # More smoothing when extra_smooth enabled and slider high
                prev_x, prev_y = self.last_aim
                # smoothing_factor applies to previous point contribution
                smoothing_factor = (0.15 + 0.55 * self.smoothing_amount)
                if self.extra_smooth:
                    smoothing_factor = min(0.80, smoothing_factor + 0.10)
                # In relative mode, keep smoothing moderate to avoid lag
                if getattr(self, 'relative_mouse', False):
                    smoothing_factor = min(smoothing_factor, 0.45)
                aim_x = int((1 - smoothing_factor) * aim_x + smoothing_factor * prev_x)
                aim_y = int((1 - smoothing_factor) * aim_y + smoothing_factor * prev_y)
            self.last_aim = (aim_x, aim_y)

            # Optimized variable delays based on stealth mode
            if self.stealth_mode:
                if random.random() < 0.18:  # Less frequent for better speed
                    time.sleep(random.uniform(0.01, 0.04))  # Shorter delays
            else:
                if random.random() < 0.08:  # Even less frequent
                    time.sleep(random.uniform(0.005, 0.015))  # Minimal delays

            # Move mouse: use relative step in-game, else smooth Bezier
            if getattr(self, 'relative_mouse', False):
                self.mouse_controller.step_towards(aim_x, aim_y)
            else:
                self.mouse_controller.move_to(aim_x, aim_y)

            # Auto shoot when stable and crosshair is close
            if getattr(self, 'auto_shoot', False) and self.target_stability >= self.required_stability:
                # Compute on-screen aim error
                class POINT(ctypes.Structure):
                    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
                pt = POINT()
                ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
                err = ((aim_x - pt.x) ** 2 + (aim_y - pt.y) ** 2) ** 0.5
                shoot_radius = 20 if not self.headshot_mode else 16
                if err <= shoot_radius and (current_time - self.last_shot_time) >= self.shoot_cooldown:
                    self.mouse_controller.left_click()
                    self.last_shot_time = current_time

            self.last_detection_time = current_time

    def compute_tracking_active(self) -> bool:
        # Focus guard placeholder: always True unless disabled logic added
        guard_ok = (not self.focus_guard) or True
        if self.mode_hold:
            hold_pressed = self.lalt_held or self.rmb_held
            return guard_ok and hold_pressed and self.mouse_tracking
        else:
            return guard_ok and self.tracking_latch and self.mouse_tracking

    # Backward-compatible alias
    def is_tracking_active(self) -> bool:
        return self.compute_tracking_active()

    def run(self):
        try:
            while self.running:
                loop_start = time.time()

                frame = self.camera.get_latest_frame()
                if frame is None:
                    continue

                # Update overlay POV circle
                try:
                    h, w = frame.shape[:2]
                    pov_r = int(min(w, h) * float(self.pov_radius_pct))
                except Exception:
                    pov_r = 0
                self.overlay.update_pov(pov_r)

                if self.detection_active:
                    # Send frame to inference thread with stride
                    try:
                        self._frame_iter = getattr(self, '_frame_iter', 0) + 1
                        stride = int(getattr(self, 'detection_stride', 1))
                        if stride <= 1 or (self._frame_iter % stride == 0):
                            self.frame_queue.put_nowait(frame.copy())
                    except queue.Full:
                        pass

                    # Get latest results
                    try:
                        boxes = self.result_queue.get_nowait()
                        boxes = self.smooth_boxes(boxes)
                        self.move_mouse(boxes)
                        self.last_missing_count = 0
                    except queue.Empty:
                        # Use last boxes briefly to reduce flicker
                        self.last_missing_count += 1
                        boxes = self.last_boxes if self.last_missing_count <= 2 else []
                else:
                    boxes = []

                self.overlay.update_boxes(boxes)
                # Remember last boxes for persistence
                self.last_boxes = boxes

                loop_time = (time.time() - loop_start) * 1000
                self.frame_times.append(loop_time)
                fps = 1000 / max(1, np.mean(self.frame_times))
                avg_inf = np.mean(self.inference_times) if self.inference_times else 0

                self.hud.update_stats(fps, len(boxes), avg_inf, loop_time)

                status = f"FORTNITE • {fps:.0f} FPS"
                if not self.detection_active:
                    status += " • PAUSED"
                elif len(boxes) > 0:
                    status += f" • {len(boxes)}T"
                if self.is_tracking_active():
                    status += " • TRACK"
                if self.headshot_mode:
                    status += " • HEAD"
                if self.stealth_mode:
                    status += " • STEALTH"
                self.status.update_text(status)

                self.app.processEvents()

        except KeyboardInterrupt:
            pass
        finally:
            self.inference_running = False
            if self.inference_thread:
                self.inference_thread.join(timeout=1.0)
            self.camera.stop()
            try:
                self.listener.stop()
            except Exception:
                pass
            try:
                if getattr(self, 'mouse_listener', None):
                    self.mouse_listener.stop()
            except Exception:
                pass
            self.status.stop()
            self.hud.close()
            self.overlay.close()
            self.app.quit()
            print("Stopped.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=str, default="", help="Path to model (.pt/.onnx/.engine)")
    args, _ = parser.parse_known_args()
    init_model = args.model if args.model else None
    tracker = FortniteTracker(initial_model=init_model)
    tracker.run()


if __name__ == "__main__":
    main()
