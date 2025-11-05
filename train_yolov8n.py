import torch
from ultralytics import YOLO

# Check for GPU
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"Using device: {device}")

if device == "cpu":
    print("⚠️ Warning: No GPU detected. Training will be very slow.")
else:
    print("✅ GPU detected! Training will be fast.")

# Load YOLOv8n base model
print("\nLoading YOLOv8n base model...")
model = YOLO("yolov8n.pt")
model.to(device)

# Train on Fortnite dataset
print("\n--- Starting YOLOv8n Training on Fortnite Dataset ---")
print("This will take 10-30 minutes depending on GPU...")

try:
    results = model.train(
        data="datasets/data.yaml",
        epochs=50,  # Good balance of speed and accuracy
        imgsz=640,
        batch=16,  # Adjust based on GPU memory
        device=device,
        name="fortnite_yolov8n",
        patience=10,  # Early stopping
        save=True,
        plots=True,
        val=True,
    )

    print("\n✅ Training complete!")
    print("Best model saved at: runs/detect/fortnite_yolov8n/weights/best.pt")
    print("\nTo use the new model:")
    print('  .\\run.ps1 -ModelPath "runs/detect/fortnite_yolov8n/weights/best.pt"')

except Exception as e:
    print(f"❌ Training failed: {e}")
