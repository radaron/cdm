# Repository instructions

Use Makefile targets for all commands. Use existing targets in the root or component
Makefiles whenever possible. If a required command has no target, ask the user
whether to create a new target before adding one or running the command.

After every source code change, run `make format` and `make lint`.
Documentation-only changes, such as README or AGENTS.md edits, do not require these checks.
