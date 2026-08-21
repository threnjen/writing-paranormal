#!/usr/bin/env python3
"""Prove a Markdown conversion is content-identical to its source.

Reverses everything convert.py added -- structural markers, emphasis, and
backslash escapes -- then compares the whitespace-normalized word stream
against text extracted independently from the source by `textutil`.
Exit 0 means identical and the source is safe to delete.

Usage: verify.py SOURCE DEST.md
"""
import os
import re
import subprocess
import sys


# Glyphs textutil emits for list bullets; convert.py renders these as "- ".
BULLETS = {'\u2022', '\uf0b7', '\u25e6', '\u25aa', '\u2043'}


def source_words(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == '.txt':
        with open(path, encoding='utf-8', errors='replace') as handle:
            text = handle.read()
    else:
        text = subprocess.run(
            ['textutil', '-convert', 'txt', '-stdout', path],
            capture_output=True, text=True, check=True,
        ).stdout
    return [w for w in text.split() if w not in BULLETS]


def md_words(path):
    with open(path, encoding='utf-8') as handle:
        text = handle.read()
    # Structural markers the converter added at line starts.
    text = re.sub(r'(?m)^#{1,6} ', '', text)
    text = re.sub(r'(?m)^- ', '', text)
    text = re.sub(r'(?m)^\| | \| | \|$', ' ', text)
    # Emphasis markers are unescaped asterisks; literal ones are backslashed.
    text = re.sub(r'(?<!\\)\*', '', text)
    # Now drop the escapes, restoring the author's literal characters.
    text = re.sub(r'\\(.)', r'\1', text)
    return text.split()


def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    src, md = sys.argv[1], sys.argv[2]
    if not os.path.exists(md):
        print('MISSING  no markdown for %s' % src)
        return 1
    want, got = source_words(src), md_words(md)
    if want == got:
        print('OK       %5d words  %s' % (len(want), md))
        return 0
    print('MISMATCH source=%d md=%d  %s' % (len(want), len(got), md))
    for i, (a, b) in enumerate(zip(want, got)):
        if a != b:
            print('  first difference at word %d: source=%r md=%r' % (i, a, b))
            break
    else:
        extra = want[len(got):] or got[len(want):]
        print('  trailing words only on one side: %r' % (extra[:10],))
    return 1


if __name__ == '__main__':
    sys.exit(main())
