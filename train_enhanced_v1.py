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

    # Load the base model (YOLOv8 nano for speed)
    print("\n--- Loading YOLOv8n model ---")
    model = YOLO("yolov8n.pt")
    model.to(device)

    # Train the model with enhanced settings
    print("\n--- Starting ENHANCED training (100 epochs) ---")
    try:
        results = model.train(
            data="combined_dataset/data.yaml",  # Using combined dataset
            epochs=100,  # Increased from 50 to 100 for better learning
            imgsz=640,  # Standard image size
            batch=16,  # Increased batch size for better convergence
            patience=20,  # Early stopping patience
            save=True,  # Save checkpoints
            save_period=10,  # Save every 10 epochs
            cache=True,  # Cache images for faster training
            device=device,
            workers=8,  # More workers for data loading
            optimizer='AdamW',  # Better optimizer
            lr0=0.001,  # Initial learning rate
            lrf=0.01,  # Final learning rate
            momentum=0.937,  # SGD momentum
            weight_decay=0.0005,  # Regularization
            warmup_epochs=3.0,  # Warmup for stable training
            warmup_momentum=0.8,
            box=7.5,  # Box loss gain
            cls=0.5,  # Class loss gain
            dfl=1.5,  # Distribution focal loss gain
            augment=True,  # Use augmentation
            hsv_h=0.015,  # HSV-Hue augmentation
            hsv_s=0.7,  # HSV-Saturation augmentation
            hsv_v=0.4,  # HSV-Value augmentation
            degrees=0.0,  # Rotation augmentation
            translate=0.1,  # Translation augmentation
            scale=0.5,  # Scale augmentation
            shear=0.0,  # Shear augmentation
            perspective=0.0,  # Perspective augmentation
            flipud=0.0,  # Vertical flip probability
            fliplr=0.5,  # Horizontal flip probability
            mosaic=1.0,  # Mosaic augmentation probability
            mixup=0.0,  # Mixup augmentation probability
            copy_paste=0.0,  # Copy-paste augmentation probability
            name="fortnite_enhanced_v1_100epochs",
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

    except Exception as e:
        print(f"❌ An error occurred during training: {e}")
        print("Possible fixes: Check your data folder structure and GPU memory.")


if __name__ == "__main__":
    main()
