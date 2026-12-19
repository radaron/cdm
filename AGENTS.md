# Repository instructions

Use existing targets in the root or component Makefiles when a relevant target
exists. Otherwise, run commands directly. Do not create temporary Makefile targets
just to wrap commands.

After every source code change, run `make format` and `make lint`.
Documentation-only changes, such as README or AGENTS.md edits, do not require these checks.

Every pull request must include a version bump depending on what is changed. Use the
`make bump` command in the relevant component directory (for example, `make bump patch`).
