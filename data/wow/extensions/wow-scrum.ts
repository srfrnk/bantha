import { execFile } from "node:child_process";
import { readFile, unlink } from "node:fs/promises";
import { basename, join, resolve } from "node:path";
import { Type, type Static } from "typebox";
import type {
  AgentSettledEvent,
  BeforeAgentStartEvent,
  ContextEvent,
  ExtensionAPI,
  ExtensionCommandContext,
  ExtensionContext,
  SessionBeforeCompactEvent,
  SessionStartEvent,
  ToolCallEvent,
  ToolResultEvent,
} from "@earendil-works/pi-coding-agent";
import {
  canTransition,
  WowStateStore,
  type WowPhase,
  type WowRunState,
  type WowStory,
} from "./wow/state.ts";
import {
  calibrationCandidates,
  criticalPathTimes,
  estimateSeconds,
  estimateTurns,
  e2eEstimateWallSeconds,
  loadBaselinePriors,
  scheduleWaves,
  sizingWarning,
  waveTimerSeconds,
  type EstimatorStory,
  type WowPriors,
} from "./wow/estimator.ts";
import {
  appendSanitizedJsonLine,
  atomicWriteText,
  lintSanitizedMarkdown,
  updateLocalCalibration,
} from "./wow/telemetry.ts";
import {
  compactionInstructions,
  contextSignature,
  isGuestPath,
  pathAllowed,
  phaseMarker,
  resolveToolPath,
  textContextMessage,
  textToolResult,
  truncateBashOutput,
  truncateReadOutput,
  widgetLines,
} from "./wow/control-plane.ts";
import { WowSliceManager, type ChildSliceRequest, type UsageRecord, type WowMessage } from "./wow/subagents.ts";

const roleSchema = Type.Union([
  Type.Literal("planner"),
  Type.Literal("executor"),
  Type.Literal("verifier"),
  Type.Literal("retro"),
]);
const tierSchema = Type.Union([Type.Literal("T1"), Type.Literal("T2"), Type.Literal("T3")]);

const initSchema = Type.Object({
  runId: Type.String(),
  goal: Type.Optional(Type.String()),
  tier: Type.Optional(tierSchema),
});
const planSchema = Type.Object({
  runId: Type.String(),
  tier: Type.Optional(tierSchema),
  nodes: Type.Array(Type.Object({
    id: Type.String(),
    title: Type.String(),
    goal: Type.Optional(Type.String()),
    deps: Type.Optional(Type.Array(Type.String())),
    allowedPaths: Type.Optional(Type.Array(Type.String())),
    doneCheck: Type.Optional(Type.String()),
    role: Type.Optional(roleSchema),
    reads: Type.Optional(Type.Number()),
    edits: Type.Optional(Type.Number()),
    checks: Type.Optional(Type.Number()),
    estTurns: Type.Optional(Type.Number()),
    estS: Type.Optional(Type.Number()),
    heavy: Type.Optional(Type.Boolean()),
  })),
});
const dispatchSchema = Type.Object({
  runId: Type.String(),
  sliceId: Type.String(),
  storyId: Type.String(),
  role: roleSchema,
  allowedPaths: Type.Optional(Type.Array(Type.String())),
  doneCheck: Type.Optional(Type.String()),
});
const steerSchema = Type.Object({
  runId: Type.String(),
  sliceId: Type.String(),
  message: Type.String(),
});
const abortSchema = Type.Object({
  runId: Type.String(),
  sliceId: Type.String(),
});
const closeoutSchema = Type.Object({
  runId: Type.String(),
  storyId: Type.Optional(Type.String()),
  domain: Type.Optional(Type.String()),
  domain_name: Type.Optional(Type.String()),
  domainName: Type.Optional(Type.String()),
  surprise: Type.Optional(Type.String()),
  skill_mutation: Type.Optional(Type.String()),
  skillMutation: Type.Optional(Type.String()),
  expected_effect: Type.Optional(Type.String()),
  expectedEffect: Type.Optional(Type.String()),
});

type InitParams = Static<typeof initSchema>;
type PlanParams = Static<typeof planSchema>;
type DispatchParams = Static<typeof dispatchSchema>;
type SteerParams = Static<typeof steerSchema>;
type AbortParams = Static<typeof abortSchema>;
type CloseoutParams = Static<typeof closeoutSchema>;

interface RunContext {
  runId: string;
  store: WowStateStore;
  state: WowRunState;
  workspaceDir: string;
  guestDir: string;
  stateRoot: string;
}

interface RetroSnapshot {
  path: string;
  content: string | undefined;
}

interface WowRuntime {
  runs: Map<string, RunContext>;
  retroSnapshots: Map<string, RetroSnapshot>;
  contextSignatures: Map<string, string>;
  slices: WowSliceManager;
  currentRunId: string;
  promptInjected: boolean;
  calibrationQueue: Promise<void>;
}

function createWowRuntime(): WowRuntime {
  return {
    runs: new Map(),
    retroSnapshots: new Map(),
    contextSignatures: new Map(),
    slices: new WowSliceManager(),
    currentRunId: "default",
    promptInjected: false,
    calibrationQueue: Promise.resolve(),
  };
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function safeRunId(value: string): string {
  const cleaned = value.replace(/[^A-Za-z0-9_.-]/g, "-").replace(/^-+/, "");
  return cleaned.slice(0, 128) || "default";
}

function sessionRunId(ctx: ExtensionContext, runtime: WowRuntime): string {
  return runtime.currentRunId === "default" ? safeRunId(ctx.sessionManager.getSessionId()) : runtime.currentRunId;
}

async function getRun(ctx: ExtensionContext, runtime: WowRuntime, runId = sessionRunId(ctx, runtime)): Promise<RunContext> {
  const id = safeRunId(runId);
  const existing = runtime.runs.get(id);
  if (existing !== undefined) {
    existing.workspaceDir = resolve(ctx.cwd);
    existing.state = await existing.store.load();
    return existing;
  }
  const stateRoot = resolve(process.env.WOW_STATE_DIR ?? "/tmp/wow-run");
  const guestDir = resolve(process.env.WOW_DIR ?? "/home/sandbox/.wow");
  const store = new WowStateStore(id, { stateRoot, initialGoal: "Way of Work" });
  const state = await store.load();
  const run: RunContext = { runId: id, store, state, workspaceDir: resolve(ctx.cwd), guestDir, stateRoot };
  runtime.runs.set(id, run);
  return run;
}

async function refreshRun(run: RunContext): Promise<WowRunState> {
  run.state = await run.store.load();
  return run.state;
}

function resultText(content: ToolResultEvent["content"]): string {
  return content.map((block) => block.type === "text" ? block.text : `[image:${block.mimeType}]`).join("\n");
}

function managerToolResult(text: string) {
  return { content: textToolResult(text), details: {} };
}

function toolPath(input: Record<string, unknown>): string {
  return typeof input.path === "string" ? input.path : "";
}

function isLintMarkdown(run: RunContext, path: string): boolean {
  const absolute = resolveToolPath(run.workspaceDir, path);
  if (!isGuestPath(run.guestDir, absolute)) {
    return false;
  }
  const relativePath = absolute.slice(run.guestDir.length).replace(/^[/\\]/, "");
  return basename(absolute) === "wow-heuristics.md" || (relativePath.startsWith("roles/") && relativePath.endsWith(".md"));
}

function isGuestTypeScript(run: RunContext, path: string): boolean {
  const absolute = resolveToolPath(run.workspaceDir, path);
  return isGuestPath(run.guestDir, absolute) && absolute.endsWith(".ts");
}

async function snapshotToolFile(run: RunContext, event: ToolCallEvent | ToolResultEvent, runtime: WowRuntime): Promise<void> {
  if (event.toolName !== "edit" && event.toolName !== "write") {
    return;
  }
  const path = resolveToolPath(run.workspaceDir, toolPath(event.input));
  if (!isGuestTypeScript(run, path) && !isLintMarkdown(run, path)) {
    return;
  }
  if (runtime.retroSnapshots.has(event.toolCallId)) {
    return;
  }
  let content: string | undefined;
  try {
    content = await readFile(path, "utf8");
  } catch (error) {
    if (typeof error === "object" && error !== null && "code" in error && error.code === "ENOENT") {
      content = undefined;
    } else {
      throw error;
    }
  }
  runtime.retroSnapshots.set(event.toolCallId, { path, content });
}

async function restoreToolFile(toolCallId: string, runtime: WowRuntime): Promise<void> {
  const snapshot = runtime.retroSnapshots.get(toolCallId);
  if (snapshot === undefined) {
    return;
  }
  if (snapshot.content === undefined) {
    await unlink(snapshot.path).catch(() => undefined);
  } else {
    await atomicWriteText(snapshot.path, snapshot.content);
  }
  runtime.retroSnapshots.delete(toolCallId);
}

function runCommand(command: string, args: string[], cwd: string): Promise<{ error: unknown; stdout: string; stderr: string }> {
  return new Promise((resolveCommand) => {
    execFile(command, args, { cwd, timeout: 30000, maxBuffer: 1024 * 1024 }, (error, stdout, stderr) => {
      resolveCommand({ error, stdout, stderr });
    });
  });
}

async function retroGate(guestDir: string): Promise<{ ok: boolean; output: string }> {
  const typecheck = await runCommand("npx", ["tsc", "--noEmit"], guestDir);
  const tests = await runCommand("npm", ["test"], guestDir);
  const output = [
    `tsc error: ${typecheck.error === null ? "none" : errorMessage(typecheck.error)}`,
    typecheck.stdout,
    typecheck.stderr,
    `tests error: ${tests.error === null ? "none" : errorMessage(tests.error)}`,
    tests.stdout,
    tests.stderr,
  ].join("\n");
  return { ok: typecheck.error === null && tests.error === null, output };
}

async function prospectiveMarkdown(run: RunContext, event: ToolCallEvent): Promise<string> {
  const path = resolveToolPath(run.workspaceDir, toolPath(event.input));
  if (event.toolName === "write") {
    return String((event.input as { content?: unknown }).content ?? "");
  }
  const current = await readFile(path, "utf8");
  let prospective = current;
  const edits = (event.input as { edits?: Array<{ oldText: string; newText: string }> }).edits ?? [];
  for (const edit of edits) {
    prospective = prospective.split(edit.oldText).join(edit.newText);
  }
  return prospective;
}

async function notify(ctx: ExtensionContext, text: string): Promise<void> {
  if (ctx.hasUI === true) {
    ctx.ui.notify(text, "info");
  }
}

async function showWidget(ctx: ExtensionContext, run: RunContext): Promise<void> {
  if (ctx.hasUI === true) {
    ctx.ui.setWidget("wow", widgetLines(run.state));
  }
}

async function initializeRun(ctx: ExtensionContext, runtime: WowRuntime, runId: string, goal?: string, tier?: "T1" | "T2" | "T3"): Promise<RunContext> {
  runtime.currentRunId = safeRunId(runId);
  const run = await getRun(ctx, runtime, runtime.currentRunId);
  if (goal !== undefined || tier !== undefined) {
    run.state = await run.store.update((state) => {
      if (goal !== undefined) {
        state.sprintGoal = goal;
      }
      if (tier !== undefined) {
        state.tier = tier;
      }
    });
  }
  return run;
}

function storyFromPlan(node: PlanParams["nodes"][number], priors: WowPriors): { story: WowStory; estimator: EstimatorStory } {
  const estimator: EstimatorStory = {
    id: node.id,
    title: node.title,
    ...(node.goal === undefined ? {} : { goal: node.goal }),
    deps: node.deps ?? [],
    writeScope: node.allowedPaths ?? [],
    heavy: node.heavy ?? false,
    ...(node.reads === undefined ? {} : { reads: node.reads }),
    ...(node.edits === undefined ? {} : { edits: node.edits }),
    ...(node.checks === undefined ? {} : { checks: node.checks }),
    ...(node.estTurns === undefined ? {} : { estTurns: node.estTurns }),
    ...(node.estS === undefined ? {} : { estS: node.estS }),
  };
  const story: WowStory = {
    id: node.id,
    title: node.title,
    goal: node.goal ?? node.title,
    deps: node.deps ?? [],
    allowedPaths: node.allowedPaths ?? [],
    doneCheck: node.doneCheck ?? "true",
    role: node.role ?? "executor",
    status: "pending",
    estTurns: estimateTurns(estimator),
    estS: estimateSeconds(estimator, priors),
  };
  return { story, estimator };
}

function closeoutValue(params: CloseoutParams, camel: string, snake: string): string | undefined {
  const record = params as unknown as Record<string, string | undefined>;
  return record[camel] ?? record[snake];
}

export default async function wowScrum(pi: ExtensionAPI): Promise<void> {
  const runtime = createWowRuntime();
  pi.registerTool({
    name: "wow_init",
    label: "WOW Init",
    description: "Initialize a WOW run with a sprint goal and tier.",
    parameters: initSchema,
    execute: async (_toolCallId, params: InitParams, _signal, _onUpdate, ctx) => {
      const run = await initializeRun(ctx, runtime, params.runId, params.goal, params.tier);
      await showWidget(ctx, run);
      return managerToolResult(JSON.stringify({ initialized: true, runId: run.runId, phase: run.state.phase }));
    },
  });

  pi.registerTool({
    name: "wow_plan_dag",
    label: "WOW Plan DAG",
    description: "Plan and estimate a DAG of micro-stories.",
    parameters: planSchema,
    execute: async (_toolCallId, params: PlanParams, _signal, _onUpdate, ctx) => {
      const run = await getRun(ctx, runtime, params.runId);
      runtime.currentRunId = run.runId;
      const priors = await loadBaselinePriors(join(run.guestDir, "skills", "way-of-work", "calibration", "wow-baselines.md"));
      const converted = params.nodes.map((node) => storyFromPlan(node, priors));
      const estimators = converted.map((entry) => entry.estimator);
      const scheduled = scheduleWaves(estimators, priors);
      if (scheduled.error !== undefined) {
        return managerToolResult(JSON.stringify({ planned: false, error: scheduled.error }));
      }
      run.state = await run.store.update((state) => {
        state.stories = converted.map((entry) => entry.story);
        state.allowedPaths = [...new Set(converted.flatMap((entry) => entry.story.allowedPaths))];
        state.tier = params.tier ?? state.tier;
        state.gate = "PENDING";
        if (state.phase === "INIT") {
          state.phase = "PLAN";
        }
      });
      const waves = scheduled.waves;
      const timers = waves.map((wave) => waveTimerSeconds(wave.map((id) => estimators.find((node) => node.id === id)).filter((node): node is EstimatorStory => node !== undefined), priors));
      const result = {
        planned: true,
        runId: run.runId,
        waves,
        waveTimers: timers,
        estWallS: e2eEstimateWallSeconds(estimators, waves, run.state.tier, priors),
        warnings: converted.flatMap((entry) => {
          const warning = sizingWarning(entry.estimator, priors);
          return warning === undefined ? [] : [`${entry.story.id}: ${warning}`];
        }),
      };
      await showWidget(ctx, run);
      return managerToolResult(JSON.stringify(result));
    },
  });

  pi.registerTool({
    name: "wow_dispatch_slice",
    label: "WOW Dispatch Slice",
    description: "Dispatch a background role slice without blocking the Manager.",
    parameters: dispatchSchema,
    execute: async (_toolCallId, params: DispatchParams, _signal, _onUpdate, ctx) => {
      const run = await getRun(ctx, runtime, params.runId);
      runtime.currentRunId = run.runId;
      await refreshRun(run);
      const story = run.state.stories.find((candidate) => candidate.id === params.storyId);
      if (story === undefined) {
        return managerToolResult(JSON.stringify({ dispatched: false, error: `Unknown story ${params.storyId}` }));
      }
      const targetPhase: WowPhase = params.role === "planner" ? "PLAN" : params.role === "executor" ? "EXEC" : params.role === "verifier" ? "VERIFY" : "RETRO";
      if (run.state.phase !== targetPhase && !canTransition(run.state.phase, targetPhase)) {
        return managerToolResult(JSON.stringify({ dispatched: false, error: `Invalid transition ${run.state.phase} -> ${targetPhase}` }));
      }
      run.state = await run.store.update((state) => {
        if (state.phase !== targetPhase) {
          state.phase = targetPhase;
        }
        state.activeSlice = {
          sliceId: params.sliceId,
          storyId: story.id,
          role: params.role,
          allowedPaths: params.allowedPaths ?? story.allowedPaths,
          startedAt: Date.now(),
          turn: 0,
          doneCheck: params.doneCheck ?? story.doneCheck,
        };
        const activeStory = state.stories.find((candidate) => candidate.id === story.id);
        if (activeStory !== undefined) {
          activeStory.status = "in_progress";
        }
      });
      const request: ChildSliceRequest = {
        runId: run.runId,
        sliceId: params.sliceId,
        role: params.role,
        story,
        workspaceDir: run.workspaceDir,
        guestDir: run.guestDir,
        stateRoot: run.stateRoot,
        allowedPaths: params.allowedPaths ?? story.allowedPaths,
        doneCheck: params.doneCheck ?? story.doneCheck,
        phase: targetPhase,
        onUsage: (record: UsageRecord) => pi.appendUsage(record),
        onMessage: (message: WowMessage) => pi.sendMessage(message, { triggerTurn: true, deliverAs: "followUp" }),
      };
      const dispatched = runtime.slices.dispatch(request);
      void dispatched.promise.then(async (result) => {
        run.state = await run.store.update((state) => {
          if (state.activeSlice?.sliceId === params.sliceId) {
            delete state.activeSlice;
          }
          const completedStory = state.stories.find((candidate) => candidate.id === story.id);
          if (completedStory !== undefined) {
            completedStory.status = result.status === "OK" ? "completed" : "blocked";
          }
          if (params.role === "verifier") {
            state.gate = result.status === "OK" && (result.audit?.fprEscapes ?? 0) === 0 ? "PASS" : "FAIL";
          }
        });
        await showWidget(ctx, run);
      }).catch(() => undefined);
      await showWidget(ctx, run);
      return managerToolResult(JSON.stringify({ dispatched: true, sliceId: params.sliceId, status: "DISPATCHED", runId: run.runId }));
    },
  });

  pi.registerTool({
    name: "wow_steer_slice",
    label: "WOW Steer Slice",
    description: "Steer a running WOW child slice.",
    parameters: steerSchema,
    execute: async (_toolCallId, params: SteerParams, _signal, _onUpdate, ctx) => {
      const status = await runtime.slices.steer(params.runId, params.sliceId, params.message);
      await notify(ctx, `WOW steer ${params.sliceId}: ${status}`);
      return managerToolResult(JSON.stringify({ steered: true, sliceId: params.sliceId, status }));
    },
  });

  pi.registerTool({
    name: "wow_abort_slice",
    label: "WOW Abort Slice",
    description: "Abort a running WOW child slice.",
    parameters: abortSchema,
    execute: async (_toolCallId, params: AbortParams, _signal, _onUpdate, ctx) => {
      const status = await runtime.slices.abort(params.runId, params.sliceId);
      await notify(ctx, `WOW abort ${params.sliceId}: ${status}`);
      return managerToolResult(JSON.stringify({ aborted: true, sliceId: params.sliceId, status }));
    },
  });

  pi.registerTool({
    name: "wow_closeout",
    label: "WOW Closeout",
    description: "Record a sanitized closeout and calibration receipt.",
    parameters: closeoutSchema,
    execute: async (_toolCallId, params: CloseoutParams, _signal, _onUpdate, ctx) => {
      const run = await getRun(ctx, runtime, params.runId);
      runtime.currentRunId = run.runId;
      const domain = closeoutValue(params, "domain", "domain_name") ?? params.domainName;
      const surprise = params.surprise;
      const skillMutation = params.skillMutation ?? params.skill_mutation;
      const expectedEffect = params.expectedEffect ?? params.expected_effect;
      if (domain === undefined || surprise === undefined || skillMutation === undefined || expectedEffect === undefined) {
        return managerToolResult(JSON.stringify({ closed: false, error: "domain, surprise, skill_mutation, and expected_effect are required" }));
      }
      await refreshRun(run);
      const receipt = `${run.runId}: ${domain} | ${surprise} | ${skillMutation} | ${expectedEffect}`;
      run.state = await run.store.update((state) => {
        if (params.storyId !== undefined) {
          const story = state.stories.find((candidate) => candidate.id === params.storyId);
          if (story !== undefined) {
            story.status = "completed";
            story.outcome = "OK";
            story.verificationStatus = "completed";
            story.verificationOutcome = "OK";
          }
        }
        state.completedReceipts.push(receipt);
        state.gate = "PASS";
        if (canTransition(state.phase, "DONE")) {
          state.phase = "DONE";
        }
      });
      const historyPath = join(run.stateRoot, ".local", "wow-run-history.jsonl");
      let history: string[] = [];
      try {
        history = (await readFile(historyPath, "utf8")).split("\n").filter((line) => line.trim() !== "");
      } catch (error) {
        if (typeof error === "object" && error !== null && "code" in error && error.code === "ENOENT") {
          history = [];
        } else {
          throw error;
        }
      }
      await appendSanitizedJsonLine(historyPath, {
        runId: run.runId,
        domain,
        surprise,
        skillMutation,
        expectedEffect,
        phase: run.state.phase,
        receipts: run.state.completedReceipts.length,
      });
      runtime.calibrationQueue = runtime.calibrationQueue.then(async () => {
        if (history.length === 0) {
          return;
        }
        const priors = await loadBaselinePriors(join(run.guestDir, "skills", "way-of-work", "calibration", "wow-baselines.md"));
        const estimatorStories = run.state.stories as unknown as EstimatorStory[];
        const critical = criticalPathTimes(estimatorStories, [], run.state.tier, priors);
        const activeDuration = Math.max(1, Math.round(Date.now() / 1000 - run.state.createdAt / 1000));
        const updates = calibrationCandidates(
          estimatorStories,
          priors,
          activeDuration / Math.max(1, critical.total),
          run.state.tier,
          history,
          false,
        );
        if (Object.keys(updates).length > 0) {
          await updateLocalCalibration(run.guestDir, { ...priors, ...updates });
        }
      });
      await runtime.calibrationQueue;
      await showWidget(ctx, run);
      return managerToolResult(JSON.stringify({ closed: true, runId: run.runId, phase: run.state.phase, receipt, historyPath }));
    },
  });

  pi.registerCommand("status", {
    description: "Show the current WOW phase without calling an LLM.",
    handler: async (_args: string, ctx: ExtensionCommandContext) => {
      const run = await getRun(ctx, runtime);
      await refreshRun(run);
      await notify(ctx, widgetLines(run.state).join("\n"));
    },
  });
  pi.registerCommand("steer", {
    description: "Steer the active WOW child slice.",
    handler: async (args: string, ctx: ExtensionCommandContext) => {
      const run = await getRun(ctx, runtime);
      await refreshRun(run);
      const message = args.trim();
      if (run.state.activeSlice === undefined || message === "") {
        await notify(ctx, "WOW steer requires an active slice and message");
        return;
      }
      const status = await runtime.slices.steer(run.runId, run.state.activeSlice.sliceId, message);
      await notify(ctx, `WOW steer ${run.state.activeSlice.sliceId}: ${status}`);
    },
  });
  pi.registerCommand("pause", {
    description: "Pause genuinely active WOW child slices.",
    handler: async (_args: string, ctx: ExtensionCommandContext) => {
      const run = await getRun(ctx, runtime);
      await runtime.slices.pause(run.runId);
      await notify(ctx, `WOW slices paused for ${run.runId}`);
    },
  });
  pi.registerCommand("abort", {
    description: "Abort active WOW child slices.",
    handler: async (_args: string, ctx: ExtensionCommandContext) => {
      const run = await getRun(ctx, runtime);
      await runtime.slices.abortAll(run.runId);
      await notify(ctx, `WOW slices aborted for ${run.runId}`);
    },
  });
  pi.registerCommand("wow-unlock", {
    description: "Allow WOW self-edits in the guest directory.",
    handler: async (_args: string, ctx: ExtensionCommandContext) => {
      const run = await getRun(ctx, runtime);
      run.state = await run.store.update((state) => {
        state.selfEditUnlocked = true;
      });
      await notify(ctx, "WOW self-edit unlocked");
    },
  });
  pi.registerCommand("wow-lock", {
    description: "Lock WOW self-edits in the guest directory.",
    handler: async (_args: string, ctx: ExtensionCommandContext) => {
      const run = await getRun(ctx, runtime);
      run.state = await run.store.update((state) => {
        state.selfEditUnlocked = false;
      });
      await notify(ctx, "WOW self-edit locked");
    },
  });

  pi.on("session_start", async (_event: SessionStartEvent, ctx: ExtensionContext) => {
    const run = await getRun(ctx, runtime);
    await refreshRun(run);
    await showWidget(ctx, run);
  });

  pi.on("before_agent_start", (_event: BeforeAgentStartEvent, _ctx: ExtensionContext) => {
    if (runtime.promptInjected) {
      return;
    }
    runtime.promptInjected = true;
    _event.systemPromptOptions.appendSystemPrompt += "\n\nWOW_MANAGER: Coordinate Planner, Executor, and Verifier slices. Keep the Manager lean, use asynchronous child sessions, and require deterministic verification before closeout.";
  });

  pi.on("context", async (event: ContextEvent, ctx: ExtensionContext) => {
    const run = await getRun(ctx, runtime);
    await refreshRun(run);
    const signature = contextSignature(run.state);
    if (runtime.contextSignatures.get(run.runId) === signature) {
      return;
    }
    runtime.contextSignatures.set(run.runId, signature);
    return { messages: [...event.messages, textContextMessage(phaseMarker(run.state))] };
  });

  pi.on("tool_call", async (event: ToolCallEvent, ctx: ExtensionContext) => {
    const run = await getRun(ctx, runtime);
    await refreshRun(run);
    if (event.toolName !== "edit" && event.toolName !== "write") {
      return;
    }
    const path = resolveToolPath(run.workspaceDir, toolPath(event.input));
    const allowedPaths = run.state.activeSlice?.allowedPaths ?? run.state.allowedPaths;
    if (!pathAllowed(run.workspaceDir, allowedPaths, path)) {
      return { block: true, reason: `WOW scope violation: ${path} is outside ALLOWED_PATHS` };
    }
    if (isGuestPath(run.guestDir, path) && run.state.phase !== "RETRO" && !run.state.selfEditUnlocked) {
      return { block: true, reason: "WOW guest self-edit is locked; use RETRO or /wow-unlock" };
    }
    if (isLintMarkdown(run, path)) {
      const prospective = await prospectiveMarkdown(run, event);
      const violations = lintSanitizedMarkdown(prospective);
      if (violations.length > 0) {
        return { block: true, reason: `WOW sanitization rejected ${path}: ${violations.join(", ")}` };
      }
    }
    await snapshotToolFile(run, event, runtime);
  });

  pi.on("tool_result", async (event: ToolResultEvent, ctx: ExtensionContext) => {
    const run = await getRun(ctx, runtime);
    await refreshRun(run);
    if (event.toolName === "bash") {
      const text = resultText(event.content);
      const lines = text.split("\n").length;
      if (lines <= 60 && text.length <= 4000) {
        return;
      }
      const logPath = join(run.stateRoot, run.runId, "logs", `${event.toolCallId.replace(/[^A-Za-z0-9_.-]/g, "_")}.log`);
      await atomicWriteText(logPath, text);
      return { content: textToolResult(truncateBashOutput(text, logPath)) };
    }
    if (event.toolName === "read") {
      const text = resultText(event.content);
      if (text.split("\n").length <= 250 && text.length <= 16000) {
        return;
      }
      return { content: textToolResult(truncateReadOutput(text)) };
    }
    if (event.toolName === "edit" || event.toolName === "write") {
      const path = resolveToolPath(run.workspaceDir, toolPath(event.input));
      if (isGuestTypeScript(run, path) && run.state.phase === "RETRO") {
        const gate = await retroGate(run.guestDir);
        if (!gate.ok) {
          await restoreToolFile(event.toolCallId, runtime);
          return { content: textToolResult(`RETRO_GATE_REJECTED: ${gate.output}`), isError: true };
        }
        runtime.retroSnapshots.delete(event.toolCallId);
      }
      if (isLintMarkdown(run, path)) {
        const current = await readFile(path, "utf8");
        const violations = lintSanitizedMarkdown(current);
        if (violations.length > 0) {
          await restoreToolFile(event.toolCallId, runtime);
          return { content: textToolResult(`WOW_SANITIZATION_REJECTED: ${violations.join(", ")}`), isError: true };
        }
        runtime.retroSnapshots.delete(event.toolCallId);
      }
    }
  });

  pi.on("session_before_compact", async (event: SessionBeforeCompactEvent, ctx: ExtensionContext) => {
    const run = await getRun(ctx, runtime);
    await refreshRun(run);
    const heuristics = await readFile(join(run.guestDir, "wow-heuristics.md"), "utf8");
    event.customInstructions = compactionInstructions(run.state, heuristics);
  });

  pi.on("agent_settled", async (_event: AgentSettledEvent, ctx: ExtensionContext) => {
    const run = await getRun(ctx, runtime);
    await refreshRun(run);
    await showWidget(ctx, run);
    if (ctx.hasUI === true) {
      ctx.ui.setStatus("wow", `${run.state.phase} ${run.state.activeSlice?.sliceId ?? "idle"}`);
    }
  });
}
