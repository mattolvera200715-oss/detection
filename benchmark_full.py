import time

import cv2
import dxcam
import numpy as np
import torch
from ultralytics import YOLO

print("=" * 60)
print("FULL PIPELINE BENCHMARK (Current Optimizations)")
print("=" * 60)

# Load model
print("\n1. Loading model...")
model = YOLO("best_new.pt")
device = "cuda" if torch.cuda.is_available() else "cpu"
model.to(device)
print(f"   Device: {device}")

# Fuse and optimize
if hasattr(model.model, "eval"):
    model.model.eval()
model.fuse()
print("   Model fused and optimized")

# Warmup
print("\n2. Warming up model...")
dummy = np.zeros((640, 640, 3), dtype=np.uint8)
for _ in range(10):
    _ = model(dummy, verbose=False, device=device)
print("   Warmup complete")

# Initialize DXcam
print("\n3. Initializing DXcam...")
camera = dxcam.create(output_color="RGB")
camera.start(target_fps=144, video_mode=True)
time.sleep(0.5)
print("   DXcam ready")

# Test components
print("\n4. Testing individual components...")

# Screen capture test
print("\n   Testing screen capture (100 frames)...")
capture_times = []
for i in range(100):
    start = time.time()
    frame = camera.get_latest_frame()
    if frame is not None:
        capture_times.append(time.time() - start)

avg_capture = np.mean(capture_times) * 1000
print(f"   • Capture: {avg_capture:.2f}ms ({1/np.mean(capture_times):.1f} FPS)")

# Resize test
print("\n   Testing resize (100 frames)...")
frame = camera.get_latest_frame()
resize_times = []
for i in range(100):
    start = time.time()
    scale = 0.3
    target_width = int(frame.shape[1] * scale)
    target_height = int(frame.shape[0] * scale)
    small = cv2.resize(frame, (target_width, target_height), interpolation=cv2.INTER_NEAREST)
    resize_times.append(time.time() - start)

avg_resize = np.mean(resize_times) * 1000
print(f"   • Resize: {avg_resize:.2f}ms ({1/np.mean(resize_times):.1f} FPS)")

# Inference test
print("\n   Testing inference with AMP (100 frames)...")
frame = camera.get_latest_frame()
scale = 0.3
target_width = int(frame.shape[1] * scale)
target_height = int(frame.shape[0] * scale)
small = cv2.resize(frame, (target_width, target_height), interpolation=cv2.INTER_NEAREST)

inference_times = []
with torch.amp.autocast("cuda"):
    with torch.no_grad():
        for i in range(100):
            start = time.time()
            results = model(small, conf=0.35, iou=0.5, max_det=8, verbose=False, device=device)
            inference_times.append(time.time() - start)

avg_inference = np.mean(inference_times) * 1000
print(f"   • Inference: {avg_inference:.2f}ms ({1/np.mean(inference_times):.1f} FPS)")

# Full pipeline test
print("\n5. Testing FULL PIPELINE (100 frames)...")
print("   (Capture + Resize + Inference + Box Processing)")

total_times = []
for i in range(100):
    start = time.time()

    # Capture
    frame = camera.get_latest_frame()
    if frame is None:
        continue

    # Resize
    scale = 0.3
    target_width = int(frame.shape[1] * scale)
    target_height = int(frame.shape[0] * scale)
    small_frame = cv2.resize(frame, (target_width, target_height), interpolation=cv2.INTER_NEAREST)

    # Inference
    with torch.amp.autocast("cuda"):
        with torch.no_grad():
            results = model(
                small_frame, conf=0.35, iou=0.5, max_det=8, verbose=False, device=device
            )

    # Process boxes (simulate box extraction)
    for result in results:
        boxes = result.boxes
        if boxes is not None and len(boxes) > 0:
            xyxy = boxes.xyxy.cpu().numpy()
            if len(xyxy) > 0:
                widths = xyxy[:, 2] - xyxy[:, 0]
                heights = xyxy[:, 3] - xyxy[:, 1]
                padding_x = widths * 0.03
                padding_y = heights * 0.03
                xyxy[:, 0] = (xyxy[:, 0] + padding_x) / scale
                xyxy[:, 1] = (xyxy[:, 1] + padding_y) / scale
                xyxy[:, 2] = (xyxy[:, 2] - padding_x) / scale
                xyxy[:, 3] = (xyxy[:, 3] - padding_y) / scale

    total_times.append(time.time() - start)

avg_total = np.mean(total_times) * 1000
actual_fps = 1 / np.mean(total_times)

print(f"\n   • Total time: {avg_total:.2f}ms")
print(f"   • ACTUAL FPS: {actual_fps:.1f}")

# Cleanup
camera.stop()

print("\n" + "=" * 60)
print("RESULTS SUMMARY")
print("=" * 60)
print(f"Screen Capture:  {1/np.mean(capture_times):.1f} FPS")
print(f"Resize:          {1/np.mean(resize_times):.1f} FPS")
print(f"Inference:       {1/np.mean(inference_times):.1f} FPS")
print(f"\n>>> EXPECTED DETECTOR FPS: {actual_fps:.1f} <<<")
print("=" * 60)
print("\nNote: PyQt overlay adds ~2-5ms overhead")
print(f"Final FPS with overlay: ~{actual_fps * 0.9:.0f}-{actual_fps * 0.95:.0f} FPS")
