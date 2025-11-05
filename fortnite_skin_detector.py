from collections import deque
import sys
import time

import cv2
import dxcam
import numpy as np
import pyautogui

# Global hotkeys
try:
    import keyboard  # type: ignore
except Exception:
    keyboard = None

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QVBoxLayout, QWidget
import torch
from ultralytics import YOLO

from overlay import StatusOverlay
from screen_overlay import TransparentOverlay


class ControlHUD(QWidget):
    def __init__(self, tracker):
        super().__init__()
        self.tracker = tracker
        self.setWindowTitle("Fortnite Detector")
        self.setWindowFlags(Qt.WindowStaysOnTopHint)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout()
        layout.setSpacing(8)

        # Title
        title = QLabel("Fortnite Detector")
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
        self.power_btn = QPushButton("Turn OFF (T)")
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
        self.mouse_btn = QPushButton("Mouse Tracking: OFF")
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
        self.headshot_btn = QPushButton("Headshot: OFF")
        self.headshot_btn.setFont(QFont("Arial", 9, QFont.Bold))
        self.headshot_btn.clicked.connect(self.toggle_headshot)
        self.headshot_btn.setStyleSheet(
            """
            QPushButton {
                background-color: #455A64;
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

        # Quit
        quit_btn = QPushButton("Quit (Q)")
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
        self.setFixedSize(260, 250)

    def toggle_power(self):
        self.tracker.detection_active = not self.tracker.detection_active
        if self.tracker.detection_active:
            self.status_label.setText("Status: ACTIVE")
            self.status_label.setStyleSheet("color: #4CAF50;")
            self.power_btn.setText("Turn OFF (T)")
        else:
            self.status_label.setText("Status: PAUSED")
            self.status_label.setStyleSheet("color: #f44336;")
            self.power_btn.setText("Turn ON (T)")

    def toggle_mouse(self):
        self.tracker.mouse_tracking = not self.tracker.mouse_tracking
        if self.tracker.mouse_tracking:
            self.mouse_btn.setText("Mouse Tracking: ON")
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
            self.mouse_btn.setText("Mouse Tracking: OFF")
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

    def update_stats(self, fps, targets):
        self.stats_label.setText(f"FPS: {fps:.0f} | Targets: {targets}")

    def toggle_headshot(self):
        self.tracker.headshot_mode = not self.tracker.headshot_mode
        if self.tracker.headshot_mode:
            self.headshot_btn.setText("Headshot: ON")
            self.headshot_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #3F51B5;
                    color: white;
                    padding: 8px;
                    border-radius: 4px;
                }
            """
            )
        else:
            self.headshot_btn.setText("Headshot: OFF")
            self.headshot_btn.setStyleSheet(
                """
                QPushButton {
                    background-color: #455A64;
                    color: white;
                    padding: 8px;
                    border-radius: 4px;
                }
            """
            )


class FortniteTracker:
    def __init__(self):
        self.app = QApplication(sys.argv)
        self.running = True
        self.detection_active = True
        self.mouse_tracking = False
        self.headshot_mode = False

        # Optimized tuning params for speed and accuracy
        self.scale_fast = 0.58  # Optimized for detail retention
        self.scale_slow = 0.70  # Faster high-res pass
        self.highres_interval = 6  # Less frequent for speed
        self.conf_fast = 0.18  # Lower for better detection
        self.conf_slow = 0.12  # More sensitive on high-res pass
        self.iou = 0.38  # Optimized for precision
        self.max_det_fast = 20  # More detections
        self.max_det_slow = 35  # Much more on high-res
        self.imgsz_fast = 640
        self.imgsz_slow = 960
        self.frame_count = 0

        # Overlays
        self.status = StatusOverlay("Initializing...")
        self.status.start()
        self.overlay = TransparentOverlay()
        self.overlay.show()
        self.hud = ControlHUD(self)
        self.hud.show()

        # Load model
        print("Loading model...")
        self.model = YOLO("best_new.pt")
        self.model.to("cuda")
        if hasattr(self.model, "model"):
            self.model.model.eval()
        # Fuse first, then optionally switch to FP16
        self.model.fuse()
        try:
            if hasattr(self.model, "model"):
                self.model.model.half()
        except Exception:
            pass
        torch.backends.cudnn.benchmark = True

        # Setup capture
        print("Initializing capture...")
        self.camera = dxcam.create(output_color="RGB")
        self.camera.start(target_fps=144, video_mode=True)
        time.sleep(0.2)

        # Warmup
        dummy = np.zeros((384, 384, 3), dtype=np.uint8)
        with torch.amp.autocast("cuda"), torch.no_grad():
            self.model(
                dummy,
                conf=self.conf_fast,
                verbose=False,
                device="cuda",
                imgsz=self.imgsz_fast,
            )

        # Tracking
        self.prev_boxes = deque(maxlen=3)

        # Global hotkeys
        self._setup_hotkeys()

        print("Ready!")
        self.status.update_text("READY")

    def detect(self, frame, *, scale: float, conf: float, iou: float, max_det: int, imgsz: int):
        h, w = frame.shape[:2]
        if scale != 1.0:
            small = cv2.resize(
                frame, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA
            )
        else:
            small = frame

        with torch.amp.autocast("cuda"), torch.no_grad():
            results = self.model(
                small,
                conf=conf,
                iou=iou,
                max_det=max_det,
                verbose=False,
                device="cuda",
                imgsz=imgsz,
            )

        # Optimized exclusion zone for player character
        # Better tuned for Fortnite's 3rd person camera positioning
        exclude_x = (w * 0.36, w * 0.50)
        exclude_y = (h * 0.40, h * 0.86)

        boxes = []
        inv = 1.0 / max(1e-6, scale)
        for r in results:
            if r.boxes is not None and len(r.boxes) > 0:
                xyxy = r.boxes.xyxy.cpu().numpy()
                for x1, y1, x2, y2 in xyxy:
                    box = (int(x1 * inv), int(y1 * inv), int(x2 * inv), int(y2 * inv))

                    # Calculate box center
                    box_cx = (box[0] + box[2]) // 2
                    box_cy = (box[1] + box[3]) // 2

                    # Skip if box center is in exclusion zone (player character)
                    if (
                        exclude_x[0] <= box_cx <= exclude_x[1]
                        and exclude_y[0] <= box_cy <= exclude_y[1]
                    ):
                        continue

                    boxes.append(box)
        return boxes

    def smooth_boxes(self, boxes):
        """Optimized smoothing with adaptive weighting"""
        if not boxes:
            self.prev_boxes.clear()
            return []

        self.prev_boxes.append(boxes)
        if len(self.prev_boxes) >= 2:
            smoothed = []
            for i, box in enumerate(boxes):
                if i < len(self.prev_boxes[-2]):
                    prev = self.prev_boxes[-2][i]
                    # Distance-adaptive smoothing
                    box_area = (box[2] - box[0]) * (box[3] - box[1])
                    if box_area < 2000:  # Small/distant
                        weight = 0.75  # More smoothing
                    else:
                        weight = 0.85  # Faster response
                    smoothed.append(tuple(int(weight * n + (1 - weight) * p) for n, p in zip(box, prev)))
                else:
                    smoothed.append(box)
            return smoothed
        return boxes

    def move_mouse(self, boxes):
        """Optimized mouse movement with natural behavior"""
        if not boxes or not self.mouse_tracking:
            return

        # Prioritize closest to cursor instead of just largest
        import random
        mouse_x, mouse_y = pyautogui.position()
        
        best_target = None
        best_score = -999999
        for box in boxes:
            x1, y1, x2, y2 = box
            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2
            dist = ((cx - mouse_x) ** 2 + (cy - mouse_y) ** 2) ** 0.5
            size = (x2 - x1) * (y2 - y1)
            score = -(dist / 15) + (size / 12000)  # Prioritize distance
            if score > best_score:
                best_score = score
                best_target = box
        
        if not best_target:
            return
            
        x1, y1, x2, y2 = best_target
        cx = (x1 + x2) // 2
        if self.headshot_mode:
            cy = int(y1 + (y2 - y1) * 0.25)  # upper 25%
        else:
            cy = (y1 + y2) // 2
        
        # Natural movement with slight randomization
        duration = random.uniform(0.008, 0.015)
        pyautogui.moveTo(cx, cy, duration=duration)

    def _setup_hotkeys(self):
        # Use global hotkeys if available; otherwise, rely on UI buttons
        if keyboard is None:
            print("Global hotkeys unavailable. Use UI buttons.")
            return
        try:
            keyboard.add_hotkey("t", lambda: self.hud.toggle_power())
            keyboard.add_hotkey("m", lambda: self.hud.toggle_mouse())
            keyboard.add_hotkey("q", lambda: setattr(self, "running", False))
            keyboard.add_hotkey("h", lambda: self.hud.toggle_headshot())
            print("Hotkeys active: [T]=toggle, [M]=mouse, [H]=headshot, [Q]=quit")
        except Exception:
            print("Failed to register global hotkeys. Use UI buttons.")

    def run(self):
        try:
            while self.running:
                t = time.time()

                frame = self.camera.get_latest_frame()
                if frame is None:
                    self.app.processEvents()
                    continue

                # Detect
                if self.detection_active:
                    self.frame_count += 1
                    if self.frame_count % self.highres_interval == 0:
                        boxes = self.detect(
                            frame,
                            scale=self.scale_slow,
                            conf=self.conf_slow,
                            iou=self.iou,
                            max_det=self.max_det_slow,
                            imgsz=self.imgsz_slow,
                        )
                    else:
                        boxes = self.detect(
                            frame,
                            scale=self.scale_fast,
                            conf=self.conf_fast,
                            iou=self.iou,
                            max_det=self.max_det_fast,
                            imgsz=self.imgsz_fast,
                        )
                    boxes = self.smooth_boxes(boxes)
                    self.move_mouse(boxes)
                else:
                    boxes = []

                # Update
                self.overlay.update_boxes(boxes)
                fps = 1.0 / max(0.001, time.time() - t)
                self.hud.update_stats(fps, len(boxes))

                status = f"FORTNITE • {fps:.0f} FPS"
                if not self.detection_active:
                    status += " • PAUSED"
                elif len(boxes) > 0:
                    status += f" • {len(boxes)} target{'s' if len(boxes) > 1 else ''}"
                if self.mouse_tracking:
                    status += " • TRACKING"
                if self.headshot_mode:
                    status += " • HS"
                self.status.update_text(status)

                # Process UI events
                self.app.processEvents()

        except KeyboardInterrupt:
            pass
        finally:
            self.camera.stop()
            self.status.stop()
            try:
                if keyboard is not None:
                    keyboard.unhook_all_hotkeys()
            except Exception:
                pass
            self.hud.close()
            self.app.quit()
            print("Stopped.")


def main():
    tracker = FortniteTracker()
    tracker.run()


if __name__ == "__main__":
    main()
