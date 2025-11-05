import multiprocessing as mp
import os
from pathlib import Path
import shutil

from ultralytics import YOLO
import yaml


def main() -> None:
    print("=" * 70)
    print("ULTIMATE MODEL TRAINING - Fortnite + Roblox Arsenal")
    print("=" * 70)

    # Create combined dataset directory
    combined_dir = Path("C:/Users/Molve/test 2/combined_dataset")
    combined_dir.mkdir(exist_ok=True)

    # Create subdirectories
    for split in ["train", "valid", "test"]:
        (combined_dir / split / "images").mkdir(parents=True, exist_ok=True)
        (combined_dir / split / "labels").mkdir(parents=True, exist_ok=True)

    print("\n[1/5] Combining datasets...")

    # Dataset sources
    datasets = [
        ("C:/Users/Molve/test 2/dataset1", "fortnite1"),  # Fortnite Detection
        ("C:/Users/Molve/test 2/dataset2", "fortnite2"),  # Fortnite Skin Detector
        ("C:/Users/Molve/test 2/dataset3", "arsenal"),  # Arsenal (Roblox)
    ]

    # Combine all datasets
    total_images = {"train": 0, "valid": 0, "test": 0}

    for dataset_path, dataset_name in datasets:
        print(f"\n  Processing {dataset_name}...")

        for split in ["train", "valid", "test"]:
            src_images = Path(dataset_path) / split / "images"
            src_labels = Path(dataset_path) / split / "labels"

            if not src_images.exists():
                print(f"    {split}: not found, skipping")
                continue

            count = 0
            # Copy images
            for img_file in src_images.glob("*.*"):
                if img_file.suffix.lower() in [".jpg", ".jpeg", ".png", ".bmp"]:
                    new_name = f"{dataset_name}_{img_file.name}"
                    dst = combined_dir / split / "images" / new_name
                    shutil.copy2(img_file, dst)
                    count += 1

            # Copy labels
            if src_labels.exists():
                for lbl_file in src_labels.glob("*.txt"):
                    new_name = f"{dataset_name}_{lbl_file.name}"
                    dst = combined_dir / split / "labels" / new_name
                    shutil.copy2(lbl_file, dst)

            total_images[split] = len(list((combined_dir / split / "images").glob("*.*")))
            print(f"    {split}: added {count} images (total: {total_images[split]})")

    print("\n[2/5] Dataset combination complete!")
    print(f"  Training images: {total_images['train']}")
    print(f"  Validation images: {total_images['valid']}")
    print(f"  Test images: {total_images['test']}")

    # Create data.yaml
    data_yaml = {
        "path": str(combined_dir.absolute()),
        "train": "train/images",
        "val": "valid/images",
        "test": "test/images",
        "names": {0: "player"},
        "nc": 1,
    }

    yaml_path = combined_dir / "data.yaml"
    with open(yaml_path, "w") as f:
        yaml.dump(data_yaml, f, default_flow_style=False)

    print(f"\n[3/5] Created data.yaml at: {yaml_path}")

    # Start training
    print("\n" + "=" * 70)
    print("[4/5] STARTING TRAINING")
    print("=" * 70)
    print("\nTraining configuration:")
    print("  Model: YOLOv10n")
    print("  Epochs: 100 (early stop at 20 no improvement)")
    print("  Image size: 640x640")
    print("  Batch size: 16")
    print("  Device: CUDA (GPU)")
    print("\nOptimizations for distant targets:")
    print("  ✓ Scale augmentation (0.5x - simulates distance)")
    print("  ✓ Multi-scale training")
    print("  ✓ Increased box loss (7.5)")
    print("  ✓ Mosaic + Mixup augmentation")
    print("\nThis will take 2-4 hours. Progress will be shown below.")
    print("=" * 70 + "\n")

    # Load pretrained YOLOv10n model
    model = YOLO("yolov10n.pt")

    # Windows-safe workers
    workers = min(4, (os.cpu_count() or 2))

    # Train with optimized settings
    try:
        model.train(
            data=str(yaml_path),
            epochs=100,
            imgsz=640,
            batch=16,
            device="cuda",
            patience=20,
            save=True,
            project="combined_training",
            name="best_detector",
            exist_ok=True,
            # Performance
            cache=True,
            workers=workers,
            # Augmentation for distant targets
            degrees=15,
            translate=0.1,
            scale=0.5,
            fliplr=0.5,
            mosaic=1.0,
            mixup=0.1,
            copy_paste=0.1,
            # Optimizer
            optimizer="AdamW",
            lr0=0.001,
            lrf=0.01,
            momentum=0.937,
            weight_decay=0.0005,
            warmup_epochs=3,
            # Loss for small objects
            box=7.5,
            cls=0.5,
            dfl=1.5,
            # Multi-scale
            multi_scale=True,
            val=True,
        )

        print("\n" + "=" * 70)
        print("[5/5] TRAINING COMPLETE!")
        print("=" * 70)

        # Validate
        print("\nRunning final validation...")
        metrics = model.val()

        print("\n✓ Validation Results:")
        print(f"  mAP50: {metrics.box.map50:.4f}")
        print(f"  mAP50-95: {metrics.box.map:.4f}")
        print(f"  Precision: {metrics.box.p:.4f}")
        print(f"  Recall: {metrics.box.r:.4f}")

        # Copy best model
        best_model = Path("combined_training/best_detector/weights/best.pt")
        if best_model.exists():
            shutil.copy2(best_model, "best_ultimate.pt")
            print("\n✓ Best model saved as: best_ultimate.pt")
            print("\nYour detectors will automatically use this model!")

        print("\n" + "=" * 70)
        print("SUCCESS! Training completed successfully.")
        print("=" * 70)

    except Exception as e:
        print(f"\n✗ Training error: {e}")
        print("\nTrying with reduced batch size...")

        # Retry with smaller batch
        model.train(
            data=str(yaml_path),
            epochs=100,
            imgsz=640,
            batch=8,  # Reduced
            device="cuda",
            patience=20,
            save=True,
            project="combined_training",
            name="best_detector",
            exist_ok=True,
            cache=True,
            workers=max(2, workers // 2),  # Reduced
            degrees=15,
            translate=0.1,
            scale=0.5,
            fliplr=0.5,
            mosaic=1.0,
            mixup=0.1,
            optimizer="AdamW",
            lr0=0.001,
            box=7.5,
            cls=0.5,
            dfl=1.5,
            multi_scale=True,
            val=True,
        )

        metrics = model.val()
        best_model = Path("combined_training/best_detector/weights/best.pt")
        if best_model.exists():
            shutil.copy2(best_model, "best_ultimate.pt")
            print("\n✓ Best model saved as: best_ultimate.pt")


if __name__ == "__main__":
    mp.freeze_support()
    try:
        mp.set_start_method("spawn", force=True)
    except RuntimeError:
        pass
    main()
