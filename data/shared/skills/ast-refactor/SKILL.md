---
name: ast-refactor
description: "Perform safe, syntax-aware refactoring and codemods across codebases using ast-grep rewriting, lsp_rename, or lsp_replace_symbol instead of plain text string replacement. Use whenever renaming symbols, updating API calls, migrating signatures, or transforming AST patterns."
version: 1.0.0
user-invocable: true
platforms: [linux, macos, windows]
tags: [ast-grep, refactor, codemod, lsp_rename, lsp_replace_symbol]
category: software-development
---

# AST-Aware Refactoring Workflow

Never use brute-force line replacement or plain regex for renaming semantic code constructs. LLMs make subtle syntax errors when re-emitting entire files or using fuzzy text replacements. Use deterministic transformation tools: `lsp_rename`, `lsp_replace_symbol`, and `ast-grep --rewrite`.

## When to Use

1. **Symbol Renaming**: Renaming functions, variables, parameters, interfaces, or classes across files.
   $\to$ Use `lsp_rename` or `lsp_replace_symbol`.
2. **API Migration / Pattern Replacement**: Updating call signatures, replacing deprecated functions, or altering syntax across many files.
   $\to$ Use `ast-grep --rewrite`.
3. **Never use plain `edit` / `write` when**:
   - The symbol appears in comments, strings, or unrelated types that shouldn't change.
   - The transformation can be expressed as an AST pattern rewrite.

## Exact Commands

### 1. LSP Renaming (Preferred for semantic symbols)
When an LSP server is active for the language:

```text
# Use crush's built-in LSP tools
lsp_rename(path="/absolute/path/file.ts", line=42, character=10, new_name="newMethodName")
lsp_replace_symbol(path="/absolute/path/file.ts", symbol="oldMethodName", replacement="newMethodName")
```

### 2. AST Pattern Rewriting with ast-grep
For structured rewrites across files:

```bash
# Preview changes first (dry run)
ast-grep --pattern 'oldFunction($ARG1, $ARG2)' --rewrite 'newFunction($ARG2, $ARG1)' --lang typescript

# Apply changes in-place across target files
ast-grep --pattern 'oldFunction($ARG1, $ARG2)' --rewrite 'newFunction($ARG2, $ARG1)' --lang typescript --update-all

# Transform class method or object property patterns
ast-grep --pattern 'object.$OLD_METHOD($$$ARGS)' --rewrite 'object.$NEW_METHOD($$$ARGS)' --lang typescript --update-all
```

### 3. Immediate Verification
After any AST refactor:
1. Run `git diff` to inspect the exact AST diff.
2. Check `lsp_diagnostics` or the repo's type checker (`tsc --noEmit`, etc.) to confirm zero introduced compiler errors.
