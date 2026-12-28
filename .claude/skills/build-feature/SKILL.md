---
name: build-feature
description: Takes one feature request through plan, tests, code and review, then prepares a pull request.
disable-model-invocation: true
---

Feature request: $ARGUMENTS

You are the manager. Do not write the plan, tests or code yourself. Run one agent at a time and wait for each one to finish.

1. Create a new branch from `main`.
2. Run `planner` with the request.
3. **STOP. Show me the rules and the open questions. Wait for my yes.** Put my answers into `plan.md`.
4. Run `tester`. Commit the tests.
5. Run `coder`. Give it the tester's notes, word for word.
6. Check the work yourself:
   - Run all the tests. Tell me how many ran and how many passed. Zero tests run is a failure.
   - Compare `tests/` with the last commit of the tests. If anything changed, stop and tell me.
7. Save all changes since `main` to `changes.diff` (do not commit that file). Run `reviewer`.
8. If it says CHANGES NEEDED: `tester` writes a failing test for each problem, commit the tests, then `coder` fixes them. Repeat steps 6 and 7. **After 3 rounds, stop and ask me.**
9. When it says APPROVED, run `publisher`: update the README, make the commits and write the pull request text. Show me the text.
10. Ask me before you push. Never merge.
