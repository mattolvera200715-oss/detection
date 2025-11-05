import multiprocessing as mp
import os
from pathlib import Path
import shutil

from ultralytics import YOLO
import yaml


def main() -> None:
    # Create combined dataset directory
    combined_dir = Path("C:/Users/Molve/test 2/combined_dataset")
    combined_dir.mkdir(exist_ok=True)

    # Create subdirectories
    for split in ["train", "valid", "test"]:
        (combined_dir / split / "images").mkdir(parents=True, exist_ok=True)
        (combined_dir / split / "labels").mkdir(parents=True, exist_ok=True)

    print("Combining datasets...")

    # Dataset sources
    datasets = [
        "C:/Users/Molve/test 2/dataset1",  # Fortnite Detection
        "C:/Users/Molve/test 2/dataset2",  # Fortnite Skin Detector
        "C:/Users/Molve/test 2/dataset3",  # Arsenal (Roblox)
    ]

    # Combine all datasets
    for idx, dataset_path in enumerate(datasets):
        dataset_name = f"dataset{idx+1}"
        print(f"Processing {dataset_name}...")

        for split in ["train", "valid", "test"]:
            src_images = Path(dataset_path) / split / "images"
            src_labels = Path(dataset_path) / split / "labels"

            if not src_images.exists():
                print(f"  Skipping {split} (not found)")
                continue

            # Copy images
            for img_file in src_images.glob("*.*"):
                if img_file.suffix.lower() in [".jpg", ".jpeg", ".png"]:
                    new_name = f"{dataset_name}_{img_file.name}"
                    dst = combined_dir / split / "images" / new_name
                    shutil.copy2(img_file, dst)

            # Copy labels
            if src_labels.exists():
                for lbl_file in src_labels.glob("*.txt"):
                    new_name = f"{dataset_name}_{lbl_file.name}"
                    dst = combined_dir / split / "labels" / new_name
                    shutil.copy2(lbl_file, dst)

            img_count = len(list((combined_dir / split / "images").glob("*.*")))
            print(f"  {split}: {img_count} images")

    # Create data.yaml
    data_yaml = {
        "path": str(combined_dir),
        "train": "train/images",
        "val": "valid/images",
        "test": "test/images",
        "names": {0: "player"},  # Single class for all player detections
        "nc": 1,
    }

    yaml_path = combined_dir / "data.yaml"
    with open(yaml_path, "w") as f:
        yaml.dump(data_yaml, f, default_flow_style=False)

    print("\nDataset combined successfully!")
    print(f"Total training images: {len(list((combined_dir / 'train' / 'images').glob('*.*')))}")
    print(f"Total validation images: {len(list((combined_dir / 'valid' / 'images').glob('*.*')))}")

    # Start training
    print("\n" + "=" * 60)
    print("Starting training with YOLOv10n...")
    print("=" * 60 + "\n")

    # Load pretrained YOLOv10n model
    model = YOLO("yolov10n.pt")

    workers = min(4, (os.cpu_count() or 2))

    # Train the model with optimized settings
    model.train(
        data=str(yaml_path),
        epochs=100,
        imgsz=640,
        batch=16,
        device="cuda",
        patience=20,
        save=True,
        project="combined_training",
        name="yolov10n_combined",
        exist_ok=True,
        # Performance optimizations
        cache=True,  # Cache images for faster training
        workers=workers,
        # Augmentation for better distant/small target detection
        degrees=15,  # Rotation augmentation
        translate=0.1,
        scale=0.5,  # Scale down to 50% to simulate distant targets
        fliplr=0.5,
        mosaic=1.0,
        mixup=0.1,
        copy_paste=0.1,
        # Optimizer settings
        optimizer="AdamW",
        lr0=0.001,
        lrf=0.01,
        momentum=0.937,
        weight_decay=0.0005,
        warmup_epochs=3,
        # Loss weights for small objects
        box=7.5,  # Increased for better box prediction
        cls=0.5,
        dfl=1.5,
        # Multi-scale training for various distances
        multi_scale=True,
        # Validation
        val=True,
    )

    print("\n" + "=" * 60)
    print("Training complete!")
    print("=" * 60)
    print("\nBest model saved at: combined_training/yolov10n_combined/weights/best.pt")
    print("Latest model saved at: combined_training/yolov10n_combined/weights/last.pt")

    # Validate the model
    print("\nValidating model...")
    metrics = model.val()

    print("\nValidation Results:")
    print(f"mAP50: {metrics.box.map50:.4f}")
    print(f"mAP50-95: {metrics.box.map:.4f}")
    print(f"Precision: {metrics.box.p:.4f}")
    print(f"Recall: {metrics.box.r:.4f}")

    # Copy best model to main directory
    best_model = Path("combined_training/yolov10n_combined/weights/best.pt")
    if best_model.exists():
        shutil.copy2(best_model, "best_combined.pt")
        print("\nBest model copied to: best_combined.pt")
        print("Update your detector to use: best_combined.pt")


if __name__ == "__main__":
    mp.freeze_support()
    try:
        mp.set_start_method("spawn", force=True)
    except RuntimeError:
        pass
    main()
