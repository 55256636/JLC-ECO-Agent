# Repository workflow

The canonical development checkout on this machine is `D:\JLC-ECO-Agent`.
Run future edits, tests, commits, and pushes there. The earlier
`outputs/eco-agent` checkout is a synchronization mirror.

The shared remote is `https://github.com/55256636/JLC-ECO-Agent.git`, branch `main`.
The user explicitly requires each future feature commit to be pushed to GitHub.
After a successful push, fast-forward the clean mirror with `git pull --ff-only`
and verify both checkouts and `origin/main` have the same commit and tree.
If either checkout has user edits or diverging commits, preserve them and inspect
the differences before merging. Report a failed push or synchronization explicitly.

Keep the implementation history rooted at `ca77a5a` and the initialization history
rooted at `2ca495b`. Preserve raw EDA evidence. Test fixtures cover software
contracts only. Report hardware verification only when actual EDA runs support it.
