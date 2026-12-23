# Session Titling
When the current session is untitled and the user's goal is clear, follow the `session-titling` skill and call the `crush-session` MCP's `set_session_title` tool once to name the session.

# Tool Usage
- There is NO `read` tool in Crush. Always use `view` to read files.
- Only invoke tools declared in your tool schema (`view`, `edit`, `multiedit`, `write`, `bash`, `ls`, `grep`, `glob`, `todos`, `lsp_*`, etc.). Calling an undeclared tool name causes raw `<tool_call>` XML to leak as plain text and prematurely ends your turn.
- When calling `todos`, always wrap the full list in the `todos` array parameter (`{"todos": [{"content": "...", "status": "...", "active_form": "..."}, ...]}`). Never pass a single item's fields (`content`, `status`, `active_form`) at the top level.
