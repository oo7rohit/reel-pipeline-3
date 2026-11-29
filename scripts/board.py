#!/usr/bin/env python3
"""Labeled visual storyboard / style-frame contact board generator.

Usage:
  board.py OUT.png [--cols 4] [--title "Title"] IMG1|label1 IMG2|label2 ...
"""
import argparse
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def build_board(out_path, items, cols=4, cell_w=360, title=None):
    if not items:
        raise SystemExit("board: no images provided")
    first = Image.open(items[0][0])
    cell_h = round(cell_w * first.height / first.width)
    th = 104
    top_h = 56 if title else 0
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, top_h + rows * (cell_h + th)), (16, 18, 24))
    d = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 19)
        tfont = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 26)
    except Exception:
        font = tfont = ImageFont.load_default()
    if title:
        d.text((16, 14), title, fill=(240, 244, 248), font=tfont)
    for i, (img_path, label) in enumerate(items):
        x = (i % cols) * cell_w
        y = top_h + (i // cols) * (cell_h + th)
        im = Image.open(img_path).convert("RGB").resize((cell_w, cell_h), Image.LANCZOS)
        sheet.paste(im, (x, y))
        for j, line in enumerate(textwrap.wrap(label, 34)[:4]):
            d.text((x + 10, y + cell_h + 10 + j * 22), line, fill=(228, 232, 238), font=font)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(f"wrote {out} ({len(items)} frames)")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--title")
    ap.add_argument("items", nargs="+", help="path|label")
    args = ap.parse_args(argv)
    pairs = []
    for raw in args.items:
        if "|" in raw:
            p, lbl = raw.split("|", 1)
        else:
            p, lbl = raw, Path(raw).stem
        pairs.append((p, lbl))
    build_board(args.out, pairs, cols=args.cols, title=args.title)
    return 0


if __name__ == "__main__":
    sys.exit(main())
