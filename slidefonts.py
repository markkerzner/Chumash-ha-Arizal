#!/usr/bin/env python3
"""Set the body font size of a generated deck, in place.

md2pptx.py leaves the body text at the template's default size, which is too
small for these decks. This sets every body placeholder to SIZE points, and
steps a slide down to the next smaller size when its text would not fit the
placeholder at SIZE. Slides carrying a picture or a table are left untouched.

    slidefonts.py [-s SIZE] deck.pptx [deck.pptx ...]

The fit is an estimate (average glyph width, greedy word wrap), not a layout
engine; it is tuned to err on the side of the smaller size.
"""
import argparse
import unicodedata

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.text import MSO_AUTO_SIZE
from pptx.util import Emu, Pt

LADDER = [72, 66, 60, 54, 48, 44, 40, 36, 32, 28, 24]
CHAR_WIDTH = 0.52    # average glyph width, in ems
LINE_HEIGHT = 1.2    # line pitch, in ems
PARA_GAP = 0.25      # space between paragraphs, in ems
INSET = 14.4         # left+right (and top+bottom) text inset, in points
BULLET_INDENT = 1.0  # hanging indent of a bullet, in ems, per level


def width_of(text):
    """Number of advancing glyphs: vowel points and cantillation take no room."""
    return sum(1 for c in text if not unicodedata.combining(c))


def lines_needed(text, per_line):
    lines = 0
    for hard_line in text.split("\n"):
        used = 0
        lines += 1
        for word in hard_line.split():
            w = width_of(word)
            if used and used + 1 + w > per_line:
                lines += 1
                used = w
            else:
                used += w + (1 if used else 0)
    return lines


def fits(shape, size):
    avail_w = Emu(shape.width).pt - INSET
    avail_h = Emu(shape.height).pt - INSET
    height = 0.0
    for para in shape.text_frame.paragraphs:
        if not para.text.strip():
            continue
        indent = BULLET_INDENT * size * (para.level + 1)
        per_line = max(1, int((avail_w - indent) / (CHAR_WIDTH * size)))
        height += lines_needed(para.text, per_line) * LINE_HEIGHT * size
        height += PARA_GAP * size
    return height <= avail_h


def resize(path, size):
    prs = Presentation(path)
    ladder = [s for s in LADDER if s <= size]
    if not ladder or ladder[0] != size:
        ladder.insert(0, size)
    report = []
    for number, slide in enumerate(prs.slides, 1):
        # A picture or table is laid over the body placeholder by md2pptx.py;
        # big text would run underneath it, so leave such a slide alone.
        if any(sh.shape_type in (MSO_SHAPE_TYPE.PICTURE, MSO_SHAPE_TYPE.TABLE)
               for sh in slide.shapes):
            report.append(f"slide {number}: left as is (picture/table)")
            continue
        for shape in slide.placeholders:
            if shape.placeholder_format.idx != 1 or not shape.has_text_frame:
                continue
            if not shape.text_frame.text.strip():
                continue
            chosen = next((s for s in ladder if fits(shape, s)), ladder[-1])
            shape.text_frame.word_wrap = True
            shape.text_frame.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE
            for para in shape.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size = Pt(chosen)
            if chosen != size:
                report.append(f"slide {number}: {chosen}pt")
    prs.save(path)
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-s", "--size", type=int, default=60,
                    help="body font size in points (default: 60)")
    ap.add_argument("decks", nargs="+")
    args = ap.parse_args()
    for deck in args.decks:
        stepped = resize(deck, args.size)
        note = "; except " + ", ".join(stepped) if stepped else ""
        print(f"    body font {args.size}pt{note}")


if __name__ == "__main__":
    main()
