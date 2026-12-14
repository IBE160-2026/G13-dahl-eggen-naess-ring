// The hub's CTA under Story 2.8's rules (#254): it reads the pending action and `offline`
// from the game store as the other screens do. The flows through the whole game root are
// in HjemStatus.test.tsx.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { newPageSession, type PageSession, type PendingAction } from "@/shared/api/store";
import type { PlayerView } from "@/shared/api/client";
import {
  HUB_VIEW,
  INTEREST_CHIP,
  LAST_MONTH_VIEW,
  NEW_COPY,
  NEW_COPY_2,
  PLAYTHROUGH_ID,
  withNewRows,
} from "@/shared/test/fixtures/envelopes";
import { pendingAction } from "@/shared/test/fixtures/pending";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Hub } from "./Hub";

const replace = vi.fn();
const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace, push }) }));
const sendAction = vi.fn();
const retryNow = vi.fn();
vi.mock("@/shared/api/game", () => ({
  sendAction: (...args: unknown[]) => sendAction(...args),
  retryNow: () => retryNow(),
}));

afterEach(() => {
  replace.mockReset();
  push.mockReset();
  sendAction.mockReset();
  retryNow.mockReset();
});

const CONTINUE = { type: "continue", plan_version: 0 } as const;

function show(props: { pendingAction?: PendingAction | null; offline?: boolean } = {}) {
  return render(
    <>
      <p id={OFFLINE_BAR_ID}>Ingen nett.</p>
      <Hub
        view={HUB_VIEW}
        hub={HUB_VIEW.hub!}
        pendingAction={props.pendingAction ?? null}
        offline={props.offline ?? false}
        chrome={null}
      />
    </>,
  );
}

describe("Hub, the CTA (Story 2.8 rules)", () => {
  it("a remount mid-save reads «Lagrer …», locked, and sends nothing more", async () => {
    show({ pendingAction: pendingAction(CONTINUE) });
    const cta = screen.getByRole("button", { name: "Lagrer …" });
    expect(cta).toHaveAttribute("aria-disabled", "true");
    await userEvent.setup().click(cta);
    expect(sendAction).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Prøv igjen" })).toBeNull();
  });

  it("still trying: «Prøver fortsatt …» with «Prøv igjen» in the chrome line", async () => {
    show({ pendingAction: pendingAction(CONTINUE, true) });
    expect(screen.getByRole("button", { name: "Prøver fortsatt …" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(retryNow).toHaveBeenCalledOnce();
  });

  it("offline: the CTA is locked, described by the bar, and sends nothing", async () => {
    show({ offline: true });
    const cta = screen.getByRole("button", { name: /Fortsett til februar/ });
    expect(cta).toHaveAttribute("aria-disabled", "true");
    expect(cta).toHaveAccessibleDescription("Ingen nett.");
    await userEvent.setup().click(cta);
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("online with nothing pending, a tap sends one continue", async () => {
    sendAction.mockResolvedValue("sent");
    show();
    const cta = screen.getByRole("button", { name: /Fortsett til februar/ });
    expect(cta).not.toHaveAttribute("aria-disabled");
    expect(cta).not.toHaveAccessibleDescription();
    await userEvent.setup().click(cta);
    expect(sendAction).toHaveBeenCalledOnce();
    expect(sendAction.mock.calls[0][0]).toEqual(CONTINUE);
  });
});

describe("Hub, the wellbeing tile (Story 2.7)", () => {
  it("shows the tile after «Denne måneden» when the view has wellbeing", () => {
    show();
    const month = screen.getByRole("region", { name: "Denne måneden" });
    const tile = screen.getByRole("region", { name: "Trivsel" });
    expect(month.compareDocumentPosition(tile) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(tile).toHaveTextContent("81/100 Det går bra");
  });

  it("shows no tile when the view has none", () => {
    render(
      <Hub
        view={{ ...HUB_VIEW, wellbeing: null }}
        hub={HUB_VIEW.hub!}
        pendingAction={null}
        offline={false}
        chrome={null}
      />,
    );
    expect(screen.queryByRole("region", { name: "Trivsel" })).toBeNull();
  });
});

describe("Hub, «Denne måneden»'s chips (Story 3.1)", () => {
  const withChip = { ...HUB_VIEW.hub!, chips: [INTEREST_CHIP] };

  it("shows no chip when the engine sends none", () => {
    show();
    expect(screen.queryByRole("button", { name: /rente/ })).toBeNull();
  });

  it("shows the interest chip under the sentence; it opens the interest sheet", async () => {
    render(
      <Hub view={HUB_VIEW} hub={withChip} pendingAction={null} offline={false} chrome={null} />,
    );
    const month = screen.getByRole("region", { name: "Denne måneden" });
    const chip = within(month).getByRole("button", { name: INTEREST_CHIP.text });
    expect(chip).toHaveAttribute("aria-haspopup", "dialog");
    expect(month.textContent?.indexOf(HUB_VIEW.hub!.summary!)).toBeLessThan(
      month.textContent!.indexOf(INTEREST_CHIP.text),
    );
    await userEvent.setup().click(chip);
    const sheet = screen.getByRole("dialog", { name: "Rente" });
    const sheetPart = INTEREST_CHIP.sheet!;
    const lines = within(sheet)
      .getAllByRole("listitem")
      .map((item) => item.textContent);
    expect(lines).toEqual(sheetPart.lines);
    expect(sheet.textContent).toContain(sheetPart.intro);
    expect(sheet.textContent).toContain(sheetPart.pointer);
    expect(sheet.textContent).toContain(sheetPart.bsu);
    // The whole text is read with the title when the sheet opens (#323); the button is not.
    expect(sheet).toHaveAccessibleDescription(
      [sheetPart.intro, ...sheetPart.lines, sheetPart.pointer, sheetPart.bsu].join(" "),
    );
    // The pointer and the BSU line are sentences, not links.
    expect(within(sheet).queryByRole("link")).toBeNull();
    await userEvent.setup().click(within(sheet).getByRole("button", { name: "Skjønner" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("the open sheet follows the view: a newer chip's lines, closed when the chip is gone", async () => {
    const hubWith = (chips: typeof withChip.chips) => (
      <Hub
        view={HUB_VIEW}
        hub={{ ...withChip, chips }}
        pendingAction={null}
        offline={false}
        chrome={null}
      />
    );
    const { rerender } = render(hubWith([INTEREST_CHIP]));
    await userEvent.setup().click(screen.getByRole("button", { name: INTEREST_CHIP.text }));
    // A newer view (another device, another month) carries another calculation.
    const newer = {
      ...INTEREST_CHIP,
      sheet: { ...INTEREST_CHIP.sheet!, lines: ["1 kr", "× 1 %", "÷ 12 måneder", "≈ 0 kr"] },
    };
    rerender(hubWith([newer]));
    const lines = within(screen.getByRole("dialog", { name: "Rente" }))
      .getAllByRole("listitem")
      .map((item) => item.textContent);
    expect(lines).toEqual(newer.sheet.lines);
    // The chip is gone: the sheet closes, and a later chip doesn't open it again.
    rerender(hubWith([]));
    expect(screen.queryByRole("dialog")).toBeNull();
    rerender(hubWith([INTEREST_CHIP]));
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});

describe("Hub, the phone (Story 5.1)", () => {
  const SESSION = newPageSession(PLAYTHROUGH_ID);

  function hubWith(rows: (typeof NEW_COPY)[], session: PageSession = SESSION) {
    const view = withNewRows(HUB_VIEW, rows);
    return (
      <Hub
        view={view}
        hub={view.hub!}
        pendingAction={null}
        offline={false}
        chrome={null}
        session={session}
      />
    );
  }

  it("with nothing new: the sticker reads «Mobil», links to /mobil, and no toast", () => {
    render(hubWith([]));
    const sticker = within(screen.getByTestId("scene-stickers")).getByRole("link");
    expect(sticker).toHaveAccessibleName("Mobil");
    expect(sticker).toHaveAttribute("href", "/mobil");
    expect(screen.queryByTestId("sticker-new")).toBeNull();
    expect(screen.queryByTestId("message-toast")).toBeNull();
  });

  it("one new: «1 ny», named «1 ny melding», with the dot; the toast comes first", () => {
    render(hubWith([NEW_COPY]));
    const sticker = within(screen.getByTestId("scene-stickers")).getByRole("link");
    expect(sticker).toHaveTextContent("1 ny");
    expect(sticker).toHaveAccessibleName("1 ny melding");
    expect(screen.getByTestId("sticker-new")).toBeInTheDocument();
    const toast = screen.getByTestId("message-toast");
    // First in reading order: before every other link and heading of the hub.
    expect(screen.getAllByRole("link")[0]).toBe(within(toast).getByRole("link"));
    expect(toast).not.toHaveTextContent("til");
  });

  it("two new: «2 nye» and the toast's «og 1 til»; × moves focus to «Denne måneden»", async () => {
    render(hubWith([NEW_COPY, NEW_COPY_2]));
    expect(within(screen.getByTestId("scene-stickers")).getByRole("link")).toHaveAccessibleName(
      "2 nye meldinger",
    );
    expect(screen.getByTestId("message-toast")).toHaveTextContent("og 1 til");
    await userEvent.setup().click(screen.getByRole("button", { name: "Lukk varselet" }));
    expect(screen.getByRole("heading", { level: 2, name: "Denne måneden" })).toHaveFocus();
  });

  it("an opened row no longer counts, and a closed toast stays closed this month", () => {
    const opened = { ...SESSION, openedMessages: [NEW_COPY.key] };
    const { rerender } = render(hubWith([NEW_COPY, NEW_COPY_2], opened));
    expect(within(screen.getByTestId("scene-stickers")).getByRole("link")).toHaveAccessibleName(
      "1 ny melding",
    );
    expect(screen.getByTestId("message-toast")).toHaveTextContent(NEW_COPY_2.text);
    rerender(hubWith([NEW_COPY, NEW_COPY_2], { ...opened, toastClosedMonth: 1 }));
    expect(screen.queryByTestId("message-toast")).toBeNull();
  });

  it("a toast closed last month shows again in a new month with a new message", () => {
    const view = withNewRows(HUB_VIEW, [NEW_COPY]);
    const february = { ...view, calendar: { ...view.calendar!, month: 2 } };
    render(
      <Hub
        view={february}
        hub={february.hub!}
        pendingAction={null}
        offline={false}
        chrome={null}
        session={{ ...SESSION, toastClosedMonth: 1 }}
      />,
    );
    expect(screen.getByTestId("message-toast")).toHaveTextContent(NEW_COPY.text);
  });
});

describe("Hub, the wage and spending chips and the job sticker (Story 6.3)", () => {
  const WAGE = { kind: "wage", amount: 5911, text: "+5 911 kr lønn", sheet: null } as const;
  const SPENT = { kind: "spending", amount: -4433, text: "−4 433 kr brukt", sheet: null } as const;

  function showHub(hub: NonNullable<typeof HUB_VIEW.hub>, job: typeof HUB_VIEW.job = null) {
    render(
      <Hub
        view={{ ...HUB_VIEW, job }}
        hub={hub}
        pendingAction={null}
        offline={false}
        chrome={null}
      />,
    );
    return screen.getByRole("region", { name: "Denne måneden" });
  }

  it("shows the wage, spending and interest chips in the engine's order, with no sentence", () => {
    const month = showHub({ ...HUB_VIEW.hub!, summary: null, chips: [WAGE, SPENT, INTEREST_CHIP] });
    expect(month.querySelector("h2 + p")).toBeNull();
    const text = month.textContent!;
    expect(text.indexOf(WAGE.text)).toBeLessThan(text.indexOf(SPENT.text));
    expect(text.indexOf(SPENT.text)).toBeLessThan(text.indexOf(INTEREST_CHIP.text));
    // Only the interest chip opens a sheet.
    expect(within(month).queryByRole("button", { name: WAGE.text })).toBeNull();
    expect(within(month).getByRole("button", { name: INTEREST_CHIP.text })).toBeInTheDocument();
  });

  it("shows the engine's sentence in a month with no chip", () => {
    const month = showHub({ ...HUB_VIEW.hub!, summary: "Ingen lønn denne måneden.", chips: [] });
    expect(month).toHaveTextContent("Ingen lønn denne måneden.");
  });

  it("puts the job sticker after the phone's while a job runs; none without", () => {
    const job = {
      current: null,
      offers: [],
      next_text: null,
      sticker: "Jobb 10 t i uka",
      summer: null,
      hours: null,
      extra_shifts: null,
      employer_offers: [],
      dot: false,
    };
    showHub(HUB_VIEW.hub!, job);
    const links = within(screen.getByTestId("scene-stickers")).getAllByRole("link");
    expect(links.map((link) => link.getAttribute("href"))).toEqual(["/mobil", "/jobb"]);
    expect(links[1]).toHaveAccessibleName("Jobb 10 t i uka");
  });

  it("has no job sticker with no job", () => {
    showHub(HUB_VIEW.hub!);
    const links = within(screen.getByTestId("scene-stickers")).getAllByRole("link");
    expect(links.map((link) => link.getAttribute("href"))).toEqual(["/mobil"]);
  });
});

describe("Hub, «Ble ikke noe av» (Story 6.2)", () => {
  it("shows a note card for each activity last month's end dropped, under «Denne måneden»", () => {
    const text = "Kino ble ikke noe av. Du manglet 78\u00a0kr da mars var over.";
    const view = {
      ...HUB_VIEW,
      plan: {
        ...HUB_VIEW.plan!,
        dropped: [{ activity: "A-008", title: "Kino", label: "Ble ikke noe av", text }],
      },
    };
    render(<Hub view={view} hub={view.hub!} pendingAction={null} offline={false} chrome={null} />);
    const month = screen.getByRole("region", { name: "Denne måneden" });
    const list = within(month).getByRole("list", { name: "Aktiviteter som ikke ble noe av" });
    expect(
      within(list)
        .getAllByRole("listitem")
        .map((item) => item.textContent),
    ).toEqual([`Ble ikke noe av${text}`]);
  });

  it("shows none when nothing was dropped", () => {
    show();
    expect(screen.queryByRole("list", { name: "Aktiviteter som ikke ble noe av" })).toBeNull();
  });
});

// The crisis check (Story 7.5, UX-DR26): the band above the CTA when something would start a
// crisis, and the confirm sheet while `continue_warning` isn't `none`. The `now` and `later`
// checks are the engine's shapes with v1's words; month 60's comes from ci-siste's dump.
type Check = NonNullable<NonNullable<PlayerView["crisis"]>["check"]>;
const BELOW_ZERO = "Brukskontoen er i minus.";
const NOW: Check = {
  status: "now",
  tone: "bad",
  heading: "Krise i februar hvis du fortsetter nå",
  sentence: BELOW_ZERO,
  month: 2,
  triggers: ["below_zero"],
};
const LATER: Check = {
  ...NOW,
  status: "later",
  heading: "Krise i april hvis det fortsatt gjelder da",
  sentence: `${BELOW_ZERO} Det har nettopp vært en krise, så en ny kan ikke starte med en gang.`,
  month: 4,
};
const NONE: Check = {
  status: "none",
  tone: "good",
  heading: "Ingen krise på vei",
  sentence: "Ingenting av det som starter en krise, gjelder nå.",
  month: null,
  triggers: [],
};

function withCrisis(
  check: Check,
  warning: PlayerView["continue_warning"] = "none",
  text: string | null = null,
  skipped: string | null = null,
): PlayerView {
  return {
    ...HUB_VIEW,
    crisis: { check, skipped },
    continue_warning: warning,
    continue_warning_text: text,
  };
}

function hubTree(view: PlayerView, offline = false) {
  return (
    <>
      <p id={OFFLINE_BAR_ID}>Ingen nett.</p>
      <Hub view={view} hub={view.hub!} pendingAction={null} offline={offline} chrome={null} />
    </>
  );
}

function showView(view: PlayerView, offline = false) {
  return render(hubTree(view, offline));
}

describe("Hub, the crisis check (Story 7.5)", () => {
  it("with nothing coming, no band and the CTA continues at once", async () => {
    sendAction.mockResolvedValue("sent");
    showView(withCrisis(NONE));
    expect(document.getElementById("crisis-check")).toBeNull();
    await userEvent.setup().click(screen.getByRole("button", { name: /Fortsett til februar/ }));
    expect(sendAction).toHaveBeenCalledWith(CONTINUE, expect.anything());
  });

  it("«Kortet er betalt» stays in the bank: no band on the hub", () => {
    showView(withCrisis({ ...NONE, status: "paid", heading: "Kortet er betalt" }));
    expect(document.getElementById("crisis-check")).toBeNull();
  });

  it("a trigger new in month 60 shows the band, never «Kortet er betalt», and asks nothing", async () => {
    sendAction.mockResolvedValue("sent");
    const FINAL: Check = {
      status: "final",
      tone: "bad",
      heading: "Ingen krise, men dette gjelder nå",
      sentence:
        "Brukskontoen er i minus. Det gir ikke tap, men det står i oppsummeringen når spillet er slutt.",
      month: null,
      triggers: ["below_zero"],
    };
    showView(withCrisis(FINAL));
    const band = document.getElementById("crisis-check")!;
    expect(band).toHaveTextContent(FINAL.heading);
    expect(band).not.toHaveTextContent("Kortet er betalt");
    await userEvent.setup().click(screen.getByRole("button", { name: /Fortsett til februar/ }));
    expect(sendAction).toHaveBeenCalledOnce();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("a trigger during a cooldown shows the band and continues with no sheet", async () => {
    sendAction.mockResolvedValue("sent");
    showView(withCrisis(LATER));
    const band = document.getElementById("crisis-check")!;
    expect(band).toHaveTextContent(LATER.heading);
    expect(band).toHaveTextContent(LATER.sentence);
    expect(band).toHaveAttribute("tabindex", "-1");
    expect(band).toHaveAttribute("data-tone", "bad");
    const cta = screen.getByRole("button", { name: /Fortsett til februar/ });
    expect(cta).not.toHaveAttribute("aria-haspopup");
    await userEvent.setup().click(cta);
    expect(sendAction).toHaveBeenCalledOnce();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("a crisis next month: the CTA opens the sheet, «Til banken» first and sends nothing", async () => {
    const user = userEvent.setup();
    showView(withCrisis(NOW, "trigger", NOW.heading));
    expect(document.getElementById("crisis-check")).toHaveTextContent(NOW.heading);
    const cta = screen.getByRole("button", { name: /Fortsett til februar/ });
    expect(cta).toHaveAttribute("aria-haspopup", "dialog");
    await user.click(cta);
    const sheet = await screen.findByRole("dialog", { name: NOW.heading });
    expect(sheet).toHaveAccessibleDescription(BELOW_ZERO);
    const buttons = within(sheet)
      .getAllByRole("button")
      .map((button) => button.textContent);
    expect(buttons.filter((t) => t === "Til banken" || t === "Fortsett likevel")).toEqual([
      "Til banken",
      "Fortsett likevel",
    ]);
    expect(sendAction).not.toHaveBeenCalled();
    await user.click(within(sheet).getByRole("button", { name: "Til banken" }));
    expect(push).toHaveBeenCalledWith("/penger");
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("«Fortsett likevel» sends the one continue", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("sent");
    showView(withCrisis(NOW, "trigger", NOW.heading));
    await user.click(screen.getByRole("button", { name: /Fortsett til februar/ }));
    const sheet = await screen.findByRole("dialog", { name: NOW.heading });
    await user.click(within(sheet).getByRole("button", { name: "Fortsett likevel" }));
    expect(sendAction).toHaveBeenCalledOnce();
    expect(sendAction).toHaveBeenCalledWith(CONTINUE, expect.anything());
  });

  it("offline: «Fortsett likevel» is locked, described by the bar, and sends nothing", async () => {
    const user = userEvent.setup();
    const view = withCrisis(NOW, "trigger", NOW.heading);
    const { rerender } = showView(view);
    await user.click(screen.getByRole("button", { name: /Fortsett til februar/ }));
    const sheet = await screen.findByRole("dialog", { name: NOW.heading });
    // The connection drops while the sheet is open.
    rerender(hubTree(view, true));
    const anyway = within(sheet).getByRole("button", { name: "Fortsett likevel" });
    expect(anyway).toHaveAttribute("aria-disabled", "true");
    expect(anyway).toHaveAccessibleDescription("Ingen nett.");
    await user.click(anyway);
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("closes the open sheet when continuing stops asking, and doesn't reopen it unasked", async () => {
    const user = userEvent.setup();
    const asking = withCrisis(NOW, "trigger", NOW.heading);
    const { rerender } = showView(asking);
    const cta = screen.getByRole("button", { name: /Fortsett til februar/ });
    await user.click(cta);
    await screen.findByRole("dialog", { name: NOW.heading });
    // Another device fixed it: the view no longer asks.
    rerender(hubTree(withCrisis(NONE)));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: /Fortsett til februar/ })).toHaveFocus();
    // It asks again later the same month: the sheet waits for the CTA.
    rerender(hubTree(asking));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("month 60 asks with its own text and the band's last line (ci-siste)", async () => {
    const user = userEvent.setup();
    const view = LAST_MONTH_VIEW;
    expect(view.continue_warning).toBe("month_60");
    showView(view);
    const band = document.getElementById("crisis-check")!;
    expect(band).toHaveTextContent(view.crisis!.check!.heading);
    await user.click(screen.getByRole("button", { name: /Se hvordan det gikk/ }));
    const sheet = await screen.findByRole("dialog", { name: view.continue_warning_text! });
    expect(sheet).toHaveAccessibleDescription(view.crisis!.check!.sentence);
  });

  it("shows the skipped note in «Denne måneden»", () => {
    const note = "Ingen krise likevel: det var i orden igjen da måneden startet.";
    showView(withCrisis(NONE, "none", null, note));
    expect(screen.getByRole("region", { name: "Denne måneden" })).toHaveTextContent(note);
  });
});
