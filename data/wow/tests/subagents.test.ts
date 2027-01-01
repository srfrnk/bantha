import assert from "node:assert/strict";
import { mkdtemp, readFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { createInitialState, type WowStory } from "../extensions/wow/state.ts";
import {
  WowSliceManager,
  runChildSlice,
  roleBrief,
  type WowChildSession,
  type WowMessage,
} from "../extensions/wow/subagents.ts";
import type { UsageRecord } from "../extensions/wow/subagents.ts";

class MockSession implements WowChildSession {
  disposed = false;
  aborted = false;
  steers: string[] = [];
  private last = "child output";
  readonly model = { provider: "mock", id: "mock-model" };

  async prompt(_text: string): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve, 15));
  }

  async steer(text: string): Promise<unknown> {
    this.steers.push(text);
    return { queued: true };
  }

  async abort(): Promise<void> {
    this.aborted = true;
  }

  dispose(): void {
    this.disposed = true;
  }

  getLastAssistantText(): string {
    return this.last;
  }

  getSessionStats(): {
    tokens: { input: number; output: number; cacheRead: number; cacheWrite: number; total: number };
    cost: number;
  } {
    return {
      tokens: { input: 10, output: 20, cacheRead: 1, cacheWrite: 2, total: 33 },
      cost: 0.5,
    };
  }
}

function story(): WowStory {
  return {
    id: "story",
    title: "Story",
    goal: "Contract",
    deps: [],
    allowedPaths: ["."],
    doneCheck: "true",
    role: "executor",
    status: "pending",
  };
}

test("child slice writes packets and logs, rolls usage, wakes manager, and disposes", async () => {
  const root = await mkdtemp(join(tmpdir(), "wow-child-"));
  const guest = join(root, "guest");
  const session = new MockSession();
  const usage: UsageRecord[] = [];
  const messages: WowMessage[] = [];
  const result = await runChildSlice({
    runId: "run",
    sliceId: "slice",
    role: "executor",
    story: story(),
    workspaceDir: root,
    guestDir: guest,
    stateRoot: join(root, "state"),
    sessionFactory: async () => session,
    onUsage: (record) => {
      usage.push(record);
    },
    onMessage: (message) => {
      messages.push(message);
    },
  });
  assert.equal(result.status, "OK");
  assert.equal(session.disposed, true);
  assert.equal(usage.length, 1);
  assert.equal(usage[0]?.model, "mock-model");
  assert.equal(messages.length, 1);
  assert.equal(messages[0]?.customType, "wow_slice_result");
  assert.match(await readFile(result.logPath, "utf8"), /STATUS: OK/);
  assert.match(await readFile(join(root, "state", "run", "packets", "slice-executor.md"), "utf8"), /ROLE: executor/);
});

test("manager dispatch is non-blocking and supports queued steer and abort with dispose", async () => {
  const root = await mkdtemp(join(tmpdir(), "wow-manager-"));
  const session = new MockSession();
  let ready!: () => void;
  const readyPromise = new Promise<void>((resolve) => {
    ready = resolve;
  });
  const manager = new WowSliceManager();
  const dispatched = manager.dispatch({
    runId: "run",
    sliceId: "slice",
    role: "executor",
    story: story(),
    workspaceDir: root,
    guestDir: join(root, "guest"),
    stateRoot: join(root, "state"),
    sessionFactory: async () => session,
    onSession: () => ready(),
  });
  assert.equal(dispatched.status(), "DISPATCHED");
  await readyPromise;
  assert.equal(await manager.steer("run", "slice", "please continue"), "DISPATCHED");
  assert.deepEqual(session.steers, ["please continue"]);
  assert.equal(await manager.abort("run", "slice"), "ABORTED");
  const result = await dispatched.promise;
  assert.equal(result.status, "ABORTED");
  assert.equal(session.disposed, true);
});

test("planner brief is read-only and has the declared budget", () => {
  const brief = roleBrief({
    runId: "run",
    sliceId: "slice",
    role: "planner",
    story: { ...story(), role: "planner" },
    workspaceDir: "/workspace",
    guestDir: "/guest",
  }, "/tmp/wow-run/run/packets/slice-planner.md");
  assert.match(brief, /TOOLS: read, grep, find, ls/);
  assert.match(brief, /BUDGET: 6 turns \/ 120s/);
  assert.doesNotMatch(brief, /TOOLS:.*bash/);
});
