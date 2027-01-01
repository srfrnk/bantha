import { readFile } from "node:fs/promises";

export const MAX_K = 3;
export const MAX_K_HEAVY = 2;

export type WowTier = "T1" | "T2" | "T3";

export interface WowPriors {
  secPerTurnBaseline: number;
  parallelContentionAlpha: number;
  maxParallelKReadonly: number;
  maxParallelKHeavy: number;
  tier1E2eBuffer: number;
  tier2E2eBuffer: number;
  tier3E2eBuffer: number;
}

export interface EstimatorStory {
  id: string;
  title?: string;
  goal?: string;
  label?: string;
  persona?: string;
  deps?: string[];
  writeScope?: string[];
  heavy?: boolean;
  deep?: boolean;
  reads?: number;
  edits?: number;
  checks?: number;
  estTurns?: number;
  estS?: number;
  status?: string;
  outcome?: string;
  actualS?: number;
  turnsUsed?: number;
  scrConflicts?: number;
  isMeta?: boolean;
  chsOk?: boolean;
  upstreamClaim?: string;
  verifierRejected?: boolean;
  downstreamVerifierRejected?: boolean;
  verification?: {
    status?: string;
    rejected?: boolean;
  };
}

export interface MetricsContext {
  now?: number;
  tStart?: number;
  t_start?: number;
  idleS?: number;
  idle_s?: number;
  suspendedS?: number;
  suspended_s?: number;
}

export interface ScheduleResult {
  waves: string[][];
  error?: string;
}

export interface CriticalPathTimes {
  total: number;
  remaining: number;
}

export const DEFAULT_PRIORS: WowPriors = {
  secPerTurnBaseline: 14.0,
  parallelContentionAlpha: 0.25,
  maxParallelKReadonly: 4,
  maxParallelKHeavy: 2,
  tier1E2eBuffer: 1.15,
  tier2E2eBuffer: 1.30,
  tier3E2eBuffer: 1.45,
};

const priorKeys = [
  "sec_per_turn_baseline",
  "parallel_contention_alpha",
  "max_parallel_k_readonly",
  "max_parallel_k_heavy",
  "tier1_e2e_buffer",
  "tier2_e2e_buffer",
  "tier3_e2e_buffer",
] as const;

const priorToCamel: Readonly<Record<(typeof priorKeys)[number], keyof WowPriors>> = {
  sec_per_turn_baseline: "secPerTurnBaseline",
  parallel_contention_alpha: "parallelContentionAlpha",
  max_parallel_k_readonly: "maxParallelKReadonly",
  max_parallel_k_heavy: "maxParallelKHeavy",
  tier1_e2e_buffer: "tier1E2eBuffer",
  tier2_e2e_buffer: "tier2E2eBuffer",
  tier3_e2e_buffer: "tier3E2eBuffer",
};

function hasValue(value: number | undefined): value is number {
  return value !== undefined && value !== null;
}

function pythonRound(value: number): number {
  const floor = Math.floor(value);
  const fraction = value - floor;
  if (fraction === 0.5) {
    return floor % 2 === 0 ? floor : floor + 1;
  }
  return Math.round(value);
}

function round2(value: number): number {
  return pythonRound(value * 100) / 100;
}

function normalizeOutcome(value: string | undefined): string {
  const raw = (value ?? "OK").toUpperCase();
  return raw === "PASS" ? "OK" : raw;
}

export function parseBaselinePriors(text: string): WowPriors {
  const priors = { ...DEFAULT_PRIORS };
  for (const key of priorKeys) {
    const pattern = new RegExp(`\`${key}\`\\s*:\\s*\`([0-9.]+)\``);
    const match = pattern.exec(text);
    if (match?.[1] !== undefined) {
      const value = Number(match[1]);
      if (Number.isFinite(value)) {
        (priors as Record<string, number>)[priorToCamel[key]] = key.startsWith("max_parallel_")
          ? Math.trunc(value)
          : value;
      }
    }
  }
  priors.maxParallelKReadonly = Math.min(MAX_K, Math.trunc(priors.maxParallelKReadonly));
  priors.maxParallelKHeavy = Math.min(MAX_K_HEAVY, Math.trunc(priors.maxParallelKHeavy));
  return priors;
}

export async function loadBaselinePriors(path: string): Promise<WowPriors> {
  try {
    return parseBaselinePriors(await readFile(path, "utf8"));
  } catch (error) {
    if (typeof error === "object" && error !== null && "code" in error && error.code === "ENOENT") {
      return {
        ...DEFAULT_PRIORS,
        maxParallelKReadonly: MAX_K,
        maxParallelKHeavy: Math.min(MAX_K_HEAVY, DEFAULT_PRIORS.maxParallelKHeavy),
      };
    }
    throw error;
  }
}

export function estimateTurns(story: EstimatorStory): number {
  if (hasValue(story.estTurns)) {
    return Math.trunc(story.estTurns);
  }
  const hasSizing = [story.reads, story.edits, story.checks].some((value) => value !== undefined);
  if (!hasSizing) {
    return 6;
  }
  return Math.trunc((story.reads ?? 2) + (story.edits ?? 0) + (story.checks ?? 0) + 3);
}

export function estimateSeconds(story: EstimatorStory, priors: WowPriors = DEFAULT_PRIORS): number {
  if (hasValue(story.estS)) {
    return Math.trunc(story.estS);
  }
  const turns = estimateTurns(story);
  const checkCost = (story.checks ?? 0) * (story.heavy === true ? 25 : 10);
  return pythonRound(turns * priors.secPerTurnBaseline + checkCost);
}

export function sizingWarning(story: EstimatorStory, priors: WowPriors = DEFAULT_PRIORS): string | undefined {
  const turns = estimateTurns(story);
  const seconds = estimateSeconds(story, priors);
  if (turns > 12 || seconds > 180) {
    return `SPLIT_REQUIRED — brutally narrow to 1 file/question <=12 turns / <=180s (got est_s=${seconds}, est_turns=${turns})`;
  }
  return undefined;
}

export function contentionFactor(k: number, alpha = DEFAULT_PRIORS.parallelContentionAlpha): number {
  const count = Math.max(1, Math.trunc(k));
  return count > 1 ? 1 + alpha * (count - 1) : 1;
}

function isDeepOrHeavy(story: EstimatorStory): boolean {
  if (story.heavy === true || story.deep === true) {
    return true;
  }
  const text = [story.persona, story.title, story.goal, story.label].filter(Boolean).join(" ").toLowerCase();
  return text.includes("deep");
}

function isLightScoutOrProbe(story: EstimatorStory): boolean {
  if (isDeepOrHeavy(story)) {
    return false;
  }
  const text = [story.persona, story.title, story.goal, story.label].filter(Boolean).join(" ").toLowerCase();
  if (!text.includes("scout") && !text.includes("probe")) {
    return false;
  }
  const seconds = story.estS ?? 90;
  const turns = story.estTurns ?? 6;
  return seconds <= 90 && turns <= 6;
}

function waveCap(candidate: EstimatorStory, wave: EstimatorStory[], capReadonly: number, capHeavy: number): number {
  if (isDeepOrHeavy(candidate) || wave.some(isDeepOrHeavy)) {
    return Math.min(capHeavy, MAX_K_HEAVY);
  }
  if (isLightScoutOrProbe(candidate) && wave.every(isLightScoutOrProbe)) {
    return Math.min(capReadonly, MAX_K);
  }
  return Math.min(capReadonly, MAX_K_HEAVY);
}

export function scopesOverlap(a: readonly string[], b: readonly string[]): boolean {
  if (a.length === 0 || b.length === 0) {
    return false;
  }
  const left = a.filter(Boolean).map((path) => path.replace(/\/+$/, ""));
  const right = b.filter(Boolean).map((path) => path.replace(/\/+$/, ""));
  return left.some((pa) => right.some((pb) => pa === pb || pa.startsWith(`${pb}/`) || pb.startsWith(`${pa}/`)));
}

export function waveTimerSeconds(
  nodes: readonly EstimatorStory[],
  priors: WowPriors = DEFAULT_PRIORS,
  ece = 1,
): number {
  const hasWrite = nodes.some((node) => (node.writeScope?.length ?? 0) > 0 || node.heavy === true);
  const k = Math.max(1, nodes.length);
  const base = nodes.length === 0 ? 90 : Math.max(...nodes.map((node) => Math.trunc(node.estS ?? 90)));
  const contended = k > 1 ? base * contentionFactor(k, priors.parallelContentionAlpha) : base;
  const scaled = pythonRound(contended * (ece > 1.4 ? ece : 1));
  return Math.max(60, Math.min(hasWrite ? 180 : 90, scaled));
}

export function scheduleWaves(
  nodes: readonly EstimatorStory[],
  priors: WowPriors = DEFAULT_PRIORS,
  uncapped = false,
): ScheduleResult {
  const byId = new Map<string, EstimatorStory>();
  for (const node of nodes) {
    if (byId.has(node.id)) {
      return { waves: [], error: "Duplicate node ID in DAG" };
    }
    byId.set(node.id, node);
  }
  for (const node of nodes) {
    for (const dependency of node.deps ?? []) {
      if (!byId.has(dependency)) {
        return { waves: [], error: `Unknown dependency '${dependency}' referenced by '${node.id}'` };
      }
      if (dependency === node.id) {
        return { waves: [], error: `Self dependency detected on '${node.id}'` };
      }
    }
  }
  const capReadonly = Math.min(MAX_K, Math.max(1, Math.trunc(priors.maxParallelKReadonly)));
  const capHeavy = Math.min(MAX_K_HEAVY, Math.max(1, Math.trunc(priors.maxParallelKHeavy)));
  const remaining = new Set(nodes.map((node) => node.id));
  const scheduled = new Set<string>();
  const waves: string[][] = [];
  while (remaining.size > 0) {
    const ready = nodes.filter((node) => remaining.has(node.id) && (node.deps ?? []).every((dep) => scheduled.has(dep)));
    if (ready.length === 0) {
      const cycle = [...remaining].sort().map((id) => `'${id.replace(/\\/g, "\\\\").replace(/'/g, "\\'")}'`).join(", ");
      return { waves: [], error: `Cycle detected among nodes: [${cycle}]` };
    }
    const wave: string[] = [];
    const waveNodes: EstimatorStory[] = [];
    for (const candidate of ready) {
      if (!uncapped && wave.length >= waveCap(candidate, waveNodes, capReadonly, capHeavy)) {
        continue;
      }
      if (waveNodes.some((existing) => scopesOverlap(candidate.writeScope ?? [], existing.writeScope ?? []))) {
        continue;
      }
      wave.push(candidate.id);
      waveNodes.push(candidate);
    }
    if (wave.length === 0) {
      const fallback = ready[0];
      if (fallback === undefined) {
        return { waves: [], error: "Cycle detected among nodes" };
      }
      wave.push(fallback.id);
      waveNodes.push(fallback);
    }
    waves.push(wave);
    for (const id of wave) {
      remaining.delete(id);
      scheduled.add(id);
    }
  }
  return { waves };
}

function tierBuffer(tier: WowTier, priors: WowPriors): number {
  if (tier === "T1") {
    return priors.tier1E2eBuffer;
  }
  if (tier === "T3") {
    return priors.tier3E2eBuffer;
  }
  return priors.tier2E2eBuffer;
}

export function criticalPathTimes(
  stories: readonly EstimatorStory[],
  waves: readonly (readonly string[])[],
  tier: WowTier,
  priors?: WowPriors,
): CriticalPathTimes {
  const byId = new Map(stories.map((story) => [story.id, story]));
  const effectiveWaves = waves.length === 0 ? stories.map((story) => [story.id]) : waves;
  const rawTotal = effectiveWaves.reduce((sum, wave) => {
    const estimates = wave.map((id) => byId.get(id)).filter((story): story is EstimatorStory => story !== undefined);
    return sum + Math.max(0, ...estimates.map((story) => Math.trunc(story.estS ?? 90)));
  }, 0);
  const rawRemaining = effectiveWaves.reduce((sum, wave) => {
    const estimates = wave
      .map((id) => byId.get(id))
      .filter((story): story is EstimatorStory => story !== undefined && story.status !== "completed");
    return sum + Math.max(0, ...estimates.map((story) => Math.trunc(story.estS ?? 90)));
  }, 0);
  const buffer = priors === undefined ? 1 : tierBuffer(tier, priors);
  return { total: pythonRound(rawTotal * buffer), remaining: pythonRound(rawRemaining * buffer) };
}

export function e2eEstimateWallSeconds(
  stories: readonly EstimatorStory[],
  waves: readonly (readonly string[])[],
  tier: WowTier,
  priors: WowPriors = DEFAULT_PRIORS,
): number {
  return criticalPathTimes(stories, waves, tier, priors).total;
}

export function dampedCalibration(oldValue: number, observedValue: number): number {
  if (!Number.isFinite(oldValue) || !Number.isFinite(observedValue)) {
    throw new Error("Calibration values must be finite");
  }
  return round2(0.7 * oldValue + 0.3 * observedValue);
}

export function dampedE2eCalibration(oldValue: number, observedRatio: number): number {
  if (!Number.isFinite(oldValue) || !Number.isFinite(observedRatio)) {
    throw new Error("Calibration values must be finite");
  }
  const observed = Math.min(2.5, Math.max(0.8, oldValue * round2(observedRatio)));
  return round2(0.7 * oldValue + 0.3 * observed);
}

export function calibrationCandidates(
  stories: readonly EstimatorStory[],
  priors: WowPriors = DEFAULT_PRIORS,
  observedE2eRatio = 1,
  tier: WowTier = "T2",
  history: readonly unknown[] = [{}],
  overlap = false,
): Partial<WowPriors> {
  if (history.length === 0 || overlap) {
    return {};
  }
  const healthy = stories.filter((story) =>
    story.status === "completed" &&
    normalizeOutcome(story.outcome) === "OK" &&
    Boolean(story.turnsUsed),
  );
  const rates = healthy
    .map((story) => (story.actualS ?? 0) / Math.max(1, Math.trunc(story.turnsUsed ?? 1)))
    .sort((a, b) => a - b);
  const updates: Partial<WowPriors> = {};
  if (rates.length > 0) {
    updates.secPerTurnBaseline = dampedCalibration(
      priors.secPerTurnBaseline,
      rates[Math.floor(rates.length / 2)] ?? priors.secPerTurnBaseline,
    );
  }
  const key = tier === "T1" ? "tier1E2eBuffer" : tier === "T3" ? "tier3E2eBuffer" : "tier2E2eBuffer";
  updates[key] = dampedE2eCalibration(tierBuffer(tier, priors), observedE2eRatio);
  return updates;
}

function isMetaNode(story: EstimatorStory): boolean {
  if (story.isMeta !== undefined) {
    return story.isMeta === true;
  }
  const persona = story.persona ?? "";
  return persona === "wow-exec-scrum-master.md" || persona === "wow-qa-peer-critic.md" ||
    persona.startsWith("wow-plan-") || persona.startsWith("wow-fix-") || persona.startsWith("wow-evo-");
}

function hasFprEvidence(story: EstimatorStory): boolean {
  const rejected = story.verification?.rejected === true || story.verifierRejected === true || story.downstreamVerifierRejected === true;
  return rejected && normalizeOutcome(story.upstreamClaim ?? story.outcome) === "OK";
}

export function computeMetrics(
  tasks: readonly EstimatorStory[],
  w0s = 1,
  context: MetricsContext = {},
): Record<string, number | string> {
  const done = tasks.filter((task) => task.status === "completed");
  const now = context.now ?? Date.now() / 1000;
  const tStart = context.tStart ?? context.t_start ?? now;
  const idle = Math.trunc(context.idleS ?? context.idle_s ?? 0);
  const suspended = Math.trunc(context.suspendedS ?? context.suspended_s ?? 0);
  const common = {
    active_duration_s: Math.max(1, pythonRound(Math.max(0, now - tStart) - Math.max(0, idle + suspended))),
    wall_duration_s: Math.max(1, pythonRound(now - tStart)),
    idle_s: idle,
    suspended_s: suspended,
  };
  if (done.length === 0) {
    return { FTR: 1.0, FPR: 0, SCR: 0, ECE: 1.0, CDO: 0.0, CHS: "100%", W0S: w0s, MSS: "100%", FFV: 0, completed: 0, total: tasks.length, ...common };
  }
  const ftr = round2(done.filter((task) => normalizeOutcome(task.outcome) === "OK").length / done.length);
  const fpr = done.filter(hasFprEvidence).length;
  const scr = done.reduce((sum, task) => sum + Math.trunc(task.scrConflicts ?? 0), 0);
  const estimated = done
    .filter((task) => (task.estS ?? 0) > 0)
    .reduce((sum, task) => sum + Math.trunc(task.estS ?? 0), 0);
  const actual = done
    .filter((task) => (task.estS ?? 0) > 0)
    .reduce((sum, task) => sum + Math.trunc(task.actualS ?? 0), 0);
  const ece = estimated > 0 ? round2(actual / estimated) : 1;
  const cdo = round2(done.filter(isMetaNode).length / done.length);
  const chs = Math.round(100 * done.filter((task) => task.chsOk !== false).length / done.length);
  const microOk = done.filter((task) => (task.actualS ?? 0) <= 180 && (task.turnsUsed || task.estTurns || 6) <= 12).length;
  const failedTimes = done
    .filter((task) => ["PARTIAL", "BLOCKED"].includes(normalizeOutcome(task.outcome)))
    .map((task) => Math.trunc(task.actualS ?? 0))
    .sort((a, b) => a - b);
  return {
    FTR: ftr,
    FPR: fpr,
    SCR: scr,
    ECE: ece,
    CDO: cdo,
    CHS: `${chs}%`,
    W0S: w0s,
    MSS: `${Math.round(100 * microOk / done.length)}%`,
    FFV: failedTimes.length === 0 ? 0 : failedTimes[Math.floor(failedTimes.length / 2)] ?? 0,
    completed: done.length,
    total: tasks.length,
    ...common,
  };
}
