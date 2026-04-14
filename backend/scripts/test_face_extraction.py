#!/usr/bin/env python3
"""Simple DeepFace extraction smoke test.

Default input:
  backend/media/documents/6/pass1.jpg

Output directory:
  backend/media/faces/debug/
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from PIL import Image


def to_uint8_image(face_array: np.ndarray) -> np.ndarray:
    arr = np.asarray(face_array)
    if arr.dtype.kind == "f" and arr.size > 0 and arr.max() <= 1.0:
        arr = arr * 255.0
    arr = np.clip(arr, 0, 255).astype("uint8")
    return arr


def extract_faces(input_path: Path, output_dir: Path, detector_backend: str) -> int:
    from deepface import DeepFace

    faces = DeepFace.extract_faces(
        img_path=str(input_path),
        detector_backend=detector_backend,
        enforce_detection=False,
        normalize_face=False,
    )

    output_dir.mkdir(parents=True, exist_ok=True)

    saved = 0
    for i, face_data in enumerate(faces):
        face = face_data.get("face")
        if face is None:
            continue

        face_uint8 = to_uint8_image(face)
        out_path = output_dir / f"face_{i:03d}.jpg"
        Image.fromarray(face_uint8).save(out_path, format="JPEG")
        saved += 1
        print(f"Saved: {out_path}")

    return saved


def main() -> int:
    parser = argparse.ArgumentParser(description="Test face extraction on one file.")
    parser.add_argument(
        "--input",
        default="media/documents/6/pass1.jpg",
        help="Input image path (relative to backend/ or absolute).",
    )
    parser.add_argument(
        "--output",
        default="media/faces/debug",
        help="Output directory for cropped faces (relative to backend/ or absolute).",
    )
    parser.add_argument(
        "--detector-backend",
        default="opencv",
        help="DeepFace detector backend (opencv, retinaface, mtcnn, etc.).",
    )
    args = parser.parse_args()

    backend_root = Path(__file__).resolve().parents[1]

    input_path = Path(args.input)
    if not input_path.is_absolute():
        input_path = backend_root / input_path

    output_dir = Path(args.output)
    if not output_dir.is_absolute():
        output_dir = backend_root / output_dir

    if not input_path.exists():
        print(f"Input file not found: {input_path}")
        return 1

    try:
        count = extract_faces(input_path, output_dir, args.detector_backend)
    except Exception as exc:
        print(f"Extraction failed: {exc}")
        return 2

    print(f"Detected faces: {count}")
    print(f"Output directory: {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
