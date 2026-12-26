import { expect, test } from "@playwright/test";

test("follow the agent and release a larger payout once", async ({
  page,
  request,
}) => {
  await page.goto("/");
  const detail = page.locator("article");
  await expect(detail.getByText("Waiting", { exact: true })).toBeVisible();
  const done = request.post("/api/test/run");
  try {
    await expect(detail.getByText("Assessing coverage and payout")).toBeVisible(
      { timeout: 15000 },
    );
    await expect(detail.getByText("In progress")).toBeVisible();
  } finally {
    await request.post("/api/test/continue");
  }
  await expect(await done).toBeOK();
  await expect(detail.getByText("Paid $420.00")).toBeVisible();
  for (const [id, result] of [
    ["CLM-1002", "decline"],
    ["CLM-1003", "refer"],
  ]) {
    await page.getByRole("button", { name: new RegExp(id) }).click();
    await expect(
      detail.getByText("Review complete. Test result is " + result + "."),
    ).toBeVisible();
    await expect(detail.getByText(/Simulated payment recorded/)).toHaveCount(0);
  }
  await page.getByRole("button", { name: /CLM-1004/ }).click();
  await expect(detail.getByText("Waiting for sign-off")).toBeVisible();
  const pay = () =>
    request.post("/api/claims/CLM-1004/pay", { data: { amount: 1250 } });
  expect((await pay()).status()).toBe(409);
  await page
    .getByRole("button", { name: "Sign off and pay $1,250.00" })
    .click();
  await expect(detail.getByText("Paid $1,250.00")).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: /CLM-1004/ }).click();
  await expect(detail.getByText("Simulated payment recorded")).toHaveCount(1);
  expect((await pay()).status()).toBe(409);
});
