import time

import cv2
import mss
import numpy as np
import torch
from ultralytics import YOLO

print("Loading model...")
model = YOLO("best_new.pt")
device = "cuda" if torch.cuda.is_available() else "cpu"
model.to(device)
print(f"Using device: {device}")

# Warmup
print("Warming up...")
dummy = np.zeros((640, 640, 3), dtype=np.uint8)
for _ in range(10):
    _ = model(dummy, verbose=False, device=device)

# Benchmark screen capture
print("\nBenchmarking screen capture...")
sct = mss.mss()
monitor = sct.monitors[1]

capture_times = []
for i in range(100):
    start = time.time()
    screenshot = sct.grab(monitor)
    frame = np.frombuffer(screenshot.rgb, dtype=np.uint8).reshape(
        screenshot.height, screenshot.width, 3
    )
    capture_times.append(time.time() - start)

print(
    f"Average capture time: {np.mean(capture_times)*1000:.2f}ms ({1/np.mean(capture_times):.1f} FPS)"
)

# Benchmark resize
print("\nBenchmarking resize...")
resize_times = []
for i in range(100):
    screenshot = sct.grab(monitor)
    frame = np.frombuffer(screenshot.rgb, dtype=np.uint8).reshape(
        screenshot.height, screenshot.width, 3
    )
    start = time.time()
    small = cv2.resize(frame, (int(frame.shape[1] * 0.4), int(frame.shape[0] * 0.4)))
    resize_times.append(time.time() - start)

print(
    f"Average resize time: {np.mean(resize_times)*1000:.2f}ms ({1/np.mean(resize_times):.1f} FPS)"
)

# Benchmark inference
print("\nBenchmarking inference...")
screenshot = sct.grab(monitor)
frame = np.frombuffer(screenshot.rgb, dtype=np.uint8).reshape(
    screenshot.height, screenshot.width, 3
)
small = cv2.resize(frame, (int(frame.shape[1] * 0.4), int(frame.shape[0] * 0.4)))

inference_times = []
with torch.no_grad():
    for i in range(100):
        start = time.time()
        results = model(small, verbose=False, device=device)
        inference_times.append(time.time() - start)

print(
    f"Average inference time: {np.mean(inference_times)*1000:.2f}ms ({1/np.mean(inference_times):.1f} FPS)"
)

# Total pipeline
print("\nBenchmarking full pipeline (no overlay)...")
total_times = []
for i in range(100):
    start = time.time()
    screenshot = sct.grab(monitor)
    frame = np.frombuffer(screenshot.rgb, dtype=np.uint8).reshape(
        screenshot.height, screenshot.width, 3
    )
    small = cv2.resize(frame, (int(frame.shape[1] * 0.4), int(frame.shape[0] * 0.4)))
    with torch.no_grad():
        results = model(small, verbose=False, device=device)
    total_times.append(time.time() - start)

print(f"Average total time: {np.mean(total_times)*1000:.2f}ms ({1/np.mean(total_times):.1f} FPS)")

print("\n" + "=" * 50)
print("BENCHMARK COMPLETE")
print("=" * 50)
print(f"Expected FPS without overlay: {1/np.mean(total_times):.1f}")
print("\nIf this FPS is high but your detector is slow,")
print("the PyQt5 overlay is the bottleneck.")
