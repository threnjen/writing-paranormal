---
name: scrivener-conversion
description: "Convert writing-project documents (.docx, .odt, .rtf, .txt) into Markdown 1:1, verify each conversion word-for-word, and delete the verified originals. Handles Scrivener .scriv packages, whose manuscript lives in numbered .rtf files. Use when: converting a writing folder to Markdown, migrating a Scrivener project, or asked to turn documents into .md."
---

# Scrivener and Document Conversion

Convert every text-format file in a writing folder to Markdown, prove each
conversion preserved the content exactly, then delete the verified original.

This is a **conversion, not an edit**. Never summarize, reorder, retitle, fix
spelling, or "clean up" prose. The author's words go through unchanged.

## TL;DR

1. Find the text-format files. Decide how to treat any `.scriv` package.
2. `scripts/convert.py SOURCE DEST.md` for each file.
3. `scripts/verify.py SOURCE DEST.md` — exit 0 means word-for-word identical.
4. Delete the source **only** when step 3 passed, and only if the deletion rule
   below allows it. The one exception is a template placeholder, deleted at
   step 2 with nothing written.
5. Report what converted, what did not, and why.

## Step 1: Find the files

```bash
find . -not -path './.git/*' -not -path './.obsidian/*' \
  \( -iname '*.txt' -o -iname '*.rtf' -o -iname '*.docx' -o -iname '*.odt' \) -print
```

The pattern list is the allowlist, so `.md` files are never picked up. Do not
widen it to "every text file" — a folder converted once is full of Markdown, and
re-reading it wastes a pass at best and overwrites finished work at worst.
`convert.py` refuses a `.md` source outright, without opening it, and refuses a
run whose source and destination are the same path.

Re-running on a folder already converted is safe: the surviving sources are the
ones that failed the gate last time. Skip any source whose `.md` already exists
unless the user asked for a re-convert.

Old `.doc` is not supported by the script. Convert it with
`textutil -convert docx` first, or report it as skipped.

### Scrivener packages need a decision

A `.scriv` folder is an application package, not a document folder. Its layout:

| Path | What it is |
|---|---|
| `Files/Docs/*.rtf` | The manuscript. Numbered, not named. This is the content. |
| `Files/Docs/*_notes.rtf`, `*_synopsis.txt` | Per-document notes and synopses. Content. |
| `Files/ProjectNotes/*.rtf` | Project-level notes. Content. |
| `Snapshots/*.snapshots/*.rtf` | Old versions of a document. Usually skip. |
| `*.scrivx` | Binder XML mapping numbers to chapter titles. |
| `Settings/recents.txt`, `Files/version.txt` | Housekeeping. Always skip. |

Ask the user before converting a package. The three sensible answers are: skip
the package entirely, convert the manuscript into a **sibling folder outside the
package**, or convert in place. Writing `.md` files inside a `.scriv` package
can confuse Scrivener, so the sibling folder is the safe default.

## Step 2: Convert

```bash
python3 scripts/convert.py "path/to/source.docx" "path/to/source.md"
```

The script is stdlib-only Python plus macOS `textutil` for RTF. It maps Word and
ODT heading styles to `#`, bold to `**`, italics to `*`, list paragraphs to `-`,
and tables to pipe rows. It escapes Markdown syntax characters in the source, so
a scene break the author typed as `*****` stays `*****` on the page.

Three failure modes exit non-zero and convert nothing:

- **0-byte file.** Report it as empty. There is nothing to convert.
- **No extractable text.** An RTF holding only formatting produces no Markdown.
  Do not leave an empty `.md` behind.
- **Template placeholder.** The message starts with `PLACEHOLDER:`. See below —
  this is the one case where the source is deleted without being converted.

### Template placeholders: delete, do not convert

Scrivener drops boilerplate into documents the author never filled in, most
often:

> Feel free to delete this document if you don't need it.

A document whose **entire** content is that line carries nothing. Delete the
source and write no `.md`. `convert.py` detects this and exits with a
`PLACEHOLDER:` message, so the driver can act on it:

```bash
out=$(python3 scripts/convert.py "$src" "$md" 2>&1)
case "$out" in
  PLACEHOLDER:*) rm -- "$src"; echo "PLACEHOLDER deleted: $src" ;;
  "")            echo "converted: $md" ;;
  *)             echo "SKIPPED: $out" ;;
esac
```

The match requires the placeholder to be the whole document, after stripping
Markdown and normalizing apostrophes and whitespace. A real note that quotes the
line in passing converts normally. Add new boilerplate strings to `PLACEHOLDERS`
in `scripts/convert.py` as you meet them.

These deletions bypass the verify gate by design, since there is no `.md` to
verify against. Always report them in a separate line item — the user should see
which files vanished with no Markdown to show for them.

### Name collisions

Two sources can share a base name — commonly a `.docx` and an `.odt` of the same
draft. **Never let one overwrite the other.** Diff them first: they are often
different drafts, not duplicates. Suffix each output with its source extension,
`notes (docx).md` and `notes (odt).md`, and say so in the report.

## Step 3: Verify before deleting anything

```bash
python3 scripts/verify.py "path/to/source.docx" "path/to/source.md"
```

The verifier reverses everything `convert.py` added — heading and list markers,
emphasis, backslash escapes — then compares the whitespace-normalized word
stream against text extracted independently by `textutil`. Exit 0 means the two
are identical word for word, and prints the first differing word when they are
not. It normalizes the bullet glyphs `textutil` emits for list items, since the
converter writes those as `- `.

This is the gate. A conversion that has not passed the verifier is not a
conversion, and its source is not eligible for deletion.

## Step 4: Delete the verified originals

Re-verify inside the delete loop so the check and the deletion cannot drift:

```bash
while IFS=$'\t' read -r src md; do
  if python3 scripts/verify.py "$src" "$md" >/dev/null 2>&1; then
    rm -- "$src"
  else
    echo "KEPT (unverified): $src"
  fi
done < pairs.tsv
```

### What not to delete

**Do not delete files that live inside a `.scriv` package.** Those RTFs are the
manuscript as far as Scrivener is concerned. Removing them leaves a project that
opens with every document blank, even though the Markdown is perfect. The
package is a working application, not a pile of loose documents.

Delete a source inside a package only when the user has confirmed, in that
conversation, that they are abandoning the Scrivener project. Converting a
project is not the same decision as retiring it — ask.

Also never delete:

- Anything the verifier did not pass, including empty and text-free sources.
- Anything tracked by git and uncommitted, without saying so first. Deleted
  untracked files are not recoverable.

## Step 5: Report

Give the user a table of source to new file. Then list separately, with reasons:

- Files skipped, and why (empty, no text, unsupported format, housekeeping).
- Template placeholders deleted without conversion.
- Name collisions and how they were resolved.
- Sources deleted, and sources kept.
- Fidelity limits. RTF goes through `textutil -convert txt`, which drops bold
  and italic runs — the words survive, the emphasis does not. Say this when the
  job included RTF, because a manuscript that uses italics for emphasis loses
  them.
