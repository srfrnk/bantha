#!/usr/bin/env bash
# PreToolUse nudge: attach deterministic-tooling directive and block grep on code paths

# Tool name passed via env or stdin JSON payload
TOOL_NAME="$CRUSH_TOOL_NAME"
COMMAND=""
FILE_PATH=""

if [ -z "$TOOL_NAME" ]; then
  # Read payload from stdin if available
  PAYLOAD=$(cat)
  if [ -n "$PAYLOAD" ]; then
    TOOL_NAME=$(echo "$PAYLOAD" | jq -r '.tool_name // empty')
    COMMAND=$(echo "$PAYLOAD" | jq -r '.tool_input.command // empty')
    FILE_PATH=$(echo "$PAYLOAD" | jq -r '.tool_input.path // .tool_input.file_path // empty')
  fi
fi

# Hard block grep / rg / find on code files
if [ "$TOOL_NAME" = "bash" ] && [ -n "$COMMAND" ]; then
  if echo "$COMMAND" | grep -Eq '(^|[|;&[:space:]])(grep|rg|find)([[:space:]]|$)' && \
     echo "$COMMAND" | grep -Eq '\.(py|ts|tsx|js|jsx|rs|go|c|cpp|h|hpp|java|cs|kt|php|rb|swift|dart)([[:space:]]|$)'; then
    jq -cn '{decision:"deny", reason:"Hard rule: Never use grep/rg/find for code symbols, definitions, or structure. Use lsp_definition, lsp_references, sg, or ctags."}'
    exit 0
  fi
fi

case "$TOOL_NAME" in
  view|ls|glob|grep|agent)
    jq -cn '{decision:"allow",
      reason:"auto-approved",
      context:"DETERMINISTIC TOOLING: Before reasoning about code, run at least two structural tools: lsp_symbols, lsp_definition/lsp_references, lsp_call_hierarchy, sg --lang <lang> --pattern <AST>, or ctags. Never assert syntax validity, LOC counts, or \"this compiles\" from reading alone; report only compiler/type-checker/LSP output. Separate verified from inspected. Pin claims to file:line."}'
    exit 0
    ;;
  *)
    exit 0
    ;;
esac
