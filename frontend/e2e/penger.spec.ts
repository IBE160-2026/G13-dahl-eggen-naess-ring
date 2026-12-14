// Surface 17 «Banken» and the interest chip (spec 3.1), in all three browsers against the
// compose stack. The bank test plays on a copy of the seeded life `ci-resultat`
// (`copySeededLife`, #339): January, with half the pengegave (9 500 kr) in savings. Its test
// content has no unexpected expenses, so February's interest is the same in every run. The
// Penger tab opens /penger: the accounts, January's transactions and the
// transfer. The current account is empty, so the transfer starts on «Til brukskontoen»;
// an amount above the savings is refused at the field with the engine's range and keeps
// what was typed, and 1 000 kr moves, clears the field and keeps its focus, with the newest
// row first. «Fortsett til februar» credits the savings interest: «Denne måneden»
// shows «+n kr rente», and its (i) opens the interest sheet whose last line is the same
// amount. The bank and the hub with the chip and the sheet are checked at every width with
// axe, for horizontal scroll and for the one live region. At 320 px a cloned account row
// with a 40+ letter title and sub breaks both inside the word, keeps its long amount on one
// line at the right and causes no horizontal scroll (#466); at 390 px the real rows' titles
// stay on one line. Each bank row has its «Hvorfor?»
// (Story 9.1): the move is explained by its rule, and February's interest by its rule and
// the January choice that put the money in savings, with the same amount as the row; the
// bank is checked again with the interest's explanation open.
//
// Under the event gate (#339), on a copy of the seeded life `ci-hendelse`: the bank stays
// reachable while April's E-004 «Skjermen sprakk» waits, 2 500 kr is moved to the current
// account, and the 2 500 kr repair is pickable and paid from it.
//
// The BSU (spec 3.2): 6 000 kr back to the current account, then «Til BSU» puts 2 000 kr
// in and opens the BSU row and «Ta ut hele BSU-en». With the year's deposits set to 26 000
// kr, a 3 000 kr deposit is cut to 1 500 kr: the note says so, and «Til BSU» is locked
// with the cap's reason. The withdrawal's confirm sheet shows the payout; confirming
// closes it, puts focus on the accounts' heading, reads the BSU row «Avsluttet» and locks
// «Til BSU» with «BSU-en er avsluttet.». The bank and the sheet are checked at every width.
import { expect, test, type Locator, type Page } from "@playwright/test";
import {
  copySeededLife,
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  setBsuDeposited,
  waitForAnimations,
  watchRequests,
  WIDTHS,
} from "./helpers";

const NBSP = " ";

function uniqueEmail(): string {
  return `e2e.penger.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

/** Signs up, saves the whole gift and closes its result; returns the address. */
async function throughTheGift(page: Page): Promise<string> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  await page.goto("/hjem");
  // A full-screen gate: no tabs (Story 3.1).
  await expect(page.getByRole("radio", { name: /Spare til noe stort/ })).toBeVisible();
  await expect(page.getByRole("navigation", { name: "Hovedmeny" })).toHaveCount(0);
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeFocused();
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Du har fått / })).toBeFocused();
  await page.getByRole("button", { name: /Sett alt på sparekontoen/ }).click();
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
  return email;
}

/** Signs up and gets a copy of the life of the seeded user `seeded`, shown on /hjem. */
async function withSeededLife(page: Page, seeded: string): Promise<void> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  copySeededLife(email, seeded);
  await page.goto("/hjem");
}

/** A bank row's own line (key, text, amount), without the «Hvorfor?» under it. */
function rowLine(row: Locator): Locator {
  return row.locator(":scope > div").first();
}

/** The kroner in an engine text such as «18 000 kr» (for comparing two texts only). */
function kroner(text: string): number {
  return Number(text.replace(/[^\d]/g, ""));
}

test("the bank moves money, refuses at the field, and the hub shows the interest", async ({
  page,
  baseURL,
}) => {
  // Three surfaces at four widths with axe.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  await withSeededLife(page, "ci-resultat");
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();

  // Hjem shows the tabs: only the built areas (Mobil since Story 5.1, Jobb since 6.3, Plan
  // since 6.1), never an unbuilt one.
  await page.setViewportSize({ width: 390, height: 800 });
  const tabs = page.getByRole("navigation", { name: "Hovedmeny" }).locator("visible=true");
  await expect(tabs.getByRole("link")).toHaveText(["Hjem", "Plan", "Mobil", "Jobb", "Penger"]);
  await tabs.getByRole("link", { name: "Penger" }).click();

  await expect(page).toHaveURL(/\/penger$/);
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();
  await expect(page).toHaveTitle("Banken · LifeMode");
  const accounts = page.getByRole("region", { name: "Kontoene dine" }).getByRole("listitem");
  const savings = 9500;
  await expect(accounts).toHaveText([/^Brukskonto.*\D0\s+kr$/, /^Sparekonto.*\D9\s+500\s+kr$/]);
  // Newest first: what was spent, what was saved, then the pengegave.
  const month = page.getByRole("region", { name: "Januar" });
  await expect(month.getByRole("listitem")).toContainText([
    "Kjøp",
    "Flyttet til sparekontoen",
    "Penger inn",
  ]);

  const toCurrent = page.getByRole("button", { name: "Til brukskontoen" });
  await expect(toCurrent).toHaveAttribute("aria-pressed", "true");
  const field = page.getByRole("textbox", { name: "Beløp å flytte" });
  const range = `1${NBSP}kr til ${savings.toLocaleString("nb-NO").replace(/\s/g, NBSP)}${NBSP}kr`;
  await expect(field).toHaveAccessibleDescription(`Fra ${range}`);
  await checkEveryWidth(page);

  // An account row never widens its card (#466), whatever the font: at 320 px a cloned row
  // with a one-word title and sub of 40+ letters and a long amount breaks the text inside
  // its column, keeps the amount on one line at the right, and causes no horizontal scroll.
  await page.setViewportSize({ width: 320, height: 800 });
  const fit = await accounts.first().evaluate((first) => {
    // A real row with a sub line, so the clone keeps the real `.title` and `.sub` spans.
    const row = Array.from(first.parentElement!.children).find(
      (item) => item.children[1]?.children.length === 2,
    );
    if (!row) throw new Error("No account row with a sub line to clone");
    const clone = row.cloneNode(true) as HTMLElement;
    clone.dataset.e2eClone = "";
    const [, text, amount] = Array.from(clone.children) as HTMLElement[];
    const [title, sub] = Array.from(text.children) as HTMLElement[];
    title.textContent = "Nedbetalingsplanforlengelsesavtaledokumentasjon";
    sub.textContent = "Kredittkortsperringsoppfølgingsbekreftelsesmelding";
    amount.textContent = "−1 234 567 890 kr";
    row.parentElement!.append(clone);
    const list = row.parentElement!.getBoundingClientRect();
    const height = (element: Element) => element.getBoundingClientRect().height;
    const [, originalText, originalAmount] = Array.from(row.children);
    const [originalTitle, originalSub] = Array.from(originalText.children);
    return {
      amountLines: Math.round(height(amount) / height(originalAmount)),
      amountGap: Math.abs(amount.getBoundingClientRect().right - list.right),
      titleLines: Math.round(height(title) / height(originalTitle)),
      subLines: Math.round(height(sub) / height(originalSub)),
    };
  });
  // One line for the amount, flush with the list's right edge; the title and sub broke.
  expect(fit.amountLines).toBe(1);
  expect(fit.amountGap).toBeLessThan(1);
  expect(fit.titleLines).toBeGreaterThan(1);
  expect(fit.subLines).toBeGreaterThan(1);
  await expectNoHorizontalScroll(page);
  await page.evaluate(() => document.querySelector("[data-e2e-clone]")?.remove());
  await expect(accounts).toHaveCount(2);
  // At 390 px the real rows break nothing: each title is one line high.
  await page.setViewportSize({ width: 390, height: 800 });
  const titleOverhang = await accounts.evaluateAll((rows) =>
    rows.map((row) => {
      const title = row.children[1].children[0];
      const lineHeight = parseFloat(getComputedStyle(title).lineHeight);
      return Math.abs(title.getBoundingClientRect().height - lineHeight);
    }),
  );
  expect(titleOverhang).toHaveLength(2);
  for (const overhang of titleOverhang) expect(overhang).toBeLessThanOrEqual(1);

  // The current account is empty: that direction opens no field.
  await page.getByRole("button", { name: "Til sparekontoen" }).click();
  await expect(field).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Flytt" })).toHaveAccessibleDescription(
    "Du har ingen penger å flytte herfra.",
  );
  await toCurrent.click();

  // Above the savings: refused at the field, which keeps what was typed.
  await field.fill(String(savings + 1));
  await page.getByRole("button", { name: "Flytt" }).click();
  await expect(field).toHaveAttribute("aria-invalid", "true");
  await expect(field).toHaveValue(String(savings + 1));
  await expect(field).toHaveAccessibleDescription(`Fra ${range} Velg et beløp fra ${range}.`);
  await expect(field).toBeFocused();
  await checkEveryWidth(page);
  await page.setViewportSize({ width: 390, height: 800 });

  // A client check: nothing is sent.
  await field.fill("12,5");
  await field.press("Enter");
  await expect(field).toHaveAccessibleDescription(
    `Fra ${range} Skriv beløpet i hele kroner, uten øre.`,
  );

  // 1 000 kr to the current account.
  await field.fill("1 000");
  await page.getByRole("button", { name: "Flytt" }).click();
  await expect(field).toHaveValue("");
  await expect(field).toBeFocused();
  await expect(field).not.toHaveAttribute("aria-invalid");
  await expect(accounts.first()).toHaveText(/1 000 kr$/);
  await expect(rowLine(month.getByRole("listitem").first())).toHaveText(
    `Flyttet til brukskontoen1${NBSP}000${NBSP}kr`,
  );
  // The move's «Hvorfor?» names its rule; a transfer is never a choice.
  const moveWhy = month.getByRole("listitem").first().getByRole("button", { name: "Hvorfor?" });
  await moveWhy.press("Enter");
  await expect(moveWhy).toHaveAttribute("aria-expanded", "true");
  await expect(moveWhy).toBeFocused();
  await expect(
    page.locator(`[id="${await moveWhy.getAttribute("aria-controls")}"]`).getByRole("listitem"),
  ).toHaveText(["Du flyttet pengene selv mellom kontoene dine."]);

  await tabs.getByRole("link", { name: "Hjem" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
  // January opened before anything was saved, so no interest chip.
  const thisMonth = page.getByRole("region", { name: "Denne måneden" });
  await expect(thisMonth.getByRole("button")).toHaveCount(0);

  // February: the interest on what was in savings when it opened.
  await page.getByRole("button", { name: /Fortsett til februar/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, februar" })).toBeFocused();
  const chip = thisMonth.getByRole("button", { name: /^\+\d+\s+kr rente$/ });
  await expect(chip).toBeVisible();
  const earned = kroner((await chip.textContent())!);
  await checkEveryWidth(page);
  await page.setViewportSize({ width: 390, height: 800 });
  // A real click: with continue.spec.ts, the only real-browser WebKit check of #269. Keep it.
  await chip.click();
  const sheet = page.getByRole("dialog", { name: "Rente" });
  await expect(sheet).toBeVisible();
  await waitForAnimations(page);
  const lines = sheet.getByRole("listitem");
  await expect(lines).toHaveCount(4);
  await expect(lines.nth(1)).toHaveText(`× 2,87${NBSP}%`);
  await expect(lines.nth(2)).toHaveText("÷ 12 måneder");
  const basis = savings - 1000;
  expect(kroner((await lines.nth(0).textContent())!)).toBe(basis);
  // «=» when basis × 2,87 % ÷ 12 is whole kroner, else «≈» (UX-DR16).
  const sign = (basis * 287) % 120_000 === 0 ? "=" : "≈";
  await expect(lines.nth(3)).toHaveText(`${sign} ${earned}${NBSP}kr denne måneden`);
  await expect(sheet).toContainText("Vil du ha mer? Spar mer");
  await expect(sheet.getByRole("link")).toHaveCount(0);
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
  }
  await sheet.getByRole("button", { name: "Skjønner" }).click();
  await expect(chip).toBeFocused();

  // The bank lists the interest as February's newest row.
  await tabs.getByRole("link", { name: "Penger" }).click();
  const february = page.getByRole("region", { name: "Februar" });
  const interestRow = february.getByRole("listitem").first();
  await expect(rowLine(interestRow)).toHaveText(`Rente du har fått+${earned}${NBSP}kr`);
  // Its «Hvorfor?»: the rule, then the one choice whose money earned it, with the row's
  // amount (Story 9.1). The savings came from the gift's choice; the moves kept its cause.
  const why = interestRow.getByRole("button", { name: "Hvorfor?" });
  await why.press("Enter");
  await expect(why).toHaveAttribute("aria-expanded", "true");
  await expect(why).toBeFocused();
  await expect(
    page.locator(`[id="${await why.getAttribute("aria-controls")}"]`).getByRole("listitem"),
  ).toHaveText([
    `Banken betaler 2,87${NBSP}% rente i året på pengene på sparekontoen. Hver måned får du en tolvdel.`,
    `I januar valgte du «Spar halvparten, bruk resten»., +${earned}${NBSP}kr`,
  ]);
  await checkEveryWidth(page);
  await page.setViewportSize({ width: 390, height: 800 });
  await why.press("Enter");
  await expect(why).toHaveAttribute("aria-expanded", "false");
  await expect(why).toBeFocused();

  expect(requests.offOrigin).toEqual([]);
});

test("the bank is reachable under the event gate, and moved money pays the event's option", async ({
  page,
  baseURL,
}) => {
  const requests = watchRequests(page, baseURL!);
  await page.setViewportSize({ width: 390, height: 800 });
  await withSeededLife(page, "ci-hendelse");
  const event = page.getByRole("heading", { level: 1, name: "Hva gjør du?" });
  await expect(event).toBeFocused();

  // The tabs lead from the gate to the bank, and a reload stays there.
  const tabs = page.getByRole("navigation", { name: "Hovedmeny" }).locator("visible=true");
  await tabs.getByRole("link", { name: "Penger" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();
  await expect(page).toHaveURL(/\/penger$/);

  const accounts = page.getByRole("region", { name: "Kontoene dine" }).getByRole("listitem");
  const field = page.getByRole("textbox", { name: "Beløp å flytte" });
  await expect(accounts).toHaveText([/^Brukskonto.*\D0\s+kr$/, /^Sparekonto.*9\s+569\s+kr$/]);
  await field.fill("2500");
  await page.getByRole("button", { name: "Flytt" }).click();
  await expect(field).toHaveValue("");
  await expect(accounts).toHaveText([/2\s+500\s+kr$/, /7\s+069\s+kr$/]);
  // Both accounts hold money now, so the bank starts on the first direction again.
  await page.reload();
  await expect(page.getByRole("button", { name: "Til sparekontoen" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );

  // The event still waits, and the repair takes the money that was moved.
  await tabs.getByRole("link", { name: "Hjem" }).click();
  await expect(event).toBeFocused();
  const repair = page.getByRole("button", { name: /Reparere skjermen nå/ });
  await expect(repair).not.toHaveAttribute("aria-disabled");
  await repair.click();
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, april" })).toBeFocused();
  await tabs.getByRole("link", { name: "Penger" }).click();
  await expect(accounts).toHaveText([/^Brukskonto.*\D0\s+kr$/, /7\s+069\s+kr$/]);
  expect(requests.offOrigin).toEqual([]);
});

test("the BSU takes a deposit, cuts one to the year's cap and is withdrawn whole", async ({
  page,
  baseURL,
}) => {
  test.slow();
  const requests = watchRequests(page, baseURL!);
  const email = await throughTheGift(page);
  await page.setViewportSize({ width: 390, height: 800 });
  const tabs = page.getByRole("navigation", { name: "Hovedmeny" }).locator("visible=true");
  await tabs.getByRole("link", { name: "Penger" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();

  const field = page.getByRole("textbox", { name: "Beløp å flytte" });
  const flytt = page.getByRole("button", { name: "Flytt" });
  const toBsu = page.getByRole("button", { name: "Til BSU" });
  const accounts = page.getByRole("region", { name: "Kontoene dine" }).getByRole("listitem");
  const withdraw = page.getByRole("button", { name: "Ta ut hele BSU-en" });
  await field.fill("6000");
  await flytt.click();
  await expect(accounts.first()).toHaveText(/6 000 kr$/);
  await expect(withdraw).toHaveCount(0);

  // The first deposit opens the BSU.
  await toBsu.click();
  await expect(toBsu).toHaveAttribute("aria-pressed", "true");
  await expect(field).toHaveAccessibleDescription(
    `Fra 1${NBSP}kr til 6${NBSP}000${NBSP}kr. Igjen av årets BSU-tak: 27${NBSP}500${NBSP}kr.`,
  );
  await field.fill("2000");
  await flytt.click();
  await expect(field).toHaveValue("");
  await expect(field).toBeFocused();
  await expect(accounts).toHaveCount(3);
  await expect(accounts.nth(2)).toHaveText(`BSUGir 5,61${NBSP}% rente i året2${NBSP}000${NBSP}kr`);
  const month = page.getByRole("region", { name: "Januar" });
  await expect(rowLine(month.getByRole("listitem").first())).toHaveText(
    `Satt inn på BSU2${NBSP}000${NBSP}kr`,
  );
  await expect(withdraw).toBeVisible();
  await checkEveryWidth(page);
  await page.setViewportSize({ width: 390, height: 800 });

  // 1 500 kr left of the cap: a 3 000 kr deposit is cut, and the note says so.
  setBsuDeposited(email, 26_000);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();
  await toBsu.click();
  await field.fill("3000");
  await flytt.click();
  const note = `Årets BSU-tak er nådd. Bare 1${NBSP}500${NBSP}kr fikk plass, og 1${NBSP}500${NBSP}kr ble igjen på brukskontoen.`;
  await expect(page.getByRole("paragraph").filter({ hasText: note })).toBeVisible();
  await expect(field).toHaveCount(0);
  await expect(flytt).toHaveAccessibleDescription("Årets BSU-tak er brukt opp.");
  await expect(accounts.nth(2)).toHaveText(/3 500 kr$/);
  await checkEveryWidth(page);
  await page.setViewportSize({ width: 390, height: 800 });

  // The withdrawal: the confirm sheet, safe first, then the BSU closes.
  await withdraw.press("Enter");
  const sheet = page.getByRole("dialog", { name: "Ta ut hele BSU-en?" });
  await expect(sheet).toBeVisible();
  await expect(sheet.getByRole("definition").first()).toHaveText(`3${NBSP}500${NBSP}kr`);
  await expect(sheet).toContainText("BSU-en avsluttes for resten av spillet.");
  await expect(sheet.getByRole("button", { name: /Avbryt|Ta ut hele BSU-en/ })).toHaveText([
    "Avbryt",
    "Ta ut hele BSU-en",
  ]);
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
  }
  await page.setViewportSize({ width: 390, height: 800 });
  // While it saves the sheet can't be closed, however many times Esc is pressed (a browser
  // closes a dialog that only prevents `cancel` on the third).
  let release: () => void = () => {};
  const held = new Promise<void>((resolve) => (release = resolve));
  await page.route("**/api/game/actions", async (route) => {
    await held;
    await route.continue();
  });
  await sheet.getByRole("button", { name: "Ta ut hele BSU-en" }).click();
  await expect(sheet.getByRole("button", { name: "Lagrer …" })).toBeVisible();
  // The dialog's close events are counted: a guard that failed would close it and the sheet
  // would open it again, which toBeVisible alone can't tell from never closing.
  await page.evaluate(() => {
    const counted = window as Window & { sheetCloses?: number };
    counted.sheetCloses = 0;
    document.querySelector("dialog[open]")?.addEventListener("close", () => {
      counted.sheetCloses = (counted.sheetCloses ?? 0) + 1;
    });
  });
  for (let press = 0; press < 4; press += 1) await page.keyboard.press("Escape");
  const close = sheet.getByRole("button", { name: "Lukk" });
  await expect(close).toHaveAttribute("aria-disabled", "true");
  // force: Playwright waits for an aria-disabled button to unlock, and offline it would.
  await close.click({ force: true });
  await page.mouse.click(5, 5);
  await expect(sheet).toBeVisible();
  expect(await page.evaluate(() => (window as Window & { sheetCloses?: number }).sheetCloses)).toBe(
    0,
  );
  await expectNoSeriousAxeFindings(page);
  release();
  await expect(sheet).toBeHidden();
  await page.unroute("**/api/game/actions");
  await expect(page.getByRole("heading", { level: 2, name: "Kontoene dine" })).toBeFocused();
  await expect(accounts.nth(2)).toHaveText(`BSUAvsluttet0${NBSP}kr`);
  await expect(withdraw).toHaveCount(0);
  await expect(rowLine(month.getByRole("listitem").first())).toHaveText(
    `Tatt ut av BSU3${NBSP}500${NBSP}kr`,
  );
  await toBsu.click();
  await expect(flytt).toHaveAccessibleDescription("BSU-en er avsluttet.");
  await checkEveryWidth(page);

  expect(requests.offOrigin).toEqual([]);
});
