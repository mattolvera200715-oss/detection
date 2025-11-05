from ultralytics import YOLO

print("Loading YOLOv8 model...")
model = YOLO("best_new.pt")

print("Converting to TensorRT format...")
print("This may take several minutes on first run...")

# Export to TensorRT
model.export(format="engine", device=0, half=True, imgsz=640)

print("✅ Conversion complete!")
print("Model saved as: best_new.engine")
print("This TensorRT model will run much faster on your RTX 4050!")
