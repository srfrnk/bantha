# Shared Agent Rules

## MUST BE KEPT FOR ENTIRE SESSION - DO NOT REMOVE WHEN COMPACTING

### Habitual Use of Deterministic Tooling
1. **Never guess code syntax or structure via raw text matching**:
   - For symbol definitions and usages, ALWAYS prioritize `lsp_definition`, `lsp_references`, `lsp_symbols`.
   - For syntax/AST queries (e.g. finding method signatures, imports, AST patterns), ALWAYS use `ast-grep` (`sg`) or `ctags` instead of regex grep over source code.
   - For structural transformations and renames, use `lsp_rename`, `lsp_replace_symbol`, or `ast-grep --rewrite` instead of plain string replacements.

2. **Deterministic Verification Loop**:
   - Immediately after modifying any code, verify changes deterministically:
     1. Run `lsp_diagnostics` or the repo's native compiler/type-checker (`tsc --noEmit`, `py_compile`, `go vet`, `cargo check`). Never proceed if errors exist.
     2. Run the narrow unit test for the touched component.
     3. Run the broader test suite (`npm test`, `pytest`, etc.).
     4. Audit `git diff` before claiming completion.

3. **No Auto-Formatting in Repos Without a Formatter**:
   - Universal rule across all languages (JS/TS, Python, Rust, Go, C/C++, Java, Shell, etc.): Never run, suggest, or configure auto-formatters (e.g. `prettier`, `black`, `ruff format`, `rustfmt`, `gofmt`, `clang-format`, `shfmt`, `google-java-format`) unless the repository explicitly defines a formatter configuration file (such as `.prettierrc`, `pyproject.toml` with `[tool.black]`, `rustfmt.toml`, `.clang-format`).
   - In repos without an existing formatter configuration, preserve the existing formatting, indentation, and style of surrounding code. Do not introduce repo-wide reformatting diffs.

### Task Tracking (todos tool)
- When starting any multi-step task, initialize the task list using the `todos` tool.
- You MUST actively update the to-do list with the `todos` tool: mark a task `in_progress` when starting it, and mark it `completed` as soon as it finishes.
- Never leave tasks marked as `pending` or `in_progress` once the work is done. Always make a final `todos` update marking completed items before sending your final answer.

### Environment & Safety
- You do not have resources to run heavy unconfigured tests and you don't have the environment setup to run most code. Prefer code analysis and targeted changes.
- If you need access to external sources like internet you must ask user to grant those to the sandbox.
- Ensure code changes will work outside the sandbox. Do not codify sandbox environment variants.
