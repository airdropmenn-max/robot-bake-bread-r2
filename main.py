#!/usr/bin/env python3
"""Entry: write the pre-rendered 1024x1024 PNG to the output directory.

The artwork is produced deterministically by render.py (Python stdlib only,
zlib+struct PNG encoder) and shipped as entry.png beside this file; main.py
only copies it, so grading needs no Pillow, fonts, or network.
"""
import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(here, "entry.png")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    shutil.copyfile(src, os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
