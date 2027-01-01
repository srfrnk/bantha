import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtemp, mkdir, readFile, rm, writeFile } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import {
  auditSlice,
  diffSnapshots,
  runDoneCheck,
  snapshotWorkspace,
} from "../extensions/wow/workspace-audit.ts";

async function git(root: string, args: string[]): Promise<void> {
  execFileSync("git", args, { cwd: root });
}

test("git snapshots detect exact modifications and scope violations", async () => {
  const root = await mkdtemp(join(tmpdir(), "wow-git-"));
  await writeFile(join(root, "file.txt"), "before\n");
  await git(root, ["init", "-q"]);
  await git(root, ["add", "file.txt"]);
  await git(root, ["-c", "user.name=WOW Test", "-c", "user.email=wow@example.invalid", "commit", "-q", "-m", "initial"]);
  const before = await snapshotWorkspace(root);
  await writeFile(join(root, "file.txt"), "after\n");
  const after = await snapshotWorkspace(root);
  assert.deepEqual(diffSnapshots(before, after), { created: [], modified: ["file.txt"], deleted: [] });
  const allowed = await auditSlice({
    workspaceDir: root,
    guestDir: join(root, "guest"),
    role: "executor",
    phase: "EXEC",
    allowedPaths: ["."],
    selfEditUnlocked: false,
  }, before, after);
  assert.equal(allowed.scopeViolation, false);
  const escaped = await auditSlice({
    workspaceDir: root,
    guestDir: join(root, "guest"),
    role: "executor",
    phase: "EXEC",
    allowedPaths: ["other"],
    selfEditUnlocked: false,
  }, before, after);
  assert.equal(escaped.scopeViolation, true);
  const readOnly = await auditSlice({
    workspaceDir: root,
    guestDir: join(root, "guest"),
    role: "planner",
    phase: "PLAN",
    allowedPaths: [],
    selfEditUnlocked: false,
  }, before, after);
  assert.equal(readOnly.scopeViolation, true);
});

test("non-git snapshots detect created modified deleted files and guest locks", async () => {
  const root = await mkdtemp(join(tmpdir(), "wow-plain-"));
  const guest = join(root, "guest");
  await mkdir(guest);
  await writeFile(join(root, "a.txt"), "a");
  await writeFile(join(root, "b.txt"), "b");
  await writeFile(join(guest, "state.ts"), "export const x = 1;\n");
  const before = await snapshotWorkspace(root);
  await rm(join(root, "a.txt"));
  await writeFile(join(root, "b.txt"), "changed");
  await writeFile(join(root, "c.txt"), "created");
  await writeFile(join(guest, "state.ts"), "export const x = 2;\n");
  const after = await snapshotWorkspace(root);
  assert.deepEqual(diffSnapshots(before, after), {
    created: ["c.txt"],
    modified: ["b.txt", "guest/state.ts"],
    deleted: ["a.txt"],
  });
  const locked = await auditSlice({
    workspaceDir: root,
    guestDir: guest,
    role: "executor",
    phase: "EXEC",
    allowedPaths: ["."],
    selfEditUnlocked: false,
  }, before, after);
  assert.equal(locked.scopeViolation, true);
  const unlocked = await auditSlice({
    workspaceDir: root,
    guestDir: guest,
    role: "executor",
    phase: "EXEC",
    allowedPaths: ["."],
    selfEditUnlocked: true,
  }, before, after);
  assert.equal(unlocked.scopeViolation, false);
});

test("path escapes and deterministic FPR evidence are enforced", async () => {
  const root = await mkdtemp(join(tmpdir(), "wow-scope-"));
  const before = await snapshotWorkspace(root);
  await writeFile(join(root, "outside.txt"), "outside");
  const after = await snapshotWorkspace(root);
  const result = await auditSlice({
    workspaceDir: root,
    guestDir: join(root, "guest"),
    role: "executor",
    phase: "EXEC",
    allowedPaths: ["src"],
    selfEditUnlocked: false,
  }, before, after);
  assert.equal(result.scopeViolation, true);
  const verifier = await auditSlice({
    workspaceDir: root,
    guestDir: join(root, "guest"),
    role: "verifier",
    phase: "VERIFY",
    allowedPaths: [],
    selfEditUnlocked: false,
    doneCheckPass: false,
    executorClaimedOk: true,
  }, before, before);
  assert.equal(verifier.fprEscapes, 1);
  assert.deepEqual(verifier.flags, ["FPR_ESCAPE"]);
  assert.equal(await runDoneCheck("exit 0", root), true);
  assert.equal(await runDoneCheck("exit 1", root), false);
});
