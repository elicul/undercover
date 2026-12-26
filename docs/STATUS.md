# Claims pilot

The backend, dashboard and command-line agent are implemented. SQLite seeds the 25 claims on first use and keeps decisions, activity and simulated payments across restarts.

## Start the pilot

Use Python 3.12 with uv and Node 26. From the repository root, run these commands on macOS or Windows.

```sh
uv sync
npm install
npm run dev
```

Open [the dashboard](http://localhost:5173) or [the API documentation](http://127.0.0.1:8000/docs). The backend uses `claims.db` in the repository root. Set `CLAIMS_DB` before starting the backend to use a separate database.

## Work claims

Set `OPENROUTER_API_KEY` in the root `.env` file. The default model is `openai/gpt-6-luna` with low reasoning effort. To override it, set `MODEL_NAME`, for example `MODEL_NAME=openrouter/free`. Normal runs send fictional claim records to OpenRouter and may incur charges.

Keep the servers running. In another terminal at the repository root, work one waiting claim with `uv run -m agent CLM-1001` or all waiting claims in order with `uv run -m agent`.

Select a claim to watch progress. Open the records and supporting documents to review the evidence. Instructions shows the read-only agent prompt. A referral is a completed decision with no payment.

For approvals over $1,000.00, select **Waiting for sign-off**, review the amount and choose **Sign off and pay**. If payment fails after consent, use **Retry payment**. A failed assessment normally returns to the queue for another CLI run. An interrupted process or backend outage may leave unfinished work in progress.

## Verification and limits

Run `npm run check` for all checks or `npm run e2e` for Playwright alone. Browser tests use ports 8101 and 5181 and their own temporary database. All automated checks use stub models and require no API key.

Payments are simulated. The backend checks consent and the approved amount, but the pilot has no sign-in and cannot authenticate the person giving consent. Use locally. The agent works from policy wording without the claims manual. Model accuracy against handler decisions has not been evaluated.

The full check passed with 11 pytest tests (98.69% coverage), 3 Vitest tests (97.72% statement coverage) and 1 Playwright scenario.
