// /plan through the real game store (Story 6.1): the evenings and the add list, placing from
// the sheet (an evening) and from the list beside it (the first free evening), removing,
// «Samme kvelder som i <måned>», the locks, the Fritid | Jobb filters, the Plan tab's dot,
// a stale plan, and the gates that send the player to /hjem. The client's calls are mocked
// as in Job.test.tsx. jsdom applies no CSS, so both the sheet's opener and the list beside
// the evenings are in the document here.
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import { OTHER_DEVICE_MESSAGE } from "@/shared/api/messages";
import {
  APRIL_DONE_VIEW,
  COMPLETED_VIEW,
  SETUP_ENVELOPE,
  envelope,
  withSeenDisclosures,
} from "@/shared/test/fixtures/envelopes";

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

const { PlanStatus } = await import("./PlanStatus");
const { reset } = await import("@/shared/api/reset");

afterEach(() => {
  reset();
  replace.mockReset();
  getGameAnswer.mockReset();
  postAction.mockReset();
  markDisclosureSeen.mockReset();
  announce.mockReset();
});

type PlanPart = NonNullable<PlayerView["plan"]>;
/** toHaveTextContent collapses the view's no-break spaces; so does the expected text here. */
const plain = (text: string) => text.replace(/\s+/g, " ");
/** April after its event (ci-hendelse-valgt): four free evenings, nothing planned. */
const APRIL = APRIL_DONE_VIEW;
const PLAN = APRIL.plan!;
const CAFE = PLAN.activities.find((activity) => activity.id === "A-005")!;
const REST = PLAN.activities.find((activity) => activity.id === "A-003")!;

/** The plan as the engine shows it after Kafé went on `slot`. */
function withCafe(slot: number, extra: Partial<PlanPart> = {}): PlayerView {
  return {
    ...APRIL,
    state_version: APRIL.state_version + 1,
    plan_version: APRIL.plan_version + 1,
    plan: {
      ...PLAN,
      summary: "4 frie kvelder · 1 planlagt",
      free: 3,
      evenings: PLAN.evenings.map((evening) =>
        evening.slot === slot
          ? { ...evening, activity: CAFE.id, title: CAFE.title, meta: CAFE.meta }
          : evening,
      ),
      activities: PLAN.activities.map((activity) =>
        activity.id === CAFE.id ? { ...activity, placed: true } : activity,
      ),
      total: CAFE.cost,
      total_text: "129 kr",
      ...extra,
    },
  };
}

const answered = (view: PlayerView) =>
  ({ kind: "ok", data: envelope(view, { result: { result_id: null, replayed: false } }) }) as const;

async function showPlan(view: PlayerView = APRIL) {
  getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(view) });
  render(<PlanStatus />);
  return screen.findByRole("heading", { level: 1, name: view.plan!.title });
}

function evenings() {
  return within(screen.getByRole("list", { name: "Kveldene" }));
}

/** The add list beside the evenings (from 1100px). */
function sideList() {
  return within(screen.getByRole("region", { name: "Legg til en aktivitet" }));
}

describe("/plan (surface 15)", () => {
  it("shows the month's free evenings, the locked line and the total under the Plan tab", async () => {
    await showPlan();
    expect(document.title).toBe("Plan · LifeMode");
    expect(screen.getByText("4 frie kvelder · 0 planlagt")).toBeInTheDocument();
    const rows = evenings().getAllByRole("listitem");
    expect(rows.map((row) => row.textContent)).toEqual([
      "Kveld 1TomLegg tilVelg i lista →",
      "Kveld 2TomLegg tilVelg i lista →",
      "Kveld 3TomLegg tilVelg i lista →",
      "Kveld 4TomLegg tilVelg i lista →",
      "Skole tar resten av uka",
    ]);
    expect(screen.getByText("Aktivitetene koster").parentElement).toHaveTextContent(
      "Aktivitetene koster0 kr",
    );
    // The list beside the evenings: every activity with its cost and effect.
    const titles = sideList()
      .getAllByRole("heading", { level: 3 })
      .map((heading) => heading.textContent);
    expect(titles).toEqual(PLAN.activities.map((activity) => activity.title));
    expect(sideList().getByText(plain(CAFE.meta))).toBeInTheDocument();
    // The Plan tab is current and carries the dot while free evenings are left.
    const tab = screen.getAllByRole("link", { name: "Plan, noe nytt" })[0];
    expect(tab).toHaveAttribute("href", "/plan");
    expect(tab).toHaveAttribute("aria-current", "page");
    // Nothing of last month's to place again.
    expect(screen.queryByRole("button", { name: /^Samme kvelder/ })).toBeNull();
  });

  it("«Legg til» opens the list in a sheet titled with the evening; + places it there", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(answered(withCafe(2)));
    await showPlan();
    await user.click(evenings().getByRole("button", { name: "Legg til, Kveld 2" }));
    const sheet = await screen.findByRole("dialog", { name: "Kveld 2" });
    const cafe = within(sheet).getByRole("heading", { level: 3, name: CAFE.title });
    const add = within(sheet).getByRole("button", { name: "Legg til", description: CAFE.title });
    expect(cafe).toBeInTheDocument();
    await user.click(add);
    expect(postAction.mock.calls[0][0].action).toEqual({
      type: "place_activity",
      activity: "A-005",
      slot: 2,
      plan_version: APRIL.plan_version,
    });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const row = evenings().getAllByRole("listitem")[1];
    expect(row).toHaveTextContent(`Kveld 2${CAFE.title}${plain(CAFE.meta)}`);
    await waitFor(() => expect(row).toHaveFocus());
    expect(announce).toHaveBeenCalledWith("Kafé med en venn er lagt på Kveld 2.");
    // The list marks it placed with a check.
    expect(sideList().getByText("Planlagt")).toBeInTheDocument();
    expect(screen.getByText("Aktivitetene koster").parentElement).toHaveTextContent("129 kr");
  });

  it("+ in the list beside the evenings places on the first free evening", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(answered(withCafe(1)));
    await showPlan();
    await user.click(sideList().getByRole("button", { name: "Legg til", description: CAFE.title }));
    expect(postAction.mock.calls[0][0].action).toEqual({
      type: "place_activity",
      activity: "A-005",
      slot: null,
      plan_version: APRIL.plan_version,
    });
    const row = await waitFor(() => {
      const first = evenings().getAllByRole("listitem")[0];
      expect(first).toHaveTextContent(CAFE.title);
      return first;
    });
    await waitFor(() => expect(row).toHaveFocus());
  });

  it("× removes the activity, announces the empty evening and focuses its «Legg til»", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(
      answered({ ...APRIL, state_version: APRIL.state_version + 2, plan_version: 2 }),
    );
    await showPlan(withCafe(1));
    await user.click(
      evenings().getByRole("button", { name: "Fjern Kafé med en venn fra Kveld 1" }),
    );
    expect(postAction.mock.calls[0][0].action).toEqual({
      type: "remove_activity",
      slot: 1,
      plan_version: APRIL.plan_version + 1,
    });
    const add = await screen.findByRole("button", { name: "Legg til, Kveld 1" });
    await waitFor(() => expect(add).toHaveFocus());
    expect(announce).toHaveBeenCalledWith("Kveld 1 er tom igjen.");
  });

  it("from 1100px, where the evening's «Legg til» is hidden, × focuses the list's heading", async () => {
    const user = userEvent.setup();
    // jsdom applies no CSS: the evening's «Legg til» reads as hidden, as it is from 1100px.
    Object.defineProperty(HTMLElement.prototype, "checkVisibility", {
      configurable: true,
      value(this: HTMLElement) {
        return !this.hasAttribute("data-add-slot");
      },
    });
    try {
      postAction.mockResolvedValue(
        answered({ ...APRIL, state_version: APRIL.state_version + 2, plan_version: 2 }),
      );
      await showPlan(withCafe(1));
      await user.click(
        evenings().getByRole("button", { name: "Fjern Kafé med en venn fra Kveld 1" }),
      );
      const heading = screen.getByRole("heading", { level: 2, name: "Legg til en aktivitet" });
      await waitFor(() => expect(heading).toHaveFocus());
    } finally {
      delete (HTMLElement.prototype as { checkVisibility?: unknown }).checkVisibility;
    }
  });

  it("a locked activity says why: no free evening, or what is missing", async () => {
    const full = "Alle de frie kveldene er fylt opp. Fjern en aktivitet først.";
    const view = withCafe(1, {
      free: 0,
      activities: PLAN.activities.map((activity) =>
        activity.id === REST.id
          ? { ...activity, locked_reason: full }
          : activity.id === CAFE.id
            ? { ...activity, placed: true }
            : { ...activity, locked_reason: "Mangler 249 kr" },
      ),
    });
    await showPlan(view);
    const rest = sideList().getByRole("button", {
      name: "Legg til",
      description: `${full} ${REST.title}`,
    });
    expect(rest).toHaveAttribute("aria-disabled", "true");
    const missing = sideList().getAllByRole("button", {
      name: "Legg til",
      description: /^Mangler/,
    });
    expect(missing).toHaveLength(PLAN.activities.length - 2);
    for (const button of missing) expect(button).toHaveAttribute("aria-disabled", "true");
    // No free evening: the Plan tab has no dot.
    expect(screen.getAllByRole("link", { name: "Plan" })).toHaveLength(2);
  });

  it("«Samme kvelder som i mars» sends repeat_plan and lists what didn't fit", async () => {
    const user = userEvent.setup();
    const repeated = withCafe(1, {
      not_placed: [
        { activity: "A-006", title: "Treningssenter, én måned", text: "Mangler 78 kr." },
      ],
    });
    postAction.mockResolvedValue(answered(repeated));
    await showPlan({ ...APRIL, plan: { ...PLAN, repeat_text: "Samme kvelder som i mars" } });
    await user.click(screen.getByRole("button", { name: "Samme kvelder som i mars" }));
    expect(postAction.mock.calls[0][0].action).toEqual({
      type: "repeat_plan",
      plan_version: APRIL.plan_version,
    });
    const note = await waitFor(() => {
      const strong = screen
        .getAllByText("Treningssenter, én måned")
        .find((el) => el.tagName === "STRONG");
      expect(strong).toBeDefined();
      return strong!;
    });
    expect(note.parentElement).toHaveTextContent("Treningssenter, én måned Mangler 78 kr.");
    // Free evenings are left, so the plan isn't «fylt ut» (PR #379).
    expect(announce).toHaveBeenCalledWith(
      "Aktivitetene fra forrige måned er lagt inn. 4 frie kvelder · 1 planlagt. 1 aktivitet kom ikke med.",
    );
    await waitFor(() => expect(evenings().getAllByRole("listitem")[0]).toHaveFocus());
  });

  it("a repeat that fills every free evening says the plan is filled", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(
      answered(withCafe(1, { summary: "1 fri kveld · 1 planlagt", free: 0 })),
    );
    await showPlan({ ...APRIL, plan: { ...PLAN, repeat_text: "Samme kvelder som i mars" } });
    await user.click(screen.getByRole("button", { name: "Samme kvelder som i mars" }));
    await waitFor(() =>
      expect(announce).toHaveBeenCalledWith("Planen er fylt ut. 1 fri kveld · 1 planlagt."),
    );
  });

  it("an open sheet closes when a newer view fills its evening", async () => {
    const user = userEvent.setup();
    await showPlan();
    await user.click(evenings().getByRole("button", { name: "Legg til, Kveld 2" }));
    await screen.findByRole("dialog", { name: "Kveld 2" });
    // Another device placed Kafé on Kveld 2; this view arrives while the sheet is open.
    const store = await import("@/shared/api/store");
    act(() => {
      store.acceptEnvelope(envelope(withCafe(2)), store.nextSeq());
    });
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(evenings().getAllByRole("listitem")[1]).toHaveTextContent(CAFE.title);
    // Review of #389: the evening emptied again (another device removed it) doesn't
    // reopen the sheet by itself: the Sheet's onClose (a parent setting open=false) has
    // already forgotten its evening.
    act(() => {
      store.acceptEnvelope(
        envelope({
          ...APRIL,
          state_version: APRIL.state_version + 2,
          plan_version: APRIL.plan_version + 2,
        }),
        store.nextSeq(),
      );
    });
    await waitFor(() =>
      expect(evenings().getByRole("button", { name: "Legg til, Kveld 2" })).toBeInTheDocument(),
    );
    await expect(screen.findByRole("dialog", {}, { timeout: 300 })).rejects.toThrow();
  });

  it("an evening continue would drop warns, and an invitation says who sent it", async () => {
    const warning = "Blir ikke noe av: mangler 78 kr.";
    const view = withCafe(1, {
      evenings: withCafe(1).plan!.evenings.map((evening) =>
        evening.slot === 1 ? { ...evening, warning } : evening,
      ),
      activities: [
        ...withCafe(1).plan!.activities,
        {
          ...CAFE,
          id: "A-008",
          title: "Kino",
          placed: false,
          invitation: "Invitasjon fra Ida",
        },
      ],
    });
    await showPlan(view);
    expect(evenings().getAllByRole("listitem")[0]).toHaveTextContent(
      `Kveld 1${CAFE.title}${plain(CAFE.meta)}${warning}`,
    );
    expect(sideList().getByText("Invitasjon fra Ida")).toBeInTheDocument();
    // A basic activity has no invitation line.
    expect(sideList().getAllByText(/^Invitasjon fra/)).toHaveLength(1);
  });

  it("a repeat that placed nothing says so and names the list of what didn't fit", async () => {
    const user = userEvent.setup();
    const repeated: PlayerView = {
      ...APRIL,
      state_version: APRIL.state_version + 1,
      plan_version: APRIL.plan_version + 1,
      plan: {
        ...PLAN,
        not_placed: [
          { activity: "A-006", title: "Treningssenter, én måned", text: "Mangler 78 kr." },
        ],
      },
    };
    postAction.mockResolvedValue(answered(repeated));
    await showPlan({ ...APRIL, plan: { ...PLAN, repeat_text: "Samme kvelder som i mars" } });
    await user.click(screen.getByRole("button", { name: "Samme kvelder som i mars" }));
    const list = await screen.findByRole("list", { name: "Kom ikke med" });
    expect(list).toHaveTextContent("Treningssenter, én måned Mangler 78 kr.");
    expect(announce).toHaveBeenCalledWith(`Ingen av aktivitetene kom med. ${PLAN.summary}.`);
  });

  it("Fritid | Jobb are toggle buttons; with no job Jobb says so", async () => {
    const user = userEvent.setup();
    await showPlan();
    const leisure = sideList().getByRole("button", { name: "Fritid" });
    const work = sideList().getByRole("button", { name: "Jobb" });
    expect(leisure).toHaveAttribute("aria-pressed", "true");
    expect(work).toHaveAttribute("aria-pressed", "false");
    await user.click(work);
    expect(work).toHaveAttribute("aria-pressed", "true");
    expect(sideList().getByText("Du har ingen jobb ennå.")).toBeInTheDocument();
    expect(sideList().queryByRole("heading", { level: 3 })).toBeNull();
  });

  it("with a job, the Jobb filter says there are no shifts this month", async () => {
    const user = userEvent.setup();
    const current = { ...COMPLETED_VIEW.job, current: {} } as unknown as PlayerView["job"];
    await showPlan({ ...APRIL, job: current });
    await user.click(sideList().getByRole("button", { name: "Jobb" }));
    expect(sideList().getByText("Ingen vakter denne måneden.")).toBeInTheDocument();
  });

  // Story 6.7: this month's one-off shifts in the Jobb filter, placed with `place_shift`.
  const JOB = { ...COMPLETED_VIEW.job, current: {} } as unknown as PlayerView["job"];
  const SHIFT = {
    id: "stocktaking",
    title: "Varetelling",
    meta: "6,5 t · +887\u00a0kr lønn i februar",
    pay: 887,
    placed: false,
    locked_reason: null,
  };
  const WITH_SHIFT: PlayerView = { ...APRIL, job: JOB, plan: { ...PLAN, shifts: [SHIFT] } };

  /** The plan as the engine shows it after the shift went on `slot`. */
  function withShift(slot: number): PlayerView {
    return {
      ...WITH_SHIFT,
      state_version: APRIL.state_version + 1,
      plan_version: APRIL.plan_version + 1,
      plan: {
        ...PLAN,
        summary: "4 frie kvelder · 1 planlagt",
        free: 3,
        evenings: PLAN.evenings.map((evening) =>
          evening.slot === slot
            ? { ...evening, shift: SHIFT.id, title: SHIFT.title, meta: SHIFT.meta }
            : evening,
        ),
        shifts: [{ ...SHIFT, placed: true }],
      },
    };
  }

  it("the Jobb filter lists the month's shifts; + places one with place_shift", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(answered(withShift(1)));
    await showPlan(WITH_SHIFT);
    await user.click(sideList().getByRole("button", { name: "Jobb" }));
    expect(sideList().getByRole("heading", { level: 3, name: "Varetelling" })).toBeInTheDocument();
    expect(sideList().getByText(plain(SHIFT.meta))).toBeInTheDocument();
    await user.click(
      sideList().getByRole("button", { name: "Legg til", description: "Varetelling" }),
    );
    expect(postAction.mock.calls[0][0].action).toEqual({
      type: "place_shift",
      shift: "stocktaking",
      slot: null,
      plan_version: APRIL.plan_version,
    });
    const row = await waitFor(() => {
      const first = evenings().getAllByRole("listitem")[0];
      expect(first).toHaveTextContent(`Kveld 1Varetelling${plain(SHIFT.meta)}`);
      return first;
    });
    await waitFor(() => expect(row).toHaveFocus());
    expect(announce).toHaveBeenCalledWith("Varetelling er lagt på Kveld 1.");
    expect(sideList().getByText("Planlagt")).toBeInTheDocument();
  });

  it("a shift's evening has the × that removes it with remove_activity", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(
      answered({ ...WITH_SHIFT, state_version: APRIL.state_version + 2, plan_version: 2 }),
    );
    await showPlan(withShift(2));
    await user.click(evenings().getByRole("button", { name: "Fjern Varetelling fra Kveld 2" }));
    expect(postAction.mock.calls[0][0].action).toEqual({
      type: "remove_activity",
      slot: 2,
      plan_version: APRIL.plan_version + 1,
    });
    expect(announce).toHaveBeenCalledWith("Kveld 2 er tom igjen.");
  });

  it("/plan#jobb opens with Jobb pressed, and a locked shift says why", async () => {
    const reason = "For mange timer: du kan jobbe høyst 52 t i januar.";
    window.location.hash = "#jobb";
    try {
      await showPlan({
        ...WITH_SHIFT,
        plan: { ...PLAN, shifts: [{ ...SHIFT, locked_reason: reason }] },
      });
      expect(sideList().getByRole("button", { name: "Jobb" })).toHaveAttribute(
        "aria-pressed",
        "true",
      );
      const add = sideList().getByRole("button", { name: "Legg til" });
      expect(add).toHaveAttribute("aria-disabled", "true");
      expect(add).toHaveAccessibleDescription(new RegExp(reason));
    } finally {
      window.location.hash = "";
    }
  });

  it("a stale plan is refused with plan_changed and shows the chrome line", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "plan_changed", message: "Planen er endret.", state: withCafe(1) } as never,
    });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(APRIL) });
    await showPlan();
    await user.click(sideList().getByRole("button", { name: "Legg til", description: REST.title }));
    expect(await screen.findByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
  });

  it("a finished life locks every control with the engine's reason", async () => {
    const reason = "Spillet er avsluttet, så du kan ikke planlegge kveldene.";
    const view = withCafe(1, {
      locked_reason: reason,
      repeat_text: "Samme kvelder som i mars",
      activities: PLAN.activities.map((activity) => ({ ...activity, locked_reason: reason })),
    });
    await showPlan(view);
    expect(
      evenings().getByRole("button", { name: "Fjern Kafé med en venn fra Kveld 1" }),
    ).toHaveAttribute("aria-disabled", "true");
    expect(screen.getByRole("button", { name: "Samme kvelder som i mars" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    for (const button of sideList().getAllByRole("button", { name: "Legg til" })) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    // The empty evenings' «Legg til» is locked too, and the Plan tab has no dot.
    expect(evenings().getByRole("button", { name: "Legg til, Kveld 2" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    expect(screen.getAllByRole("link", { name: "Plan" })).toHaveLength(2);
  });

  it("sends the player to /hjem under a full-screen gate", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<PlanStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/hjem"));
  });
});

describe("/plan, «Forenklet» (Story 9.3)", () => {
  it("«Skjønner» stores D26: the note goes and focus moves to the (i), with no refetch", async () => {
    const user = userEvent.setup();
    markDisclosureSeen.mockResolvedValue({ kind: "ok", data: undefined });
    await showPlan();
    expect(getGameAnswer).toHaveBeenCalledTimes(1);
    await user.click(screen.getByRole("button", { name: "Skjønner" }));
    expect(markDisclosureSeen).toHaveBeenCalledWith({ disclosure_id: "D26" });
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
    expect(screen.getByRole("button", { name: "Forenklet: Kveldene" })).toHaveFocus();
    expect(getGameAnswer).toHaveBeenCalledTimes(1);
  });

  const D26 = APRIL.explain!.disclosures.find((d) => d.id === "D26")!;

  it("shows D26 as a note under the summary the first time, with no (i)", async () => {
    await showPlan();
    const note = screen.getByRole("note", { name: "Forenklet" });
    expect(note).toHaveTextContent(D26.text);
    expect(within(note).getByRole("button", { name: "Skjønner" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
  });

  it("once seen, D26 is behind the (i) beside the h1, whose name stays the title", async () => {
    const h1 = await showPlan(withSeenDisclosures(APRIL, ["D26"]));
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
    const info = screen.getByRole("button", { name: "Forenklet: Kveldene" });
    expect(info.parentElement).toBe(h1.parentElement);
    expect(h1).toHaveAccessibleName(APRIL.plan!.title);
  });
});
