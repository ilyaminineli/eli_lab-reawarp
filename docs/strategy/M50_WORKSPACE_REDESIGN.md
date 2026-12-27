# M50 — Reawarp Workspace Redesign

**Status:** M50-A1 navigation decluttering in implementation.
**Platform:** retain PySide6 and the existing shared MainWindow/project/session architecture.

## Intent

Reduce visual crowding and obsolete explanatory copy while preserving the depth of Reawarp's specialist workspaces. The interface should expose the current task and its relevant controls, not every capability at once.

## Design direction

- Keep the current grouped workspace navigation and shared project context.
- Add a compact workspace search field that filters existing navigation entries without changing their indices or page instances.
- Keep group labels and workspace names concise; descriptions remain available as tooltips, not persistent screen copy.
- Keep the active workspace title and project state visible.
- Use the existing monochrome theme and typography; no new UI toolkit or design-system dependency.
- Remove redundant introductory prose from dense specialist pages when it repeats the workspace title or the same workflow contract.

## M50-A1 scope

Add case-insensitive, whitespace-trimmed filtering to `WorkspaceNavigator`; hide unmatched pages and empty groups; expand groups containing matches; restore all entries when the query is cleared. Integrate a clearable search input into the existing sidebar without replacing the navigator or page stack. Shorten the redundant HIRO page introduction to a single task-oriented sentence.

## Non-goals

- No wholesale rewrite of MainWindow.
- No migration from PySide6 to VibeGUI.
- No removal of advanced controls, provenance, evidence, or specialist workspaces.
- No change to project, Score, audio, worker or rendering ownership.
- No broad acceptance/debugging campaign before the planned milestone implementation phase is complete.

## Approaches

1. Replace the UI toolkit — rejected because it would duplicate or destabilize existing page and signal integration.
2. Rewrite MainWindow and all pages at once — rejected because it couples unrelated behavior and makes incremental integration difficult.
3. Progressive decluttering inside the current workspace shell — selected because it improves navigation immediately while retaining the current architecture.


## M50-A2 — progressive disclosure for material management

The Library keeps search, results, selected-material evidence and audition in the primary view. Corpus indexing, external/generic acquisition, IRO browsing and collection management move behind one compact, initially collapsed “MATERIAL MANAGEMENT” disclosure. All existing controls remain instantiated and retain their signal connections; the change is visibility and hierarchy only.
