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

    # Load the base model (YOLOv8 nano, pre-trained on the COCO dataset)
    model = YOLO("yolov8n.pt")
    model.to(device)

    # Train the model
    print("\n--- Starting model training ---")
    try:
        results = model.train(
            data="datasets/data.yaml",  # Path to your data configuration
            epochs=50,  # Recommended number of training cycles
            imgsz=640,  # Standard image size for YOLOv8
            batch=8,  # Adjust this down (e.g., to 8 or 4) if you run out of GPU memory
            name="fortnite_skin_detector_v1",  # Name for the results folder
        )

        print("\n✅ Training complete!")
        # The path to your final model is critical for the detector script
        final_model_path = os.path.join(results.save_dir, "weights", "best.pt")
        print(f"Your trained model is saved here: {final_model_path}")
        print("Remember to update 'fortnite_skin_detector.py' with this path.")

    except Exception as e:
        print(f"❌ An error occurred during training: {e}")
        print("Possible fixes: Check your data folder structure and the contents of data.yaml.")


if __name__ == "__main__":
    main()
