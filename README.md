# writing-paranormal

An Obsidian vault laid out for the Creative Toolkit developmental editor.

## Layout

```text
canon/                          source of truth            READ ONLY to agents
  world/                        rules shared by every book
  <book>/characters|plot|themes|world/
drafts/                         manuscript                 READ ONLY to agents
  <book>/                       current prose
  <book>/_versions/             superseded revisions
scene-summaries/                macro rollups              written on request
_editor-notes/                  agent-authored             written freely
  session-logs/
  user-patterns.md
```

## Books

| Book | Canon | Drafts |
|---|---|---|
| An Uninvited Guest | `canon/an-uninvited-guest/` | `drafts/an-uninvited-guest/` |
| Kiss of the Colonial | `canon/kiss-of-the-colonial/` | `drafts/kiss-of-the-colonial/` |
| Ghost in the Machine | `canon/ghost-in-the-machine/` | `drafts/ghost-in-the-machine/` |
| Best Friend Possession | `canon/best-friend-possession/` | not started |

Numbered filenames under `an-uninvited-guest` keep the original Scrivener
document order. `drafts/an-uninvited-guest/_scrivener-template/` holds Scrivener
boilerplate, not manuscript.

Start an editor session from inside this directory. Detection walks up for
`.obsidian/`.
