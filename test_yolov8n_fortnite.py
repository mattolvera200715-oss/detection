import time

import cv2
import dxcam
import numpy as np
import torch
from ultralytics import YOLO

print("=" * 60)
print("Testing YOLOv8n Fortnite Model")
print("=" * 60)

# Load model
print("\nLoading YOLOv8n Fortnite model...")
model = YOLO("runs/detect/fortnite_yolov8n/weights/best.pt")
device = "cuda"
model.to(device)

# Optimize
if hasattr(model.model, "eval"):
    model.model.eval()
model.fuse()

# Get model info
print("\nModel info:")
print(model.info())

# Warmup
print("\nWarming up...")
dummy = np.zeros((640, 640, 3), dtype=np.uint8)
for _ in range(10):
    _ = model(dummy, verbose=False, device=device)

# Initialize DXcam
print("\nInitializing DXcam...")
camera = dxcam.create(output_color="RGB")
camera.start(target_fps=144, video_mode=True)
time.sleep(0.5)

# Get frame for testing
frame = camera.get_latest_frame()
scale = 0.3
target_width = int(frame.shape[1] * scale)
target_height = int(frame.shape[0] * scale)
small = cv2.resize(frame, (target_width, target_height), interpolation=cv2.INTER_NEAREST)

# Test inference speed
print("\nTesting inference (100 iterations)...")
inference_times = []
with torch.amp.autocast("cuda"):
    with torch.no_grad():
        for i in range(100):
            start = time.time()
            results = model(small, conf=0.35, iou=0.5, max_det=8, verbose=False, device=device)
            inference_times.append(time.time() - start)

avg_time = np.mean(inference_times) * 1000
inference_fps = 1 / np.mean(inference_times)

print(f"\nInference time: {avg_time:.2f}ms")
print(f"Inference FPS: {inference_fps:.1f}")

# Test full pipeline
print("\nTesting full pipeline (100 iterations)...")
total_times = []
for i in range(100):
    start = time.time()
    frame = camera.get_latest_frame()
    if frame is None:
        continue
    small = cv2.resize(frame, (target_width, target_height), interpolation=cv2.INTER_NEAREST)
    with torch.amp.autocast("cuda"):
        with torch.no_grad():
            results = model(small, conf=0.35, iou=0.5, max_det=8, verbose=False, device=device)
    total_times.append(time.time() - start)

total_fps = 1 / np.mean(total_times)

print(f"\nFull pipeline FPS: {total_fps:.1f}")

camera.stop()

print("\n" + "=" * 60)
print("RESULTS")
print("=" * 60)
print(f"Expected detector FPS: {total_fps:.1f}")
print(f"With overlay overhead: ~{total_fps * 0.92:.1f} FPS")
print("=" * 60)
