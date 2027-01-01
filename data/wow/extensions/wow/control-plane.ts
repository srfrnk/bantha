import { isAbsolute, relative, resolve, sep } from "node:path";
import type { ContextEvent, ToolResultEvent } from "@earendil-works/pi-coding-agent";
import type { WowRunState } from "./state.ts";

export type WowToolResultContent = NonNullable<ToolResultEvent["content"]>;
export type WowContextMessage = ContextEvent["messages"][number];

export function textToolResult(text: string): WowToolResultContent {
  return [{ type: "text", text }];
}

export function textContextMessage(text: string): WowContextMessage {
  return {
    role: "user",
    content: [{ type: "text", text }],
    timestamp: Date.now(),
  };
}

export function truncateBashOutput(content: string, logPath: string): string {
  const lines = content.split("\n");
  if (lines.length <= 60 && content.length <= 4000) {
    return content;
  }
  const pointer = `[truncated; full output: ${logPath}]`;
  if (lines.length <= 60) {
    const last = lines.length - 1;
    lines[last] = `${lines[last] ?? ""} ${pointer}`;
    return lines.join("\n");
  }
  const head = lines.slice(0, 15);
  const tail = lines.slice(-45);
  const lastHead = head.length - 1;
  head[lastHead] = `${head[lastHead] ?? ""} ${pointer}`;
  return [...head, ...tail].join("\n");
}

export function truncateReadOutput(content: string): string {
  const lines = content.split("\n");
  if (lines.length <= 250 && content.length <= 16000) {
    return content;
  }
  if (lines.length <= 250) {
    return `${lines.map((line, index) => `${index + 1}: ${line}`).join("\n")}\n[truncated: ${content.length} chars]`;
  }
  const head = lines.slice(0, 125).map((line, index) => `${index + 1}: ${line}`);
  const tailStart = lines.length - 125;
  const tail = lines.slice(tailStart).map((line, index) => `${tailStart + index + 1}: ${line}`);
  return `${head.join("\n")}\n[truncated; showing lines 1-125 and ${tailStart + 1}-${lines.length}]\n${tail.join("\n")}`;
}

export function widgetLines(state: WowRunState): string[] {
  const active = state.activeSlice;
  const role = active?.role ?? "none";
  const turns = active?.turn ?? 0;
  const maxTurns = active === undefined ? 12 : ({ planner: 6, executor: 12, verifier: 6, retro: 6 } as const)[active.role];
  const gate = state.gate ?? "none";
  return [
    `[WOW: ${state.phase}] Story ${state.stories.filter((story) => story.status === "completed").length}/${state.stories.length} | Active: ${role} (T${turns}/${maxTurns}) | Gate: ${gate}`,
    `Goal: ${state.sprintGoal.slice(0, 80)}`,
  ];
}

export function contextSignature(state: WowRunState): string {
  return JSON.stringify({
    phase: state.phase,
    activeSlice: state.activeSlice?.sliceId ?? null,
    activeRole: state.activeSlice?.role ?? null,
    gate: state.gate,
    stories: state.stories.map((story) => ({ id: story.id, status: story.status, outcome: story.outcome })),
  });
}

export function phaseMarker(state: WowRunState): string {
  return `WOW CONTEXT: phase=${state.phase}; active=${state.activeSlice?.sliceId ?? "none"}; role=${state.activeSlice?.role ?? "none"}; gate=${state.gate ?? "none"}`;
}

export function compactionInstructions(state: WowRunState, heuristics: string): string {
  const active = state.activeSlice;
  const story = active === undefined ? undefined : state.stories.find((candidate) => candidate.id === active.storyId);
  const receipts = state.stories
    .filter((candidate) => candidate.status === "completed")
    .map((candidate) => `${candidate.id}: ${candidate.outcome ?? "unknown"}`)
    .join("\n");
  return [
    `Sprint Goal: ${state.sprintGoal}`,
    `Active Story: ${story?.id ?? "none"}`,
    `Contract: ${story?.goal ?? "none"}`,
    `Deps: ${(story?.deps ?? []).join(", ") || "none"}`,
    `ALLOWED_PATHS: ${(story?.allowedPaths ?? []).join(", ") || "none"}`,
    `DONE_CHECK: ${story?.doneCheck ?? "none"}`,
    `Completed receipts:\n${state.completedReceipts.join("\n") || receipts || "none"}`,
    `Heuristics:\n${heuristics}`,
  ].join("\n\n");
}

function contained(root: string, candidate: string): boolean {
  const rel = relative(root, candidate);
  return rel === "" || (rel !== ".." && !rel.startsWith(`..${sep}`) && !isAbsolute(rel));
}

export function resolveToolPath(cwd: string, path: string): string {
  return isAbsolute(path) ? path : resolve(cwd, path);
}

export function pathInside(root: string, candidate: string): boolean {
  return contained(resolve(root), resolveToolPath(root, candidate));
}

export function pathAllowed(workspaceDir: string, allowedPaths: readonly string[], candidate: string): boolean {
  const target = resolveToolPath(workspaceDir, candidate);
  if (!pathInside(workspaceDir, target)) {
    return false;
  }
  return allowedPaths.some((allowed) => pathInside(resolveToolPath(workspaceDir, allowed), target));
}

export function isGuestPath(guestDir: string, candidate: string): boolean {
  return pathInside(guestDir, candidate);
}
