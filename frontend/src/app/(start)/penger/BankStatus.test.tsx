// /penger through the real game store (Story 3.1): the bank, the transfer and its refusals,
// and the gates that send the player to /hjem. The client's calls are mocked as in
// HjemStatus.test.tsx.
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import {
  AMOUNT_TOO_LARGE_MESSAGE,
  costStoppedMessage,
  optionTakenMessage,
  MOPED_SOLD_MESSAGE,
  MOVED_MESSAGE,
  NOT_MOVED_MESSAGE,
  OFFLINE_MESSAGE,
  OTHER_DEVICE_MESSAGE,
  STILL_TRYING_MESSAGE,
  TRANSPORT_MESSAGE,
} from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { ACTIVITIES_LABEL } from "@/features/explain/SavingsPanel";
import { UPCOMING_LABEL } from "@/features/explain/UpcomingCosts";
import { WHY_LABEL } from "@/shared/ui/Why/Why";
import {
  BANK,
  COMPLETED_VIEW,
  EMPTY_SOURCE_REASON,
  EVENT_ENVELOPE,
  EXPERIENCE,
  HUB_VIEW,
  NEW_COPY,
  NEW_COPY_2,
  NONE_ENVELOPE,
  SETUP_ENVELOPE,
  BSU_TEXTS,
  LAST_MONTH_LOCK,
  LAST_MONTH_VIEW,
  LATE_COSTS,
  MOPED_OFFERS,
  OWNED_MOPED,
  SPENDING_TEXTS,
  bank,
  envelope,
  kr,
  withBsu,
  withCosts,
  withMoped,
  withNewRows,
  plain,
  withOption,
  withSpending,
  withSeenDisclosures,
} from "@/shared/test/fixtures/envelopes";

const NBSP = " ";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const getGameAnswer = vi.fn<() => Promise<GameApiResult>>();
const markDisclosureSeen =
  vi.fn<(body: { disclosure_id: string }) => Promise<{ kind: "ok"; data: undefined }>>();
const postAction = vi.fn<(body: GameRequest) => Promise<GameApiResult>>();
vi.mock("@/shared/api/client", async () => {
  const store = await import("@/shared/api/store");
  const sequenced = async (answer: Promise<GameApiResult>) => {
    const seq = store.nextSeq();
    return { ...(await answer), seq };
  };
  return {
    getGame: async () => {
      await store.actionSettled();
      const result = await sequenced(getGameAnswer());
      if (result.kind === "ok" && store.acceptEnvelope(result.data, result.seq)) {
        store.setChrome(null);
      }
      return result;
    },
    fetchGame: () => sequenced(getGameAnswer()),
    postAction: (body: GameRequest) => sequenced(postAction(body)),
    markDisclosureSeen: (body: { disclosure_id: string }) => markDisclosureSeen(body),
  };
});

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { BankStatus } = await import("./BankStatus");
const { reset } = await import("@/shared/api/reset");
const { retryNow } = await import("@/shared/api/game");

const HUB_ENVELOPE = envelope(HUB_VIEW);
/** The dumped bank's savings direction (ci-resultat): the half-saved gift. */
const SAVINGS = BANK.directions.find((d) => d.source === "savings")!;
/** January's explanations (ci-resultat), oldest row first. */
const EXPLAIN = HUB_VIEW.explain!;
/** The engine's hint for what savings hold. */
const RANGE = SAVINGS.range_hint;

/** After moving 1 000 kr from savings: the newest row first. */
const MOVED_VIEW: PlayerView = {
  ...HUB_VIEW,
  state_version: HUB_VIEW.state_version + 1,
  bank: bank(1000, SAVINGS.max - 1000, [
    {
      id: "1-4",
      key: "move",
      kind: "to_current",
      text: "Flyttet til brukskontoen",
      amount: 1000,
      amount_text: `1${NBSP}000${NBSP}kr`,
    },
    ...BANK.entries,
  ]),
};

/** The hint after moving 1 000 kr from savings. */
const MOVED_RANGE = MOVED_VIEW.bank!.directions.find((d) => d.source === "savings")!.range_hint;
/** One krone more than savings hold. */
const ABOVE = String(SAVINGS.max + 1);

function refused(code: string, state: PlayerView, message = "Fra serveren."): GameApiResult {
  return { kind: "refused", status: 422, error: { code, message, state } as never };
}

beforeEach(() => {
  document.title = "";
});

afterEach(() => {
  reset();
  replace.mockReset();
  getGameAnswer.mockReset();
  postAction.mockReset();
  markDisclosureSeen.mockReset();
  announce.mockReset();
});

async function showBank(data = HUB_ENVELOPE) {
  return (await showBankRendered(data)).h1;
}

async function showBankRendered(data = HUB_ENVELOPE) {
  getGameAnswer.mockResolvedValue({ kind: "ok", data });
  const { unmount } = render(<BankStatus />);
  const h1 = await screen.findByRole("heading", { level: 1, name: "Banken" });
  return { h1, unmount };
}

const field = () => screen.getByRole("textbox", { name: "Beløp å flytte" });
const flytt = () => screen.getByRole("button", { name: "Flytt" });

describe("/penger, the bank", () => {
  it("shows the accounts, the month's transactions newest first and the tabs", async () => {
    const h1 = await showBank();
    expect(h1).toHaveFocus();
    expect(document.title).toBe("Banken · LifeMode");
    const accounts = within(screen.getByRole("region", { name: "Kontoene dine" }));
    expect(accounts.getAllByRole("listitem").map((row) => row.textContent)).toEqual([
      ...BANK.accounts.map((account) => `${account.title}${account.sub}${account.amount_text}`),
    ]);
    const month = within(screen.getByRole("region", { name: "Januar" }));
    // Each row's line; its «Hvorfor?» sits under it (Story 9.1).
    expect(month.getAllByRole("listitem").map((row) => row.firstElementChild?.textContent)).toEqual(
      BANK.entries.map((entry) => `${entry.text}${entry.amount_text}`),
    );
    for (const nav of screen.getAllByRole("navigation", { name: "Hovedmeny" })) {
      const current = within(nav).getByRole("link", { current: "page" });
      expect(current).toHaveTextContent("Penger");
    }
    expect(screen.getByRole("link", { name: "Tilbake til Hjem" })).toHaveAttribute("href", "/hjem");
  });

  it("shows the life goal after the accounts, «Hva kommer neste måned» and «Aktiviteter i år», and no card with no goal (Stories 3.6, 9.4, 9.5)", async () => {
    const { unmount } = await showBankRendered();
    const goal = BANK.life_goal!;
    const card = screen.getByRole("region", { name: goal.heading });
    const accounts = screen.getByRole("region", { name: "Kontoene dine" });
    // With no credit card, the closed row comes right after the accounts (Story 9.4).
    const upcoming = screen.getByRole("button", { name: UPCOMING_LABEL }).parentElement;
    expect(accounts.nextElementSibling).toBe(upcoming);
    // The test content has no savings target to pin, so only the year's activities sit
    // between (Story 9.5).
    const activities = screen.getByRole("button", { name: ACTIVITIES_LABEL }).parentElement;
    expect(upcoming?.nextElementSibling).toBe(activities);
    expect(activities?.nextElementSibling).toBe(card);
    expect(within(card).getByRole("progressbar", { name: goal.heading })).toHaveAttribute(
      "aria-valuenow",
      String(goal.percent),
    );
    unmount();
    reset();
    await showBank(envelope({ ...HUB_VIEW, bank: { ...BANK, life_goal: null } }));
    expect(screen.queryByRole("progressbar")).not.toBeInTheDocument();
  });

  it("gives each transaction its «Hvorfor?», with the engine's lines for that row", async () => {
    const user = userEvent.setup();
    await showBank();
    const month = within(screen.getByRole("region", { name: "Januar" }));
    const rows = month.getAllByRole("listitem");
    expect(rows).toHaveLength(BANK.entries.length);
    // Opening one shows its lines as list items too, so the rows are read first.
    for (const [index, entry] of BANK.entries.entries()) {
      const row = within(rows[index]);
      const why = row.getByRole("button", { name: WHY_LABEL });
      expect(why).toHaveAttribute("aria-expanded", "false");
      // Every row's button has the same name; its description says which row it is.
      expect(why).toHaveAccessibleDescription(entry.text);
      await user.click(why);
      expect(why).toHaveAttribute("aria-expanded", "true");
      expect(why).toHaveFocus();
      const panel = document.getElementById(why.getAttribute("aria-controls")!)!;
      const lines = EXPLAIN.entries.find((e) => e.entry_id === entry.id)!.lines;
      expect(
        within(panel)
          .getAllByRole("listitem")
          .map((item) => item.textContent),
      ).toEqual(
        lines.map((line) => (line.amount_text ? `${line.text}, ${line.amount_text}` : line.text)),
      );
    }
    // The pengegave's row is explained by its rule, the gift's rows by the choice.
    expect(rows.at(-1)).toHaveTextContent(EXPLAIN.entries[0].lines[0].text);
  });

  it("shows the compact «Tidligere valg» note only on a row the engine traces back (Story 9.2)", async () => {
    const note = { label: "Tidligere valg", text: "Du valgte «Ta Premium» i mars." };
    const traced = BANK.entries[0].id;
    const view: PlayerView = {
      ...HUB_VIEW,
      explain: {
        ...EXPLAIN,
        entries: EXPLAIN.entries.map((e) => (e.entry_id === traced ? { ...e, earlier: note } : e)),
      },
    };
    await showBank(envelope(view));
    const month = screen.getByRole("region", { name: "Januar" });
    const rows = [...month.querySelectorAll(":scope > ul > li")] as HTMLElement[];
    const marked = rows.map((row) => row.querySelector("[data-note='past-choice']")?.textContent);
    expect(marked).toEqual(
      BANK.entries.map((e) =>
        e.id === traced ? "Tidligere valg: Du valgte «Ta Premium» i mars." : undefined,
      ),
    );
  });

  it("shows no «Tidligere valg» note where the engine sent none (ci-resultat)", async () => {
    await showBank();
    const month = screen.getByRole("region", { name: "Januar" });
    expect(month.querySelector("[data-note='past-choice']")).toBeNull();
  });

  it("keeps an open «Hvorfor?» open when a new row arrives", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(MOVED_VIEW, { result: { result_id: null, replayed: false } }),
    });
    await showBank();
    // The month's rows, not the lines of an open explanation inside one.
    const rowsOf = () => [
      ...screen.getByRole("region", { name: "Januar" }).querySelectorAll(":scope > ul > li"),
    ];
    const oldest = rowsOf().at(-1)!;
    const why = within(oldest as HTMLElement).getByRole("button", { name: WHY_LABEL });
    await user.click(why);
    await user.type(field(), "1000");
    await user.click(flytt());
    await waitFor(() => expect(rowsOf()).toHaveLength(BANK.entries.length + 1));
    const rows = rowsOf() as HTMLElement[];
    // Keyed by the engine's id, the old row is the same element: still open.
    expect(rows.at(-1)).toBe(oldest);
    expect(why).toHaveAttribute("aria-expanded", "true");
    // The new row has no explanation in this hand-made view, so no button.
    expect(within(rows[0]).queryByRole("button", { name: WHY_LABEL })).toBeNull();
  });

  it("a row with another id is a new row, with its «Hvorfor?» closed", async () => {
    const user = userEvent.setup();
    // As many rows as before, but under other ids (as in another month): keyed by the
    // engine's id, not by place, each row is new.
    const renamed = (id: string) => id.replace(/^1-/, "2-");
    const other: PlayerView = {
      ...HUB_VIEW,
      state_version: HUB_VIEW.state_version + 1,
      bank: { ...BANK, entries: BANK.entries.map((e) => ({ ...e, id: renamed(e.id) })) },
      explain: {
        ...EXPLAIN,
        entries: EXPLAIN.entries.map((e) => ({ ...e, entry_id: renamed(e.entry_id) })),
      },
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(other, { result: { result_id: null, replayed: false } }),
    });
    await showBank();
    const rowsOf = () => [
      ...screen.getByRole("region", { name: "Januar" }).querySelectorAll(":scope > ul > li"),
    ];
    const oldest = rowsOf().at(-1)! as HTMLElement;
    await user.click(within(oldest).getByRole("button", { name: WHY_LABEL }));
    await user.type(field(), "1000");
    await user.click(flytt());
    await waitFor(() => expect(rowsOf().at(-1)).not.toBe(oldest));
    expect(rowsOf()).toHaveLength(BANK.entries.length);
    const fresh = rowsOf().at(-1)! as HTMLElement;
    expect(within(fresh).getByRole("button", { name: WHY_LABEL })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });

  it("shows the engine's empty line when nothing happened this month", async () => {
    await showBank(envelope({ ...HUB_VIEW, bank: bank(0, SAVINGS.max, []) }));
    const month = screen.getByRole("region", { name: "Januar" });
    expect(month).toHaveTextContent(BANK.entries_empty);
    expect(within(month).queryByRole("list")).toBeNull();
  });

  it("starts on the direction with money to move, with the engine's range as the hint", async () => {
    await showBank();
    const toCurrent = screen.getByRole("button", { name: "Til brukskontoen" });
    expect(toCurrent).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Til sparekontoen" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(field()).toHaveAttribute("inputmode", "numeric");
    expect(field()).toHaveAccessibleDescription(RANGE);
  });

  it("an empty source opens no field: a locked «Flytt» with the reason", async () => {
    const user = userEvent.setup();
    await showBank();
    await user.click(screen.getByRole("button", { name: "Til sparekontoen" }));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(flytt()).toHaveAttribute("aria-disabled", "true");
    expect(flytt()).toHaveAccessibleDescription(EMPTY_SOURCE_REASON);
    await user.click(flytt());
    expect(postAction).not.toHaveBeenCalled();
  });

  it.each([
    ["", "Skriv et beløp."],
    ["12,5", "Skriv beløpet i hele kroner, uten øre."],
    ["abc", "Skriv beløpet i hele kroner, uten øre."],
    [`1${"0".repeat(21)}`, AMOUNT_TOO_LARGE_MESSAGE],
  ])("checks %j before sending: %s, marked and focused, nothing sent", async (typed, message) => {
    const user = userEvent.setup();
    await showBank();
    if (typed) await user.type(field(), typed);
    await user.click(flytt());
    expect(postAction).not.toHaveBeenCalled();
    expect(field()).toHaveFocus();
    expect(field()).toHaveAttribute("aria-invalid", "true");
    expect(field()).toHaveAccessibleDescription(`${RANGE} ${message}`);
    expect(field()).toHaveValue(typed);
  });

  it("Enter in the field with a bad amount announces the error, since focus doesn't move", async () => {
    const user = userEvent.setup();
    await showBank();
    await user.type(field(), "12,5{Enter}");
    expect(postAction).not.toHaveBeenCalled();
    expect(field()).toHaveFocus();
    expect(field()).toHaveAttribute("aria-invalid", "true");
    expect(announce).toHaveBeenLastCalledWith("Skriv beløpet i hele kroner, uten øre.");
  });

  it("moving the whole balance closes the field and puts focus on the direction's toggle", async () => {
    const user = userEvent.setup();
    const emptied: PlayerView = {
      ...HUB_VIEW,
      state_version: HUB_VIEW.state_version + 1,
      bank: bank(SAVINGS.max, 0, [
        {
          id: "1-4",
          key: "move",
          kind: "to_current",
          text: "Flyttet til brukskontoen",
          amount: SAVINGS.max,
          amount_text: SAVINGS.max_text,
        },
        ...BANK.entries,
      ]),
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(emptied, { result: { result_id: null, replayed: false } }),
    });
    await showBank();
    await user.type(field(), String(SAVINGS.max));
    await user.click(flytt());
    const toggle = screen.getByRole("button", { name: "Til brukskontoen" });
    await waitFor(() => expect(toggle).toHaveFocus());
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(flytt()).toHaveAccessibleDescription(EMPTY_SOURCE_REASON);
    expect(announce).toHaveBeenLastCalledWith(`Flyttet til brukskontoen: ${SAVINGS.max_text}`);
  });

  it("a transfer: «Lagrer …», then the new balances, the field cleared and focused, the newest row announced", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank();
    await user.type(field(), "1 000");
    await user.click(flytt());
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      playthrough_id: HUB_VIEW.playthrough_id,
      month: 1,
      action: { type: "transfer", source: "savings", amount: 1000 },
    });
    const saving = screen.getByRole("button", { name: "Lagrer …" });
    expect(saving).toHaveAttribute("aria-disabled", "true");
    await user.click(saving);
    expect(postAction).toHaveBeenCalledOnce();

    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(MOVED_VIEW, { result: { result_id: null, replayed: false } }),
      }),
    );
    await waitFor(() => expect(field()).toHaveFocus());
    expect(field()).toHaveValue("");
    expect(field()).not.toHaveAttribute("aria-invalid");
    expect(field()).toHaveAccessibleDescription(MOVED_RANGE);
    expect(announce).toHaveBeenLastCalledWith(`Flyttet til brukskontoen: 1${NBSP}000${NBSP}kr`);
    const month = within(screen.getByRole("region", { name: "Januar" }));
    expect(month.getAllByRole("listitem")[0]).toHaveTextContent("Flyttet til brukskontoen");
    // A transfer is no choice: the bank stays, with no result.
    expect(screen.getByRole("heading", { level: 1, name: "Banken" })).toBeInTheDocument();
  });

  it("while a transfer saves, the field and the direction toggles take no input", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank();
    await user.type(field(), "1000");
    await user.click(flytt());
    expect(field()).toHaveAttribute("readonly");
    await user.type(field(), "5");
    expect(field()).toHaveValue("1000");
    const other = screen.getByRole("button", { name: "Til sparekontoen" });
    expect(other).toHaveAttribute("aria-disabled", "true");
    // The saving button says why the toggles are locked.
    expect(other).toHaveAccessibleDescription("Lagrer …");
    await user.click(other);
    expect(other).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("textbox")).toBe(field());
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(MOVED_VIEW, { result: { result_id: null, replayed: false } }),
      }),
    );
    expect(field()).not.toHaveAttribute("readonly");
    expect(other).not.toHaveAttribute("aria-disabled");
    expect(other).not.toHaveAttribute("aria-describedby");
  });

  it("on success the field clears only if it still holds what was sent", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank();
    await user.type(field(), "1000");
    await user.click(flytt());
    // A change that gets past the read-only field (e.g. an assistive tool) is kept.
    fireEvent.change(field(), { target: { value: "250" } });
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(MOVED_VIEW, { result: { result_id: null, replayed: false } }),
      }),
    );
    await waitFor(() => expect(field()).toHaveFocus());
    expect(field()).toHaveValue("250");
  });

  it("announces «Pengene er flyttet.» when the newest row isn't this move", async () => {
    const user = userEvent.setup();
    // Another device's move of another amount came after this one.
    const later: PlayerView = {
      ...MOVED_VIEW,
      bank: {
        ...MOVED_VIEW.bank!,
        entries: [
          {
            id: "1-5",
            key: "move",
            kind: "to_savings",
            text: "Flyttet til sparekontoen",
            amount: 5,
            amount_text: `5${NBSP}kr`,
          },
          ...MOVED_VIEW.bank!.entries,
        ],
      },
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(later, { result: { result_id: null, replayed: false } }),
    });
    await showBank();
    await user.type(field(), "1000");
    await user.click(flytt());
    await waitFor(() => expect(announce).toHaveBeenLastCalledWith(MOVED_MESSAGE));
  });

  it("refused with a bank another device changed: the new range at the field, and chrome says so", async () => {
    const user = userEvent.setup();
    // Meanwhile savings fell to 300 kr on another device.
    const elsewhere: PlayerView = { ...HUB_VIEW, bank: bank(0, 300) };
    const after = elsewhere.bank!.directions.find((d) => d.source === "savings")!;
    postAction.mockResolvedValue(refused("amount_out_of_range", elsewhere));
    await showBank();
    await user.type(field(), "1000");
    await user.click(flytt());
    await waitFor(() => expect(field()).toHaveAttribute("aria-invalid", "true"));
    expect(after.range_hint).toBe(`Fra 1${NBSP}kr til 300${NBSP}kr`);
    expect(field()).toHaveAccessibleDescription(`${after.range_hint} ${after.range_error}`);
    expect(after.range_error).toBe(`Velg et beløp fra 1${NBSP}kr til 300${NBSP}kr.`);
    expect(field()).toHaveValue("1000");
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(announce).toHaveBeenCalledWith(OTHER_DEVICE_MESSAGE);
  });

  it("out of range: the field keeps what was typed and shows the refused view's range_error", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(refused("amount_out_of_range", HUB_VIEW));
    await showBank();
    await user.type(field(), ABOVE);
    await user.click(flytt());
    await waitFor(() => expect(field()).toHaveAttribute("aria-invalid", "true"));
    expect(field()).toHaveValue(ABOVE);
    expect(field()).toHaveFocus();
    expect(field()).toHaveAccessibleDescription(`${RANGE} ${SAVINGS.range_error}`);
    // The field shows it, so no chrome line under the controls.
    expect(screen.queryByText("Fra serveren.")).toBeNull();
  });

  it.each(["amount_not_positive", "amount_not_whole"])(
    "%s shows the server's message at the field",
    async (code) => {
      const user = userEvent.setup();
      postAction.mockResolvedValue(refused(code, HUB_VIEW, "Skriv et beløp over 0 kr."));
      await showBank();
      await user.type(field(), "0");
      await user.click(flytt());
      await waitFor(() =>
        expect(field()).toHaveAccessibleDescription(`${RANGE} Skriv et beløp over 0 kr.`),
      );
      expect(field()).toHaveValue("0");
      // Another direction drops the message.
      await user.click(screen.getByRole("button", { name: "Til sparekontoen" }));
      await user.click(screen.getByRole("button", { name: "Til brukskontoen" }));
      expect(field()).not.toHaveAttribute("aria-invalid");
    },
  );

  it("leaving the bank after a refusal drops it: a later visit opens an unmarked field", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(refused("amount_out_of_range", HUB_VIEW));
    const { unmount } = await showBankRendered();
    await user.type(field(), ABOVE);
    await user.click(flytt());
    await waitFor(() => expect(field()).toHaveAttribute("aria-invalid", "true"));
    unmount();
    render(<BankStatus />);
    await screen.findByRole("heading", { level: 1, name: "Banken" });
    expect(field()).toHaveValue("");
    expect(field()).not.toHaveAttribute("aria-invalid");
    expect(field()).toHaveAccessibleDescription(RANGE);
  });

  it("a refusal that lands after the player left the bank doesn't mark the field on the next visit", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    const { unmount } = await showBankRendered();
    await user.type(field(), ABOVE);
    await user.click(flytt());
    unmount();
    await act(async () => answer(refused("amount_out_of_range", HUB_VIEW)));
    // No field shows it now, so it is a chrome notice, not a stored field error.
    expect(getSnapshot().refusal).toBeNull();
    expect(getSnapshot().chrome).toBe(`${NOT_MOVED_MESSAGE} Fra serveren.`);
    expect(announce).toHaveBeenLastCalledWith(`${NOT_MOVED_MESSAGE} Fra serveren.`);
    render(<BankStatus />);
    await screen.findByRole("heading", { level: 1, name: "Banken" });
    expect(field()).not.toHaveAttribute("aria-invalid");
    expect(field()).toHaveAccessibleDescription(RANGE);
  });

  it("another refusal shows the chrome line on the bank, not at the field", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "wrong_month", message: "Fra serveren.", state: HUB_VIEW } as never,
    });
    await showBank();
    await user.type(field(), "100");
    await user.click(flytt());
    expect(await screen.findByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(announce).toHaveBeenCalledWith(OTHER_DEVICE_MESSAGE);
    expect(field()).not.toHaveAttribute("aria-invalid");
    expect(field()).toHaveValue("100");
  });

  it("a slow transfer reads «Prøver fortsatt …» with «Prøv igjen»", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      postAction.mockReturnValueOnce(new Promise(() => {}));
      postAction.mockResolvedValueOnce({
        kind: "ok",
        data: envelope(MOVED_VIEW, { result: { result_id: null, replayed: false } }),
      });
      await showBank();
      await user.type(field(), "1000");
      await user.click(flytt());
      expect(screen.getByRole("button", { name: "Lagrer …" })).toBeInTheDocument();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(screen.getByRole("button", { name: STILL_TRYING_MESSAGE })).toBeInTheDocument();
      expect(announce).toHaveBeenCalledWith(STILL_TRYING_MESSAGE);
      await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
      await waitFor(() => expect(field()).toHaveAccessibleDescription(MOVED_RANGE));
      expect(postAction).toHaveBeenCalledTimes(2);
      expect(postAction.mock.calls[1][0]).toEqual(postAction.mock.calls[0][0]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("offline: «Flytt» is locked, described by the bar, and sends nothing", async () => {
    const user = userEvent.setup();
    await showBank();
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => false);
    try {
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      await user.type(field(), "100");
      expect(flytt()).toHaveAttribute("aria-disabled", "true");
      expect(flytt()).toHaveAccessibleDescription(OFFLINE_MESSAGE);
      await user.click(flytt());
      expect(postAction).not.toHaveBeenCalled();
    } finally {
      onLine.mockRestore();
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
    }
  });

  it("a finished life's bank locks every direction with the engine's reason", async () => {
    const [first, ...others] = COMPLETED_VIEW.bank!.directions;
    // ci-ferdig: every direction carries the same reason, also the one with money in it.
    for (const other of others) expect(other.locked_reason).toBe(first.locked_reason);
    // The ending fills the screen for a completed life (Story 4.4), so its bank part is
    // shown on an active view here.
    await showBank(envelope({ ...HUB_VIEW, bank: COMPLETED_VIEW.bank }));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(flytt()).toHaveAccessibleDescription(first.locked_reason!);
  });

  it("has the inbox in the pane and the new messages' count on the Mobil tab (Story 5.1)", async () => {
    await showBank(envelope(withNewRows(HUB_VIEW, [NEW_COPY, NEW_COPY_2])));
    expect(
      within(screen.getByRole("complementary", { name: "Mobilen" })).getAllByRole("link"),
    ).toHaveLength(2);
    const navs = screen.getAllByRole("navigation", { name: "Hovedmeny" });
    expect(navs).toHaveLength(2);
    for (const nav of navs) {
      expect(within(nav).getByRole("link", { name: "Mobil, 2 nye" })).toBeInTheDocument();
    }
  });

  it("stays under the event gate: the transfer works there", async () => {
    await showBank(EVENT_ENVELOPE);
    expect(replace).not.toHaveBeenCalled();
    expect(screen.getAllByRole("navigation", { name: "Hovedmeny" })).toHaveLength(2);
  });

  it.each([
    ["the start", NONE_ENVELOPE],
    ["a setup step", SETUP_ENVELOPE],
    // A page load two hours after the last action (server_time 12:00): the recap (Story 4.3).
    ["the recap", envelope({ ...HUB_VIEW, last_action_at: "2026-12-02T10:00:00Z" })],
    // A completed life's ending fills the screen; only the menu stays reachable (Story 4.4).
    ["the ending", envelope(COMPLETED_VIEW)],
  ])("sends the player to /hjem under %s, with no tabs", async (_name, data) => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data });
    render(<BankStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/hjem"));
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.queryByRole("heading", { name: "Banken" })).toBeNull();
  });

  it("a 401 on the load goes to the login page", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "", state: null } as never,
    });
    render(<BankStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
  });

  it("a load the server keeps answering with internal_error: the h1 and the transport line", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      getGameAnswer.mockResolvedValueOnce({ kind: "transport", internalError: true });
      getGameAnswer.mockResolvedValueOnce({ kind: "transport", internalError: true });
      getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: HUB_ENVELOPE });
      render(<BankStatus />);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2000);
      });
      expect(await screen.findByText(TRANSPORT_MESSAGE)).toBeInTheDocument();
      expect(screen.getByRole("heading", { level: 1, name: "Banken" })).toBeInTheDocument();
      expect(screen.queryByText(OFFLINE_MESSAGE)).toBeNull();
      expect(screen.queryByText("Laster …")).toBeNull();
      await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
      expect(await screen.findByRole("heading", { level: 1, name: "Banken" })).toHaveFocus();
      expect(screen.queryByText(TRANSPORT_MESSAGE)).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });
});

// --- the BSU (Story 3.2) -------------------------------------------------------------------

/** 5 000 kr on the current account, the BSU not yet opened. */
const READY_VIEW: PlayerView = { ...HUB_VIEW, bank: bank(5000, SAVINGS.max) };
/** 3 000 kr left after a 2 000 kr deposit: the BSU open, its row newest. */
const DEPOSITED_VIEW: PlayerView = {
  ...HUB_VIEW,
  state_version: HUB_VIEW.state_version + 1,
  bank: withBsu(
    bank(3000, SAVINGS.max, [
      {
        id: "1-5",
        key: "move",
        kind: "to_bsu",
        text: "Satt inn på BSU",
        amount: 2000,
        amount_text: kr(2000),
      },
      ...BANK.entries,
    ]),
    2000,
    { capLeft: 25500 },
  ),
};
/** An open BSU of 5 000 kr with 124 kr of deductions received. */
const OPEN_VIEW: PlayerView = {
  ...HUB_VIEW,
  bank: withBsu(bank(0, SAVINGS.max), 5000, { clawback: 124 }),
};
/** After the withdrawal: the payout newest, the BSU closed. */
const WITHDRAWN_VIEW: PlayerView = {
  ...HUB_VIEW,
  state_version: HUB_VIEW.state_version + 1,
  bank: withBsu(
    bank(4876, SAVINGS.max, [
      {
        id: "1-6",
        key: "move",
        kind: "from_bsu",
        text: "Tatt ut av BSU",
        amount: 4876,
        amount_text: kr(4876),
      },
      {
        id: "1-7",
        key: "out",
        kind: "out_bsu_deduction",
        text: "BSU-fradrag betalt tilbake",
        amount: -124,
        amount_text: `\u2212${kr(124)}`,
      },
      ...BANK.entries,
    ]),
    0,
    { closed: true },
  ),
};

const toBsu = () => screen.getByRole("button", { name: "Til BSU" });
const withdrawButton = () => screen.getByRole("button", { name: "Ta ut hele BSU-en" });
const sent = (data: PlayerView) => ({
  kind: "ok" as const,
  data: envelope(data, { result: { result_id: null, replayed: false } }),
});

describe("/penger, the BSU", () => {
  it("«Til BSU» is the third direction: the hint names the cap left, and it sends a bsu_deposit", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(sent(DEPOSITED_VIEW));
    await showBank(envelope(READY_VIEW));
    const group = screen.getByRole("group", { name: "Hvor skal pengene?" });
    expect(
      within(group)
        .getAllByRole("button")
        .map((b) => b.textContent),
    ).toEqual(["Til sparekontoen", "Til brukskontoen", "Til BSU"]);
    await user.click(toBsu());
    expect(toBsu()).toHaveAttribute("aria-pressed", "true");
    const hint = READY_VIEW.bank!.directions[2].range_hint;
    expect(hint).toBe(
      `Fra 1${NBSP}kr til 5${NBSP}000${NBSP}kr. Igjen av årets BSU-tak: 27${NBSP}500${NBSP}kr.`,
    );
    expect(field()).toHaveAccessibleDescription(hint);
    // No BSU yet: no row and no withdrawal.
    expect(screen.queryByRole("button", { name: "Ta ut hele BSU-en" })).toBeNull();
    await user.type(field(), "2000");
    await user.click(flytt());
    expect(postAction.mock.calls[0][0].action).toEqual({ type: "bsu_deposit", amount: 2000 });
    await waitFor(() => expect(field()).toHaveFocus());
    expect(announce).toHaveBeenLastCalledWith(`Satt inn på BSU: ${kr(2000)}`);
    const accounts = within(screen.getByRole("region", { name: "Kontoene dine" }));
    expect(accounts.getAllByRole("listitem")[2].textContent).toBe(
      `${BSU_TEXTS.title}${BSU_TEXTS.sub}${kr(2000)}`,
    );
    expect(withdrawButton()).toBeInTheDocument();
    expect(field()).toHaveAccessibleDescription(DEPOSITED_VIEW.bank!.directions[2].range_hint);
  });

  it("a deposit cut to the year's cap shows the engine's note and announces it", async () => {
    const user = userEvent.setup();
    const note = `Årets BSU-tak er nådd. Bare 7${NBSP}500${NBSP}kr fikk plass, og 2${NBSP}500${NBSP}kr ble igjen på brukskontoen.`;
    const cut: PlayerView = {
      ...DEPOSITED_VIEW,
      bank: {
        ...withBsu(DEPOSITED_VIEW.bank!, 27500, { capLeft: 0 }),
        bsu_note: note,
      },
    };
    postAction.mockResolvedValue(sent(cut));
    await showBank(
      envelope({ ...READY_VIEW, bank: withBsu(READY_VIEW.bank!, 20000, { capLeft: 7500 }) }),
    );
    await user.click(toBsu());
    await user.type(field(), "10000");
    await user.click(flytt());
    await waitFor(() => expect(announce).toHaveBeenLastCalledWith(note));
    const move = screen.getByRole("region", { name: "Flytt penger" });
    expect([...move.querySelectorAll("p")].map((p) => p.textContent)).toContain(note);
    // The cap is used up: no field, a locked «Flytt» with the reason, focus on the toggle.
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(flytt()).toHaveAccessibleDescription(BSU_TEXTS.capReason);
    await waitFor(() => expect(toBsu()).toHaveFocus());
  });

  it("bsu_cap_used: the refused view locks «Til BSU» with the reason, and chrome says it changed", async () => {
    const user = userEvent.setup();
    const used: PlayerView = {
      ...READY_VIEW,
      bank: withBsu(READY_VIEW.bank!, 27500, { capLeft: 0 }),
    };
    const shown: PlayerView = {
      ...READY_VIEW,
      bank: withBsu(READY_VIEW.bank!, 20000, { capLeft: 7500 }),
    };
    postAction.mockResolvedValue(refused("bsu_cap_used", used, BSU_TEXTS.capReason));
    await showBank(envelope(shown));
    await user.click(toBsu());
    await user.type(field(), "100");
    await user.click(flytt());
    await waitFor(() => expect(flytt()).toHaveAccessibleDescription(BSU_TEXTS.capReason));
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(postAction.mock.calls[0][0].action).toEqual({ type: "bsu_deposit", amount: 100 });
  });

  it("a deposit refused because the BSU was closed elsewhere: the field goes, focus on «Til BSU»", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(refused("bsu_closed", WITHDRAWN_VIEW, BSU_TEXTS.closedReason));
    await showBank(envelope(READY_VIEW));
    await user.click(toBsu());
    await user.type(field(), "100");
    await user.click(flytt());
    await waitFor(() => expect(screen.queryByRole("textbox")).toBeNull());
    expect(screen.getByText(BSU_TEXTS.closedReason, { selector: "p" })).toBeInTheDocument();
    await waitFor(() => expect(toBsu()).toHaveFocus());
  });

  it("the same refusal moves focus to «Til BSU» when WebKit left it on <main>", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank(envelope(READY_VIEW));
    await user.click(toBsu());
    await user.type(field(), "100");
    await user.click(flytt());
    // WebKit doesn't focus a tapped button: focus lands on <main tabindex="-1"> (#269).
    screen.getByRole("main").focus();
    await act(async () => answer(refused("bsu_closed", WITHDRAWN_VIEW, BSU_TEXTS.closedReason)));
    await waitFor(() => expect(toBsu()).toHaveFocus());
  });

  it("a refused deposit leaves focus alone when the player has moved it", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank(envelope(READY_VIEW));
    await user.click(toBsu());
    await user.type(field(), "100");
    await user.click(flytt());
    const back = screen.getByRole("link", { name: "Tilbake til Hjem" });
    back.focus();
    await act(async () => answer(refused("bsu_closed", WITHDRAWN_VIEW, BSU_TEXTS.closedReason)));
    await act(() => new Promise((resolve) => requestAnimationFrame(() => resolve(undefined))));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(back).toHaveFocus();
  });

  it("an open BSU offers «Ta ut hele BSU-en»: the sheet shows the payout, the clawback and the sentence, safe first", async () => {
    const user = userEvent.setup();
    await showBank(envelope(OPEN_VIEW));
    await user.click(withdrawButton());
    const sheet = within(await screen.findByRole("dialog", { name: "Ta ut hele BSU-en?" }));
    expect(sheet.getAllByRole("definition").map((dd) => dd.textContent)).toEqual([
      kr(4876),
      kr(124),
    ]);
    // The dialog is described by the figures and the sentence (#325).
    expect(screen.getByRole("dialog")).toHaveAccessibleDescription(
      `Til brukskontoen ${kr(4876)} Skattefradrag du betaler tilbake ${kr(124)} ${BSU_TEXTS.sentence}`,
    );
    expect(sheet.getByText(BSU_TEXTS.sentence)).toBeInTheDocument();
    const buttons = sheet.getAllByRole("button").filter((b) => b.textContent !== "");
    expect(buttons.map((b) => b.textContent)).toEqual(["Avbryt", "Ta ut hele BSU-en"]);
    await user.click(sheet.getByRole("button", { name: "Avbryt" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(postAction).not.toHaveBeenCalled();
    expect(withdrawButton()).toHaveFocus();
  });

  it("a confirmed withdrawal: «Lagrer …» in the sheet, then it closes, focus on the accounts, the payout announced", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank(envelope(OPEN_VIEW));
    await user.click(withdrawButton());
    const sheet = within(await screen.findByRole("dialog"));
    await user.click(sheet.getByRole("button", { name: "Ta ut hele BSU-en" }));
    expect(postAction.mock.calls[0][0].action).toEqual({ type: "bsu_withdraw" });
    const saving = sheet.getByRole("button", { name: "Lagrer …" });
    expect(saving).toHaveAttribute("aria-disabled", "true");
    await user.click(saving);
    expect(postAction).toHaveBeenCalledOnce();
    await act(async () => answer(sent(WITHDRAWN_VIEW)));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("heading", { level: 2, name: "Kontoene dine" })).toHaveFocus();
    expect(announce).toHaveBeenLastCalledWith(`BSU-en er tatt ut: ${kr(4876)}`);
    const accounts = within(screen.getByRole("region", { name: "Kontoene dine" }));
    expect(accounts.getAllByRole("listitem")[2].textContent).toBe(
      `${BSU_TEXTS.title}${BSU_TEXTS.closedSub}${kr(0)}`,
    );
    expect(screen.queryByRole("button", { name: "Ta ut hele BSU-en" })).toBeNull();
    await user.click(toBsu());
    expect(flytt()).toHaveAccessibleDescription(BSU_TEXTS.closedReason);
  });

  it("a refused withdrawal closes the sheet and shows the server's message as a chrome line", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: {
        code: "bsu_closed",
        message: "BSU-en er avsluttet.",
        state: WITHDRAWN_VIEW,
      } as never,
    });
    await showBank(envelope(OPEN_VIEW));
    await user.click(withdrawButton());
    const sheet = within(await screen.findByRole("dialog"));
    await user.click(sheet.getByRole("button", { name: "Ta ut hele BSU-en" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByText("BSU-en er avsluttet.", { selector: "p" })).toBeInTheDocument();
    expect(announce).toHaveBeenCalledWith("BSU-en er avsluttet.");
    // The withdrawal button is gone with the BSU: focus is on the accounts' heading.
    expect(screen.getByRole("heading", { level: 2, name: "Kontoene dine" })).toHaveFocus();
  });

  it("a withdrawal the server can't save closes the sheet, so its message shows", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({ kind: "transport", internalError: true });
    await showBank(envelope(OPEN_VIEW));
    await user.click(withdrawButton());
    const sheet = within(await screen.findByRole("dialog"));
    await user.click(sheet.getByRole("button", { name: "Ta ut hele BSU-en" }));
    // The first internal_error is retried; the second ends the withdrawal.
    act(() => retryNow());
    await waitFor(() => expect(postAction).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByText(TRANSPORT_MESSAGE, { selector: "p" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 2, name: "Kontoene dine" })).toHaveFocus();
    // Nothing was withdrawn: the sheet opens again for another try.
    await user.click(withdrawButton());
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
  });

  it("a withdrawal dropped because another device changed the game closes the sheet", async () => {
    const user = userEvent.setup();
    await showBank(envelope(OPEN_VIEW));
    await user.click(withdrawButton());
    const sheet = within(await screen.findByRole("dialog"));
    // Back on the tab: the game is fetched before the input, and the BSU is closed by now.
    const visibility = vi.spyOn(document, "visibilityState", "get").mockReturnValue("hidden");
    document.dispatchEvent(new Event("visibilitychange"));
    visibility.mockRestore();
    document.dispatchEvent(new Event("visibilitychange"));
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(WITHDRAWN_VIEW) });
    await user.click(sheet.getByRole("button", { name: "Ta ut hele BSU-en" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(postAction).not.toHaveBeenCalled();
    expect(screen.getByText(OTHER_DEVICE_MESSAGE, { selector: "p" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 2, name: "Kontoene dine" })).toHaveFocus();
  });

  it("while the withdrawal saves, neither «Avbryt», ×, Esc nor the scrim closes the sheet", async () => {
    const user = userEvent.setup();
    postAction.mockReturnValue(new Promise(() => {}));
    await showBank(envelope(OPEN_VIEW));
    await user.click(withdrawButton());
    const sheet = within(await screen.findByRole("dialog"));
    await user.click(sheet.getByRole("button", { name: "Ta ut hele BSU-en" }));
    const cancel = sheet.getByRole("button", { name: "Avbryt" });
    expect(cancel).toHaveAttribute("aria-disabled", "true");
    expect(cancel).toHaveAccessibleDescription("Lagrer …");
    await user.click(cancel);
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    const close = sheet.getByRole("button", { name: "Lukk" });
    expect(close).toHaveAttribute("aria-disabled", "true");
    expect(close).toHaveAccessibleDescription("Lagrer …");
    // Never closed, not closed and opened again (the sheet reopens a dialog a browser
    // closes anyway, so a missing guard would otherwise pass unseen).
    let closes = 0;
    screen.getByRole("dialog").addEventListener("close", () => (closes += 1));
    await user.click(close);
    await user.keyboard("{Escape}");
    fireEvent.pointerDown(screen.getByRole("dialog"));
    fireEvent.click(screen.getByRole("dialog"));
    expect(closes).toBe(0);
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(sheet.getByRole("button", { name: "Lagrer …" })).toBeInTheDocument();
  });

  it("offline while the withdrawal saves, × closes the sheet, «Avbryt» stays locked and the withdrawal keeps trying", async () => {
    const user = userEvent.setup();
    postAction.mockReturnValue(new Promise(() => {}));
    await showBank(envelope(OPEN_VIEW));
    await user.click(withdrawButton());
    const sheet = within(await screen.findByRole("dialog"));
    await user.click(sheet.getByRole("button", { name: "Ta ut hele BSU-en" }));
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => false);
    try {
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      const close = sheet.getByRole("button", { name: "Lukk" });
      expect(close).not.toHaveAttribute("aria-disabled");
      expect(sheet.getByRole("button", { name: "Avbryt" })).toHaveAttribute(
        "aria-disabled",
        "true",
      );
      await user.click(close);
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(postAction).toHaveBeenCalledOnce();
      expect(getSnapshot().pendingAction?.action).toEqual({ type: "bsu_withdraw" });
    } finally {
      onLine.mockRestore();
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
    }
  });

  it("a slow withdrawal reads «Prøver fortsatt …» in the sheet, whose «Prøv igjen» resends it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      postAction.mockReturnValue(new Promise(() => {}));
      await showBank(envelope(OPEN_VIEW));
      await user.click(withdrawButton());
      const sheet = within(await screen.findByRole("dialog"));
      await user.click(sheet.getByRole("button", { name: "Ta ut hele BSU-en" }));
      expect(sheet.getByRole("button", { name: "Lagrer …" })).toBeInTheDocument();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(sheet.getByRole("button", { name: STILL_TRYING_MESSAGE })).toBeInTheDocument();
      // One still-trying line, the sheet's: none under the transfer card.
      const move = within(screen.getByRole("region", { name: "Flytt penger" }));
      expect(move.queryByText(STILL_TRYING_MESSAGE)).toBeNull();
      expect(move.queryByRole("button", { name: "Prøv igjen" })).toBeNull();
      expect(flytt()).toHaveTextContent("Flytt");
      expect(flytt()).toHaveAttribute("aria-disabled", "true");
      expect(flytt()).toHaveAccessibleDescription(STILL_TRYING_MESSAGE);
      // Still locked: the sheet, and its «Prøv igjen», stay (R1's reason for the lock).
      const close = sheet.getByRole("button", { name: "Lukk" });
      expect(close).toHaveAttribute("aria-disabled", "true");
      expect(close).toHaveAccessibleDescription(STILL_TRYING_MESSAGE);
      await user.keyboard("{Escape}");
      expect(screen.getByRole("dialog")).toBeInTheDocument();
      await user.click(sheet.getByRole("button", { name: "Prøv igjen" }));
      await waitFor(() => expect(postAction).toHaveBeenCalledTimes(2));
      expect(postAction.mock.calls[1][0].action).toEqual({ type: "bsu_withdraw" });
    } finally {
      vi.useRealTimers();
    }
  });

  // Issue 504: with the sheet closed, the transfer section has the «Prøv igjen».
  it("a slow withdrawal whose sheet was closed offline gets the transfer's «Prøv igjen» back online", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      postAction.mockReturnValue(new Promise(() => {}));
      await showBank(envelope(OPEN_VIEW));
      await user.click(withdrawButton());
      const sheet = within(await screen.findByRole("dialog"));
      await user.click(sheet.getByRole("button", { name: "Ta ut hele BSU-en" }));
      const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => false);
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      await user.click(sheet.getByRole("button", { name: "Lukk" }));
      expect(screen.queryByRole("dialog")).toBeNull();
      onLine.mockRestore();
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(getSnapshot().pendingAction?.stillTrying).toBe(true);
      // One «Prøv igjen» on screen, the transfer section's; the closed sheet's is not.
      expect(screen.getAllByRole("button", { name: "Prøv igjen" })).toHaveLength(1);
      const move = within(screen.getByRole("region", { name: "Flytt penger" }));
      const calls = postAction.mock.calls.length;
      await user.click(move.getByRole("button", { name: "Prøv igjen" }));
      await waitFor(() => expect(postAction).toHaveBeenCalledTimes(calls + 1));
      expect(postAction.mock.calls[calls][0].action).toEqual({ type: "bsu_withdraw" });
    } finally {
      vi.useRealTimers();
    }
  });

  it("a slow withdrawal with its sheet closed (back in the bank) keeps the transfer's «Prøv igjen»", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      postAction.mockReturnValue(new Promise(() => {}));
      const { unmount } = await showBankRendered(envelope(OPEN_VIEW));
      await user.click(withdrawButton());
      const sheet = within(await screen.findByRole("dialog"));
      await user.click(sheet.getByRole("button", { name: "Ta ut hele BSU-en" }));
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      // Leaving the bank and coming back: the sheet is closed, the withdrawal still trying.
      unmount();
      render(<BankStatus />);
      await screen.findByRole("heading", { level: 1, name: "Banken" });
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(screen.getAllByRole("button", { name: "Prøv igjen" })).toHaveLength(1);
      const move = within(screen.getByRole("region", { name: "Flytt penger" }));
      await user.click(move.getByRole("button", { name: "Prøv igjen" }));
      await waitFor(() => expect(postAction).toHaveBeenCalledTimes(2));
      expect(postAction.mock.calls[1][0].action).toEqual({ type: "bsu_withdraw" });
    } finally {
      vi.useRealTimers();
    }
  });

  it("offline, «Ta ut hele BSU-en» is locked and opens nothing", async () => {
    const user = userEvent.setup();
    await showBank(envelope(OPEN_VIEW));
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => false);
    try {
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      expect(withdrawButton()).toHaveAttribute("aria-disabled", "true");
      expect(withdrawButton()).toHaveAccessibleDescription(OFFLINE_MESSAGE);
      await user.click(withdrawButton());
      expect(screen.queryByRole("dialog")).toBeNull();
    } finally {
      onLine.mockRestore();
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
    }
  });

  it("a finished life locks «Ta ut hele BSU-en» with the engine's reason", async () => {
    const reason = "Spillet er avsluttet, så du kan ikke flytte penger.";
    const ended: PlayerView = {
      ...OPEN_VIEW,
      bank: {
        ...OPEN_VIEW.bank!,
        bsu_withdraw: { ...OPEN_VIEW.bank!.bsu_withdraw!, locked_reason: reason },
      },
    };
    await showBank(envelope(ended));
    expect(withdrawButton()).toHaveAttribute("aria-disabled", "true");
    expect(withdrawButton()).toHaveAccessibleDescription(reason);
  });
});

// Story 3.3: «Hvor mye bruker du i måneden?» and the running everyday costs with «Stopp».
const AMOUNTS = { low: 4365, normal: 9216, high: 14066 } as const;
const WAGE_VIEW: PlayerView = { ...HUB_VIEW, bank: withSpending(BANK, AMOUNTS) };
const radio = (name: string) => screen.getByRole("radio", { name: new RegExp(`^${name}`) });

/** A pick answered: the level chosen for next month. */
function picked(level: "low" | "normal" | "high"): PlayerView {
  return {
    ...WAGE_VIEW,
    state_version: WAGE_VIEW.state_version + 1,
    bank: withSpending(BANK, AMOUNTS, { chosen: level }),
  };
}

describe("/penger, spending (Story 3.3)", () => {
  it("shows three cards with the engine's kroner and examples, the level in use marked", async () => {
    await showBank(envelope(WAGE_VIEW));
    const section = within(screen.getByRole("region", { name: "Hvor mye bruker du i måneden?" }));
    const radios = section.getAllByRole("radio");
    expect(radios.map((r) => (r as HTMLInputElement).value)).toEqual(["low", "normal", "high"]);
    const levels = WAGE_VIEW.bank!.spending.levels;
    for (const [index, level] of levels.entries()) {
      const card = radios[index].closest("label")!;
      expect(card.textContent).toContain(level.name);
      expect(card.textContent).toContain(kr(AMOUNTS[level.level]));
      expect(card.textContent).toContain(level.examples);
    }
    expect(radio("Vanlig")).toBeChecked();
    expect(radios[1].closest("label")).toHaveTextContent("Dette bruker du nå");
    expect(section.queryByText("Dette bruker du nå", { exact: false })).toBeInTheDocument();
    expect(section.getAllByText("Dette bruker du nå")).toHaveLength(1);
  });

  it("with no wage, shows the engine's note", async () => {
    await showBank();
    expect(screen.getByText(BANK.spending.note!)).toBeInTheDocument();
  });

  it("a pick sends set_spending_level, shows «Gjelder fra …», announces it and keeps the radio", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(picked("high"), { result: { result_id: null, replayed: false } }),
    });
    await showBank(envelope(WAGE_VIEW));
    const high = radio("Mye");
    await user.click(high);
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      action: { type: "set_spending_level", level: "high" },
    });
    await waitFor(() =>
      expect(announce).toHaveBeenCalledWith(`Mye. ${SPENDING_TEXTS.appliesFrom("februar")}.`),
    );
    // The same node, checked and focused: the group was not re-rendered.
    expect(radio("Mye")).toBe(high);
    expect(high).toBeChecked();
    expect(high).toHaveFocus();
    expect(high.closest("label")).toHaveTextContent(SPENDING_TEXTS.appliesFrom("februar"));
    // «Dette bruker du nå» stays on the level in use until next month.
    expect(radio("Vanlig").closest("label")).toHaveTextContent("Dette bruker du nå");
  });

  it("while a pick saves, «Flytt» keeps its label and is locked, not «Lagrer …»", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank(envelope(WAGE_VIEW));
    await user.type(field(), "100");
    await user.click(radio("Mye"));
    expect(postAction).toHaveBeenCalledOnce();
    expect(flytt()).toHaveAttribute("aria-disabled", "true");
    expect(screen.queryByRole("button", { name: "Lagrer …" })).toBeNull();
    await user.click(flytt());
    expect(postAction).toHaveBeenCalledOnce();
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(picked("high"), { result: { result_id: null, replayed: false } }),
      }),
    );
    expect(flytt()).not.toHaveAttribute("aria-disabled");
  });

  it("offline: the radios are locked, described by the bar, and send nothing", async () => {
    const user = userEvent.setup();
    await showBank(envelope(WAGE_VIEW));
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => false);
    try {
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      expect(radio("Lite")).toHaveAttribute("aria-disabled", "true");
      expect(radio("Lite")).toHaveAccessibleDescription(OFFLINE_MESSAGE);
      await user.click(radio("Lite"));
      expect(postAction).not.toHaveBeenCalled();
      expect(radio("Vanlig")).toBeChecked();
    } finally {
      onLine.mockRestore();
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
    }
  });

  it("month 60: the radios and every «Stopp» are locked, since a change would have no effect", async () => {
    const user = userEvent.setup();
    expect(LAST_MONTH_LOCK).toMatch(/^Siste måned\./);
    await showBank(envelope(LAST_MONTH_VIEW));
    expect(radio("Mye")).toHaveAttribute("aria-disabled", "true");
    expect(radio("Mye")).toHaveAccessibleDescription(LAST_MONTH_LOCK);
    const region = within(screen.getByRole("region", { name: "Utgifter hver måned" }));
    for (const stop of region.getAllByRole("button")) {
      expect(stop).toHaveAttribute("aria-disabled", "true");
      expect(stop).toHaveAccessibleDescription(LAST_MONTH_LOCK);
    }
    await user.click(radio("Mye"));
    expect(postAction).not.toHaveBeenCalled();
  });

  it("a finished life's bank locks the radios with the engine's reason", async () => {
    const user = userEvent.setup();
    const reason = COMPLETED_VIEW.bank!.spending.locked_reason!;
    // The ending fills the screen for a completed life (Story 4.4): its bank part on an
    // active view.
    await showBank(envelope({ ...HUB_VIEW, bank: COMPLETED_VIEW.bank }));
    expect(radio("Mye")).toHaveAttribute("aria-disabled", "true");
    expect(radio("Mye")).toHaveAccessibleDescription(reason);
    await user.click(radio("Mye"));
    expect(postAction).not.toHaveBeenCalled();
  });
});

describe("/penger, everyday costs (Story 3.3)", () => {
  const COSTS_VIEW: PlayerView = { ...HUB_VIEW, bank: withCosts(BANK, LATE_COSTS) };
  const costs = () => within(screen.getByRole("region", { name: "Utgifter hver måned" }));

  it("lists each running cost by its event, with its kroner a month and «Stopp»", async () => {
    await showBank(envelope(COSTS_VIEW));
    const rows = costs().getAllByRole("listitem");
    expect(rows).toHaveLength(LATE_COSTS.length);
    for (const [index, cost] of LATE_COSTS.entries()) {
      expect(rows[index].textContent).toContain(cost.title);
      expect(rows[index].textContent).toContain(`${cost.amount_text} i måneden`);
      expect(
        within(rows[index]).getByRole("button", { name: `Stopp ${cost.title}` }),
      ).toBeInTheDocument();
    }
  });

  it("is hidden with no running cost", async () => {
    await showBank();
    expect(screen.queryByRole("region", { name: "Utgifter hver måned" })).toBeNull();
  });

  it("a bound cost's «Stopp» is locked with the engine's reason and sends nothing", async () => {
    const user = userEvent.setup();
    const reason = SPENDING_TEXTS.bindingReason("mars");
    const bound = LATE_COSTS.map((c, i) => (i === 2 ? { ...c, stop_locked_reason: reason } : c));
    await showBank(envelope({ ...HUB_VIEW, bank: withCosts(BANK, bound) }));
    const stop = costs().getByRole("button", { name: `Stopp ${bound[2].title}` });
    expect(stop).toHaveAttribute("aria-disabled", "true");
    expect(stop).toHaveAccessibleDescription(reason);
    expect(screen.getByText(reason)).toBeVisible();
    await user.click(stop);
    expect(postAction).not.toHaveBeenCalled();
  });

  it("«Stopp» sends stop_cost, the cost leaves the list and it is announced", async () => {
    const user = userEvent.setup();
    const [first, ...rest] = LATE_COSTS;
    const stopped: PlayerView = {
      ...COSTS_VIEW,
      state_version: COSTS_VIEW.state_version + 1,
      bank: withCosts(BANK, rest),
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(stopped, { result: { result_id: null, replayed: false } }),
    });
    await showBank(envelope(COSTS_VIEW));
    await user.click(costs().getByRole("button", { name: `Stopp ${first.title}` }));
    expect(postAction.mock.calls[0][0]).toMatchObject({
      action: { type: "stop_cost", cost: first.id },
    });
    await waitFor(() => expect(announce).toHaveBeenCalledWith(costStoppedMessage(first.title)));
    expect(costs().getAllByRole("listitem")).toHaveLength(rest.length);
    await waitFor(() =>
      expect(screen.getByRole("heading", { name: "Utgifter hver måned" })).toHaveFocus(),
    );
  });

  it("stopping the last cost removes the section and moves focus to the month's heading", async () => {
    const user = userEvent.setup();
    const [only] = LATE_COSTS;
    const one: PlayerView = { ...HUB_VIEW, bank: withCosts(BANK, [only]) };
    const none: PlayerView = {
      ...one,
      state_version: one.state_version + 1,
      bank: withCosts(BANK, []),
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(none, { result: { result_id: null, replayed: false } }),
    });
    await showBank(envelope(one));
    await user.click(costs().getByRole("button", { name: `Stopp ${only.title}` }));
    await waitFor(() =>
      expect(screen.queryByRole("region", { name: "Utgifter hver måned" })).toBeNull(),
    );
    await waitFor(() =>
      expect(screen.getByRole("heading", { level: 2, name: "Januar" })).toHaveFocus(),
    );
    expect(announce).toHaveBeenCalledWith(costStoppedMessage(only.title));
  });

  it("a refused stop shows the server's message in the chrome line and keeps the cost", async () => {
    const user = userEvent.setup();
    const message = "Denne utgiften er stoppet eller finnes ikke.";
    postAction.mockResolvedValue(refused("cost_not_running", COSTS_VIEW, message));
    await showBank(envelope(COSTS_VIEW));
    await user.click(costs().getByRole("button", { name: `Stopp ${LATE_COSTS[0].title}` }));
    await waitFor(() => expect(screen.getByText(message, { selector: "p" })).toBeInTheDocument());
    expect(costs().getAllByRole("listitem")).toHaveLength(LATE_COSTS.length);
    expect(announce).not.toHaveBeenCalledWith(costStoppedMessage(LATE_COSTS[0].title));
  });
});

/** The experience's row button: the label names it, the name follows for a screen reader. */
const BUY_EXPERIENCE = "Kjøp opplevelsen Den store opplevelsen";
/** The open confirm sheet (#382), and its purchase button. */
const purchaseSheet = () => within(screen.getByRole("dialog", { name: "Vil du kjøpe dette?" }));
/** «Flytt» also while a sheet hides the page from the accessibility tree. */
const flyttBehind = () => screen.getByRole("button", { name: "Flytt", hidden: true });

describe("/penger, «Kan kjøpes eller selges» (Story 5.4)", () => {
  const options = () => within(screen.getByRole("region", { name: "Kan kjøpes eller selges" }));

  it("lists the open option with its price, the same as its offer shows it", async () => {
    await showBank(envelope(withOption(HUB_VIEW, EXPERIENCE.available)));
    const [row] = options().getAllByRole("listitem");
    expect(row).toHaveTextContent("Den store opplevelsen");
    expect(row).toHaveTextContent(plain(EXPERIENCE.available.price_text!));
    expect(within(row).getByRole("button", { name: BUY_EXPERIENCE })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("is hidden with no open option", async () => {
    await showBank();
    expect(screen.queryByRole("region", { name: "Kan kjøpes eller selges" })).toBeNull();
  });

  it.each([
    ["missing", EXPERIENCE.missing_money],
    ["locked by age", EXPERIENCE.locked],
  ])("%s: «Kjøp» is locked with the engine's status and sends nothing", async (_, option) => {
    const user = userEvent.setup();
    await showBank(envelope(withOption(HUB_VIEW, option)));
    const button = options().getByRole("button", { name: BUY_EXPERIENCE });
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAccessibleDescription(option.status_text!);
    await user.click(button);
    expect(postAction).not.toHaveBeenCalled();
  });

  it("while an option saves, «Flytt» keeps its label and is locked, not «Lagrer …»", async () => {
    const user = userEvent.setup();
    const before = withOption(HUB_VIEW, EXPERIENCE.available);
    const after: PlayerView = {
      ...withOption(HUB_VIEW, EXPERIENCE.taken, []),
      state_version: before.state_version + 1,
    };
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank(envelope(before));
    await user.type(field(), "100");
    await user.click(options().getByRole("button", { name: BUY_EXPERIENCE }));
    expect(postAction).not.toHaveBeenCalled();
    await user.click(purchaseSheet().getByRole("button", { name: "Kjøp opplevelsen" }));
    expect(postAction).toHaveBeenCalledOnce();
    // The sheet's button reads «Lagrer …»; «Flytt» keeps its label and is locked.
    expect(purchaseSheet().getByRole("button", { name: "Lagrer …" })).toBeInTheDocument();
    expect(flyttBehind()).toHaveTextContent("Flytt");
    expect(flyttBehind()).toHaveAttribute("aria-disabled", "true");
    await user.click(flyttBehind());
    expect(postAction).toHaveBeenCalledOnce();
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(after, { result: { result_id: null, replayed: false } }),
      }),
    );
    expect(flytt()).not.toHaveAttribute("aria-disabled");
  });

  it("«Kjøp» asks in the sheet, which sends take_option; the option leaves the list and focus goes on", async () => {
    const user = userEvent.setup();
    const before = withOption(HUB_VIEW, EXPERIENCE.available);
    const after: PlayerView = {
      ...withOption(HUB_VIEW, EXPERIENCE.taken, []),
      state_version: before.state_version + 1,
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(after, { result: { result_id: null, replayed: false } }),
    });
    await showBank(envelope(before));
    await user.click(options().getByRole("button", { name: BUY_EXPERIENCE }));
    await user.click(purchaseSheet().getByRole("button", { name: "Kjøp opplevelsen" }));
    expect(postAction.mock.calls[0][0]).toMatchObject({
      action: { type: "take_option", option: "experience" },
    });
    await waitFor(() =>
      expect(announce).toHaveBeenCalledWith(optionTakenMessage("Den store opplevelsen")),
    );
    await waitFor(() =>
      expect(screen.queryByRole("region", { name: "Kan kjøpes eller selges" })).toBeNull(),
    );
    await waitFor(() =>
      expect(screen.getByRole("heading", { level: 2, name: "Januar" })).toHaveFocus(),
    );
  });
});

describe("/penger, the moped (Story 8.3)", () => {
  const region = () => within(screen.getByRole("region", { name: "Kan kjøpes eller selges" }));
  const BOUGHT: PlayerView = {
    ...withMoped(HUB_VIEW, [], OWNED_MOPED),
    state_version: HUB_VIEW.state_version + 1,
  };
  const SOLD: PlayerView = {
    ...withMoped(HUB_VIEW, MOPED_OFFERS),
    state_version: HUB_VIEW.state_version + 2,
  };
  const ok = (state: PlayerView): GameApiResult => ({
    kind: "ok",
    data: envelope(state, { result: { result_id: null, replayed: false } }),
  });
  const sellButton = () => region().getByRole("button", { name: "Selg Mopeden din" });

  it("shows the two moped rows in «Kan kjøpes eller selges», used first", async () => {
    await showBank(envelope(withMoped(HUB_VIEW, MOPED_OFFERS)));
    const rows = region().getAllByRole("listitem");
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent("Brukt moped");
    expect(rows[0]).toHaveTextContent(plain(MOPED_OFFERS[0].price_text));
    const locked = within(rows[1]).getByRole("button", { name: "Kjøp ny moped" });
    expect(locked).toHaveAttribute("aria-disabled", "true");
    expect(locked).toHaveAccessibleDescription(MOPED_OFFERS[1].status_text!);
  });

  it("«Kjøp brukt moped» asks in the sheet, which sends buy_moped; the owned moped takes the rows' place", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(ok(BOUGHT));
    await showBank(envelope(withMoped(HUB_VIEW, MOPED_OFFERS)));
    await user.click(region().getByRole("button", { name: "Kjøp brukt moped" }));
    expect(postAction).not.toHaveBeenCalled();
    await user.click(purchaseSheet().getByRole("button", { name: "Kjøp brukt moped" }));
    expect(postAction.mock.calls[0][0].action).toEqual({ type: "buy_moped", model: "used" });
    await waitFor(() => expect(announce).toHaveBeenCalledWith(optionTakenMessage("Brukt moped")));
    const [row] = region()
      .getAllByRole("listitem")
      .filter((li) => li.dataset.option === "moped");
    expect(row).toHaveTextContent("Mopeden din");
    expect(row).toHaveTextContent("Verdi nå");
    expect(row).toHaveTextContent(plain(OWNED_MOPED.value_text));
    expect(row).toHaveTextContent(plain(OWNED_MOPED.sub[1]));
    await waitFor(() =>
      expect(
        screen.getByRole("heading", { level: 2, name: "Kan kjøpes eller selges" }),
      ).toHaveFocus(),
    );
  });

  it("while a moped buy saves, «Flytt» keeps its label and is locked, not «Lagrer …»", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank(envelope(withMoped(HUB_VIEW, MOPED_OFFERS)));
    await user.type(field(), "100");
    await user.click(region().getByRole("button", { name: "Kjøp brukt moped" }));
    await user.click(purchaseSheet().getByRole("button", { name: "Kjøp brukt moped" }));
    expect(postAction).toHaveBeenCalledOnce();
    expect(purchaseSheet().getByRole("button", { name: "Lagrer …" })).toBeInTheDocument();
    expect(flyttBehind()).toHaveTextContent("Flytt");
    expect(flyttBehind()).toHaveAttribute("aria-disabled", "true");
    await user.click(flyttBehind());
    expect(postAction).toHaveBeenCalledOnce();
    await act(async () => answer(ok(BOUGHT)));
    expect(flytt()).not.toHaveAttribute("aria-disabled");
  });

  it("«Selg» asks once in a sheet with the value and what changes, safe first", async () => {
    const user = userEvent.setup();
    await showBank(envelope(BOUGHT));
    await user.click(sellButton());
    const sheet = within(await screen.findByRole("dialog", { name: "Selge mopeden?" }));
    expect(sheet.getByText(plain(OWNED_MOPED.sheet_value))).toBeInTheDocument();
    expect(sheet.getByText(OWNED_MOPED.sheet_changes)).toBeInTheDocument();
    const buttons = sheet.getAllByRole("button").filter((b) => b.textContent !== "");
    expect(buttons.map((b) => b.textContent)).toEqual(["Avbryt", "Selg mopeden"]);
    await user.click(sheet.getByRole("button", { name: "Avbryt" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(postAction).not.toHaveBeenCalled();
    expect(sellButton()).toHaveFocus();
  });

  it("a gift moped in the month it was taken: «Selg» is locked with its reason and opens no sheet (Story 8.4)", async () => {
    const user = userEvent.setup();
    const reason = "Du kan selge gavemopeden fra neste måned.";
    const gift: PlayerView = {
      ...withMoped(HUB_VIEW, [], {
        ...OWNED_MOPED,
        sub: ["Fikk den i gave.", OWNED_MOPED.sub[1]],
        locked: true,
        sell_reason: reason,
      }),
      state_version: HUB_VIEW.state_version + 1,
    };
    await showBank(envelope(gift));
    const button = sellButton();
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAccessibleDescription(reason);
    await user.click(button);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(postAction).not.toHaveBeenCalled();
  });

  it("a confirmed sale: «Lagrer …», then the sheet closes, focus on the heading, the sale announced", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank(envelope(BOUGHT));
    await user.click(sellButton());
    const sheet = within(await screen.findByRole("dialog"));
    await user.click(sheet.getByRole("button", { name: "Selg mopeden" }));
    expect(postAction.mock.calls[0][0].action).toEqual({ type: "sell_moped" });
    const saving = sheet.getByRole("button", { name: "Lagrer …" });
    expect(saving).toHaveAttribute("aria-disabled", "true");
    expect(flytt()).toHaveAttribute("aria-disabled", "true");
    await act(async () => answer(ok(SOLD)));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(announce).toHaveBeenCalledWith(MOPED_SOLD_MESSAGE);
    await waitFor(() =>
      expect(
        screen.getByRole("heading", { level: 2, name: "Kan kjøpes eller selges" }),
      ).toHaveFocus(),
    );
    expect(region().queryByRole("button", { name: "Selg Mopeden din" })).toBeNull();
    expect(region().getByRole("button", { name: "Kjøp brukt moped" })).toBeInTheDocument();
  });

  it("offline, the sheet's «Selg mopeden» is locked by the offline bar, and × and Esc still close it", async () => {
    const user = userEvent.setup();
    await showBank(envelope(BOUGHT));
    await user.click(sellButton());
    const sheet = within(await screen.findByRole("dialog"));
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => false);
    try {
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      const confirm = sheet.getByRole("button", { name: "Selg mopeden" });
      expect(confirm).toHaveAttribute("aria-disabled", "true");
      expect(confirm).toHaveAccessibleDescription(OFFLINE_MESSAGE);
      await user.click(confirm);
      expect(postAction).not.toHaveBeenCalled();
      await user.keyboard("{Escape}");
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    } finally {
      onLine.mockRestore();
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
    }
    // × closes it too: open it again online, go offline, close with ×.
    await user.click(sellButton());
    const again = within(await screen.findByRole("dialog"));
    const offlineAgain = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => false);
    try {
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      const close = again.getByRole("button", { name: "Lukk" });
      expect(close).not.toHaveAttribute("aria-disabled");
      await user.click(close);
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    } finally {
      offlineAgain.mockRestore();
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
    }
  });

  /** A sale sent, then the connection lost and the sheet closed with Esc while it waits. */
  async function closeWhileSelling(user: ReturnType<typeof userEvent.setup>) {
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank(envelope(BOUGHT));
    await user.click(sellButton());
    const sheet = within(await screen.findByRole("dialog"));
    await user.click(sheet.getByRole("button", { name: "Selg mopeden" }));
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => false);
    act(() => {
      window.dispatchEvent(new Event("offline"));
    });
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    onLine.mockRestore();
    act(() => {
      window.dispatchEvent(new Event("online"));
    });
    return async () => {
      await act(async () => answer(ok(SOLD)));
      await waitFor(() => expect(announce).toHaveBeenCalledWith(MOPED_SOLD_MESSAGE));
      // settle() moves focus in the next frame.
      await act(() => new Promise<void>((resolve) => requestAnimationFrame(() => resolve())));
    };
  }

  it("a sale that ends after the sheet was closed leaves focus where the player moved it", async () => {
    const user = userEvent.setup();
    const finish = await closeWhileSelling(user);
    act(() => flytt().focus());
    await finish();
    expect(flytt()).toHaveFocus();
    expect(
      screen.getByRole("heading", { level: 2, name: "Kan kjøpes eller selges" }),
    ).not.toHaveFocus();
  });

  it("a sale that ends after the sheet was closed, with focus still in the section, moves it to the heading", async () => {
    const user = userEvent.setup();
    const finish = await closeWhileSelling(user);
    act(() => sellButton().focus());
    await finish();
    await waitFor(() =>
      expect(
        screen.getByRole("heading", { level: 2, name: "Kan kjøpes eller selges" }),
      ).toHaveFocus(),
    );
  });

  it("a slow sale reads «Prøver fortsatt …» in the sheet, whose «Prøv igjen» resends it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      postAction.mockReturnValue(new Promise(() => {}));
      await showBank(envelope(BOUGHT));
      await user.click(sellButton());
      const sheet = within(await screen.findByRole("dialog"));
      await user.click(sheet.getByRole("button", { name: "Selg mopeden" }));
      expect(sheet.getByRole("button", { name: "Lagrer …" })).toBeInTheDocument();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(sheet.getByRole("button", { name: STILL_TRYING_MESSAGE })).toBeInTheDocument();
      // One «Prøv igjen» only, the sheet's: the transfer section behind it shows none (#458).
      // `hidden` counts what the open sheet hides from the accessibility tree too.
      expect(screen.getAllByRole("button", { name: "Prøv igjen", hidden: true })).toHaveLength(1);
      const move = within(screen.getByRole("region", { name: "Flytt penger", hidden: true }));
      expect(move.queryByRole("button", { name: "Prøv igjen", hidden: true })).toBeNull();
      const close = sheet.getByRole("button", { name: "Lukk" });
      expect(close).toHaveAttribute("aria-disabled", "true");
      await user.keyboard("{Escape}");
      expect(screen.getByRole("dialog")).toBeInTheDocument();
      await user.click(sheet.getByRole("button", { name: "Prøv igjen" }));
      await waitFor(() => expect(postAction).toHaveBeenCalledTimes(2));
      expect(postAction.mock.calls[1][0].action).toEqual({ type: "sell_moped" });
    } finally {
      vi.useRealTimers();
    }
  });

  it.each([
    [
      "the used moped",
      "Kjøp brukt moped",
      "Kjøp brukt moped",
      { type: "buy_moped", model: "used" },
    ],
    [
      "the experience",
      BUY_EXPERIENCE,
      "Kjøp opplevelsen",
      { type: "take_option", option: "experience" },
    ],
  ])(
    "a slow purchase of %s reads «Prøver fortsatt …» in its sheet, whose «Prøv igjen» is the only one (issue 382)",
    async (_, row, confirm, action) => {
      vi.useFakeTimers({ shouldAdvanceTime: true });
      try {
        const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
        postAction.mockReturnValue(new Promise(() => {}));
        const view = withOption(withMoped(HUB_VIEW, MOPED_OFFERS), EXPERIENCE.available);
        await showBank(envelope(view));
        await user.click(region().getByRole("button", { name: row }));
        const sheet = purchaseSheet();
        await user.click(sheet.getByRole("button", { name: confirm }));
        await act(async () => {
          await vi.advanceTimersByTimeAsync(5000);
        });
        expect(sheet.getByRole("button", { name: STILL_TRYING_MESSAGE })).toBeInTheDocument();
        expect(screen.getAllByRole("button", { name: "Prøv igjen", hidden: true })).toHaveLength(1);
        const move = within(screen.getByRole("region", { name: "Flytt penger", hidden: true }));
        expect(move.queryByRole("button", { name: "Prøv igjen", hidden: true })).toBeNull();
        await user.keyboard("{Escape}");
        expect(screen.getByRole("dialog")).toBeInTheDocument();
        await user.click(sheet.getByRole("button", { name: "Prøv igjen" }));
        await waitFor(() => expect(postAction).toHaveBeenCalledTimes(2));
        expect(postAction.mock.calls[1][0].action).toEqual(action);
      } finally {
        vi.useRealTimers();
      }
    },
  );

  it("a purchase that ends after its sheet was closed offline leaves focus where the player moved it (issue 382)", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank(envelope(withMoped(HUB_VIEW, MOPED_OFFERS)));
    await user.click(region().getByRole("button", { name: "Kjøp brukt moped" }));
    await user.click(purchaseSheet().getByRole("button", { name: "Kjøp brukt moped" }));
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => false);
    act(() => {
      window.dispatchEvent(new Event("offline"));
    });
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    onLine.mockRestore();
    act(() => {
      window.dispatchEvent(new Event("online"));
    });
    act(() => flytt().focus());
    await act(async () => answer(ok(BOUGHT)));
    await waitFor(() => expect(announce).toHaveBeenCalledWith(optionTakenMessage("Brukt moped")));
    await act(() => new Promise<void>((resolve) => requestAnimationFrame(() => resolve())));
    expect(flytt()).toHaveFocus();
  });

  it("a slow sale with its sheet closed (back in the bank) keeps the transfer's «Prøv igjen»", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      postAction.mockReturnValue(new Promise(() => {}));
      const { unmount } = await showBankRendered(envelope(BOUGHT));
      await user.click(sellButton());
      const sheet = within(await screen.findByRole("dialog"));
      await user.click(sheet.getByRole("button", { name: "Selg mopeden" }));
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      // Leaving the bank and coming back: the sheet is closed, the sale still trying.
      unmount();
      render(<BankStatus />);
      await screen.findByRole("heading", { level: 1, name: "Banken" });
      expect(screen.queryByRole("dialog")).toBeNull();
      // One «Prøv igjen» on screen, the transfer section's (#458); the closed sheet's is not.
      expect(screen.getAllByRole("button", { name: "Prøv igjen" })).toHaveLength(1);
      const move = within(screen.getByRole("region", { name: "Flytt penger" }));
      await user.click(move.getByRole("button", { name: "Prøv igjen" }));
      await waitFor(() => expect(postAction).toHaveBeenCalledTimes(2));
      expect(postAction.mock.calls[1][0].action).toEqual({ type: "sell_moped" });
    } finally {
      vi.useRealTimers();
    }
  });

  it("a refused sale closes the sheet and shows the server's message", async () => {
    const user = userEvent.setup();
    const message = "Det valget kan du ikke ta nå.";
    postAction.mockResolvedValue(refused("invalid_option", SOLD, message));
    await showBank(envelope(BOUGHT));
    await user.click(sellButton());
    const sheet = within(await screen.findByRole("dialog"));
    await user.click(sheet.getByRole("button", { name: "Selg mopeden" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByText(message, { selector: "p" })).toBeInTheDocument();
    expect(announce).not.toHaveBeenCalledWith(MOPED_SOLD_MESSAGE);
  });

  it("a finished life locks «Selg» and opens nothing", async () => {
    const user = userEvent.setup();
    await showBank(envelope(withMoped(HUB_VIEW, [], { ...OWNED_MOPED, locked: true })));
    await user.click(sellButton());
    expect(sellButton()).toHaveAttribute("aria-disabled", "true");
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("/penger, «Forenklet» (Story 9.3)", () => {
  it("«Skjønner» stores D6: the note goes and focus moves to the (i), with no refetch", async () => {
    const user = userEvent.setup();
    markDisclosureSeen.mockResolvedValue({ kind: "ok", data: undefined });
    await showBank();
    expect(getGameAnswer).toHaveBeenCalledTimes(1);
    await user.click(screen.getByRole("button", { name: "Skjønner" }));
    expect(markDisclosureSeen).toHaveBeenCalledWith({ disclosure_id: "D6" });
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
    expect(screen.getByRole("button", { name: "Forenklet: Alle satser" })).toHaveFocus();
    expect(getGameAnswer).toHaveBeenCalledTimes(1);
  });

  it("shows D6 (the rates) as a note under the h1 the first time", async () => {
    await showBank();
    const note = screen.getByRole("note", { name: "Forenklet" });
    expect(note).toHaveAttribute("data-disclosure", "D6");
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
  });

  it("once seen, D6 is behind the (i) beside the h1", async () => {
    const h1 = await showBank(envelope(withSeenDisclosures(HUB_VIEW, ["D6"])));
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
    const info = screen.getByRole("button", { name: "Forenklet: Alle satser" });
    expect(info.parentElement).toBe(h1.parentElement);
  });
});

describe("/penger, the crisis check (Story 7.5)", () => {
  it("shows «Ingen krise på vei» on top, under the heading row (ci-resultat)", async () => {
    await showBank();
    const band = document.getElementById("crisis-check")!;
    const check = HUB_ENVELOPE.state.crisis!.check!;
    expect(check.status).toBe("none");
    expect(band).toHaveTextContent(check.heading);
    expect(band).toHaveTextContent(check.sentence);
    expect(band).toHaveAttribute("data-tone", "good");
    expect(band).toHaveAttribute("tabindex", "-1");
    // On top: before the accounts.
    const accounts = screen.getByRole("region", { name: "Kontoene dine" });
    expect(band.compareDocumentPosition(accounts) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("month 60 with the loss ahead: the band says so, in the bad tone (ci-siste)", async () => {
    await showBank(envelope(LAST_MONTH_VIEW));
    const band = document.getElementById("crisis-check")!;
    const check = LAST_MONTH_VIEW.crisis!.check!;
    expect(check.status).toBe("last");
    expect(band).toHaveTextContent(check.heading);
    expect(band).toHaveAttribute("data-tone", "bad");
  });
});

describe("/penger, the car (Story 8.5)", () => {
  const CAR: NonNullable<NonNullable<PlayerView["belongings"]>["car"]> = {
    name: "Bilen til mamma og pappa",
    description:
      "Du betaler bensinen selv når du låner bilen. Den kommer i tillegg til bussbilletten eller mopeden.",
    fuel_label: "Bensin i måneden",
    fuel: 658,
    fuel_text: "658 kr",
    borrowing: false,
    next_borrowing: false,
    status_text: "Du låner ikke bilen nå.",
    change_text: null,
    action_label: "Lån bilen",
    action_borrow: true,
    locked: false,
    locked_reason: null,
  };
  const withCar = (car: typeof CAR | null): PlayerView => ({
    ...HUB_VIEW,
    belongings: { moped_offers: [], moped: null, car },
  });
  const STARTED: PlayerView = {
    ...withCar({
      ...CAR,
      next_borrowing: true,
      change_text: "Du låner bilen fra mai.",
      action_label: "Slutt å låne",
      action_borrow: false,
    }),
    state_version: HUB_VIEW.state_version + 1,
  };
  const ok = (state: PlayerView): GameApiResult => ({
    kind: "ok",
    data: envelope(state, { result: { result_id: null, replayed: false } }),
  });
  const car = () => screen.queryByRole("region", { name: "Bilen til mamma og pappa" });

  it("shows no car panel without the car licence", async () => {
    await showBank(envelope(withCar(null)));
    expect(car()).toBeNull();
  });

  it("shows the car panel after «Kan kjøpes eller selges» and before the month's transactions", async () => {
    await showBank(
      envelope({
        ...withOption(HUB_VIEW, EXPERIENCE.available),
        belongings: withCar(CAR).belongings,
      }),
    );
    const panel = car();
    expect(panel).not.toBeNull();
    const options = screen.getByRole("region", { name: "Kan kjøpes eller selges" });
    expect(options.compareDocumentPosition(panel!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const month = screen.getByRole("heading", { level: 2, name: "Januar" });
    expect(panel!.compareDocumentPosition(month) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("a slow car send reads «Prøver fortsatt …» with «Prøv igjen» under the car, not the transfer", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      postAction.mockReturnValue(new Promise(() => {}));
      await showBank(envelope(withCar(CAR)));
      await user.click(within(car()!).getByRole("button", { name: "Lån bilen" }));
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(
        within(car()!).getByRole("button", { name: STILL_TRYING_MESSAGE }),
      ).toBeInTheDocument();
      // One «Prøv igjen» only: the car's, not the transfer section's.
      expect(screen.getAllByRole("button", { name: "Prøv igjen" })).toHaveLength(1);
      await user.click(within(car()!).getByRole("button", { name: "Prøv igjen" }));
      await waitFor(() => expect(postAction).toHaveBeenCalledTimes(2));
      expect(postAction.mock.calls[1][0].action).toEqual({ type: "borrow_car", borrow: true });
    } finally {
      vi.useRealTimers();
    }
  });

  it("«Lån bilen» sends borrow_car and locks «Flytt» while it saves, without «Lagrer …»", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank(envelope(withCar(CAR)));
    await user.click(within(car()!).getByRole("button", { name: "Lån bilen" }));
    expect(postAction.mock.calls[0][0].action).toEqual({ type: "borrow_car", borrow: true });
    expect(flytt()).toHaveAttribute("aria-disabled", "true");
    // The locked direction toggle points to the car's saving button, not «Lagrer …».
    const toggle = screen.getByRole("button", { name: "Til sparekontoen" });
    expect(toggle).toHaveAttribute("aria-describedby", "car-borrow-button");
    await act(async () => answer(ok(STARTED)));
    await waitFor(() => expect(announce).toHaveBeenCalledWith("Du låner bilen fra mai."));
    expect(within(car()!).getByRole("button", { name: "Slutt å låne" })).toBeInTheDocument();
  });
});
