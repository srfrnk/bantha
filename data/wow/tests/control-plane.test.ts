import assert from "node:assert/strict";
import test from "node:test";
import { createInitialState } from "../extensions/wow/state.ts";
import {
  compactionInstructions,
  pathAllowed,
  truncateBashOutput,
  truncateReadOutput,
  widgetLines,
} from "../extensions/wow/control-plane.ts";

test("500-line bash output is bounded and retains head, tail, and log pointer", () => {
  const content = Array.from({ length: 500 }, (_, index) => `line ${index}`).join("\n");
  const truncated = truncateBashOutput(content, "/tmp/wow-run/run/logs/call.log");
  const lines = truncated.split("\n");
  assert.ok(lines.length <= 60);
  assert.equal(lines[0], "line 0");
  assert.equal(lines.at(-1), "line 499");
  assert.match(truncated, /full output: \/tmp\/wow-run\/run\/logs\/call\.log/);
});

test("200-line read output passes verbatim", () => {
  const content = Array.from({ length: 200 }, (_, index) => `read line ${index}`).join("\n");
  assert.equal(truncateReadOutput(content), content);
});

test("widget arrays are freshly allocated and goal is truncated", () => {
  const state = createInitialState("run", { initialGoal: "x".repeat(100), now: () => 1 });
  state.activeSlice = {
    sliceId: "slice",
    storyId: "story",
    role: "executor",
    allowedPaths: ["."],
    startedAt: 1,
    turn: 3,
    doneCheck: "npm test",
  };
  const first = widgetLines(state);
  const second = widgetLines(state);
  assert.notEqual(first, second);
  assert.match(first[0] ?? "", /Active: executor \(T3\/12\)/);
  assert.equal((first[1] ?? "").length, 86);
});

test("scope helpers reject parent traversal and allow allowed descendants", () => {
  assert.equal(pathAllowed("/workspace", ["."], "src/file.ts"), true);
  assert.equal(pathAllowed("/workspace", ["src"], "src/file.ts"), true);
  assert.equal(pathAllowed("/workspace", ["src"], "../outside.ts"), false);
  assert.equal(pathAllowed("/workspace", [], "src/file.ts"), false);
});

test("compaction instructions retain goal and done check verbatim", () => {
  const state = createInitialState("run", { initialGoal: "Sprint Goal: preserve DONE_CHECK", now: () => 1 });
  state.stories = [{
    id: "story",
    title: "Story",
    goal: "Contract",
    deps: [],
    allowedPaths: ["src"],
    doneCheck: "npm test && echo DONE_CHECK",
    role: "executor",
    status: "completed",
    outcome: "OK",
  }];
  state.activeSlice = {
    sliceId: "slice",
    storyId: "story",
    role: "executor",
    allowedPaths: ["src"],
    startedAt: 1,
    turn: 1,
    doneCheck: "npm test && echo DONE_CHECK",
  };
  state.completedReceipts = ["receipt one"];
  const instructions = compactionInstructions(state, "Generic heuristic");
  assert.match(instructions, /Sprint Goal: Sprint Goal: preserve DONE_CHECK/);
  assert.match(instructions, /DONE_CHECK: npm test && echo DONE_CHECK/);
  assert.match(instructions, /receipt one/);
  assert.match(instructions, /Generic heuristic/);
});
