import os
import torch
from ultralytics import YOLO


def main():
    # Check for GPU and set device for optimal performance
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using device: {device}")

    # Check for CUDA (NVIDIA GPU) and warn if missing
    if device == "cpu":
        print("⚠️ Warning: No GPU detected. Training will be very slow.")
        return

    # Load YOLO11n for even better performance
    print("\n--- Loading YOLO11n model (newer architecture) ---")
    model = YOLO("yolo11n.pt")
    model.to(device)

    # Train the model with aggressive augmentation
    print("\n--- Starting AGGRESSIVE training (120 epochs) ---")
    try:
        results = model.train(
            data="combined_dataset/data.yaml",  # Using combined dataset
            epochs=120,  # Even more epochs for maximum learning
            imgsz=640,  # Standard image size
            batch=16,  # Good batch size for convergence
            patience=25,  # More patience for better convergence
            save=True,  # Save checkpoints
            save_period=10,  # Save every 10 epochs
            cache=True,  # Cache images for faster training
            device=device,
            workers=8,  # More workers for data loading
            optimizer='AdamW',  # Best optimizer for YOLO
            lr0=0.0015,  # Slightly higher initial learning rate
            lrf=0.005,  # Lower final learning rate
            momentum=0.95,  # Higher momentum
            weight_decay=0.0008,  # More regularization
            warmup_epochs=5.0,  # Longer warmup
            warmup_momentum=0.85,
            warmup_bias_lr=0.05,
            box=8.0,  # Higher box loss gain
            cls=0.6,  # Higher class loss gain
            dfl=2.0,  # Higher DFL gain
            augment=True,  # Use augmentation
            hsv_h=0.025,  # More HSV-Hue variation
            hsv_s=0.8,  # More saturation variation
            hsv_v=0.5,  # More value variation
            degrees=5.0,  # Small rotation augmentation
            translate=0.15,  # More translation
            scale=0.6,  # More scale variation
            shear=2.0,  # Small shear augmentation
            perspective=0.0001,  # Tiny perspective change
            flipud=0.0,  # No vertical flip
            fliplr=0.5,  # Horizontal flip
            mosaic=1.0,  # Full mosaic augmentation
            mixup=0.15,  # Some mixup for robustness
            copy_paste=0.1,  # Some copy-paste for variety
            erasing=0.4,  # Random erasing for robustness
            crop_fraction=1.0,  # Full crop
            auto_augment="randaugment",  # Use RandAugment
            label_smoothing=0.1,  # Label smoothing for better generalization
            name="fortnite_enhanced_v2_120epochs",
        )

        print("\n✅ Training complete!")
        final_model_path = os.path.join(results.save_dir, "weights", "best.pt")
        print(f"Your trained model is saved here: {final_model_path}")
        
        # Export to ONNX for faster inference
        print("\n--- Exporting to ONNX format ---")
        try:
            model = YOLO(final_model_path)
            model.export(format="onnx", dynamic=False, simplify=True)
            print("✅ ONNX export complete!")
        except Exception as e:
            print(f"⚠️ ONNX export failed: {e}")
        
        # Also try TensorRT export if available
        print("\n--- Attempting TensorRT export ---")
        try:
            model.export(format="engine", device=0, half=True, workspace=4)
            print("✅ TensorRT export complete!")
        except Exception as e:
            print(f"⚠️ TensorRT export failed: {e}")

    except Exception as e:
        print(f"❌ An error occurred during training: {e}")
        print("Possible fixes: Check your data folder structure and GPU memory.")


if __name__ == "__main__":
    main()
