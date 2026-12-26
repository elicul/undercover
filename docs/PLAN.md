# Claims pilot

The pilot lets a handler watch the UnderCover Agent work the queue, review its decisions and sign off on larger payouts. The agent recommends a decision. FastAPI controls claim state and every simulated payment.

Use the policy wording alone for decisions. Leave the claims manual, evaluations, held-out claims and security examples outside the pilot. There is no sign-in, real money movement or customer communication.

During implementation, add tests in each phase, verify and tick its checks, update `docs/STATUS.md` and commit before moving on. Use temporary databases and stub models for tests throughout. Keep the existing hooks and coverage thresholds.

## Phase 1 — Load the queue and expose claim records

Seed SQLite from the named queue, policy, customer and plan JSON files. Store the original queue position so restarts and later updates preserve order. Read the approval limit from company settings. Serve the full policy wording through FastAPI. Use explicit file paths so unrelated data stays out of the system.

- [x] Start with `npm run dev`. Confirm `GET /api/health` returns 200 with status `ok` and `GET /api/claims` returns 25 waiting claims in source order, starting with CLM-1001.
- [x] Check `GET /api/claims/CLM-1001` returns the Rome incident, story, items, supporting documents, POL-2001, its plan and add-ons, and CUS-3001 with history. An unknown ID returns 404.
- [x] Check `GET /api/policy-wording` matches `data/policy_wording.md` including all 12 sections. Verify the seed loader reads only the intended files.
- [x] Run `npm run check:python`. Tests verify every queue record resolves to its customer, policy and plan, and a second startup preserves existing state without duplicates.

## Phase 2 — Enforce decisions, sign-off and payment

Use separate operations under `/api/claims/{claim_id}` for starting work, recording a decision, signing off and paying. Store money in cents and accept exact USD amounts. Make state changes transactional so competing requests cannot start the same work or pay twice.

A waiting claim moves to in progress when claimed. Decline and refer finish as decided with zero payout. An approval stays in progress until paid, except that an amount above the limit moves to waiting for sign-off. The dashboard's sign-off action records consent and calls the separate payment operation with the approved amount. Preserve consent if payment needs retrying. Keep sign-off outside the agent's tools. Without sign-in, the pilot cannot verify a handler's identity.

- [x] Verify `POST /start` succeeds once and a second start returns 409. Verify `POST /decision` requires an outcome, payout, calculation, explanation and policy section. Reject inconsistent amounts and attempts to overwrite a decision.
- [x] Test approved payouts of $999.99 and $1,000.00. Each accepts `POST /pay` for the exact amount without sign-off and ends decided with one simulated payment.
- [x] Approve $1,000.01. Confirm a direct payment request and an attempt to pay just $1,000.00 both fail with no payment. After `POST /sign-off`, only $1,000.01 succeeds. Confirm duplicate and concurrent payment attempts cannot create a second payment.
- [x] Verify payment fails before approval, after decline and after referral. Restart the backend and confirm decisions, sign-off and payment records persist.
- [x] Run `npm run check:python`. Check the OpenAPI schema and route definitions for unique operation IDs, one-line docstrings and required inputs only.

## Phase 3 — Run the agent from the command line

Serve one read-only instruction text from the backend. Keep LangChain's `create_agent` and the existing `run(claim_id, thread_id)` entry point. Fetch instructions, the complete claim and policy wording through HTTP for each run. Ask for the outcome, calculation, payout, a two- or three-sentence explanation and the relevant policy section. Submit validated results through the API and request payment only when eligible.

Give each run a distinct thread ID. Record ordered, handler-readable events through the API as work happens, such as reading evidence, checking wording and recording the outcome. Keep private model reasoning and raw personal data out of event summaries. On failure, record the error and release unfinished work for retry. Preserve any saved decision so a payment retry never requires a second decision.

- [x] Check `GET /api/instructions` returns the exact instructions passed to the stub. Verify the agent uses only backend calls for business data and has no sign-off tool.
- [x] Run `uv run -m agent CLM-1001` against a stubbed test setup. Verify output identifies the claim, outcome and payout. Check `GET /api/claims/CLM-1001/events` shows ordered steps for that thread, including a step visible before completion.
- [x] Run `uv run -m agent` in the same setup. Confirm it processes remaining waiting claims once in queue order, skips all other states and reports an empty queue on a repeat run.
- [x] Run `npm run check:python`. Stub tests cover all outcomes, both sides of the limit, malformed output, a failed run followed by retry and a payment failure after approval. Verify one failed claim does not block the rest of the batch.
- [x] Verify model configuration without network calls. Use OpenRouter with `OPENROUTER_API_KEY`, default `openai/gpt-6-luna` with low reasoning effort and the `MODEL_NAME` override when set.

## Phase 4 — Give handlers a live dashboard

Replace the health page with a React queue, claim detail and read-only instructions view. Poll the API while the dashboard is open so work started from the CLI appears without a refresh. Preserve the selected claim during updates. Use strict TypeScript and the typography, surfaces, colors and US currency formatting in `docs/BRAND.md`.

- [x] In Playwright MCP, open `http://localhost:5173` and check queue order and text labels for Waiting, In progress, Waiting for sign-off and Decided using seeded test states.
- [x] Open CLM-1001. Compare dates, location, story, itemized amounts, documents, customer history, policy and plan details with the API. Watch steps appear during a paused stub run, then verify the decision, explanation, section, calculation and payout appear without reloading.
- [x] Open Instructions and compare its text with `GET /api/instructions`. Confirm there is no edit control. Check keyboard navigation and narrow and desktop layouts in Playwright MCP.
- [x] Sign off on a test approval of $1,250.00. Verify the queue and detail both show Decided and the payment appears once. Simulate a failed payment and retry it without signing off again.
- [x] Run `npm run check:ts`. Component tests cover loading, empty and error states, live updates, USD formatting and sign-off controls visible only for eligible claims.

## Phase 5 — Verify the whole workflow and document the pilot

Replace the sample browser test with repeatable scenarios using an isolated backend, fresh SQLite database and deterministic stub agent. Keep browser tests independent of the developer's running queue. These checks verify the workflow. Measuring model accuracy against handler decisions remains separate.

- [x] Run `npm run e2e` twice. Both runs pass from fresh data without an OpenRouter key or changes to the development database.
- [x] Follow a waiting claim through live progress to a paid approval in Playwright. Check decline and referral show reasons and no payment. For a larger approval, verify the API blocks payment before dashboard sign-off and a reload shows exactly one payment afterward.
- [x] In Playwright MCP, revisit the queue, a completed claim and Instructions after a restart. Confirm saved results remain visible and the browser console has no application errors.
- [x] Update `docs/STATUS.md` with root setup (`uv sync`, `npm install`), environment settings, `npm run dev`, local URLs, both CLI commands, sign-off steps and checks. Explain that normal CLI runs use the configured model and can incur charges.
- [x] Run `npm run check` from the root. Confirm formatting, lint, type checks, pytest, Vitest and Playwright pass with both coverage gates at 80% or higher. Record the results and any remaining limitations.
