import { mkdir } from "node:fs/promises";
import { join, resolve } from "node:path";
import { createAgentSession, SessionManager, type UsageRecord } from "@earendil-works/pi-coding-agent";
import { atomicWriteText } from "./telemetry.ts";
import { auditSlice, runDoneCheck, snapshotWorkspace, type SliceAuditResult, type WorkspaceSnapshot } from "./workspace-audit.ts";
import type { WowPhase, WowRole, WowStory } from "./state.ts";

export type { UsageRecord };

export interface WowChildSession {
  prompt(text: string): Promise<void>;
  steer(text: string): Promise<unknown>;
  abort(): Promise<void>;
  dispose(): void;
  getLastAssistantText(): string | undefined;
  getSessionStats(): {
    tokens: { input: number; output: number; cacheRead: number; cacheWrite: number; total: number };
    cost: number;
  };
  readonly model?: { provider: string; id: string } | undefined;
}

export interface WowSessionOptions {
  cwd: string;
  tools: string[];
}

export type WowSessionFactory = (options: WowSessionOptions) => Promise<WowChildSession>;

export interface WowMessage {
  customType: string;
  content: string;
  display: boolean;
  details: Record<string, unknown>;
}

export interface ChildSliceRequest {
  runId: string;
  sliceId: string;
  role: WowRole;
  story: WowStory;
  workspaceDir: string;
  guestDir: string;
  stateRoot?: string;
  allowedPaths?: readonly string[];
  doneCheck?: string;
  phase?: WowPhase;
  selfEditUnlocked?: boolean;
  signal?: AbortSignal;
  sessionFactory?: WowSessionFactory;
  onSession?: (session: WowChildSession) => void;
  onUsage?: (record: UsageRecord) => void | Promise<void>;
  onMessage?: (message: WowMessage) => void | Promise<void>;
  doneCheckPass?: boolean;
  executorClaimedOk?: boolean;
}

export type ChildSliceStatus = "OK" | "INFRA_ERROR" | "ABORTED" | "SCOPE_VIOLATION";

export interface ChildSliceResult {
  sliceId: string;
  role: WowRole;
  status: ChildSliceStatus;
  output: string;
  audit?: SliceAuditResult;
  logPath: string;
  error?: string;
}

export interface DispatchedSlice {
  sliceId: string;
  promise: Promise<ChildSliceResult>;
  status: () => ChildSliceStatus | "DISPATCHED";
}

const roleTools: Readonly<Record<WowRole, readonly string[]>> = {
  planner: ["read", "grep", "find", "ls"],
  executor: ["read", "bash", "edit", "write", "grep", "find", "ls"],
  verifier: ["read", "bash", "grep", "find", "ls"],
  retro: ["read", "bash", "edit", "write", "grep", "find", "ls"],
};

const roleBudgets: Readonly<Record<WowRole, { turns: number; seconds: number }>> = {
  planner: { turns: 6, seconds: 120 },
  executor: { turns: 12, seconds: 240 },
  verifier: { turns: 6, seconds: 150 },
  retro: { turns: 6, seconds: 120 },
};

const defaultFactory: WowSessionFactory = async (options) => {
  const result = await createAgentSession({
    cwd: options.cwd,
    sessionManager: SessionManager.inMemory(options.cwd),
    tools: [...options.tools],
  });
  return result.session;
};

export function roleBrief(request: ChildSliceRequest, packetPath: string): string {
  const budget = roleBudgets[request.role];
  const tools = roleTools[request.role].join(", ");
  const allowed = request.allowedPaths !== undefined && request.allowedPaths.length > 0
    ? request.allowedPaths.join(", ")
    : "none";
  return [
    `ROLE: ${request.role}`,
    `STORY: ${request.story.id} ${request.story.title}`,
    `CONTRACT: ${request.story.goal}`,
    `DEPS: ${(request.story.deps ?? []).join(", ") || "none"}`,
    `ALLOWED_PATHS: ${allowed}`,
    `DONE_CHECK: ${request.doneCheck ?? request.story.doneCheck}`,
    `PACKET: ${packetPath}`,
    `TOOLS: ${tools}`,
    `BUDGET: ${budget.turns} turns / ${budget.seconds}s`,
    request.role === "executor" || request.role === "retro"
      ? "Modify only ALLOWED_PATHS; never modify planner/verifier scopes."
      : "Read-only role: do not edit or write files.",
  ].join("\n");
}

function usageFor(session: WowChildSession, role: WowRole, sliceId: string): UsageRecord {
  const stats = session.getSessionStats();
  const usage: UsageRecord["usage"] = {
    input: stats.tokens.input,
    output: stats.tokens.output,
    cacheRead: stats.tokens.cacheRead,
    cacheWrite: stats.tokens.cacheWrite,
    totalTokens: stats.tokens.total,
    cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0, total: stats.cost },
  };
  return {
    kind: `wow_${role}`,
    provider: session.model?.provider ?? "unknown",
    model: session.model?.id ?? "unknown",
    usage,
    note: `WOW ${role} slice ${sliceId}`,
  };
}

async function promptWithDeadline(session: WowChildSession, brief: string, milliseconds: number, signal?: AbortSignal): Promise<void> {
  let timer: ReturnType<typeof setTimeout> | undefined;
  const timeout = new Promise<never>((_resolve, reject) => {
    timer = setTimeout(() => {
      void session.abort().catch(() => undefined);
      reject(new Error(`WOW ${roleNameFromBrief(brief)} deadline exceeded`));
    }, milliseconds);
  });
  const abort = () => {
    void session.abort().catch(() => undefined);
  };
  signal?.addEventListener("abort", abort, { once: true });
  try {
    await Promise.race([session.prompt(brief), timeout]);
    if (signal?.aborted === true) {
      throw new Error("WOW slice aborted");
    }
  } finally {
    if (timer !== undefined) {
      clearTimeout(timer);
    }
    signal?.removeEventListener("abort", abort);
  }
}

function roleNameFromBrief(brief: string): string {
  const match = /^ROLE: (planner|executor|verifier|retro)$/m.exec(brief);
  return match?.[1] ?? "child";
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

export async function runChildSlice(request: ChildSliceRequest): Promise<ChildSliceResult> {
  const stateRoot = resolve(request.stateRoot ?? process.env.WOW_STATE_DIR ?? "/tmp/wow-run");
  const runDir = join(stateRoot, request.runId);
  const logPath = join(runDir, "logs", `${request.sliceId}.log`);
  const packetPath = join(runDir, "packets", `${request.sliceId}-${request.role}.md`);
  const factory = request.sessionFactory ?? defaultFactory;
  let session: WowChildSession | undefined;
  let before: WorkspaceSnapshot | undefined;
  try {
    await mkdir(join(runDir, "logs"), { recursive: true });
    await mkdir(join(runDir, "packets"), { recursive: true });
    before = await snapshotWorkspace(request.workspaceDir);
    session = await factory({ cwd: request.workspaceDir, tools: [...roleTools[request.role]] });
    request.onSession?.(session);
    const brief = roleBrief(request, packetPath);
    await atomicWriteText(packetPath, `${brief}\n`);
    const budget = roleBudgets[request.role];
    await promptWithDeadline(session, brief, budget.seconds * 1000, request.signal);
    const output = session.getLastAssistantText() ?? "";
    const after = await snapshotWorkspace(request.workspaceDir);
    let doneCheckPass = request.doneCheckPass;
    if (request.role === "verifier" && request.doneCheckPass === undefined) {
      doneCheckPass = await runDoneCheck(request.doneCheck ?? request.story.doneCheck, request.workspaceDir);
    }
    const auditInput = {
      workspaceDir: request.workspaceDir,
      guestDir: request.guestDir,
      role: request.role,
      phase: request.phase ?? (request.role === "retro" ? "RETRO" : "EXEC"),
      allowedPaths: request.allowedPaths ?? request.story.allowedPaths,
      selfEditUnlocked: request.selfEditUnlocked ?? false,
      ...(doneCheckPass === undefined ? {} : { doneCheckPass }),
      executorClaimedOk: request.executorClaimedOk ?? request.story.outcome === "OK",
    };
    const audit = await auditSlice(auditInput, before, after);
    const status: ChildSliceStatus = audit.scopeViolation ? "SCOPE_VIOLATION" : "OK";
    const usage = usageFor(session, request.role, request.sliceId);
    await request.onUsage?.(usage);
    await request.onMessage?.({
      customType: "wow_slice_result",
      content: `STATUS: ${status}\n${output}`,
      display: false,
      details: { runId: request.runId, sliceId: request.sliceId, role: request.role, logPath },
    });
    await atomicWriteText(packetPath, `${brief}\n\nOUTPUT\n${output}\n`);
    await atomicWriteText(logPath, `STATUS: ${status}\n${output}\n`);
    return { sliceId: request.sliceId, role: request.role, status, output, audit, logPath };
  } catch (error) {
    const status: ChildSliceStatus = request.signal?.aborted === true ? "ABORTED" : "INFRA_ERROR";
    const message = errorMessage(error);
    await atomicWriteText(logPath, `STATUS: ${status}\n${message}\nLOG: ${logPath}\n`).catch(() => undefined);
    await request.onMessage?.({
      customType: "wow_slice_result",
      content: `STATUS: ${status}\nSLICE: ${request.sliceId}\nROLE: ${request.role}\nERROR: ${message}\nLOG: ${logPath}`,
      display: true,
      details: {
        runId: request.runId,
        sliceId: request.sliceId,
        role: request.role,
        status,
        error: message,
        logPath,
      },
    });
    return { sliceId: request.sliceId, role: request.role, status, output: "", logPath, error: message };
  } finally {
    if (session !== undefined) {
      await session.dispose();
    }
  }
}

interface ManagedSlice {
  sliceId: string;
  controller: AbortController;
  session?: WowChildSession;
  pendingSteers: string[];
  promise: Promise<ChildSliceResult>;
  status: ChildSliceStatus | "DISPATCHED";
  result?: ChildSliceResult;
}

export class WowSliceManager {
  private readonly slices = new Map<string, Map<string, ManagedSlice>>();

  dispatch(request: ChildSliceRequest): DispatchedSlice {
    const controller = new AbortController();
    const runSlices = this.slices.get(request.runId) ?? new Map<string, ManagedSlice>();
    this.slices.set(request.runId, runSlices);
    const entry = {} as ManagedSlice;
    entry.sliceId = request.sliceId;
    entry.controller = controller;
    entry.pendingSteers = [];
    entry.status = "DISPATCHED";
    entry.promise = runChildSlice({
      ...request,
      signal: controller.signal,
      onSession: (session) => {
        entry.session = session;
        request.onSession?.(session);
        for (const message of entry.pendingSteers) {
          void session.steer(message).catch(() => undefined);
        }
        entry.pendingSteers = [];
      },
    }).then((result) => {
      entry.result = result;
      entry.status = result.status;
      return result;
    }, (error: unknown) => {
      const result: ChildSliceResult = {
        sliceId: request.sliceId,
        role: request.role,
        status: "INFRA_ERROR",
        output: "",
        logPath: join(resolve(request.stateRoot ?? process.env.WOW_STATE_DIR ?? "/tmp/wow-run"), request.runId, "logs", `${request.sliceId}.log`),
        error: errorMessage(error),
      };
      entry.result = result;
      entry.status = result.status;
      return result;
    });
    runSlices.set(request.sliceId, entry);
    return {
      sliceId: request.sliceId,
      promise: entry.promise,
      status: () => entry.status,
    };
  }

  async steer(runId: string, sliceId: string, message: string): Promise<ChildSliceStatus | "DISPATCHED" | "QUEUED"> {
    const entry = this.slices.get(runId)?.get(sliceId);
    if (entry === undefined) {
      throw new Error(`Unknown WOW slice ${sliceId}`);
    }
    if (entry.session === undefined) {
      entry.pendingSteers.push(message);
      return "QUEUED";
    }
    await entry.session.steer(message);
    return entry.status;
  }

  async abort(runId: string, sliceId: string): Promise<ChildSliceStatus | "ABORTED"> {
    const entry = this.slices.get(runId)?.get(sliceId);
    if (entry === undefined) {
      throw new Error(`Unknown WOW slice ${sliceId}`);
    }
    entry.controller.abort();
    if (entry.session !== undefined) {
      await entry.session.abort();
    }
    entry.status = "ABORTED";
    return "ABORTED";
  }

  async pause(runId: string): Promise<void> {
    const entries = this.slices.get(runId)?.values() ?? [][Symbol.iterator]();
    for (const entry of entries) {
      if (entry.status !== "DISPATCHED") {
        continue;
      }
      entry.controller.abort();
      if (entry.session !== undefined) {
        await entry.session.abort();
      }
      entry.status = "ABORTED";
    }
  }

  async abortAll(runId: string): Promise<void> {
    await this.pause(runId);
  }

  status(runId: string): Array<{ sliceId: string; status: ChildSliceStatus | "DISPATCHED" }> {
    return [...(this.slices.get(runId)?.values() ?? [])].map((entry) => ({ sliceId: entry.sliceId, status: entry.status }));
  }
}
