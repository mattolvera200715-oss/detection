import argparse
import os
from pathlib import Path
import random
import shutil
import zipfile

from ultralytics import YOLO
import yaml


def extract_zips(zips_dir: Path, out_root: Path) -> list[Path]:
    out_root.mkdir(parents=True, exist_ok=True)
    extracted = []
    for zip_path in zips_dir.glob("*.zip"):
        name = zip_path.stem.replace(" ", "_")
        dest = out_root / name
        if dest.exists():
            extracted.append(dest)
            continue
        print(f"Extracting: {zip_path} -> {dest}")
        dest.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(dest)
        # Try to locate YOLO dataset root (folder that contains train/valid/test)
        # Many exports nest one extra directory; find first dir containing 'train/images'
        candidate = None
        for p in dest.rglob("images"):
            if p.name == "images" and p.parent.name in {"train", "valid", "val", "test"}:
                candidate = p.parent.parent
                break
        if candidate and candidate != dest:
            # Flatten into dest
            for child in candidate.iterdir():
                target = dest / child.name
                if not target.exists():
                    if child.is_dir():
                        shutil.move(str(child), target)
                    else:
                        shutil.copy2(child, target)
        extracted.append(dest)
    return extracted


def combine_datasets(sources: list[Path], combined_dir: Path, *, limit_total: int = 10000) -> Path:
    # Reset combined directory to avoid stale labels/images from previous runs
    if combined_dir.exists():
        shutil.rmtree(combined_dir)
    combined_dir.mkdir(parents=True, exist_ok=True)
    for split in ["train", "valid", "test"]:
        (combined_dir / split / "images").mkdir(parents=True, exist_ok=True)
        (combined_dir / split / "labels").mkdir(parents=True, exist_ok=True)

    # Distribute limits per split (approximate)
    limits = {
        "train": int(limit_total * 0.8),
        "valid": int(limit_total * 0.15),
        "test": limit_total,
    }
    limits["test"] = limit_total - limits["train"] - limits["valid"]  # ensure sum == total

    totals = {"train": 0, "valid": 0, "test": 0}

    for src in sources:
        dataset_name = src.name
        print(f"Processing dataset: {dataset_name}")
        # Some datasets use 'val' instead of 'valid'
        split_map = {"train": "train", "valid": "valid", "test": "test"}
        if (src / "val").exists():
            split_map["valid"] = "val"
        for split, src_split in split_map.items():
            if totals[split] >= limits[split]:
                continue
            images_dir = src / src_split / "images"
            labels_dir = src / src_split / "labels"
            if not images_dir.exists():
                print(f"  - {split}: missing, skipping")
                continue
            files = [
                p
                for p in images_dir.glob("*.*")
                if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp"}
            ]
            random.shuffle(files)
            added = 0
            for img in files:
                if totals[split] >= limits[split]:
                    break
                new_name = f"{dataset_name}_{img.name}"
                dst = combined_dir / split / "images" / new_name
                shutil.copy2(img, dst)
                lbl_src = labels_dir / (img.stem + ".txt")
                if lbl_src.exists():
                    dst_lbl = combined_dir / split / "labels" / f"{dataset_name}_{img.stem}.txt"
                    try:
                        # Normalize to single-class (0) regardless of original label id
                        with (
                            open(lbl_src, encoding="utf-8") as rf,
                            open(dst_lbl, "w", encoding="utf-8") as wf,
                        ):
                            for line in rf:
                                parts = line.strip().split()
                                if not parts:
                                    continue
                                parts[0] = "0"
                                wf.write(" ".join(parts) + "\n")
                    except Exception:
                        shutil.copy2(lbl_src, dst_lbl)
                totals[split] += 1
                added += 1
            print(f"  - {split}: +{added} (total {totals[split]} / {limits[split]})")

    data_yaml = {
        "path": str(combined_dir.resolve()),
        "train": "train/images",
        "val": "valid/images",
        "test": "test/images",
        "names": {0: "player"},
        "nc": 1,
    }
    yaml_path = combined_dir / "data.yaml"
    with open(yaml_path, "w") as f:
        yaml.dump(data_yaml, f, default_flow_style=False)
    print(f"Wrote data.yaml -> {yaml_path}")
    return yaml_path


def train_ultimate(
    yaml_path: Path, project_dir: Path, out_best: Path, *, epochs: int = 30, batch: int = 8
) -> None:
    model = YOLO("yolov10n.pt")
    workers = min(4, (os.cpu_count() or 2))

    try:
        model.train(
            data=str(yaml_path),
            epochs=epochs,
            imgsz=640,
            batch=batch,
            device="cuda",
            patience=10,
            save=True,
            project=str(project_dir),
            name="ultimate",
            exist_ok=True,
            # Performance
            cache=False,
            workers=workers,
            # Augmentations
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
            # Loss
            box=7.5,
            cls=0.5,
            dfl=1.5,
            # Multi-scale
            multi_scale=True,
            val=True,
        )
    except KeyboardInterrupt:
        print("Training interrupted by user.")
    except Exception as e:
        print(f"Training failed: {e}")

    # Choose best available checkpoint
    weights_dir = project_dir / "ultimate" / "weights"
    best_model = weights_dir / "best.pt"
    last_model = weights_dir / "last.pt"
    chosen = None
    if best_model.exists():
        chosen = best_model
    elif last_model.exists():
        chosen = last_model

    if chosen:
        shutil.copy2(chosen, out_best)
        print(f"Saved model to: {out_best} (from {chosen.name})")
        # Try to export to TensorRT; fallback to ONNX
        try:
            print("Exporting to TensorRT (.engine)...")
            YOLO(str(out_best)).export(
                format="engine", device="cuda", half=True, dynamic=True, imgsz=640
            )
            print("✓ Exported TensorRT engine: best_ultimate.engine")
        except Exception as e:
            print(f"TensorRT export failed: {e}\nExporting to ONNX as fallback...")
            try:
                YOLO(str(out_best)).export(format="onnx", opset=12, dynamic=True, imgsz=640)
                print("✓ Exported ONNX model: best_ultimate.onnx")
            except Exception as e2:
                print(f"ONNX export also failed: {e2}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=10000, help="Total images limit across splits")
    parser.add_argument("--epochs", type=int, default=100, help="Training epochs (set 0 to skip)")
    parser.add_argument("--batch", type=int, default=8, help="Batch size")
    parser.add_argument(
        "--skip-train", action="store_true", help="Only combine datasets; do not train"
    )
    args = parser.parse_args()

    root = Path.cwd()
    # Input zips directory
    zips_dir = Path(r"C:\Users\Molve\OneDrive\Desktop\New folder")
    # Existing local datasets
    local_datasets = [
        Path(r"C:\Users\Molve\test 2\dataset1"),
        Path(r"C:\Users\Molve\test 2\dataset2"),
        Path(r"C:\Users\Molve\test 2\dataset3"),
    ]

    external_root = root / "datasets" / "external"
    combined_dir = root / "combined_dataset"
    training_dir = root / "combined_training"
    out_best = root / "best_ultimate.pt"

    print("[1/3] Extracting external YOLO datasets...")
    extracted = extract_zips(zips_dir, external_root)

    print("[2/3] Combining datasets...")
    sources = [p for p in local_datasets if p.exists()] + extracted
    if not sources:
        raise SystemExit("No datasets found to combine.")
    yaml_path = combine_datasets(sources, combined_dir, limit_total=args.limit)

    if not args.skip_train and args.epochs > 0:
        print("[3/3] Training ultimate combined model...")
        training_dir.mkdir(exist_ok=True)
        train_ultimate(yaml_path, training_dir, out_best, epochs=args.epochs, batch=args.batch)
    else:
        print("Skipping training as requested.")

    print("\nDone. Detectors will prefer best_ultimate.pt automatically.")


if __name__ == "__main__":
    main()
