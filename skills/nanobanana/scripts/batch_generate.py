#!/usr/bin/env python3
"""
Batch image generation using Nano Banana (default: Nano Banana 3).

Usage:
    python batch_generate.py "pixel art logo" -n 20 -d ./logos -p logo
    python batch_generate.py "product photo" -n 10 --ratio 1:1 --size 4K
    python batch_generate.py "sticker" -n 8 --background transparent
    python batch_generate.py "landscape" -n 20 --parallel 5

Environment Variables:
    Same as generate.py (GEMINI_API_KEY or GOOGLE_CLOUD_PROJECT).
"""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from generate import (  # noqa: E402
    _FORMAT_EXT,
    add_common_arguments,
    disable_ssl_verification,
    generate_image,
    resolve_model,
)

_print_lock = Lock()


def _worker(task: dict) -> dict:
    """Generate a single image (thread worker)."""
    idx, total, filepath = task["index"], task["total"], task["filepath"]
    verbose = task["verbose"]

    result = generate_image(
        prompt=task["prompt"],
        output_path=str(filepath),
        verbose=False,
        **task["options"],
    )
    result["index"] = idx
    result["filename"] = Path(result["path"]).name if result.get("path") else filepath.name

    if verbose:
        with _print_lock:
            status = "OK" if result["success"] else f"FAILED: {result['error']}"
            print(f"[{idx}/{total}] {result['filename']}: {status}")

    return result


def batch_generate(
    prompt: str,
    count: int = 10,
    output_dir: str = "./nanobanana-images",
    prefix: str = "image",
    aspect_ratio: str | None = None,
    image_size: str | None = None,
    use_search: bool = False,
    use_image_search: bool = False,
    model: str | None = None,
    force_pro: bool = False,
    background: str | None = None,
    thinking: str | None = None,
    output_format: str | None = None,
    quality: int | None = None,
    delay: float = 3.0,
    parallel: int = 1,
    verbose: bool = True,
    no_ssl_verify: bool = False,
) -> list[dict]:
    """Generate multiple images with sequential naming.

    Args:
        prompt:           Text description for image generation.
        count:            Number of images to generate.
        output_dir:       Directory to save images.
        prefix:           Filename prefix.
        aspect_ratio:     Aspect ratio (e.g. "1:1", "16:9").
        image_size:       "1K", "2K", "4K", "8K" or "WIDTHxHEIGHT".
        use_search:       Enable Google Search grounding.
        use_image_search: Enable Google Image Search grounding.
        model:            Model alias or ID (default: Nano Banana 3).
        force_pro:        Use Nano Banana Pro.
        background:       "auto", "transparent" or "opaque".
        thinking:         "minimal", "medium" or "high".
        output_format:    "png", "jpeg" or "webp" (default: png).
        quality:          JPEG / WebP quality 1-100.
        delay:            Seconds between sequential generations.
        parallel:         Number of concurrent requests (1 = sequential).
        verbose:          Print progress.
        no_ssl_verify:    Disable SSL certificate verification.

    Returns:
        List of result dicts.
    """
    if no_ssl_verify:
        disable_ssl_verification()
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    fmt = (output_format or "png").lower()
    if fmt == "jpg":
        fmt = "jpeg"
    if background and background.lower() == "transparent":
        fmt = "png"
    ext = _FORMAT_EXT[fmt]

    if verbose:
        print(f"Generating {count} images...")
        print(f"Model: {resolve_model(model, force_pro)}")
        print(f"Prompt: {prompt}")
        print(f"Output: {output_dir}/{prefix}-XX{ext}")
        for label, value in (
            ("Aspect ratio", aspect_ratio),
            ("Size", image_size),
            ("Background", background),
            ("Thinking", thinking),
        ):
            if value:
                print(f"{label}: {value}")
        if parallel > 1:
            print(f"Parallel workers: {parallel}")
        print()

    options = {
        "aspect_ratio": aspect_ratio,
        "image_size": image_size,
        "use_search": use_search,
        "use_image_search": use_image_search,
        "model": model,
        "force_pro": force_pro,
        "background": background,
        "thinking": thinking,
        "output_format": fmt,
        "quality": quality,
        "no_ssl_verify": no_ssl_verify,
    }

    tasks = []
    width = len(str(count))
    for i in range(1, count + 1):
        tasks.append({
            "index": i,
            "total": count,
            "filepath": out / f"{prefix}-{str(i).zfill(width)}{ext}",
            "prompt": prompt,
            "options": options,
            "verbose": verbose,
        })

    results: list[dict] = []

    def _failed(t: dict, exc: Exception) -> dict:
        if verbose:
            with _print_lock:
                print(f"[{t['index']}/{count}] {t['filepath'].name}: FAILED: {exc}")
        return {
            "success": False,
            "error": str(exc),
            "path": None,
            "paths": [],
            "text": None,
            "metadata": None,
            "index": t["index"],
            "filename": t["filepath"].name,
        }

    if parallel > 1:
        with ThreadPoolExecutor(max_workers=parallel) as pool:
            futures = {pool.submit(_worker, t): t for t in tasks}
            for fut in as_completed(futures):
                try:
                    results.append(fut.result())
                except Exception as exc:  # noqa: BLE001
                    results.append(_failed(futures[fut], exc))
    else:
        for t in tasks:
            try:
                results.append(_worker(t))
            except Exception as exc:  # noqa: BLE001
                results.append(_failed(t, exc))
            if t["index"] < count and delay > 0:
                time.sleep(delay)

    results.sort(key=lambda r: r["index"])

    ok = sum(1 for r in results if r["success"])
    if verbose:
        print()
        print(f"Complete: {ok}/{count} images generated")
        print(f"Saved to: {output_dir}/")

    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Batch generate images using Nano Banana (default: Nano Banana 3)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\
Examples:
  %(prog)s "pixel art logo" -n 20 -d ./logos -p logo
  %(prog)s "product photo" -n 10 --ratio 1:1 --size 4K
  %(prog)s "die-cut sticker of a fox" -n 8 --background transparent
  %(prog)s "landscape painting" -n 5 --ratio 16:9 --delay 5
  %(prog)s "icon set" -n 20 --parallel 5 --thinking minimal
""",
    )

    parser.add_argument("prompt", help="Text prompt for image generation")
    parser.add_argument(
        "-n", "--count", type=int, default=10,
        help="Number of images (default: 10)",
    )
    parser.add_argument("-d", "--dir", default="./nanobanana-images", help="Output directory")
    parser.add_argument("-p", "--prefix", default="image", help="Filename prefix")
    add_common_arguments(parser)
    parser.add_argument(
        "--delay", type=float, default=3.0,
        help="Delay between sequential generations (default: 3s)",
    )
    parser.add_argument(
        "--parallel", type=int, default=1,
        help="Concurrent requests (default: 1, max recommended: 5)",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="Suppress progress")

    args = parser.parse_args()

    results = batch_generate(
        prompt=args.prompt,
        count=args.count,
        output_dir=args.dir,
        prefix=args.prefix,
        aspect_ratio=args.ratio,
        image_size=args.size,
        use_search=args.search,
        use_image_search=args.image_search,
        model=args.model,
        force_pro=args.pro,
        background=args.background,
        thinking=args.thinking,
        output_format=args.output_format,
        quality=args.quality,
        delay=args.delay,
        parallel=args.parallel,
        verbose=not args.quiet,
        no_ssl_verify=args.no_ssl_verify,
    )

    if args.json_output:
        print(json.dumps(results, ensure_ascii=False, indent=2))

    ok = sum(1 for r in results if r["success"])
    sys.exit(0 if ok > 0 else 1)


if __name__ == "__main__":
    main()
