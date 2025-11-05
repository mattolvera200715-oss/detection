import os
import torch
from ultralytics import YOLO


def main():
    # Check for GPU
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using device: {device}")

    if device == "cpu":
        print("⚠️ Warning: No GPU detected. Training will be very slow.")
        return

    # Load model
    print("\n--- Loading YOLOv8n model ---")
    model = YOLO("yolov8n.pt")

    # Simple reliable training
    print("\n--- Starting reliable training (75 epochs) ---")
    try:
        results = model.train(
            data="combined_dataset/data.yaml",
            epochs=75,
            imgsz=640,
            batch=8,  # Smaller batch to avoid memory issues
            patience=15,
            save=True,
            cache=False,  # Don't cache to avoid issues
            device=device,
            workers=4,  # Fewer workers to avoid multiprocessing issues
            name="fortnite_reliable_75epochs",
            verbose=True,
        )

        print("\n✅ Training complete!")
        final_model_path = os.path.join(results.save_dir, "weights", "best.pt")
        print(f"Model saved: {final_model_path}")
        
        # Copy to root directory
        import shutil
        shutil.copy(final_model_path, "best_enhanced.pt")
        print("✅ Copied to: best_enhanced.pt")

    except Exception as e:
        print(f"❌ Training error: {e}")


if __name__ == "__main__":
    main()
