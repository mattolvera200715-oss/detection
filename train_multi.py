from __future__ import annotations

import argparse
import multiprocessing as mp
import os
from pathlib import Path

from ultralytics import YOLO


def train_one(
    model_name: str,
    data: Path,
    epochs: int,
    imgsz: int,
    batch: int,
    device: str,
    workers: int,
    project: str,
) -> None:
    print("\n" + "=" * 70)
    print(f"TRAINING {model_name}")
    print("=" * 70)
    model = YOLO(model_name)
    results = model.train(
        data=str(data),
        epochs=epochs,
        imgsz=imgsz,
        batch=batch,
        device=device,
        patience=20,
        save=True,
        project=project,
        name=Path(model_name).stem,
        exist_ok=True,
        cache=True,
        workers=workers,
        degrees=15,
        translate=0.1,
        scale=0.5,
        fliplr=0.5,
        mosaic=1.0,
        mixup=0.1,
        copy_paste=0.1,
        optimizer="AdamW",
        lr0=0.001,
        lrf=0.01,
        momentum=0.937,
        weight_decay=0.0005,
        warmup_epochs=3,
        box=7.5,
        cls=0.5,
        dfl=1.5,
        multi_scale=True,
        val=True,
    )
    print(f"\n✓ Done training {model_name}. Best weights: {results.save_dir}/weights/best.pt")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Train multiple YOLO models sequentially (Windows-safe)"
    )
    p.add_argument(
        "--models",
        type=str,
        default="yolov8n.pt,yolov10n.pt,yolo11n.pt",
        help="Comma-separated list of model names/paths",
    )
    p.add_argument(
        "--data",
        type=str,
        default=str(Path("combined_dataset") / "data.yaml"),
        help="Path to data.yaml",
    )
    p.add_argument("--epochs", type=int, default=100)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--device", type=str, default="cuda")
    p.add_argument("--workers", type=int, default=min(4, (os.cpu_count() or 2)))
    p.add_argument("--project", type=str, default="multi_training")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    data_path = Path(args.data)
    if not data_path.exists():
        raise FileNotFoundError(f"data.yaml not found: {data_path}")

    print(f"Training models: {models}")
    print(f"Data: {data_path}")
    print(f"Workers: {args.workers} (Windows-safe)")

    for m in models:
        train_one(
            model_name=m,
            data=data_path,
            epochs=args.epochs,
            imgsz=args.imgsz,
            batch=args.batch,
            device=args.device,
            workers=args.workers,
            project=args.project,
        )


if __name__ == "__main__":
    mp.freeze_support()
    try:
        mp.set_start_method("spawn", force=True)
    except RuntimeError:
        pass
    main()
