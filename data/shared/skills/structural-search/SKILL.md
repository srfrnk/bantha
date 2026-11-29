---
name: structural-search
description: "Perform precise, AST-aware structural code work with ast-grep (sg), ctags, or LSP instead of text regex. Use whenever reading, reviewing, assessing, comparing, explaining, OR searching code that is not yet structured-indexed - not only when searching: establish the symbol/AST map before any prose analysis or code-quality report."
version: 1.0.0
user-invocable: true
platforms: [linux, macos, windows]
tags: [ast-grep, search, ctags, symbols, code-reading]
category: software-development
---

# Structural Code Search Workflow

Use AST-aware tools (`ast-grep` / `sg`) and symbol indices (`ctags`) for precise code navigation. Unlike text regex (`grep`/`rg`), structural search respects syntax boundaries, parses language ASTs, ignores comments/strings when matching code patterns, and matches semantic nodes across newlines.

## When to Use

1. **Syntax pattern matching**: Looking for specific AST constructs (e.g. `function $NAME($$$ARGS) { $$$ }`, `class $CLASS extends $BASE`, `try { $$$ } catch ($ERR)`).
2. **Finding call sites with specific arguments**: (e.g. `fetchUrl($URL, 3000, $$$REST)`).
3. **Symbol navigation without LSP running**: When an LSP is unavailable or across multiple unindexed files, generate or query `ctags` for symbol maps.
4. **Never use plain grep when**:
   - Matching patterns spanning multiple lines.
   - Matching code without picking up comments or string literals.
   - Matching identifiers in specific structural positions (e.g. return types, parameters).

## Exact Commands

### 1. Pattern Search with ast-grep (`sg`)
Run `ast-grep` via bash with pattern variables:
- `$NAME`: matches any single AST node (identifier, expression, type).
- `$$$ARGS`: matches zero or more AST nodes (arguments, statements, parameters).

```bash
# Search for function/method calls
ast-grep --pattern 'fetchUrl($URL, $$$ARGS)' --lang typescript

# Search for class definitions extending a base class
ast-grep --pattern 'class $NAME extends $BASE { $$$BODY }' --lang typescript

# Search across a specific directory or file
ast-grep --pattern 'import { $$$IMPORTS } from "$SOURCE"' bantha/src/ --lang typescript

# Search for try-catch blocks with empty catch
ast-grep --pattern 'try { $$$A } catch ($ERR) {}' --lang javascript
```

### 2. Fast Symbol Maps with ctags
When searching across projects for definitions or generating symbol overviews:

```bash
# Generate/update tags file for the workspace across all languages
ctags -R -f .tags .

# Find definition of a symbol
ctags -x --_xformat="%(tag)s | %(kind)s | %(line)s | %(path)s | %(cmd)s" .tags | grep "^SymbolName"
```

### 3. Structured Data and Document Queries (jq, pandoc, pdftotext)
For structured data (JSON/XML) or specification/documentation files (PDF/MD/HTML):
- **JSON**: Use `jq` instead of regex (e.g. `jq '.dependencies' package.json`, `jq '.lsp' crush.json`).
- **PDF Documents**: Extract text deterministically using `pdftotext spec.pdf - | head -n 50`.
- **Markdown / Formats**: Convert or extract structure with `pandoc` (e.g. `pandoc doc.md -t plain`, `pandoc doc.html -t markdown`).

## Integration with LSP
- If LSP is active on the file, prioritize `lsp_definition`, `lsp_references`, and `lsp_symbols`.
- When searching patterns across the whole project or filtering by code structure, use `ast-grep`.
