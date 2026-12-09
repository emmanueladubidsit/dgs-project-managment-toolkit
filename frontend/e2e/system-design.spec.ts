import { execFileSync } from "node:child_process";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";

// A temporary project folder is analysed in a real browser: report, diagram, accepting a finding, a download,
// and the standards re-review. Everything created here is removed afterwards (the stored analysis rows are
// keyed by this folder and capped by the server).
const RUN = `E2E-design ${Date.now()}`;
const REPO = path.join(__dirname, "_tmp_design_repo");
const write = (rel: string, text: string) => {
  mkdirSync(path.dirname(path.join(REPO, rel)), { recursive: true });
  writeFileSync(path.join(REPO, rel), text);
};
let projectId = "";

test.beforeAll(async ({ request }) => {
  rmSync(REPO, { recursive: true, force: true });
  mkdirSync(REPO);
  write("pyproject.toml", '[project]\nname = "demo"\nversion = "0.1.0"\ndependencies = ["fastapi", "psycopg2"]\n');
  write("app/main.py", "from fastapi import FastAPI\napp = FastAPI()\n\n@app.get('/items')\ndef items():\n    return []\n");
  write("docker-compose.yml", "services:\n  db:\n    image: postgres:17\n");
  write("README.md", "# Demo\n");
  execFileSync("git", ["-C", REPO, "init", "-q", "-b", "main"]);
  projectId = (await (await request.post("/api/projects", { data: { name: RUN } })).json()).id;
  const r = await request.put(`/api/projects/${projectId}/connection`, { data: { path: REPO } });
  expect(r.ok()).toBeTruthy();
});

test.afterAll(async ({ request }) => {
  await request.delete(`/api/projects/${projectId}?confirm=${encodeURIComponent(RUN)}`);
  rmSync(REPO, { recursive: true, force: true });
});

test("analyse a project, read the report, accept a finding and download it", async ({ page }) => {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(e.message));
  await page.goto("/system-design");
  await expect(page.getByRole("heading", { name: "System design", level: 1 })).toBeVisible();
  await page.getByLabel("Project to analyse").selectOption({ label: RUN });
  await page.getByLabel("Availability target (%)").fill("99.9");
  await page.getByRole("button", { name: "Analyse design" }).click();

  await expect(page.getByText("Review required.")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("heading", { name: "Checklist" })).toBeVisible();
  await expect(page.getByText("Not determinable").first()).toBeVisible();
  await expect(page.getByText(/A single database instance is a single point of failure/)).toBeVisible();
  await expect(page.getByText(/What your availability target means/)).toBeVisible();
  await expect(page.getByText(/Static analysis only/)).toBeVisible();

  // the diagram canvas renders, and the list is the text alternative
  await expect(page.getByRole("img", { name: /Architecture diagram with \d+ elements/ })).toBeVisible();
  await expect(page.locator(".react-flow__node").first()).toBeVisible();
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(page.getByText(/Application.*→.*PostgreSQL/)).toBeVisible();

  // accepting the authentication finding turns the verdict to Pass and it can be undone
  await page.getByRole("button", { name: /Accept this finding/ }).first().click();
  await page.getByLabel(/Why is this acceptable/).fill("Local-only tool on one machine.");
  await page.getByLabel("Owner").fill("E2E");
  await page.getByRole("button", { name: "Accept finding" }).click();
  await expect(page.getByText(/By E2E on .*: Local-only tool on one machine\./)).toBeVisible();
  await page.getByRole("button", { name: /Remove acceptance/ }).click();
  await expect(page.getByRole("button", { name: /Accept this finding/ }).first()).toBeVisible();

  // a Markdown download
  await page.getByLabel("Format").selectOption("md");
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Download analysis" }).click()]);
  expect(download.suggestedFilename()).toMatch(/\.md$/);

  // the stored run appears in the history
  await page.reload();
  await expect(page.getByText(/Earlier analyses/)).toBeVisible();
  expect(problems).toEqual([]);
});

test("standards re-review compares with the baseline", async ({ page, request }) => {
  const source = { kind: "project", id: projectId };
  const recs = await (await request.post("/api/standards/recommend", { data: { source, agent_targets: ["claude_code"] } })).json();
  const selected = recs.recommendations.map((r: { id: string }) => r.id);
  const opts = { source, agent_targets: ["claude_code"], selected, folder_name: "engineering-standards", pointer_files: [] };
  const preview = await (await request.post("/api/standards/preview", { data: opts })).json();
  const applied = await request.post("/api/standards/apply", { data: { ...opts, confirmation_token: preview.confirmation.token, confirm: true } });
  expect(applied.status()).toBe(201);

  await page.goto("/standards");
  await page.getByLabel("Project to review").selectOption({ label: RUN });
  await page.getByRole("button", { name: "Run review" }).click();
  await expect(page.getByRole("heading", { name: "Re-review and plan progress" })).toBeVisible({ timeout: 60_000 });
  await page.getByRole("button", { name: /Re-review against the baseline/ }).click();
  await expect(page.getByText(/\d+ fixed, \d+ still open, \d+ new\./)).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText(/Plan steps/)).toBeVisible();
  await expect(page.getByText(/Not visible to the review/).first()).toBeVisible();
});
