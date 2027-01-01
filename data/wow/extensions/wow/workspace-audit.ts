import { exec, execFile } from "node:child_process";
import { createHash } from "node:crypto";
import { lstat, readdir, readFile } from "node:fs/promises";
import { resolve, relative, sep, isAbsolute } from "node:path";
import type { WowPhase, WowRole } from "./state.ts";

export interface FileFingerprint {
  size: number;
  mtimeMs: number;
  sha256: string;
}

export interface WorkspaceSnapshot {
  git: boolean;
  root: string;
  status: Record<string, string>;
  files: Record<string, FileFingerprint>;
}

export interface WorkspaceDiff {
  created: string[];
  modified: string[];
  deleted: string[];
}

export interface SliceAuditInput {
  workspaceDir: string;
  guestDir: string;
  role: WowRole;
  phase: WowPhase;
  allowedPaths: readonly string[];
  selfEditUnlocked: boolean;
  doneCheckPass?: boolean;
  executorClaimedOk?: boolean;
}

export interface SliceAuditResult {
  diff: WorkspaceDiff;
  violations: string[];
  scopeViolation: boolean;
  fprEscapes: number;
  flags: string[];
}

const ignoredDirectories = new Set(["node_modules", ".venv", "__pycache__", ".git", ".local", "tmp"]);

function errorCode(error: unknown): string | undefined {
  if (typeof error === "object" && error !== null && "code" in error) {
    return String(error.code);
  }
  return undefined;
}

async function exists(path: string): Promise<boolean> {
  try {
    await lstat(path);
    return true;
  } catch (error) {
    if (errorCode(error) === "ENOENT") {
      return false;
    }
    throw error;
  }
}

async function fingerprint(path: string): Promise<FileFingerprint> {
  const [info, content] = await Promise.all([lstat(path), readFile(path)]);
  return {
    size: content.length,
    mtimeMs: info.mtimeMs,
    sha256: createHash("sha256").update(content).digest("hex"),
  };
}

function parseGitStatus(output: string): Record<string, string> {
  const status: Record<string, string> = {};
  for (const line of output.split("\n")) {
    if (line.length < 4) {
      continue;
    }
    const code = line.slice(0, 2);
    let path = line.slice(3);
    const renameAt = path.indexOf(" -> ");
    if (renameAt >= 0) {
      path = path.slice(renameAt + 4);
    }
    if (path.startsWith('"') && path.endsWith('"')) {
      path = path.slice(1, -1);
    }
    status[path] = code;
  }
  return status;
}

async function gitStatus(root: string): Promise<string> {
  return new Promise((resolveStatus, rejectStatus) => {
    execFile("git", ["status", "--porcelain", "-uall"], { cwd: root, encoding: "utf8" }, (error, stdout) => {
      if (error !== null) {
        rejectStatus(error);
        return;
      }
      resolveStatus(stdout);
    });
  });
}

function shouldIgnoreDirectory(path: string, root: string, name: string): boolean {
  if (ignoredDirectories.has(name)) {
    return true;
  }
  if (path === "/tmp" && root !== "/tmp") {
    return true;
  }
  return path === "/proc" || path === "/sys" || path === "/dev";
}

async function walkNonGit(root: string, directory: string, files: Record<string, FileFingerprint>): Promise<void> {
  const entries = await readdir(directory, { withFileTypes: true });
  entries.sort((a, b) => a.name.localeCompare(b.name));
  for (const entry of entries) {
    const absolute = resolve(directory, entry.name);
    if (entry.isSymbolicLink()) {
      continue;
    }
    if (entry.isDirectory()) {
      if (!shouldIgnoreDirectory(absolute, root, entry.name)) {
        await walkNonGit(root, absolute, files);
      }
      continue;
    }
    if (!entry.isFile()) {
      continue;
    }
    const path = relative(root, absolute) || entry.name;
    files[path] = await fingerprint(absolute);
  }
}

export async function snapshotWorkspace(workspaceDir: string): Promise<WorkspaceSnapshot> {
  const root = resolve(workspaceDir);
  const git = await exists(resolve(root, ".git"));
  const status: Record<string, string> = {};
  const files: Record<string, FileFingerprint> = {};
  if (git) {
    const parsed = parseGitStatus(await gitStatus(root));
    for (const [path, code] of Object.entries(parsed)) {
      status[path] = code;
      if (!code.includes("D")) {
        try {
          files[path] = await fingerprint(resolve(root, path));
        } catch (error) {
          if (errorCode(error) !== "ENOENT") {
            throw error;
          }
        }
      }
    }
  } else {
    await walkNonGit(root, root, files);
  }
  return { git, root, status, files };
}

function fingerprintChanged(before: FileFingerprint | undefined, after: FileFingerprint | undefined): boolean {
  if (before === undefined || after === undefined) {
    return before !== after;
  }
  return before.sha256 !== after.sha256 || before.size !== after.size || before.mtimeMs !== after.mtimeMs;
}

export function diffSnapshots(before: WorkspaceSnapshot, after: WorkspaceSnapshot): WorkspaceDiff {
  const diff: WorkspaceDiff = { created: [], modified: [], deleted: [] };
  if (!before.git && !after.git) {
    const paths = new Set([...Object.keys(before.files), ...Object.keys(after.files)]);
    for (const path of [...paths].sort()) {
      const beforeFile = before.files[path];
      const afterFile = after.files[path];
      if (beforeFile === undefined && afterFile !== undefined) {
        diff.created.push(path);
      } else if (beforeFile !== undefined && afterFile === undefined) {
        diff.deleted.push(path);
      } else if (fingerprintChanged(beforeFile, afterFile)) {
        diff.modified.push(path);
      }
    }
    return diff;
  }
  const paths = new Set([
    ...Object.keys(before.status),
    ...Object.keys(before.files),
    ...Object.keys(after.status),
    ...Object.keys(after.files),
  ]);
  for (const path of [...paths].sort()) {
    const beforeCode = before.status[path];
    const afterCode = after.status[path];
    const beforeFile = before.files[path];
    const afterFile = after.files[path];
    if (beforeCode === undefined && afterCode !== undefined) {
      if (afterCode.includes("D")) {
        diff.deleted.push(path);
      } else if (afterCode.includes("??") || afterCode.includes("A")) {
        diff.created.push(path);
      } else {
        diff.modified.push(path);
      }
      continue;
    }
    if (beforeCode !== undefined && afterCode === undefined) {
      if (beforeCode.includes("D")) {
        diff.deleted.push(path);
      } else {
        diff.modified.push(path);
      }
      continue;
    }
    if (afterCode?.includes("D") === true) {
      diff.deleted.push(path);
    } else if (beforeCode !== afterCode || fingerprintChanged(beforeFile, afterFile)) {
      diff.modified.push(path);
    }
  }
  return diff;
}

function isWithin(root: string, candidate: string): boolean {
  const rel = relative(root, candidate);
  return rel === "" || (rel !== ".." && !rel.startsWith(`..${sep}`) && !isAbsolute(rel));
}

function pathAllowed(workspaceDir: string, candidate: string, allowedPaths: readonly string[]): boolean {
  const root = resolve(workspaceDir);
  const absolute = resolve(root, candidate);
  return allowedPaths.some((allowed) => {
    if (allowed === "" || allowed === ".") {
      return isWithin(root, absolute);
    }
    return isWithin(resolve(root, allowed), absolute);
  });
}

function changedPaths(diff: WorkspaceDiff): string[] {
  return [...diff.created, ...diff.modified, ...diff.deleted].sort();
}

export async function auditSlice(input: SliceAuditInput, before: WorkspaceSnapshot, after: WorkspaceSnapshot): Promise<SliceAuditResult> {
  const diff = diffSnapshots(before, after);
  const changed = changedPaths(diff);
  const violations: string[] = [];
  const flags: string[] = [];
  let fprEscapes = 0;
  if ((input.role === "planner" || input.role === "verifier") && changed.length > 0) {
    violations.push("SCOPE_VIOLATION: planner/verifier must remain read-only");
  }
  if (input.role === "executor") {
    for (const path of changed) {
      if (!pathAllowed(input.workspaceDir, path, input.allowedPaths)) {
        violations.push(`SCOPE_VIOLATION: executor write outside allowed paths: ${path}`);
      }
    }
  }
  if (input.role === "retro") {
    for (const path of changed) {
      const absolute = resolve(input.workspaceDir, path);
      if (!isWithin(resolve(input.guestDir), absolute) || input.phase !== "RETRO") {
        violations.push(`SCOPE_VIOLATION: retro may modify only the guest directory during RETRO: ${path}`);
      }
    }
  }
  for (const path of changed) {
    const absolute = resolve(input.workspaceDir, path);
    if (isWithin(resolve(input.guestDir), absolute) && input.phase !== "RETRO" && !input.selfEditUnlocked) {
      violations.push(`SCOPE_VIOLATION: guest directory write while self-edit is locked: ${path}`);
    }
  }
  if (input.role === "verifier" && input.doneCheckPass === false && input.executorClaimedOk === true) {
    fprEscapes = 1;
    flags.push("FPR_ESCAPE");
  }
  return { diff, violations, scopeViolation: violations.length > 0, fprEscapes, flags };
}

export function runDoneCheck(command: string, cwd: string): Promise<boolean> {
  if (command.trim() === "") {
    return Promise.resolve(false);
  }
  return new Promise((resolveCheck) => {
    exec(command, { cwd, timeout: 30000 }, (error) => resolveCheck(error === null));
  });
}
