from collections import deque
import ctypes
import queue
import random
import sys
import time

import cv2
import dxcam
import numpy as np
from pynput import keyboard
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget
import torch
from ultralytics import YOLO

from overlay import StatusOverlay
from screen_overlay import TransparentOverlay


# Human-like mouse movement with Bezier curves and natural timing
class HumanMouseController:
    def __init__(self):
        self.last_move_time = 0
        self.move_delay = 0.0015  # Optimized for maximum speed and naturalness
        self.movement_pattern = random.choice(['smooth', 'fast', 'precise'])
        self.pattern_change_time = time.time()

    def _bezier_curve(self, start, end, control_points=2):
        """Generate smooth Bezier curve points with optimized distribution"""
        distance = np.sqrt((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2)
        num_points = max(5, min(12, int(distance / 15)))  # Optimized for speed
        t = np.linspace(0, 1, num_points)

        # Add random control points for natural curve
        points = [start]
        for _ in range(control_points):
            mid_x = random.uniform(min(start[0], end[0]), max(start[0], end[0]))
            mid_y = random.uniform(min(start[1], end[1]), max(start[1], end[1]))
            points.append((mid_x, mid_y))
        points.append(end)

        # Calculate Bezier curve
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
        """Calculate binomial coefficient"""
        if k > n - k:
            k = n - k
        result = 1
        for i in range(k):
            result = result * (n - i) // (i + 1)
        return result

    def _ease_in_out_cubic(self, t):
        """Easing function for acceleration/deceleration"""
        if t < 0.5:
            return 4 * t * t * t
        else:
            return 1 - pow(-2 * t + 2, 3) / 2

    def move_to(self, target_x, target_y):
        """Move mouse with human-like behavior"""
        # Rate limiting
        current_time = time.time()
        if current_time - self.last_move_time < self.move_delay:
            return

        # Get current position
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        point = POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
        start_x, start_y = point.x, point.y

        # Don't move if already close
        distance = np.sqrt((target_x - start_x) ** 2 + (target_y - start_y) ** 2)
        if distance < 3:
            return

        # Generate curve with randomness
        curve_points = self._bezier_curve((start_x, start_y), (target_x, target_y))

        # Minimal overshoot for naturalness
        if distance > 80 and random.random() < 0.2:  # Less frequent
            overshoot_x = target_x + random.randint(-1, 1)
            overshoot_y = target_y + random.randint(-1, 1)
            curve_points.append((overshoot_x, overshoot_y))
            curve_points.append((target_x, target_y))

        # Move along curve with optimized timing
        for i, (x, y) in enumerate(curve_points):
            t = i / len(curve_points)
            
            # Speed-optimized timing
            if t < 0.3:
                delay = self.move_delay * random.uniform(0.5, 0.7)
            elif t > 0.85:
                delay = self.move_delay * random.uniform(0.8, 1.0)
            else:
                delay = self.move_delay * random.uniform(0.6, 0.8)

            # Minimal jitter for smoothness
            jitter_x = x + random.randint(0, 1) * random.choice([-1, 1])
            jitter_y = y + random.randint(0, 1) * random.choice([-1, 1])

            ctypes.windll.user32.SetCursorPos(jitter_x, jitter_y)
            time.sleep(delay)

        self.last_move_time = time.time()


class ControlHUD(QWidget):
    def __init__(self, tracker):
        super().__init__()
        self.tracker = tracker
        self.setWindowTitle("Fortnite Detector")
        self.setWindowFlags(Qt.WindowStaysOnTopHint)
        self.setup_ui()

        # Update timer
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_display)
        self.timer.start(50)  # 20Hz update rate

    def setup_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(8)

        # Title
        title = QLabel("🎯 Fortnite Detector PRO")
        title.setFont(QFont("Arial", 14, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        # Status
        self.status_label = QLabel("Status: ACTIVE")
        self.status_label.setFont(QFont("Arial", 11, QFont.Bold))
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet("color: #4CAF50;")
        layout.addWidget(self.status_label)

        # Toggle button
        self.power_btn = QPushButton("Turn OFF [T]")
        self.power_btn.setFont(QFont("Arial", 10, QFont.Bold))
        self.power_btn.clicked.connect(self.toggle_power)
        self.power_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #ff9800;
                color: white;
                padding: 10px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #e68900;
            }
        """
        )
        layout.addWidget(self.power_btn)

        # Mouse tracking
        self.mouse_btn = QPushButton("Mouse Tracking: OFF [M]")
        self.mouse_btn.setFont(QFont("Arial", 9, QFont.Bold))
        self.mouse_btn.clicked.connect(self.toggle_mouse)
        self.mouse_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #607D8B;
                color: white;
                padding: 8px;
                border-radius: 4px;
            }
        """
        )
        layout.addWidget(self.mouse_btn)

        # Headshot mode
        self.headshot_btn = QPushButton("Headshot Mode: OFF [H]")
        self.headshot_btn.setFont(QFont("Arial", 9, QFont.Bold))
        self.headshot_btn.clicked.connect(self.toggle_headshot)
        self.headshot_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #9C27B0;
                color: white;
                padding: 8px;
                border-radius: 4px;
            }
        """
        )
        layout.addWidget(self.headshot_btn)

        # Stats
        self.stats_label = QLabel("FPS: 0 | Targets: 0")
        self.stats_label.setFont(QFont("Arial", 10))
        self.stats_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.stats_label)

        # Performance stats
        self.perf_label = QLabel("Inf: 0ms | Total: 0ms")
        self.perf_label.setFont(QFont("Arial", 8))
        self.perf_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.perf_label)

        # Quit
        quit_btn = QPushButton("Quit [Q]")
        quit_btn.setFont(QFont("Arial", 10))
        quit_btn.clicked.connect(lambda: setattr(self.tracker, "running", False))
        quit_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #f44336;
                color: white;
                padding: 8px;
                border-radius: 5px;
            }
        """
        )
        layout.addWidget(quit_btn)

        self.setLayout(layout)
        self.setFixedSize(280, 300)

    def toggle_power(self):
        self.tracker.detection_active = not self.tracker.detection_active

    def toggle_mouse(self):
        self.tracker.mouse_tracking = not self.tracker.mouse_tracking

    def toggle_headshot(self):
        self.tracker.headshot_mode = not self.tracker.headshot_mode

    def update_display(self):
        # Update status
        if self.tracker.detection_active:
            self.status_label.setText("Status: ACTIVE")
            self.status_label.setStyleSheet("color: #4CAF50;")
            self.power_btn.setText("Turn OFF [T]")
        else:
            self.status_label.setText("Status: PAUSED")
            self.status_label.setStyleSheet("color: #f44336;")
            self.power_btn.setText("Turn ON [T]")

        # Update mouse tracking
        if self.tracker.mouse_tracking:
            self.mouse_btn.setText("Mouse Tracking: ON [M]")
            self.mouse_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #4CAF50;
                    color: white;
                    padding: 8px;
                    border-radius: 4px;
                }
            """
            )
        else:
            self.mouse_btn.setText("Mouse Tracking: OFF [M]")
            self.mouse_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #607D8B;
                    color: white;
                    padding: 8px;
                    border-radius: 4px;
                }
            """
            )

        # Update headshot mode
        if self.tracker.headshot_mode:
            self.headshot_btn.setText("Headshot Mode: ON [H]")
            self.headshot_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #E91E63;
                    color: white;
                    padding: 8px;
                    border-radius: 4px;
                }
            """
            )
        else:
            self.headshot_btn.setText("Headshot Mode: OFF [H]")
            self.headshot_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #9C27B0;
                    color: white;
                    padding: 8px;
                    border-radius: 4px;
                }
            """
            )

    def update_stats(self, fps, targets, inf_time, total_time):
        self.stats_label.setText(f"FPS: {fps:.0f} | Targets: {targets}")
        self.perf_label.setText(f"Inf: {inf_time:.1f}ms | Total: {total_time:.1f}ms")


class FortniteTracker:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.running = True
        self.detection_active = True
        self.mouse_tracking = False
        self.headshot_mode = False

        # Performance metrics
        self.frame_times = deque(maxlen=30)
        self.inference_times = deque(maxlen=30)

        # Thread-safe queues
        self.frame_queue = queue.Queue(maxsize=2)
        self.result_queue = queue.Queue(maxsize=2)

        # Overlays
        self.status = StatusOverlay("Initializing...")
        self.status.start()
        self.overlay = TransparentOverlay()
        self.overlay.show()
        self.hud = ControlHUD(self)
        self.hud.show()

        # Human-like mouse controller
        self.mouse_controller = HumanMouseController()

        # Load model (prefer TensorRT engine if present, then best_ultimate.pt, else best_new.pt)
        print("Loading model...")
        from pathlib import Path

        if Path("best_ultimate.engine").exists():
            print("Using TensorRT engine: best_ultimate.engine")
            self.model = YOLO("best_ultimate.engine")
        elif Path("best_ultimate.pt").exists():
            print("Using trained combined model: best_ultimate.pt")
            self.model = YOLO("best_ultimate.pt")
        elif Path("best_ultimate.onnx").exists():
            print("Using ONNX model: best_ultimate.onnx")
            self.model = YOLO("best_ultimate.onnx")
        else:
            print("Using current model: best_new.pt")
            self.model = YOLO("best_new.pt")
        try:
            import torch.nn as nn  # type: ignore

            self.is_pt = isinstance(getattr(self.model, "model", None), nn.Module)
        except Exception:
            self.is_pt = False
        if self.is_pt:
            self.model.to("cuda")
            self.model.model.eval()
            self.model.fuse()

        # Setup capture
        print("Initializing capture...")
        self.camera = dxcam.create(output_color="RGB")
        self.camera.start(target_fps=144, video_mode=True)
        time.sleep(0.2)

        # Warmup with optimized confidence
        dummy = np.zeros((320, 320, 3), dtype=np.uint8)
        if self.is_pt:
            with torch.amp.autocast("cuda"), torch.no_grad():
                self.model(dummy, conf=0.15, verbose=False, device="cuda")
        else:
            self.model(dummy, conf=0.15, verbose=False, device="cuda")

        # Tracking - optimized for balance
        self.prev_boxes = deque(maxlen=3)
        self.target_history = deque(maxlen=12)

        # Setup keyboard listener
        self.setup_hotkeys()

        print("Ready!")
        self.status.update_text("READY")

    def setup_hotkeys(self):
        """Setup global keyboard listener"""

        def on_press(key):
            try:
                if hasattr(key, "char"):
                    if key.char == "t":
                        self.detection_active = not self.detection_active
                    elif key.char == "m":
                        self.mouse_tracking = not self.mouse_tracking
                    elif key.char == "h":
                        self.headshot_mode = not self.headshot_mode
                    elif key.char == "q":
                        self.running = False
            except AttributeError:
                pass

        self.listener = keyboard.Listener(on_press=on_press)
        self.listener.start()

    def detect(self, frame):
        """Optimized detection with adaptive scaling"""
        h, w = frame.shape[:2]

        # Optimized resolution scaling for speed and accuracy
        avg_time = np.mean(self.inference_times) if self.inference_times else 14
        if avg_time > 18:  # If inference is slow
            scale = 0.50
        elif avg_time > 13:
            scale = 0.55
        else:
            scale = 0.58  # Better detail for accuracy

        small = cv2.resize(
            frame, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_LINEAR
        )  # Faster interpolation

        t0 = time.time()
        if self.is_pt:
            with torch.amp.autocast("cuda"), torch.no_grad():
                results = self.model(
                    small, conf=0.15, iou=0.38, max_det=30, verbose=False, device="cuda"
                )
        else:
            results = self.model(
                small, conf=0.15, iou=0.38, max_det=30, verbose=False, device="cuda"
            )

        inf_time = (time.time() - t0) * 1000
        self.inference_times.append(inf_time)

        # Optimized exclusion zone for player character
        exclude_x = (w * 0.36, w * 0.50)  # Balanced horizontal
        exclude_y = (h * 0.40, h * 0.86)  # Optimized vertical

        boxes = []
        for r in results:
            if r.boxes is not None and len(r.boxes) > 0:
                xyxy = r.boxes.xyxy.cpu().numpy()
                for x1, y1, x2, y2 in xyxy:
                    box = (int(x1 / scale), int(y1 / scale), int(x2 / scale), int(y2 / scale))

                    # Calculate box center and size
                    box_cx = (box[0] + box[2]) // 2
                    box_cy = (box[1] + box[3]) // 2
                    box_width = box[2] - box[0]
                    box_height = box[3] - box[1]
                    box_area = box_width * box_height

                    # Only exclude large close targets (your character)
                    # Small targets always pass through for better detection
                    if (
                        exclude_x[0] <= box_cx <= exclude_x[1]
                        and exclude_y[0] <= box_cy <= exclude_y[1]
                        and box_area > 5500
                    ):  # Optimized threshold
                        continue

                    boxes.append(box)

        return boxes

    def smooth_boxes(self, boxes):
        """Optimized distance-adaptive smoothing for responsiveness"""
        if not boxes:
            self.prev_boxes.clear()
            return []

        self.prev_boxes.append(boxes)

        if len(self.prev_boxes) >= 2:
            smoothed = []
            for i, box in enumerate(boxes):
                if i < len(self.prev_boxes[-2]):
                    prev = self.prev_boxes[-2][i]

                    # Calculate box size to determine distance
                    box_area = (box[2] - box[0]) * (box[3] - box[1])

                    # Optimized smoothing for better responsiveness
                    if box_area < 2000:  # Very small/distant
                        weight = 0.75  # Moderate smoothing, still responsive
                    elif box_area < 5000:  # Medium distance
                        weight = 0.82  # Light smoothing
                    else:  # Close targets
                        weight = 0.90  # Very fast response

                    smoothed.append(
                        tuple(int(weight * n + (1 - weight) * p) for n, p in zip(box, prev))
                    )
                else:
                    smoothed.append(box)
            return smoothed
        return boxes

    def prioritize_target(self, boxes):
        """Intelligent target prioritization"""
        if not boxes:
            return None

        # Get screen center
        class POINT(ctypes.Structure):
            _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

        point = POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
        mouse_x, mouse_y = point.x, point.y

        # Score each target
        best_target = None
        best_score = -1

        for box in boxes:
            x1, y1, x2, y2 = box
            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2

            # Distance to crosshair (lower is better)
            dist = np.sqrt((cx - mouse_x) ** 2 + (cy - mouse_y) ** 2)

            # Box size (larger = closer/more important)
            size = (x2 - x1) * (y2 - y1)

            # Heavily prioritize closer targets, size matters less
            # Closer = higher score (negative distance means closer is better)
            score = -(dist / 20) + (size / 10000)

            if score > best_score:
                best_score = score
                best_target = box

        return best_target

    def get_aim_point(self, box):
        """Calculate aim point (center or headshot zone)"""
        x1, y1, x2, y2 = box
        cx = (x1 + x2) // 2

        if self.headshot_mode:
            # Aim at upper 25% of bounding box (head area)
            cy = int(y1 + (y2 - y1) * 0.25)
        else:
            # Aim at center
            cy = (y1 + y2) // 2

        return cx, cy

    def move_mouse(self, boxes):
        """Optimized mouse control with natural behavior"""
        if not boxes or not self.mouse_tracking:
            return

        target = self.prioritize_target(boxes)
        if target:
            aim_x, aim_y = self.get_aim_point(target)

            # Minimal reaction delay for maximum responsiveness
            if random.random() < 0.05:  # 5% chance of micro-hesitation
                time.sleep(random.uniform(0.003, 0.010))

            self.mouse_controller.move_to(aim_x, aim_y)

    def run(self):
        try:
            while self.running:
                loop_start = time.time()

                frame = self.camera.get_latest_frame()
                if frame is None:
                    continue

                # Detect
                if self.detection_active:
                    boxes = self.detect(frame)
                    boxes = self.smooth_boxes(boxes)
                    self.move_mouse(boxes)
                else:
                    boxes = []

                # Update overlays
                self.overlay.update_boxes(boxes)

                # Calculate performance metrics
                loop_time = (time.time() - loop_start) * 1000
                self.frame_times.append(loop_time)
                fps = 1000 / max(1, np.mean(self.frame_times))
                avg_inf = np.mean(self.inference_times) if self.inference_times else 0

                self.hud.update_stats(fps, len(boxes), avg_inf, loop_time)

                # Update status
                status = f"FORTNITE • {fps:.0f} FPS"
                if not self.detection_active:
                    status += " • PAUSED"
                elif len(boxes) > 0:
                    status += f" • {len(boxes)} target{'s' if len(boxes) > 1 else ''}"
                if self.mouse_tracking:
                    status += " • TRACKING"
                if self.headshot_mode:
                    status += " • HEADSHOT"
                self.status.update_text(status)

                # Process events
                self.app.processEvents()

        except KeyboardInterrupt:
            pass
        finally:
            self.camera.stop()
            self.listener.stop()
            self.status.stop()
            self.hud.close()
            self.overlay.close()
            self.app.quit()
            print("Stopped.")


def main():
    tracker = FortniteTracker()
    tracker.run()


if __name__ == "__main__":
    main()
