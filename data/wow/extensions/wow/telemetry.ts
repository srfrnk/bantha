import { constants } from "node:fs";
import { mkdir, open, readFile, rename, unlink, writeFile } from "node:fs/promises";
import { dirname, join } from "node:path";
import { randomUUID } from "node:crypto";
import { DEFAULT_PRIORS, dampedCalibration, type WowPriors } from "./estimator.ts";

const sensitiveKeys = new Set([
  "project",
  "projectName",
  "repository",
  "repo",
  "workspace",
  "host",
  "hostname",
  "container",
  "containerId",
  "runDir",
  "run_dir",
  "path",
  "filePath",
  "cwd",
  "sessionId",
  "session_id",
  "sid",
]);

const absolutePathPattern = /\/(?:home|mnt|tmp|opt|usr|var|root|Users|private|workspace|work|repo|project)(?:\/[A-Za-z0-9_.\/-]+)?/g;
const containerIdPattern = /\b[0-9a-fA-F]{12,64}\b/g;
const uuidPattern = /\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b/g;
const lintAbsolutePathPattern = /\/(?:home|mnt|tmp|opt|usr|var|root|Users|private|workspace|work|repo|project)(?:\/[A-Za-z0-9_.\/-]+)?/;
const lintContainerIdPattern = /\b[0-9a-fA-F]{12,64}\b/;
const lintUuidPattern = /\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b/;

function errorCode(error: unknown): string | undefined {
  if (typeof error === "object" && error !== null && "code" in error) {
    return String(error.code);
  }
  return undefined;
}

function delay(ms: number): Promise<void> {
  return new Promise((resolveDelay) => setTimeout(resolveDelay, ms));
}

export function sanitizeTelemetryString(value: string): string {
  return value
    .replace(absolutePathPattern, "[redacted-path]")
    .replace(uuidPattern, "[redacted-id]")
    .replace(containerIdPattern, "[redacted-id]");
}

export function sanitizeTelemetry(value: unknown, key?: string): unknown {
  if (key !== undefined && sensitiveKeys.has(key)) {
    return "[redacted]";
  }
  if (typeof value === "string") {
    return sanitizeTelemetryString(value);
  }
  if (value === null || typeof value === "number" || typeof value === "boolean" || value === undefined) {
    return value;
  }
  if (Array.isArray(value)) {
    return value.map((entry) => sanitizeTelemetry(entry));
  }
  if (typeof value === "object") {
    const result: Record<string, unknown> = {};
    for (const [entryKey, entryValue] of Object.entries(value as Record<string, unknown>)) {
      result[entryKey] = sanitizeTelemetry(entryValue, entryKey);
    }
    return result;
  }
  return String(value);
}

export async function atomicWriteJson(path: string, value: unknown): Promise<void> {
  await mkdir(dirname(path), { recursive: true });
  const temporary = `${path}.${process.pid}.${randomUUID()}.tmp`;
  try {
    await writeFile(temporary, `${JSON.stringify(value, null, 2) ?? "null"}\n`, "utf8");
    const handle = await open(temporary, constants.O_RDWR);
    await handle.sync();
    await handle.close();
    await rename(temporary, path);
  } catch (error) {
    await unlink(temporary).catch(() => undefined);
    throw error;
  }
}

export async function atomicWriteText(path: string, text: string): Promise<void> {
  await mkdir(dirname(path), { recursive: true });
  const temporary = `${path}.${process.pid}.${randomUUID()}.tmp`;
  try {
    await writeFile(temporary, text, "utf8");
    const handle = await open(temporary, constants.O_RDWR);
    await handle.sync();
    await handle.close();
    await rename(temporary, path);
  } catch (error) {
    await unlink(temporary).catch(() => undefined);
    throw error;
  }
}

async function acquireAppendLock(lockPath: string): Promise<() => Promise<void>> {
  for (let attempt = 0; attempt < 500; attempt += 1) {
    try {
      const handle = await open(lockPath, "wx");
      await handle.close();
      return async () => {
        await unlink(lockPath);
      };
    } catch (error) {
      if (errorCode(error) !== "EEXIST") {
        throw error;
      }
      await delay(10);
    }
  }
  throw new Error(`Timed out waiting for ${lockPath}`);
}

export async function appendSanitizedJsonLine(historyPath: string, record: unknown): Promise<void> {
  await mkdir(dirname(historyPath), { recursive: true });
  const release = await acquireAppendLock(`${historyPath}.lock`);
  let handle;
  try {
    const clean = sanitizeTelemetry(record);
    const line = Buffer.from(`${JSON.stringify(clean) ?? "null"}\n`, "utf8");
    handle = await open(historyPath, constants.O_APPEND | constants.O_CREAT | constants.O_WRONLY, 0o600);
    await handle.writeFile(line);
    await handle.sync();
  } finally {
    if (handle !== undefined) {
      await handle.close();
    }
    await release();
  }
}

export async function loadLocalCalibration(guestDir: string): Promise<WowPriors> {
  const path = join(guestDir, ".local", "wow-local-calibration.json");
  try {
    const parsed = JSON.parse(await readFile(path, "utf8")) as Partial<WowPriors>;
    return { ...DEFAULT_PRIORS, ...parsed };
  } catch (error) {
    if (errorCode(error) === "ENOENT") {
      return { ...DEFAULT_PRIORS };
    }
    throw error;
  }
}

export async function updateLocalCalibration(
  guestDir: string,
  updates: Partial<WowPriors>,
): Promise<WowPriors> {
  const current = await loadLocalCalibration(guestDir);
  const next: WowPriors = {
    ...current,
    ...updates,
    maxParallelKReadonly: Math.min(3, Math.max(1, Math.trunc(updates.maxParallelKReadonly ?? current.maxParallelKReadonly))),
    maxParallelKHeavy: Math.min(2, Math.max(1, Math.trunc(updates.maxParallelKHeavy ?? current.maxParallelKHeavy))),
  };
  await atomicWriteJson(join(guestDir, ".local", "wow-local-calibration.json"), next);
  return next;
}

export function lintSanitizedMarkdown(text: string): string[] {
  const violations: string[] = [];
  if (lintAbsolutePathPattern.test(text)) {
    violations.push("absolute host path");
  }
  if (lintUuidPattern.test(text) || lintContainerIdPattern.test(text)) {
    violations.push("container or session identifier");
  }
  const modelPattern = /\b(?:A100|H100|H200|L40S|RTX\s?\d{3,4}|MI(?:200|250|300)|GPT-\d+(?:\.\d+)?|Claude-\d+(?:\.\d+)?|Qwen\d+(?:\.\d+)?|Gemini-\d+(?:\.\d+)?)\b/gi;
  if (modelPattern.test(text)) {
    violations.push("hardcoded GPU or model name");
  }
  return violations;
}

export function dampedUpdate(oldValue: number, observedValue: number): number {
  return dampedCalibration(oldValue, observedValue);
}
