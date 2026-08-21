#!/usr/bin/env python3
"""Convert one .docx, .odt, .rtf, or .txt file to Markdown.

Stdlib only, plus macOS `textutil` for RTF. Content is preserved 1:1 --
nothing is summarized, reordered, or reworded. Markdown syntax characters
in the source are escaped so they render as the literal text the author typed.

Usage: convert.py SOURCE DEST.md
"""
import os
import re
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
T = '{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
STY = '{urn:oasis:names:tc:opendocument:xmlns:style:1.0}'
FO = '{urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0}'
OFFICE = '{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'


def esc(text):
    """Escape Markdown syntax characters so they survive as literal text."""
    return re.sub(r'([\\`*_\[\]<>#])', r'\\\1', text)


def emphasize(text, bold, italic):
    """Wrap text in ** / * without swallowing its surrounding whitespace."""
    core = text.strip()
    if not core:
        return text
    lead = text[:len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    if bold:
        core = '**' + core + '**'
    if italic:
        core = '*' + core + '*'
    return lead + core + trail


def blocks(lines):
    """Join lines into Markdown: blank line between paragraphs, list items tight."""
    kept = [l.rstrip() for l in lines if l.strip()]
    out = []
    for line in kept:
        if out and line.startswith('- ') and out[-1].startswith('- '):
            out.append(line)
        elif out:
            out.append('')
            out.append(line)
        else:
            out.append(line)
    return '\n'.join(out).rstrip() + '\n'


# --- docx -------------------------------------------------------------------

def docx_run_format(run):
    rpr = run.find(W + 'rPr')
    bold = italic = False
    if rpr is not None:
        b = rpr.find(W + 'b')
        if b is not None and b.get(W + 'val') not in ('0', 'false'):
            bold = True
        i = rpr.find(W + 'i')
        if i is not None and i.get(W + 'val') not in ('0', 'false'):
            italic = True
    return bold, italic


def docx_paragraph(p):
    pieces = []
    for run in p.findall(W + 'r'):
        bold, italic = docx_run_format(run)
        seg = ''
        for node in run:
            if node.tag == W + 't':
                seg += node.text or ''
            elif node.tag == W + 'br':
                seg += '\n'
            elif node.tag == W + 'tab':
                seg += '\t'
        if seg:
            pieces.append(emphasize(esc(seg), bold, italic))
    text = ''.join(pieces)
    if not text.strip():
        return ''

    ppr = p.find(W + 'pPr')
    style = ''
    if ppr is not None:
        node = ppr.find(W + 'pStyle')
        if node is not None:
            style = node.get(W + 'val') or ''
    heading = re.match(r'(?i)heading([1-9])', style)
    if heading:
        return '#' * min(int(heading.group(1)), 6) + ' ' + text.strip()
    if ppr is not None and ppr.find(W + 'numPr') is not None:
        return '- ' + text.strip()
    return text


def conv_docx(path):
    archive = zipfile.ZipFile(path)
    body = ET.fromstring(archive.read('word/document.xml')).find(W + 'body')
    lines = []
    for el in body:
        if el.tag == W + 'p':
            lines.append(docx_paragraph(el))
        elif el.tag == W + 'tbl':
            for row in el.findall(W + 'tr'):
                cells = []
                for cell in row.findall(W + 'tc'):
                    parts = [docx_paragraph(p) for p in cell.findall(W + 'p')]
                    cells.append(' '.join(x for x in parts if x).strip())
                lines.append('| ' + ' | '.join(cells) + ' |')
    return blocks(lines)


# --- odt --------------------------------------------------------------------

def odt_styles(root):
    """Map automatic style names to (bold, italic)."""
    styles = {}
    for style in root.iter(STY + 'style'):
        name = style.get(STY + 'name')
        props = style.find(STY + 'text-properties')
        if name and props is not None:
            bold = props.get(FO + 'font-weight') in ('bold', '600', '700', '800', '900')
            italic = props.get(FO + 'font-style') == 'italic'
            if bold or italic:
                styles[name] = (bold, italic)
    return styles


def odt_text(el, styles, inherited=(False, False)):
    parts = [esc(el.text or '')]
    for child in el:
        if child.tag == T + 's':
            parts.append(' ' * int(child.get(T + 'c', '1')))
        elif child.tag == T + 'tab':
            parts.append('\t')
        elif child.tag == T + 'line-break':
            parts.append('\n')
        elif child.tag == T + 'span':
            bold, italic = styles.get(child.get(T + 'style-name'), (False, False))
            inner = odt_text(child, styles, (inherited[0] or bold, inherited[1] or italic))
            # Only mark emphasis this span introduces, not what it inherited.
            parts.append(emphasize(inner, bold and not inherited[0], italic and not inherited[1]))
        else:
            parts.append(odt_text(child, styles, inherited))
        parts.append(esc(child.tail or ''))
    return ''.join(parts)


def conv_odt(path):
    archive = zipfile.ZipFile(path)
    root = ET.fromstring(archive.read('content.xml'))
    styles = odt_styles(root)
    try:
        styles.update(odt_styles(ET.fromstring(archive.read('styles.xml'))))
    except KeyError:
        pass

    lines = []

    def walk(node):
        for child in node:
            if child.tag == T + 'h':
                level = int(child.get(T + 'outline-level', '1'))
                text = odt_text(child, styles).strip()
                lines.append('#' * min(level, 6) + ' ' + text if text else '')
            elif child.tag == T + 'p':
                lines.append(odt_text(child, styles).strip())
            elif child.tag == T + 'list':
                for item in child.findall(T + 'list-item'):
                    text = ' '.join(odt_text(p, styles).strip() for p in item)
                    lines.append('- ' + text)
            else:
                walk(child)

    walk(root.find(OFFICE + 'body'))
    return blocks(lines)


# --- rtf and txt ------------------------------------------------------------

def conv_rtf(path):
    """RTF via macOS textutil. Plain text only -- bold and italic runs are lost."""
    result = subprocess.run(
        ['textutil', '-convert', 'txt', '-stdout', path],
        capture_output=True, text=True, check=True,
    )
    return conv_lines(result.stdout)


def conv_txt(path):
    with open(path, encoding='utf-8', errors='replace') as handle:
        return conv_lines(handle.read())


def conv_lines(text):
    normalized = text.replace('\r\n', '\n').replace('\r', '\n')
    return blocks([esc(line.strip()) for line in normalized.split('\n')])


CONVERTERS = {'.docx': conv_docx, '.odt': conv_odt, '.rtf': conv_rtf, '.txt': conv_txt}

# Boilerplate a template inserts into documents the author never filled in.
# Matched only when it is the document's entire content, so a real note that
# happens to quote the line is never mistaken for an empty placeholder.
PLACEHOLDERS = {
    'feel free to delete this document if you dont need it.',
}


def is_placeholder(markdown):
    text = re.sub(r'[*#\\`_\[\]]', '', markdown)
    text = text.replace('\u2019', "'").replace("'", '')
    text = ' '.join(text.split()).lower()
    return text in PLACEHOLDERS


# Already Markdown. Never read, convert, overwrite, or delete these.
ALREADY_MARKDOWN = {'.md', '.markdown', '.mdown', '.mkd'}


def convert(src, dest):
    ext = os.path.splitext(src)[1].lower()
    if ext in ALREADY_MARKDOWN:
        raise SystemExit('ALREADY MARKDOWN: nothing to do, leaving untouched: ' + src)
    if ext not in CONVERTERS:
        raise SystemExit('unsupported extension: ' + ext)
    if os.path.realpath(src) == os.path.realpath(dest):
        raise SystemExit('source and destination are the same file: ' + src)
    if os.path.getsize(src) == 0:
        raise SystemExit('source is empty (0 bytes): ' + src)
    markdown = CONVERTERS[ext](src)
    if not markdown.strip():
        raise SystemExit('source has no extractable text: ' + src)
    if is_placeholder(markdown):
        raise SystemExit('PLACEHOLDER: unfilled template boilerplate, delete without converting: ' + src)
    os.makedirs(os.path.dirname(dest) or '.', exist_ok=True)
    with open(dest, 'w') as handle:
        handle.write(markdown)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    convert(sys.argv[1], sys.argv[2])
