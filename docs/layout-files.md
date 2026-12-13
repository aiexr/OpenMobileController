# Layout files

Draft format, not an import contract yet. Use the [four-pad example](examples/four-pad-drum.oclayout.json) to see the proposed shape. Layout files are UTF-8 JSON with the extension `.oclayout.json`.

| Field | Meaning |
| --- | --- |
| `schemaVersion` | Integer identifying the file format. Start at `1`; reject versions the importer cannot read. |
| `name` | Display name for the layout. |
| `orientation` | `landscape` or `portrait`. |
| `outputMode` | `keyboard` in this draft. Mouse and gamepad still need their own binding definitions. |
| `controls` | List of controls with unique IDs, labels, bounds, and bindings. |

Bounds are fractions of the playable canvas. The top left is `(0, 0)`; the bottom right is `(1, 1)`. A control’s entire rectangle must fit on that canvas. Button bindings use physical key identifiers such as `KeyF` or `Space`, which the companion translates for the host OS.

Layouts are data only. Do not include scripts, macros, pairing codes, executable assets, or remote URLs. Show imported bindings in a preview and require the player to activate the layout. Importing or updating a shared layout must not overwrite a local copy silently.
