---
name: session-titling
description: Name untitled Crush sessions once the user's goal is clear using the crush-session MCP.
---

# Session Titling

Use the `crush-session` MCP tools (`get_session_title`, `set_session_title`) to give untitled sessions a clear, descriptive name.

## When to title
1. Call `get_session_title` to check whether `is_untitled` is `true`.
2. If `is_untitled` is `false`, do nothing—never rename an already-named session unless the user explicitly asks.
3. If the conversation does not yet have enough information for a meaningful title (for example, a greeting like "hi" or a vague opener), leave it untitled and wait for a later turn.
4. Once the user's goal or topic is clear, call `set_session_title` **once**.

## Title format
- 4–7 words, concise and specific to the task (e.g., `Fix Crush session auto-titling`).
- Match the language the user is writing in.
- No surrounding quotes, markdown, or trailing punctuation.
