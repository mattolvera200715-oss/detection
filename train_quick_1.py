import os
import torch
from ultralytics import YOLO


def main():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using device: {device}")

    if device == "cpu":
        print("⚠️ Warning: No GPU detected.")
        return

    print("\n--- Quick Training #1 (2 epochs) ---")
    model = YOLO("best_new.pt")  # Use existing trained model as base
    
    try:
        results = model.train(
            data="combined_dataset/data.yaml",
            epochs=2,
            imgsz=640,
            batch=8,
            patience=50,
            save=True,
            cache=False,
            device=device,
            workers=4,
            name="quick_train_1",
            verbose=True,
        )

        print("\n✅ Training #1 complete!")
        final_model_path = os.path.join(results.save_dir, "weights", "best.pt")
        print(f"Model saved: {final_model_path}")
        
        import shutil
        shutil.copy(final_model_path, "best_quick_1.pt")
        print("✅ Copied to: best_quick_1.pt")

    except Exception as e:
        print(f"❌ Training error: {e}")


if __name__ == "__main__":
    main()
