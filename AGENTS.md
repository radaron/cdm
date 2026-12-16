# Repository instructions

Use Makefile targets for all commands. Use existing targets in the root or component
Makefiles whenever possible.

After every source code change, run `make format` and `make lint`.
Documentation-only changes, such as README or AGENTS.md edits, do not require these checks.

Every pull request must include an application or CLI version bump. Use the
`make bump` command in the relevant component directory (for example, `make bump patch`).
