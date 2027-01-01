import { constants } from "node:fs";
import { mkdir, open, readFile, rename, unlink, writeFile } from "node:fs/promises";
import { dirname, join, resolve, sep } from "node:path";
import { randomUUID } from "node:crypto";

export type WowPhase = "INIT" | "PLAN" | "EXEC" | "VERIFY" | "RETRO" | "DONE" | "BLOCKED";
export type WowRole = "planner" | "executor" | "verifier" | "retro";
export type WowGate = "PENDING" | "PASS" | "FAIL";

export interface WowStory {
  id: string;
  title: string;
  goal: string;
  deps: string[];
  allowedPaths: string[];
  doneCheck: string;
  role: WowRole;
  status: "pending" | "in_progress" | "completed" | "blocked";
  estTurns?: number;
  estS?: number;
  actualS?: number;
  turnsUsed?: number;
  outcome?: "OK" | "PARTIAL" | "BLOCKED";
  packetPath?: string;
  verificationStatus?: "pending" | "completed" | "blocked";
  verificationOutcome?: "OK" | "PARTIAL" | "BLOCKED";
  upstreamClaim?: "OK" | "PARTIAL" | "BLOCKED";
  verifierRejected?: boolean;
  fprEscapes?: number;
}

export interface WowActiveSlice {
  sliceId: string;
  storyId: string;
  role: WowRole;
  allowedPaths: string[];
  startedAt: number;
  turn: number;
  doneCheck: string;
}

export interface WowRunState {
  runId: string;
  phase: WowPhase;
  sprintGoal: string;
  tier: "T1" | "T2" | "T3";
  stories: WowStory[];
  allowedPaths: string[];
  completedReceipts: string[];
  selfEditUnlocked: boolean;
  gate: WowGate;
  version: number;
  createdAt: number;
  updatedAt: number;
  activeSlice?: WowActiveSlice;
}

export interface WowStateStoreOptions {
  stateRoot?: string;
  initialGoal?: string;
  initialTier?: "T1" | "T2" | "T3";
  now?: () => number;
}

const transitions: Readonly<Record<WowPhase, readonly WowPhase[]>> = {
  INIT: ["PLAN", "EXEC", "BLOCKED"],
  PLAN: ["EXEC", "BLOCKED"],
  EXEC: ["VERIFY", "BLOCKED"],
  VERIFY: ["RETRO", "BLOCKED"],
  RETRO: ["DONE", "BLOCKED"],
  DONE: [],
  BLOCKED: ["RETRO", "EXEC"],
};

function delay(ms: number): Promise<void> {
  return new Promise((resolveDelay) => setTimeout(resolveDelay, ms));
}

function errorCode(error: unknown): string | undefined {
  if (typeof error === "object" && error !== null && "code" in error) {
    return String(error.code);
  }
  return undefined;
}

export function createInitialState(
  runId: string,
  options: Pick<WowStateStoreOptions, "initialGoal" | "initialTier" | "now"> = {},
): WowRunState {
  const now = options.now ?? Date.now;
  const timestamp = now();
  return {
    runId,
    phase: "INIT",
    sprintGoal: options.initialGoal ?? "Way of Work",
    tier: options.initialTier ?? "T2",
    stories: [],
    allowedPaths: [],
    completedReceipts: [],
    selfEditUnlocked: false,
    gate: "PENDING",
    version: 0,
    createdAt: timestamp,
    updatedAt: timestamp,
  };
}

export function canTransition(from: WowPhase, to: WowPhase): boolean {
  return transitions[from].includes(to);
}

export function assertRunId(runId: string): string {
  if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(runId)) {
    throw new Error("runId must contain only letters, digits, dot, underscore, or hyphen");
  }
  return runId;
}

export class WowStateStore {
  readonly runId: string;
  readonly statePath: string;
  private readonly lockPath: string;
  private readonly initialGoal: string;
  private readonly initialTier: "T1" | "T2" | "T3";
  private readonly now: () => number;
  private queue: Promise<void> = Promise.resolve();

  constructor(runId: string, options: WowStateStoreOptions = {}) {
    this.runId = assertRunId(runId);
    const stateRoot = options.stateRoot ?? process.env.WOW_STATE_DIR ?? "/tmp/wow-run";
    const root = resolve(stateRoot);
    const runDir = join(root, this.runId);
    if (dirname(runDir) !== root || !runDir.startsWith(root + sep)) {
      throw new Error("runId escapes the WOW state root");
    }
    this.statePath = join(runDir, "state.json");
    this.lockPath = join(runDir, ".state.lock");
    this.initialGoal = options.initialGoal ?? "Way of Work";
    this.initialTier = options.initialTier ?? "T2";
    this.now = options.now ?? Date.now;
  }

  async load(): Promise<WowRunState> {
    try {
      const text = await readFile(this.statePath, "utf8");
      return JSON.parse(text) as WowRunState;
    } catch (error) {
      if (errorCode(error) === "ENOENT") {
        return createInitialState(this.runId, {
          initialGoal: this.initialGoal,
          initialTier: this.initialTier,
          now: this.now,
        });
      }
      throw error;
    }
  }

  async update(mutator: (state: WowRunState) => void | Promise<void>): Promise<WowRunState> {
    const operation = this.queue.then(async () => {
      await mkdir(dirname(this.statePath), { recursive: true });
      const release = await this.acquireLock();
      try {
        const state = await this.load();
        await mutator(state);
        state.version += 1;
        state.updatedAt = this.now();
        await this.writeAtomic(state);
        return state;
      } finally {
        await release();
      }
    });
    this.queue = operation.then(() => undefined, () => undefined);
    return operation;
  }

  async transition(next: WowPhase): Promise<WowRunState> {
    return this.update((state) => {
      if (!canTransition(state.phase, next)) {
        throw new Error(`Invalid WOW transition ${state.phase} -> ${next}`);
      }
      state.phase = next;
    });
  }

  private async acquireLock(): Promise<() => Promise<void>> {
    for (let attempt = 0; attempt < 500; attempt += 1) {
      try {
        const handle = await open(this.lockPath, "wx");
        await handle.close();
        return async () => {
          await unlink(this.lockPath);
        };
      } catch (error) {
        if (errorCode(error) !== "EEXIST") {
          throw error;
        }
        await delay(10);
      }
    }
    throw new Error(`Timed out waiting for ${this.lockPath}`);
  }

  private async writeAtomic(state: WowRunState): Promise<void> {
    const temporary = `${this.statePath}.${process.pid}.${randomUUID()}.tmp`;
    try {
      await writeFile(temporary, `${JSON.stringify(state, null, 2)}\n`, "utf8");
      const handle = await open(temporary, constants.O_RDWR);
      await handle.sync();
      await handle.close();
      await rename(temporary, this.statePath);
    } catch (error) {
      await unlink(temporary).catch(() => undefined);
      throw error;
    }
  }
}
