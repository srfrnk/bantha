---
name: session-titling
description: Name untitled Crush sessions once the user's goal is clear using the crush-session MCP.
---

# Session Titling

Use the `crush-session` MCP tools (`get_session_title`, `set_session_title`) to give untitled sessions a clear, descriptive name.

## When to title
1. Call `get_session_title` to check the current title and whether `is_untitled` is `true`.
2. If the conversation does not yet have enough information for a meaningful title (for example, a greeting, setup step, or vague opener), leave it untitled and wait for a later turn.
3. Once the user's goal or topic is clear, call `set_session_title`.
4. If the session already has an early title that no longer reflects the user's actual goal (for example, after initial setup or a topic shift), update it with `set_session_title`; otherwise leave it as is.

## Title format
- 4–7 words, concise and specific to the task (e.g., `Fix Crush session auto-titling`).
- Match the language the user is writing in.
- No surrounding quotes, markdown, or trailing punctuation.
