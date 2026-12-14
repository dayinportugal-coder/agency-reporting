"""Batch image resizer for Windows/macOS/Linux.

Usage examples:
  python resize_images.py --input "C:\\Photos" --width 1200
  python resize_images.py --input photos --width 800 --height 800 --mode fit
  python resize_images.py --input photos --width 1080 --height 1080 --mode exact --quality 90

Originals are never touched: results go to <input>/resized (or --output).
Requires: pip install pillow
"""
import argparse
import sys
from pathlib import Path

from PIL import Image, ImageOps

EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def new_size(w, h, tw, th, mode):
    if mode == "exact" and tw and th:
        return tw, th
    if tw and th:  # fit inside the box, keep aspect ratio
        r = min(tw / w, th / h)
    elif tw:
        r = tw / w
    else:
        r = th / h
    return max(1, round(w * r)), max(1, round(h * r))


def process(src: Path, dst: Path, tw, th, mode, quality, no_upscale):
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)  # respect phone camera rotation
        w, h = im.size
        nw, nh = new_size(w, h, tw, th, mode)
        if no_upscale and (nw > w or nh > h):
            nw, nh = w, h
        out = im.resize((nw, nh), Image.LANCZOS)
        ext = src.suffix.lower()
        dst.parent.mkdir(parents=True, exist_ok=True)
        if ext in (".jpg", ".jpeg"):
            out.convert("RGB").save(dst, quality=quality, optimize=True, progressive=True)
        elif ext == ".webp":
            out.save(dst, quality=quality, method=6)
        else:
            out.save(dst, optimize=True)
        return (w, h), (nw, nh)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Resize many images at once.")
    ap.add_argument("--input", required=True, help="Folder with images")
    ap.add_argument("--output", help="Output folder (default: <input>/resized)")
    ap.add_argument("--width", type=int)
    ap.add_argument("--height", type=int)
    ap.add_argument("--mode", choices=["fit", "exact"], default="fit",
                    help="fit = keep aspect ratio (default), exact = force WxH")
    ap.add_argument("--quality", type=int, default=92, help="JPG/WEBP quality 1-100")
    ap.add_argument("--recursive", action="store_true", help="Include sub-folders")
    ap.add_argument("--allow-upscale", action="store_true")
    a = ap.parse_args(argv)
    if not a.width and not a.height:
        ap.error("give --width and/or --height")
    src_dir = Path(a.input)
    out_dir = Path(a.output) if a.output else src_dir / "resized"
    files = [p for p in (src_dir.rglob("*") if a.recursive else src_dir.iterdir())
             if p.suffix.lower() in EXTS and out_dir not in p.parents]
    if not files:
        print("No JPG/JPEG/PNG/WEBP files found in", src_dir)
        return 1
    ok = fail = 0
    for p in sorted(files):
        dst = out_dir / p.relative_to(src_dir)
        try:
            before, after = process(p, dst, a.width, a.height, a.mode, a.quality, not a.allow_upscale)
            ok += 1
            print(f"OK   {p.name}: {before[0]}x{before[1]} -> {after[0]}x{after[1]}")
        except Exception as e:  # keep going on a bad file
            fail += 1
            print(f"FAIL {p.name}: {e}")
    print(f"\nDone: {ok} resized, {fail} failed. Output: {out_dir}")
    return 0 if fail == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
