import time

import cv2
import dxcam
import numpy as np
import torch
from ultralytics import YOLO

model = YOLO("best_new.pt")
model.to("cuda")
model.fuse()

cam = dxcam.create(output_color="RGB")
cam.start(target_fps=144, video_mode=True)
time.sleep(0.5)

# Warmup
frame = cam.get_latest_frame()
small = cv2.resize(frame, (frame.shape[1] // 4, frame.shape[0] // 4))
for _ in range(10):
    with torch.amp.autocast("cuda"), torch.no_grad():
        model(small, conf=0.4, max_det=5, verbose=False, device="cuda")

# Benchmark
times = []
for _ in range(100):
    t = time.time()
    frame = cam.get_latest_frame()
    small = cv2.resize(
        frame, (frame.shape[1] // 4, frame.shape[0] // 4), interpolation=cv2.INTER_NEAREST
    )
    with torch.amp.autocast("cuda"), torch.no_grad():
        model(small, conf=0.4, max_det=5, verbose=False, device="cuda")
    times.append(time.time() - t)

cam.stop()
fps = 1 / np.mean(times)
print("\n25% Resolution Performance:")
print(f"Average time: {np.mean(times)*1000:.1f}ms")
print(f"FPS: {fps:.1f}")
print(f"\nExpected with overlay: ~{fps*0.9:.1f} FPS")
