// /jobb and the job offer's thread through the real game store (Story 6.3): the offers and
// «Ta jobben», a job held with its terms and «Si opp jobben», when the next job opens, the
// refusals as the chrome line, and the gates that send the player to /hjem. The client's
// calls are mocked as in BankStatus.test.tsx.
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import { JOB_QUIT_MESSAGE } from "@/shared/api/messages";
import {
  APRIL_DONE_VIEW,
  COMPLETED_VIEW,
  EXPERIENCE,
  NEW_COPY,
  QUIET_VIEW,
  SETUP_ENVELOPE,
  envelope,
  withNewRows,
  withSeenDisclosures,
} from "@/shared/test/fixtures/envelopes";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const getGameAnswer = vi.fn<() => Promise<GameApiResult>>();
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
  };
});

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { JobStatus } = await import("./JobStatus");
const { PhoneStatus } = await import("../mobil/PhoneStatus");
const { reset } = await import("@/shared/api/reset");

afterEach(() => {
  reset();
  replace.mockReset();
  getGameAnswer.mockReset();
  postAction.mockReset();
  announce.mockReset();
});

type JobPart = NonNullable<PlayerView["job"]>;
/** toHaveTextContent collapses the view's no-break spaces; so does the expected text here. */
const plain = (text: string) => text.replace(/\s+/g, " ");
/** April after its event (ci-hendelse-valgt): the part-time job is open, from May. */
const OFFER = APRIL_DONE_VIEW.job!.offers[0];

const CURRENT: NonNullable<JobPart["current"]> = {
  option: "part_time_job",
  workplace: OFFER.workplace,
  role: OFFER.role,
  rate_text: "136,41 kr i timen",
  weekly_text: "10 t i uka",
  month_hours_text: "43,3 t i mai",
  limit_text: "12 t i uka",
  pay_label: "Lønn i mai",
  pay: 5911,
  pay_text: "5 911 kr",
  starts_text: OFFER.starts_text,
  ends_text: null,
  quit_preview: { ...OFFER.preview, left: 0, left_text: "0 kr igjen etter forbruk hver måned" },
  quit_locked_reason: null,
};

/** April after «Ta jobben»: the job held from May, no offer left. */
const TAKEN_VIEW: PlayerView = {
  ...APRIL_DONE_VIEW,
  state_version: APRIL_DONE_VIEW.state_version + 1,
  job: { current: CURRENT, offers: [], next_text: null, sticker: null, summer: null },
};

/** Story 6.4: the summer job's offer in its offer month, as the engine formats it. */
const SUMMER_OFFER: JobPart["offers"][number] = {
  ...OFFER,
  option: "summer_job",
  title: "Sommerjobb",
  workplace: "Hagesenteret",
  role: "Sommervikar",
  terms: "120 t i juli · 139,40 kr i timen · 16 728 kr",
  cut_text: null,
  starts_text: "Starter i juli",
  replaces_text: null,
  locked_reason: null,
};
const SUMMER_CARD: NonNullable<JobPart["summer"]> = {
  month: APRIL_DONE_VIEW.calendar!.month + 1,
  title: "Sommerjobb",
  workplace: "Hagesenteret",
  role: "Sommervikar",
  terms: "120 t i juli · 139,40 kr i timen · 16 728 kr",
  status_text: "Starter i juli",
};
const CAP_FULL =
  "Sommerjobben får ingen timer: den faste jobben din fyller alle 173 t du kan jobbe i måneden.";
const CUT = "Sommerjobben får bare 43 t, fordi du kan jobbe høyst 173 t i måneden til sammen.";

/** The summer offer beside the part-time job's, open. */
const SUMMER_VIEW: PlayerView = {
  ...APRIL_DONE_VIEW,
  job: { ...APRIL_DONE_VIEW.job!, offers: [OFFER, SUMMER_OFFER] },
};
/** After taking the summer job: its card, and the part-time offer still open. */
const SUMMER_TAKEN_VIEW: PlayerView = {
  ...APRIL_DONE_VIEW,
  state_version: APRIL_DONE_VIEW.state_version + 1,
  job: { ...APRIL_DONE_VIEW.job!, offers: [OFFER], summer: SUMMER_CARD },
};

async function showJob(view: PlayerView = APRIL_DONE_VIEW) {
  getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(view) });
  render(<JobStatus />);
  return screen.findByRole("heading", { level: 1, name: "Jobb" });
}

describe("/jobb (surface 16)", () => {
  it("with no job shows the open offer, its terms and preview, under the Jobb tab", async () => {
    await showJob();
    expect(document.title).toBe("Jobb · LifeMode");
    expect(screen.getByText("Du har ingen jobb.")).toBeInTheDocument();
    const offers = screen.getByRole("region", { name: "Ledige jobber" });
    const card = within(offers).getByRole("region", { name: OFFER.title });
    expect(card).toHaveTextContent(`${OFFER.workplace} · ${OFFER.role}`);
    expect(card).toHaveTextContent(plain(OFFER.terms));
    expect(card).toHaveTextContent(plain(OFFER.starts_text));
    expect(card).toHaveTextContent(
      plain(`${OFFER.preview.left_text}. ${OFFER.preview.evenings_text}.`),
    );
    expect(within(card).getByRole("button", { name: "Ta jobben" })).not.toHaveAttribute(
      "aria-disabled",
    );
    const tab = screen.getAllByRole("link", { name: "Jobb" })[0];
    expect(tab).toHaveAttribute("href", "/jobb");
    expect(tab).toHaveAttribute("aria-current", "page");
  });

  it("«Ta jobben» sends take_job, announces the start and focuses the job", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(TAKEN_VIEW, { result: { result_id: null, replayed: false } }),
    });
    await showJob();
    await user.click(screen.getByRole("button", { name: "Ta jobben" }));
    expect(postAction.mock.calls[0][0].action).toEqual({
      type: "take_job",
      option: "part_time_job",
    });
    const heading = await screen.findByRole("heading", { level: 2, name: OFFER.workplace });
    await waitFor(() => expect(heading).toHaveFocus());
    expect(announce).toHaveBeenCalledWith(`Du tok jobben. ${OFFER.starts_text}.`);
    expect(screen.queryByRole("button", { name: "Ta jobben" })).toBeNull();
  });

  it("a job held shows its terms, the pay and «Si opp jobben» with what is left without it", async () => {
    await showJob(TAKEN_VIEW);
    const card = screen.getByRole("region", { name: OFFER.workplace });
    expect(card).toHaveTextContent(`${OFFER.role} · 136,41 kr i timen`);
    const terms = within(card)
      .getAllByRole("term")
      .map((term) => [term.textContent, term.nextElementSibling?.textContent]);
    expect(terms).toEqual([
      ["Faste timer", "10 t i uka"],
      ["Timer", "43,3 t i mai"],
      ["Mest du kan jobbe", "12 t i uka"],
      ["Lønn i mai", "5 911 kr"],
    ]);
    expect(card).toHaveTextContent(plain(OFFER.starts_text));
    expect(card).toHaveTextContent("Uten jobben:");
    expect(card).toHaveTextContent("0 kr igjen etter forbruk hver måned");
  });

  it("«Si opp jobben» sends quit_job and announces it", async () => {
    const user = userEvent.setup();
    const quit: PlayerView = {
      ...TAKEN_VIEW,
      state_version: TAKEN_VIEW.state_version + 1,
      job: {
        ...TAKEN_VIEW.job!,
        current: {
          ...CURRENT,
          ends_text: "Du har sagt opp. Siste måned i jobben er april.",
          quit_preview: null,
          quit_locked_reason: "Du har allerede sagt opp.",
        },
      },
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(quit, { result: { result_id: null, replayed: false } }),
    });
    await showJob(TAKEN_VIEW);
    await user.click(screen.getByRole("button", { name: "Si opp jobben" }));
    expect(postAction.mock.calls[0][0].action).toEqual({ type: "quit_job" });
    expect(await screen.findByText(quit.job!.current!.ends_text!)).toBeInTheDocument();
    expect(announce).toHaveBeenCalledWith(JOB_QUIT_MESSAGE);
    const locked = screen.getByRole("button", { name: "Si opp jobben" });
    expect(locked).toHaveAttribute("aria-disabled", "true");
    expect(locked).toHaveAccessibleDescription("Du har allerede sagt opp.");
  });

  it("quitting a job that hasn't started moves focus to «Du har ingen jobb.»", async () => {
    const user = userEvent.setup();
    const gone: PlayerView = {
      ...APRIL_DONE_VIEW,
      state_version: TAKEN_VIEW.state_version + 1,
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(gone, { result: { result_id: null, replayed: false } }),
    });
    await showJob(TAKEN_VIEW);
    await user.click(screen.getByRole("button", { name: "Si opp jobben" }));
    const line = await screen.findByText("Du har ingen jobb.");
    await waitFor(() => expect(line).toHaveFocus());
  });

  it("a refusal is the chrome line with the server's text", async () => {
    const user = userEvent.setup();
    const message = "Du har allerede en jobb. Si opp den før du tar en ny.";
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "job_held", message, state: APRIL_DONE_VIEW } as never,
    });
    await showJob();
    await user.click(screen.getByRole("button", { name: "Ta jobben" }));
    expect(await screen.findByText(message)).toBeInTheDocument();
  });

  it("before any job opens it says when the next does", async () => {
    await showJob(QUIET_VIEW);
    expect(screen.getByText(QUIET_VIEW.job!.next_text!)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Ledige jobber" })).toBeNull();
  });

  it("a finished life locks «Ta jobben» with the engine's reason", async () => {
    // A completed life is sent to the ending (Story 4.4), so ci-ferdig's job part is shown
    // on an active view, as the bank's finished-life tests do.
    await showJob({ ...APRIL_DONE_VIEW, job: COMPLETED_VIEW.job });
    const reason = COMPLETED_VIEW.job!.offers[0].locked_reason!;
    for (const button of screen.getAllByRole("button", { name: "Ta jobben" })) {
      expect(button).toHaveAttribute("aria-disabled", "true");
      expect(button).toHaveAccessibleDescription(reason);
    }
  });

  it("sends the player to /hjem under a full-screen gate", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<JobStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/hjem"));
  });

  it("sends a completed life to /hjem, where the ending shows (Story 4.4)", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(COMPLETED_VIEW) });
    render(<JobStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/hjem"));
  });
});

describe("/jobb, the summer job (Story 6.4)", () => {
  it("offers the summer job beside the job, with its July terms", async () => {
    await showJob(SUMMER_VIEW);
    const offers = screen.getByRole("region", { name: "Ledige jobber" });
    const card = within(offers).getByRole("region", { name: "Sommerjobb" });
    expect(card).toHaveTextContent("Hagesenteret · Sommervikar");
    expect(card).toHaveTextContent(plain(SUMMER_OFFER.terms));
    expect(card).toHaveTextContent("Starter i juli");
    expect(within(card).getByRole("button", { name: "Ta jobben" })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("shows the cut under the terms when July's job hours cut it", async () => {
    const cut = { ...SUMMER_OFFER, cut_text: CUT };
    await showJob({ ...SUMMER_VIEW, job: { ...SUMMER_VIEW.job!, offers: [cut] } });
    const card = screen.getByRole("region", { name: "Sommerjobb" });
    expect(card).toHaveTextContent(CUT);
  });

  it("locks «Ta jobben» with why when the cap is full", async () => {
    const full = { ...SUMMER_OFFER, locked_reason: CAP_FULL };
    await showJob({ ...SUMMER_VIEW, job: { ...SUMMER_VIEW.job!, offers: [full] } });
    const card = screen.getByRole("region", { name: "Sommerjobb" });
    const button = within(card).getByRole("button", { name: "Ta jobben" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAccessibleDescription(CAP_FULL);
  });

  it("«Ta jobben» sends take_job with the summer job and focuses its card", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(SUMMER_TAKEN_VIEW, { result: { result_id: null, replayed: false } }),
    });
    await showJob(SUMMER_VIEW);
    const offer = screen.getByRole("region", { name: "Sommerjobb" });
    await user.click(within(offer).getByRole("button", { name: "Ta jobben" }));
    expect(postAction.mock.calls[0][0].action).toEqual({
      type: "take_job",
      option: "summer_job",
    });
    const heading = await screen.findByRole("heading", { level: 2, name: "Sommerjobb" });
    await waitFor(() => expect(heading).toHaveFocus());
    expect(announce).toHaveBeenCalledWith("Du tok jobben. Starter i juli.");
    const card = screen.getByRole("region", { name: "Sommerjobb" });
    expect(card).toHaveTextContent("Hagesenteret · Sommervikar");
    expect(card).toHaveTextContent(plain(SUMMER_CARD.terms));
    expect(card).toHaveTextContent("Starter i juli");
  });

  it("says when the next job opens beside the summer offer", async () => {
    const next = "Fulltidsjobb kan du ta fra juni.";
    await showJob({
      ...SUMMER_VIEW,
      job: { ...SUMMER_VIEW.job!, offers: [SUMMER_OFFER], next_text: next },
    });
    expect(screen.getByRole("region", { name: "Ledige jobber" })).toBeInTheDocument();
    expect(screen.getByText(next)).toBeInTheDocument();
  });
});

describe("/mobil/[id], the summer job's offer thread (Story 6.4)", () => {
  const month = APRIL_DONE_VIEW.calendar!.month;
  const SUMMER_ROW = {
    ...NEW_COPY,
    key: `m${month}-8`,
    kind: "offer" as const,
    month,
    option: {
      ...EXPERIENCE.available,
      option: "summer_job" as const,
      name: "Sommerjobb",
      price: null,
      price_text: null,
      action_label: "Ta jobben",
    },
  };

  function showThread(view: PlayerView, row = SUMMER_ROW) {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(withNewRows(view, [row])) });
    render(<PhoneStatus messageKey={row.key} />);
  }

  it("shows the summer offer, locked with why when the cap is full", async () => {
    const full = { ...SUMMER_OFFER, locked_reason: CAP_FULL };
    showThread({ ...SUMMER_VIEW, job: { ...SUMMER_VIEW.job!, offers: [OFFER, full] } });
    const card = await screen.findByRole("region", { name: "Sommerjobb" });
    const button = within(card).getByRole("button", { name: "Ta jobben" });
    expect(button).toHaveAccessibleDescription(CAP_FULL);
    expect(screen.getAllByRole("button", { name: "Ta jobben" })).toHaveLength(1);
  });

  it("says the summer job is taken, even beside a job held", async () => {
    showThread({
      ...SUMMER_TAKEN_VIEW,
      job: { ...SUMMER_TAKEN_VIEW.job!, current: CURRENT },
    });
    expect(await screen.findByText("Du har tatt sommerjobben.")).toBeInTheDocument();
  });

  it("says a cancelled summer job is taken and why July cancelled it", async () => {
    const cancelled =
      "Sommerjobben ble avlyst: den faste jobben din fylte alle 173 t du kan jobbe i måneden.";
    showThread({
      ...SUMMER_TAKEN_VIEW,
      job: { ...SUMMER_TAKEN_VIEW.job!, summer: { ...SUMMER_CARD, status_text: cancelled } },
    });
    expect(await screen.findByText("Du har tatt sommerjobben.")).toBeInTheDocument();
    expect(screen.getByText(cancelled)).toBeInTheDocument();
  });

  it("an earlier year's message reads closed beside this year's summer job", async () => {
    showThread(SUMMER_TAKEN_VIEW, { ...SUMMER_ROW, key: "m0-8", month: month - 12 });
    expect(await screen.findByText("Tilbudet er ikke åpent nå.")).toBeInTheDocument();
    expect(screen.queryByText("Du har tatt sommerjobben.")).toBeNull();
  });

  it("an earlier month's message reads closed, even with an offer open now", async () => {
    showThread(SUMMER_VIEW, { ...SUMMER_ROW, key: "m1-8", month: month - 1 });
    expect(await screen.findByText("Tilbudet er ikke åpent nå.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Ta jobben" })).toBeNull();
  });
});

describe("/mobil/[id], a job offer's thread (Story 6.3)", () => {
  const ROW = {
    ...NEW_COPY,
    key: "m4-9",
    kind: "offer" as const,
    // The job's open option (Story 5.4's `OptionView`); the thread shows the job view's
    // offer in its place.
    option: {
      ...EXPERIENCE.available,
      option: "part_time_job" as const,
      name: "Deltidsjobb",
      price: null,
      price_text: null,
      action_label: "Ta jobben",
    },
  };

  function showThread(view: PlayerView) {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(withNewRows(view, [ROW])) });
    render(<PhoneStatus messageKey={ROW.key} />);
  }

  it("shows the job's offer with «Ta jobben» under the message", async () => {
    showThread(APRIL_DONE_VIEW);
    const card = await screen.findByRole("region", { name: OFFER.title });
    expect(card).toHaveTextContent(plain(OFFER.terms));
    expect(within(card).getByRole("button", { name: "Ta jobben" })).toBeInTheDocument();
    // The job view's card stands in for the option card: one «Ta jobben», which sends
    // `take_job`.
    expect(screen.getAllByRole("button", { name: "Ta jobben" })).toHaveLength(1);
  });

  it("says the offer isn't open now when the job part has no such offer", async () => {
    showThread(QUIET_VIEW);
    expect(await screen.findByText("Tilbudet er ikke åpent nå.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Ta jobben" })).toBeNull();
  });

  it("says the job is taken when the player holds it", async () => {
    showThread(TAKEN_VIEW);
    expect(await screen.findByText("Du har tatt denne jobben.")).toBeInTheDocument();
  });

  it("says another job is held when the player holds a different one", async () => {
    const other = { ...TAKEN_VIEW.job!.current!, option: "part_time_job_after_school" as const };
    showThread({ ...TAKEN_VIEW, job: { ...TAKEN_VIEW.job!, current: other } });
    expect(await screen.findByText("Du har allerede en jobb.")).toBeInTheDocument();
  });

  it("after «Ta jobben» focus moves to the line that says the job is taken", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(withNewRows(TAKEN_VIEW, [ROW]), {
        result: { result_id: null, replayed: false },
      }),
    });
    showThread(APRIL_DONE_VIEW);
    await user.click(await screen.findByRole("button", { name: "Ta jobben" }));
    const line = await screen.findByText("Du har tatt denne jobben.");
    await waitFor(() => expect(line).toHaveFocus());
  });
});

describe("/jobb, «Forenklet» (Story 9.3)", () => {
  it("shows D12 first once the part-time job has opened, then D2 with D12 behind the (i)", async () => {
    await showJob();
    const first = screen.getByRole("note", { name: "Forenklet" });
    expect(first).toHaveAttribute("data-disclosure", "D12");
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
  });

  it("with D12 seen shows D2 as the note and D12 behind the (i)", async () => {
    const h1 = await showJob(withSeenDisclosures(APRIL_DONE_VIEW, ["D12"]));
    expect(screen.getByRole("note", { name: "Forenklet" })).toHaveAttribute(
      "data-disclosure",
      "D2",
    );
    const info = screen.getByRole("button", { name: "Forenklet: Timer og lønn" });
    expect(info.parentElement).toBe(h1.parentElement);
  });
});
