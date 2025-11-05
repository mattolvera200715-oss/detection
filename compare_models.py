import time

import cv2
import dxcam
import numpy as np
import torch
from ultralytics import YOLO


def test_model(model_path, model_name):
    print(f"\n{'='*60}")
    print(f"Testing {model_name}")
    print("=" * 60)

    # Load model
    model = YOLO(model_path)
    device = "cuda"
    model.to(device)

    # Optimize
    if hasattr(model.model, "eval"):
        model.model.eval()
    model.fuse()

    # Get model info
    print(model.info())

    # Warmup
    dummy = np.zeros((640, 640, 3), dtype=np.uint8)
    for _ in range(10):
        _ = model(dummy, verbose=False, device=device)

    # Initialize DXcam
    camera = dxcam.create(output_color="RGB")
    camera.start(target_fps=144, video_mode=True)
    time.sleep(0.3)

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
                model(small, conf=0.35, iou=0.5, max_det=8, verbose=False, device=device)
                inference_times.append(time.time() - start)

    avg_time = np.mean(inference_times) * 1000
    fps = 1 / np.mean(inference_times)

    print(f"Average inference time: {avg_time:.2f}ms")
    print(f"Inference FPS: {fps:.1f}")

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
                model(small, conf=0.35, iou=0.5, max_det=8, verbose=False, device=device)
        total_times.append(time.time() - start)

    total_fps = 1 / np.mean(total_times)
    print(f"Full pipeline FPS: {total_fps:.1f}")

    camera.stop()
    del model
    torch.cuda.empty_cache()

    return fps, total_fps


# Test both models
print("\n" + "=" * 60)
print("MODEL PERFORMANCE COMPARISON")
print("=" * 60)

yolov10_inf_fps, yolov10_total_fps = test_model("best_new.pt", "YOLOv10n (Your Model)")
yolov8_inf_fps, yolov8_total_fps = test_model("yolov8n.pt", "YOLOv8n (Base)")

print("\n" + "=" * 60)
print("COMPARISON RESULTS")
print("=" * 60)
print(f"\n{'Model':<20} {'Inference FPS':<15} {'Full Pipeline FPS':<20} {'Speedup'}")
print("-" * 60)
print(f"{'YOLOv10n (yours)':<20} {yolov10_inf_fps:<15.1f} {yolov10_total_fps:<20.1f} 1.0x")
print(
    f"{'YOLOv8n (base)':<20} {yolov8_inf_fps:<15.1f} {yolov8_total_fps:<20.1f} {yolov8_total_fps/yolov10_total_fps:.2f}x"
)

print("\n" + "=" * 60)
if yolov8_total_fps > yolov10_total_fps:
    speedup = yolov8_total_fps / yolov10_total_fps
    print(f"YOLOv8n is {speedup:.1f}x FASTER ({yolov8_total_fps - yolov10_total_fps:.1f} FPS gain)")
else:
    print("YOLOv10n is faster (keep current model)")
print("=" * 60)
