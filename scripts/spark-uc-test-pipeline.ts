/**
 * OSS Spark + UC two-agent pipeline.
 *
 * Agent 1 — apply:  reads pending-fixes.md and applies every change to the docs
 * Agent 2 — test:   runs docker compose spark-uc profile, runs pyhive smoke test,
 *                   updates tracker.md with the result
 *
 * Usage:
 *   export CURSOR_API_KEY=cursor_...
 *   npm run spark-uc-test
 *
 * Flags (env vars):
 *   SKIP_APPLY=1   skip the apply agent (docs already updated)
 *   SKIP_TEST=1    skip the test agent (dry-run the apply only)
 */

import { Agent, CursorAgentError } from "@cursor/sdk";
import * as path from "path";

const REPO_ROOT = path.resolve(__dirname, "..");
const API_KEY = process.env.CURSOR_API_KEY;
const SKIP_APPLY = process.env.SKIP_APPLY === "1";
const SKIP_TEST = process.env.SKIP_TEST === "1";

if (!API_KEY) {
  console.error("CURSOR_API_KEY is not set. Export it and retry.");
  process.exit(1);
}

// ─── shared agent config ────────────────────────────────────────────────────

function makeAgent() {
  return Agent.create({
    apiKey: API_KEY!,
    model: { id: "composer-2" },
    local: { cwd: REPO_ROOT },
  });
}

// ─── prompts ────────────────────────────────────────────────────────────────

const APPLY_PROMPT = `\
You are applying a set of documented changes to the sqlit OSS Spark + UC docs.

Instructions:
1. Read the file docs/oss-spark-uc/pending-fixes.md in full.
2. Apply every change listed in that file to the target files listed in each section.
   - Apply ONLY the changes described — do not make additional edits.
   - Follow the find/replace instructions exactly. If an old_string is not found in the
     target file, note it as "not found" in your response but continue with the rest.
3. After applying all changes, reply with a summary table:
   | File | Change | Status |
   listing each change and whether it was applied, skipped (not found), or already current.

Do not run any shell commands. Do not modify pending-fixes.md itself.
`;

const TEST_PROMPT = `\
You are testing whether OSS Spark + OSS Unity Catalog work together in the sqlit test environment.

Environment facts:
- Container runtime: docker or podman (use whichever \`which docker || which podman\` finds)
- Compose file: infra/docker/docker-compose.test.yml
- Target profile: spark-uc
- Thrift Server port: 10000
- UC server port: 8080

Steps:
1. Bring up the spark-uc profile:
   docker compose -f infra/docker/docker-compose.test.yml --profile spark-uc up -d
   (substitute podman compose if docker is not found)

2. Wait for both services to be healthy. Poll with:
   docker compose -f infra/docker/docker-compose.test.yml --profile spark-uc ps
   Retry every 15s, up to 20 retries (~5 min total).
   The spark service healthcheck uses: bash -c "echo > /dev/tcp/localhost/10000"

3. Once healthy, run this Python smoke test inline:
   python3 - <<'EOF'
   from pyhive import hive
   conn = hive.connect("localhost", port=10000, auth="NONE")
   cur = conn.cursor()
   cur.execute("SHOW CATALOGS")
   catalogs = [row[0] for row in cur.fetchall()]
   print("CATALOGS:", catalogs)
   assert "unity" in catalogs, f"FAIL: unity not in {catalogs}"
   cur.execute("SHOW SCHEMAS IN unity")
   schemas = [row[0] for row in cur.fetchall()]
   print("SCHEMAS:", schemas)
   assert "default" in schemas, f"FAIL: default schema not in {schemas}"
   print("PASS")
   EOF

4. Bring down the profile:
   docker compose -f infra/docker/docker-compose.test.yml --profile spark-uc down

5. Update docs/oss-spark-uc/tracker.md:
   - Fill in the results for rows 0c and 0d in the Phase 0 table:
     - 0d status: ✓ done (or ⚠ failed — include the error)
     - 0d result: "SHOW CATALOGS returns ['spark_catalog', 'unity']" (or actual output)
   - Append a new row to the chronology table in docs/oss-spark-uc/chronology.md:
     | [3](chronology-3.md) | 2026-05-11 | Apply pending-fixes + test phase 0d | ✓ pass (or ⚠ fail) |
   - Create docs/oss-spark-uc/chronology-3.md recording:
     - Actions taken (fixes applied, commands run)
     - Results (CATALOGS output, SCHEMAS output)
     - Any errors encountered
     - Next step decided

If the smoke test fails, record the full error in the tracker and chronology-3.md.
Do not retry the test. Just record what happened.
`;

// ─── runner ─────────────────────────────────────────────────────────────────

async function runAgent(name: string, prompt: string): Promise<void> {
  console.log(`\n${"─".repeat(60)}`);
  console.log(`▶ Agent: ${name}`);
  console.log("─".repeat(60));

  const agent = makeAgent();
  try {
    const run = await agent.send(prompt);
    console.log(`  run id: ${(run as any).id ?? "(unknown)"}`);

    for await (const event of run.stream()) {
      if (event.type === "assistant") {
        for (const block of event.message.content) {
          if (block.type === "text") process.stdout.write(block.text);
        }
      }
    }

    const result = await run.wait();
    console.log(`\n\n✓ ${name} finished — status: ${result.status}`);

    if (result.status === "error") {
      console.error(`✗ ${name} ended with status=error`);
      process.exit(2);
    }
  } catch (err) {
    if (err instanceof CursorAgentError) {
      console.error(`✗ ${name} failed to start: ${err.message} (retryable=${err.isRetryable})`);
      process.exit(1);
    }
    throw err;
  } finally {
    await agent[Symbol.asyncDispose]();
  }
}

// ─── main ────────────────────────────────────────────────────────────────────

(async () => {
  console.log("OSS Spark + UC pipeline");
  console.log(`  repo: ${REPO_ROOT}`);
  console.log(`  skip_apply=${SKIP_APPLY}  skip_test=${SKIP_TEST}`);

  if (!SKIP_APPLY) {
    await runAgent("apply — update docs from pending-fixes.md", APPLY_PROMPT);
  } else {
    console.log("\n⏭  SKIP_APPLY=1 — skipping apply agent");
  }

  if (!SKIP_TEST) {
    await runAgent("test — compose up + pyhive smoke test", TEST_PROMPT);
  } else {
    console.log("\n⏭  SKIP_TEST=1 — skipping test agent");
  }

  console.log("\n✓ pipeline complete");
})();
