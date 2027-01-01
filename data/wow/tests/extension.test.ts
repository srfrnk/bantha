import assert from "node:assert/strict";
import { mkdtemp, mkdir, readFile, symlink, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import type {
  ExtensionAPI,
  ExtensionContext,
  ExtensionToolContext,
  RegisteredCommand,
  ToolDefinition,
} from "@earendil-works/pi-coding-agent";
import wowScrum from "../extensions/wow-scrum.ts";
import { WowStateStore, type WowRunState } from "../extensions/wow/state.ts";
import { textContextMessage } from "../extensions/wow/control-plane.ts";
import type { UsageRecord } from "../extensions/wow/subagents.ts";

type Handler = (event: any, ctx: any) => Promise<any>;

class FakePi {
  readonly tools = new Map<string, ToolDefinition>();
  readonly commands = new Map<string, Omit<RegisteredCommand, "name" | "sourceInfo">>();
  readonly handlers = new Map<string, Handler>();
  readonly usage: UsageRecord[] = [];
  readonly messages: Array<{ message: unknown; options: unknown }> = [];

  registerTool(definition: ToolDefinition): void {
    this.tools.set(definition.name, definition);
  }

  registerCommand(name: string, options: Omit<RegisteredCommand, "name" | "sourceInfo">): void {
    this.commands.set(name, options);
  }

  on(event: string, handler: Handler): void {
    this.handlers.set(event, handler);
  }

  appendUsage(record: UsageRecord): void {
    this.usage.push(record);
  }

  sendMessage(message: unknown, options?: unknown): void {
    this.messages.push({ message, options });
  }
}

function context(root: string, headless = true): ExtensionContext {
  const ui = {
    notify: () => {
      if (headless) throw new Error("headless UI call");
    },
    setWidget: () => {
      if (headless) throw new Error("headless widget call");
    },
    setStatus: () => {
      if (headless) throw new Error("headless status call");
    },
  };
  return {
    cwd: root,
    hasUI: !headless,
    ui,
    sessionManager: { getSessionId: () => "session" },
  } as unknown as ExtensionContext;
}

async function invokeTool(pi: FakePi, name: string, params: unknown, ctx: ExtensionContext): Promise<any> {
  const definition = pi.tools.get(name);
  assert.ok(definition);
  return definition.execute("call", params as never, undefined, undefined, ctx as ExtensionToolContext);
}

async function invokeHandler(pi: FakePi, event: string, payload: unknown, ctx: ExtensionContext): Promise<any> {
  const handler = pi.handlers.get(event);
  assert.ok(handler);
  return handler(payload, ctx);
}

async function invokeCommand(pi: FakePi, name: string, args: string, ctx: ExtensionContext): Promise<void> {
  const command = pi.commands.get(name);
  assert.ok(command);
  await command.handler(args, ctx as never);
}

function useEnvironment(t: { after: (callback: () => void) => void }, guest: string, state: string): void {
  const oldGuest = process.env.WOW_DIR;
  const oldState = process.env.WOW_STATE_DIR;
  process.env.WOW_DIR = guest;
  process.env.WOW_STATE_DIR = state;
  t.after(() => {
    if (oldGuest === undefined) delete process.env.WOW_DIR;
    else process.env.WOW_DIR = oldGuest;
    if (oldState === undefined) delete process.env.WOW_STATE_DIR;
    else process.env.WOW_STATE_DIR = oldState;
  });
}

async function setup(t: { after: (callback: () => void) => void }): Promise<{ root: string; guest: string; state: string; pi: FakePi; ctx: ExtensionContext }> {
  const root = await mkdtemp(join(tmpdir(), "wow-extension-"));
  const guest = join(root, "guest");
  const state = join(root, "state");
  await mkdir(guest);
  await writeFile(join(guest, "wow-heuristics.md"), "Generic heuristic\n");
  const calibration = join(guest, "skills", "way-of-work", "calibration");
  await mkdir(calibration, { recursive: true });
  await writeFile(join(calibration, "wow-baselines.md"), [
    "`sec_per_turn_baseline`: `30.02`",
    "`parallel_contention_alpha`: `0.25`",
    "`max_parallel_k_readonly`: `3`",
    "`max_parallel_k_heavy`: `2`",
    "`tier1_e2e_buffer`: `1.15`",
    "`tier2_e2e_buffer`: `1.30`",
    "`tier3_e2e_buffer`: `1.45`",
    "",
  ].join("\n"));
  useEnvironment(t, guest, state);
  const pi = new FakePi();
  await wowScrum(pi as unknown as ExtensionAPI);
  return { root, guest, state, pi, ctx: context(root) };
}

test("headless startup, tail-only context, and compaction retain contracts", async (t) => {
  const { root, state, pi, ctx } = await setup(t);
  await invokeTool(pi, "wow_init", { runId: "run", goal: "Goal" }, ctx);
  await invokeTool(pi, "wow_plan_dag", {
    runId: "run",
    nodes: [{ id: "story", title: "Story", allowedPaths: ["."], doneCheck: "npm test" }],
  }, ctx);
  await invokeHandler(pi, "session_start", { type: "session_start" }, ctx);
  const prefix = textContextMessage("prefix");
  const event = { messages: [prefix] };
  const first = await invokeHandler(pi, "context", event, ctx);
  assert.equal(event.messages.length, 1);
  assert.equal(first.messages[0], prefix);
  assert.equal(first.messages.length, 2);
  assert.equal(await invokeHandler(pi, "context", event, ctx), undefined);
  const store = new WowStateStore("run", { stateRoot: state });
  await store.update((state: WowRunState) => {
    state.phase = "EXEC";
    state.activeSlice = {
      sliceId: "slice",
      storyId: "story",
      role: "executor",
      allowedPaths: ["."],
      startedAt: 1,
      turn: 1,
      doneCheck: "npm test",
    };
  });
  const compact = { customInstructions: undefined as string | undefined };
  await invokeHandler(pi, "session_before_compact", compact, ctx);
  assert.match(compact.customInstructions ?? "", /Sprint Goal: Goal/);
  assert.match(compact.customInstructions ?? "", /DONE_CHECK: npm test/);
  assert.equal(root.length > 0, true);
});

test("bash and read result hooks enforce truncation and full logs", async (t) => {
  const { pi, state, ctx } = await setup(t);
  await invokeTool(pi, "wow_init", { runId: "run" }, ctx);
  const content = Array.from({ length: 500 }, (_, index) => `line ${index}`).join("\n");
  const result = await invokeHandler(pi, "tool_result", {
    toolName: "bash",
    toolCallId: "call",
    input: {},
    content: [{ type: "text", text: content }],
  }, ctx);
  assert.ok(result.content[0].text.split("\n").length <= 60);
  assert.equal(await readFile(join(state, "run", "logs", "call.log"), "utf8"), content);
  const readContent = Array.from({ length: 200 }, (_, index) => `read ${index}`).join("\n");
  assert.equal(await invokeHandler(pi, "tool_result", {
    toolName: "read",
    toolCallId: "read-call",
    input: {},
    content: [{ type: "text", text: readContent }],
  }, ctx), undefined);
});

test("guest edits stay locked outside RETRO until explicit unlock", async (t) => {
  const { guest, pi, ctx } = await setup(t);
  await invokeTool(pi, "wow_init", { runId: "run" }, ctx);
  await invokeTool(pi, "wow_plan_dag", {
    runId: "run",
    nodes: [{ id: "story", title: "Story", allowedPaths: ["."], doneCheck: "true" }],
  }, ctx);
  const event = { toolName: "write", toolCallId: "write", input: { path: join(guest, "file.txt"), content: "x" } };
  assert.equal((await invokeHandler(pi, "tool_call", event, ctx)).block, true);
  await invokeCommand(pi, "wow-unlock", "", ctx);
  assert.equal(await invokeHandler(pi, "tool_call", event, ctx), undefined);
  await invokeCommand(pi, "wow-lock", "", ctx);
  assert.equal((await invokeHandler(pi, "tool_call", event, ctx)).block, true);
});

test("RETRO broken TypeScript is rejected and restored; valid edit is kept", async (t) => {
  const { root, guest, state, pi, ctx } = await setup(t);
  await writeFile(join(guest, "package.json"), JSON.stringify({
    type: "module",
    scripts: { test: "node --experimental-strip-types --test tests/*.test.ts" },
  }));
  await writeFile(join(guest, "tsconfig.json"), JSON.stringify({ compilerOptions: { strict: true, noEmit: true }, include: ["**/*.ts"] }));
  await mkdir(join(guest, "tests"));
  await writeFile(join(guest, "tests", "smoke.test.ts"), "import { test } from 'node:test';\ntest('ok', () => {});\n");
  await symlink(join(process.cwd(), "node_modules"), join(guest, "node_modules"), "dir");
  await invokeTool(pi, "wow_init", { runId: "run" }, ctx);
  await invokeTool(pi, "wow_plan_dag", {
    runId: "run",
    nodes: [{ id: "story", title: "Story", allowedPaths: ["."], doneCheck: "true" }],
  }, ctx);
  const store = new WowStateStore("run", { stateRoot: state });
  await store.transition("EXEC");
  await store.transition("VERIFY");
  await store.transition("RETRO");
  const path = join(guest, "broken.ts");
  const original = "export const value: number = 1;\n";
  await writeFile(path, original);
  const event = { toolName: "write", toolCallId: "retro", input: { path, content: "export const value: = ;\n" } };
  assert.equal(await invokeHandler(pi, "tool_call", event, ctx), undefined);
  await writeFile(path, event.input.content);
  const rejected = await invokeHandler(pi, "tool_result", {
    toolName: "write",
    toolCallId: "retro",
    input: event.input,
    content: [],
  }, ctx);
  assert.equal(rejected.isError, true);
  assert.equal(await readFile(path, "utf8"), original);
  const validEvent = { toolName: "write", toolCallId: "retro-valid", input: { path, content: "export const value: number = 2;\n" } };
  assert.equal(await invokeHandler(pi, "tool_call", validEvent, ctx), undefined);
  await writeFile(path, validEvent.input.content);
  assert.equal(await invokeHandler(pi, "tool_result", {
    toolName: "write",
    toolCallId: "retro-valid",
    input: validEvent.input,
    content: [],
  }, ctx), undefined);
  assert.equal(await readFile(path, "utf8"), validEvent.input.content);
  assert.equal(root.length > 0, true);
});

test("concurrent closeouts produce valid sanitized JSONL", async (t) => {
  const { guest, state, pi, ctx } = await setup(t);
  await invokeTool(pi, "wow_init", { runId: "run" }, ctx);
  await Promise.all(Array.from({ length: 5 }, (_, index) => invokeTool(pi, "wow_closeout", {
    runId: "run",
    domain: `domain-${index}`,
    surprise: `surprise-${index}`,
    skill_mutation: `mutation-${index}`,
    expected_effect: `effect-${index}`,
  }, ctx)));
  const lines = (await readFile(join(state, ".local", "wow-run-history.jsonl"), "utf8")).trim().split("\n");
  assert.equal(lines.length, 5);
  for (const line of lines) {
    const record = JSON.parse(line) as { runId: string; domain: string };
    assert.equal(record.runId, "run");
    assert.match(record.domain, /^domain-/);
  }
  assert.equal(guest.length > 0, true);
});

test("closeout persists calibrated priors after prior history", async (t) => {
  const { guest, state, pi, ctx } = await setup(t);
  await invokeTool(pi, "wow_init", { runId: "run", goal: "Goal" }, ctx);
  await invokeTool(pi, "wow_plan_dag", {
    runId: "run",
    nodes: [{ id: "story", title: "Story", allowedPaths: ["."], doneCheck: "true", estS: 100, estTurns: 2 }],
  }, ctx);
  const store = new WowStateStore("run", { stateRoot: state });
  await store.update((current: WowRunState) => {
    current.phase = "RETRO";
    current.createdAt = Date.now() - 10000;
    const story = current.stories.find((candidate) => candidate.id === "story");
    if (story !== undefined) {
      story.status = "completed";
      story.outcome = "OK";
      story.actualS = 40;
      story.turnsUsed = 2;
    }
  });
  const params = {
    runId: "run",
    storyId: "story",
    domain: "domain",
    surprise: "surprise",
    skill_mutation: "mutation",
    expected_effect: "effect",
  };
  await invokeTool(pi, "wow_closeout", params, ctx);
  await invokeTool(pi, "wow_closeout", { ...params, domain: "domain-2" }, ctx);
  const calibration = JSON.parse(await readFile(join(guest, ".local", "wow-local-calibration.json"), "utf8")) as Record<string, number>;
  assert.equal(calibration.secPerTurnBaseline, 27.01);
  assert.equal(calibration.tier2E2eBuffer, 1.15);
});
