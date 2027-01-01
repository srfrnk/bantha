import assert from "node:assert/strict";
import { mkdtemp, readFile, readdir } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import test from "node:test";
import {
  DEFAULT_PRIORS,
  calibrationCandidates,
  computeMetrics,
  contentionFactor,
  criticalPathTimes,
  dampedCalibration,
  dampedE2eCalibration,
  estimateSeconds,
  estimateTurns,
  loadBaselinePriors,
  scheduleWaves,
  sizingWarning,
  waveTimerSeconds,
} from "../extensions/wow/estimator.ts";
import {
  appendSanitizedJsonLine,
  atomicWriteJson,
  lintSanitizedMarkdown,
  sanitizeTelemetry,
} from "../extensions/wow/telemetry.ts";

test("estimator ports reference sizing and contention formulas", () => {
  assert.equal(estimateTurns({ id: "a", reads: 2, edits: 1, checks: 2 }), 8);
  assert.equal(estimateTurns({ id: "a" }), 6);
  assert.equal(estimateSeconds({ id: "a", reads: 2, edits: 1, checks: 2 }), 132);
  assert.equal(estimateSeconds({ id: "a", estS: 0 }), 0);
  assert.equal(contentionFactor(3, 0.25), 1.5);
  assert.equal(waveTimerSeconds([{ id: "a", estS: 30 }]), 60);
  assert.equal(waveTimerSeconds([]), 90);
});

test("critical path and damped calibration match reference arithmetic", () => {
  const stories = [
    { id: "a", estS: 100, status: "pending" },
    { id: "b", estS: 50, status: "completed" },
  ];
  assert.deepEqual(criticalPathTimes(stories, [["a", "b"]], "T2"), { total: 100, remaining: 100 });
  assert.deepEqual(criticalPathTimes(stories, [["a", "b"]], "T2", DEFAULT_PRIORS), { total: 130, remaining: 130 });
  assert.deepEqual(criticalPathTimes(stories, [], "T2"), { total: 150, remaining: 100 });
  assert.equal(scheduleWaves([
    { id: "b", deps: ["a"] },
    { id: "a", deps: ["b"] },
  ]).error, "Cycle detected among nodes: ['a', 'b']");
  assert.equal(sizingWarning({ id: "big", reads: 20 }), "SPLIT_REQUIRED — brutally narrow to 1 file/question <=12 turns / <=180s (got est_s=322, est_turns=23)");
  assert.equal(dampedCalibration(14, 20), 15.8);
  assert.equal(dampedE2eCalibration(1.3, 2), 1.66);
  const candidates = calibrationCandidates([
    { id: "a", estS: 100, actualS: 40, turnsUsed: 2, status: "completed", outcome: "OK" },
  ], DEFAULT_PRIORS, 2, "T2");
  assert.deepEqual(candidates, { secPerTurnBaseline: 15.8, tier2E2eBuffer: 1.66 });
});

test("metrics exclude tasks without estimates from actual-time sums", () => {
  const metrics = computeMetrics([
    { id: "a", estS: 100, actualS: 40, turnsUsed: 2, status: "completed", outcome: "OK" },
    { id: "b", estS: 0, actualS: 1000, status: "completed", outcome: "PARTIAL" },
  ]);
  assert.equal(metrics.ECE, 0.4);
  assert.equal(metrics.FTR, 0.5);
  assert.equal(metrics.FFV, 1000);
  const contextual = computeMetrics([
    { id: "meta", status: "completed", outcome: "OK", estS: 100, actualS: 40, turnsUsed: 2, persona: "wow-plan-test" },
  ], 1, { now: 110, tStart: 100, idleS: 5, suspended_s: 5 });
  assert.equal(contextual.CDO, 1);
  assert.equal(contextual.active_duration_s, 1);
  assert.equal(contextual.wall_duration_s, 10);
  assert.equal(contextual.idle_s, 5);
  assert.equal(contextual.suspended_s, 5);
  assert.deepEqual(calibrationCandidates([
    { id: "a", status: "completed", outcome: "OK", turnsUsed: 2, actualS: 0 },
  ], DEFAULT_PRIORS, 2, "T2", []), {});
  assert.deepEqual(calibrationCandidates([
    { id: "a", status: "completed", outcome: "OK", turnsUsed: 2, actualS: 0 },
  ], DEFAULT_PRIORS, 2, "T2", [{}], true), {});
});

test("guest baseline file supplies calibrated priors", async () => {
  const path = fileURLToPath(new URL("../skills/way-of-work/calibration/wow-baselines.md", import.meta.url));
  const priors = await loadBaselinePriors(path);
  assert.equal(priors.secPerTurnBaseline, 30.02);
  assert.equal(priors.parallelContentionAlpha, 0.25);
  assert.equal(priors.maxParallelKReadonly, 3);
  assert.equal(priors.maxParallelKHeavy, 2);
  assert.equal(priors.tier1E2eBuffer, 1.15);
  assert.equal(priors.tier2E2eBuffer, 1.3);
  assert.equal(priors.tier3E2eBuffer, 1.45);
});

test("telemetry strips sensitive keys, host paths, and identifiers", () => {
  const clean = sanitizeTelemetry({
    project: "secret-project",
    path: "/home/sandbox/.wow",
    note: "container abcdefabcdefab",
  }) as Record<string, unknown>;
  assert.equal(clean.project, "[redacted]");
  assert.equal(clean.path, "[redacted]");
  assert.match(String(clean.note), /\[redacted-id\]/);
  const text = "path /home/sandbox/.wow id abcdefabcdefab GPU A100";
  assert.deepEqual(lintSanitizedMarkdown(text), ["absolute host path", "container or session identifier", "hardcoded GPU or model name"]);
  assert.deepEqual(lintSanitizedMarkdown(text), ["absolute host path", "container or session identifier", "hardcoded GPU or model name"]);
});

test("atomic JSON and concurrent sanitized JSONL writes remain valid", async () => {
  const directory = await mkdtemp(join(tmpdir(), "wow-telemetry-"));
  const jsonPath = join(directory, "calibration.json");
  await atomicWriteJson(jsonPath, { secPerTurnBaseline: 14 });
  assert.deepEqual(JSON.parse(await readFile(jsonPath, "utf8")), { secPerTurnBaseline: 14 });
  const historyPath = join(directory, "history.jsonl");
  await Promise.all(Array.from({ length: 20 }, (_, index) =>
    appendSanitizedJsonLine(historyPath, { sequence: index, path: "/home/sandbox/.wow" }),
  ));
  const lines = (await readFile(historyPath, "utf8")).trim().split("\n");
  assert.equal(lines.length, 20);
  for (const line of lines) {
    const record = JSON.parse(line) as { sequence: number; path: string };
    assert.equal(record.path, "[redacted]");
    assert.equal(typeof record.sequence, "number");
  }
  assert.deepEqual(await readdir(directory), ["calibration.json", "history.jsonl"]);
});
