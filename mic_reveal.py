"""CLI and core utilities to reveal printer MIC yellow dots.

This module provides two rendering strategies:
- colored: draw bounding boxes around detected yellow dots
- highlight: keep only detected yellow pixels in the output image
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import cv2
import numpy as np


@dataclass(frozen=True)
class HsvRange:
    """Represents an HSV lower/upper interval."""

    lower: tuple[int, int, int]
    upper: tuple[int, int, int]


DEFAULT_YELLOW_RANGE = HsvRange(lower=(20, 100, 100), upper=(40, 255, 255))


def load_image(image_path: str | Path) -> np.ndarray:
    """Load an image in BGR format and fail with a clear error when invalid."""

    path = Path(image_path)
    image = cv2.imread(str(path))
    if image is None:
        raise FileNotFoundError(f"Unable to read image: {path}")
    return image


def save_image(image: np.ndarray, output_path: str | Path) -> None:
    """Write image to disk and fail if OpenCV cannot write the file."""

    path = Path(output_path)
    if not cv2.imwrite(str(path), image):
        raise OSError(f"Unable to write output image: {path}")


def build_yellow_mask(image_bgr: np.ndarray, hsv_range: HsvRange = DEFAULT_YELLOW_RANGE) -> np.ndarray:
    """Create a binary mask selecting yellow pixels in the configured HSV range."""

    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    lower = np.array(hsv_range.lower, dtype=np.uint8)
    upper = np.array(hsv_range.upper, dtype=np.uint8)
    return cv2.inRange(hsv, lower, upper)


def render_highlight(image_bgr: np.ndarray, yellow_mask: np.ndarray) -> np.ndarray:
    """Keep only yellow regions and set everything else to black."""

    return cv2.bitwise_and(image_bgr, image_bgr, mask=yellow_mask)


def render_colored_boxes(
    image_bgr: np.ndarray,
    yellow_mask: np.ndarray,
    *,
    min_area: float = 0.0,
    box_color: tuple[int, int, int] = (0, 255, 0),
    thickness: int = 2,
) -> tuple[np.ndarray, int]:
    """Draw bounding boxes around yellow mask contours and return region count."""

    output = image_bgr.copy()
    contours, _ = cv2.findContours(yellow_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    region_count = 0
    for contour in contours:
        if cv2.contourArea(contour) < min_area:
            continue
        x, y, w, h = cv2.boundingRect(contour)
        cv2.rectangle(output, (x, y), (x + w, y + h), box_color, thickness)
        region_count += 1

    return output, region_count


def _parse_hsv_triplet(raw_value: str, flag_name: str) -> tuple[int, int, int]:
    """Parse HSV values written as H,S,V and validate channel bounds."""

    parts = raw_value.split(",")
    if len(parts) != 3:
        raise ValueError(f"{flag_name} must contain exactly 3 comma-separated integers.")

    try:
        values = tuple(int(v.strip()) for v in parts)
    except ValueError as exc:
        raise ValueError(f"{flag_name} must contain integers only.") from exc

    if any(v < 0 or v > 255 for v in values):
        raise ValueError(f"{flag_name} values must be in range [0, 255].")

    return values


def _build_hsv_range(lower_hsv: str, upper_hsv: str) -> HsvRange:
    lower = _parse_hsv_triplet(lower_hsv, "--lower-hsv")
    upper = _parse_hsv_triplet(upper_hsv, "--upper-hsv")
    return HsvRange(lower=lower, upper=upper)


def _add_shared_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("input_image", help="Path to input image.")
    parser.add_argument("output_image", help="Path to output image.")
    parser.add_argument(
        "--lower-hsv",
        default="20,100,100",
        help="Lower HSV bound as H,S,V (default: 20,100,100).",
    )
    parser.add_argument(
        "--upper-hsv",
        default="40,255,255",
        help="Upper HSV bound as H,S,V (default: 40,255,255).",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mic-reveal",
        description="Reveal yellow printer MIC dots using OpenCV.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    colored = subparsers.add_parser(
        "colored",
        help="Draw rectangles around yellow MIC dots.",
    )
    _add_shared_arguments(colored)
    colored.add_argument(
        "--min-area",
        type=float,
        default=0.0,
        help="Ignore contours smaller than this area in pixels (default: 0).",
    )
    colored.add_argument(
        "--thickness",
        type=int,
        default=2,
        help="Bounding box thickness (default: 2).",
    )

    highlight = subparsers.add_parser(
        "highlight",
        help="Keep only yellow MIC dots on black background.",
    )
    _add_shared_arguments(highlight)

    return parser


def _run_colored(args: argparse.Namespace) -> None:
    hsv_range = _build_hsv_range(args.lower_hsv, args.upper_hsv)
    image = load_image(args.input_image)
    mask = build_yellow_mask(image, hsv_range)
    output, region_count = render_colored_boxes(
        image,
        mask,
        min_area=args.min_area,
        thickness=args.thickness,
    )
    save_image(output, args.output_image)
    print(f"Saved {args.output_image} ({region_count} regions detected).")


def _run_highlight(args: argparse.Namespace) -> None:
    hsv_range = _build_hsv_range(args.lower_hsv, args.upper_hsv)
    image = load_image(args.input_image)
    mask = build_yellow_mask(image, hsv_range)
    output = render_highlight(image, mask)
    save_image(output, args.output_image)
    print(f"Saved {args.output_image}.")


def main(argv: Iterable[str] | None = None) -> int:
    parser = build_parser()

    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
        if args.command == "colored":
            _run_colored(args)
        elif args.command == "highlight":
            _run_highlight(args)
        else:
            parser.error(f"Unsupported command: {args.command}")
    except Exception as exc:
        print(f"Error: {exc}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())