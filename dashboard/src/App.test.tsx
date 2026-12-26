import { cleanup, render, screen, fireEvent } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("handles an empty queue", async () => {
  vi.stubGlobal("fetch", () => Response.json([]));
  render(<App />);
  expect(screen.getByText("Loading queue…")).toBeDefined();
  expect(await screen.findByText("No claims")).toBeDefined();
});
it("reports a failed request", async () => {
  vi.stubGlobal("fetch", () => new Response(null, { status: 500 }));
  render(<App />);
  expect(await screen.findByText(/Queue unavailable/)).toBeDefined();
});
it("refreshes activity and retries payment after sign-off", async () => {
  const row = {
    claim_id: "CLM-1001",
    status: "waiting for sign-off",
    summary: "Trip delay",
    amount_claimed: 1250,
    name: "Maya",
  };
  const claim = {
    ...row,
    customer: { name: "Maya", history: [] },
    policy: { policy_id: "POL-1" },
    plan: { name: "First", limit: 2000 },
    benefits: ["Travel"],
    claim_type: "trip_delay",
    items: [{ description: "Hotel", category: "hotel", amount: 1250 }],
    documents: [{ name: "Hotel receipt", type: "receipt", content: "Paid" }],
    decision: { outcome: "approve", payout: 1250, section: "Section 3" },
    paid: null as number | null,
    signed: false,
  };
  let events = 0;
  let payments = 0;
  vi.stubGlobal("fetch", (url: string) => {
    if (url.endsWith("instructions")) return Response.json("Review policy");
    if (url.endsWith("claims")) return Response.json([row]);
    if (url.endsWith("events"))
      return Response.json(events++ ? [{ message: "Recorded" }] : []);
    if (url.endsWith("sign-off")) {
      claim.signed = true;
      claim.status = "in progress";
    }
    if (url.endsWith("pay")) {
      if (!payments++) return new Response(null, { status: 500 });
      claim.paid = 1250;
    }
    return Response.json(claim);
  });
  render(<App />);
  fireEvent.click(await screen.findByText("Sign off and pay $1,250.00"));
  expect(await screen.findByRole("alert")).toBeDefined();
  expect(
    await screen.findByText("Recorded", {}, { timeout: 3000 }),
  ).toBeDefined();
  fireEvent.click(await screen.findByText(/Retry payment/));
  expect(await screen.findByText("Paid $1,250.00")).toBeDefined();
  expect(screen.queryByText(/Sign off and pay/)).toBeNull();
  fireEvent.change(screen.getByRole("combobox"), {
    target: { value: "waiting" },
  });
  fireEvent.click(screen.getByText("Instructions"));
  expect(await screen.findByText("Review policy")).toBeDefined();
  fireEvent.click(screen.getByText("Claims"));
});
