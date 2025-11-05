#!/usr/bin/env python
import argparse
import hashlib
import os
import random
import shutil
from pathlib import Path

try:
    import yaml  # PyYAML
except Exception:
    yaml = None

IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def hash_file(path: Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha1()
    with path.open("rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


essential_labels_dirs = {"labels", "Annotations"}


def guess_label_for_image(img_path: Path) -> Path | None:
    stem = img_path.stem
    # 1) Same directory .txt
    cand = img_path.with_suffix(".txt")
    if cand.exists():
        return cand
    # 2) Replace images->labels convention
    parts = list(img_path.parts)
    try:
        idx = parts.index("images")
        parts[idx] = "labels"
        maybe = Path(*parts).with_suffix(".txt")
        if maybe.exists():
            return maybe
    except ValueError:
        pass
    # 3) Look for sibling labels directory
    for parent in [img_path.parent, *img_path.parents]:
        for labdir in essential_labels_dirs:
            p = parent / labdir / f"{stem}.txt"
            if p.exists():
                return p
    return None


def load_base_yaml(base_yaml: Path) -> dict:
    cfg = {"names": None}
    if yaml and base_yaml.exists():
        try:
            with base_yaml.open("r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            # ultralytics expects names (list or dict)
            if isinstance(data, dict):
                if "names" in data:
                    cfg["names"] = data["names"]
                elif "nc" in data:
                    cfg["nc"] = data["nc"]
        except Exception:
            pass
    return cfg


def write_data_yaml(out_dir: Path, names_cfg: dict):
    # Use absolute train/val and omit 'path' to avoid double prefixing in Ultralytics
    train_abs = str((out_dir / "images" / "train").resolve())
    val_abs = str((out_dir / "images" / "val").resolve())
    data = {
        "train": train_abs,
        "val": val_abs,
    }
    if names_cfg.get("names") is not None:
        data["names"] = names_cfg["names"]
    elif names_cfg.get("nc") is not None:
        data["nc"] = names_cfg["nc"]
    else:
        # Fallback: keep empty names; user can edit later
        data["names"] = []
    (out_dir / "data.yaml").write_text(
        (yaml.safe_dump(data, sort_keys=False) if yaml else
         f"train: {train_abs}\nval: {val_abs}\n"),
        encoding="utf-8",
    )


def main():
    ap = argparse.ArgumentParser(description="Deduplicate, merge, and split datasets for YOLO training")
    ap.add_argument("dirs", nargs="+", help="Input directories containing images (and labels)")
    ap.add_argument("--out", default="combined_training", help="Output dataset root")
    ap.add_argument("--base-yaml", default="data.yaml", help="Existing data.yaml to copy class names from")
    ap.add_argument("--val-ratio", type=float, default=0.1, help="Validation split ratio")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    random.seed(args.seed)

    out_root = Path(args.out)
    img_train = out_root / "images" / "train"
    img_val = out_root / "images" / "val"
    lab_train = out_root / "labels" / "train"
    lab_val = out_root / "labels" / "val"
    for p in [img_train, img_val, lab_train, lab_val]:
        p.mkdir(parents=True, exist_ok=True)

    # Collect unique images across provided dirs
    seen = set()
    items: list[tuple[Path, Path | None]] = []
    for d in args.dirs:
        root = Path(d)
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if path.is_file() and path.suffix.lower() in IMG_EXTS:
                try:
                    h = hash_file(path)
                except Exception:
                    continue
                if h in seen:
                    continue
                seen.add(h)
                label = guess_label_for_image(path)
                items.append((path, label))

    # Shuffle and split
    random.shuffle(items)
    n_val = max(1, int(len(items) * args.val_ratio)) if items else 0
    val_set = set(items[:n_val])

    # Copy
    for img_path, lab_path in items:
        is_val = (img_path, lab_path) in val_set
        dst_img = (img_val if is_val else img_train) / img_path.name
        shutil.copy2(img_path, dst_img)
        if lab_path and lab_path.exists():
            dst_lab = (lab_val if is_val else lab_train) / (img_path.stem + ".txt")
            shutil.copy2(lab_path, dst_lab)

    names_cfg = load_base_yaml(Path(args.base_yaml))
    write_data_yaml(out_root, names_cfg)

    print(f"Prepared {len(items)} unique images -> {out_root}")
    print("Train:", len(list(img_train.glob('*'))), "Val:", len(list(img_val.glob('*'))))
    print("Wrote:", out_root / "data.yaml")


if __name__ == "__main__":
    main()
