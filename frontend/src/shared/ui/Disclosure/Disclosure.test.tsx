import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { RETRY_LABEL, TRANSPORT_MESSAGE } from "@/shared/api/messages";
import { announce } from "@/shared/ui/LiveRegion/announce";
import {
  ABOUT_POINTER,
  DisclosureInfo,
  DisclosureNote,
  HeadingRow,
  MOVED_ANNOUNCEMENT,
  OFFLINE_ERROR,
  REFUSED_ERROR,
  UNDERSTOOD_LABEL,
  type Disclosure,
  type ScreenDisclosures,
} from "./Disclosure";

const acknowledge = vi.hoisted(() => vi.fn());

vi.mock("@/shared/api/disclosures", () => ({ acknowledgeDisclosure: acknowledge }));
vi.mock("@/shared/ui/LiveRegion/announce", () => ({ announce: vi.fn() }));

afterEach(() => {
  acknowledge.mockReset();
  vi.mocked(announce).mockReset();
});

function item(id: string, title: string, text: string): Disclosure {
  return { id, screen: "bank", label: "Forenklet", title, text, seen: false };
}

const D6 = item("D6", "Alle satser", "Alle satser er de samme i fem år.");
const D24 = item("D24", "Starte BSU", "Du kan starte BSU fra du er 13.");

/** A bank head: the screen's disclosures as state, marked seen after a stored «Skjønner». */
function Screen({ initial }: { initial: Disclosure[] }) {
  const [seenIds, setSeenIds] = useState<string[]>([]);
  acknowledge.mockImplementation(async (id: string) => {
    const outcome = await nextOutcome();
    if (outcome === "ok") setSeenIds((ids) => [...ids, id]);
    return outcome;
  });
  const disclosures: ScreenDisclosures = {
    screen: "bank",
    note: initial.find((d) => !seenIds.includes(d.id)) ?? null,
    seen: initial.filter((d) => seenIds.includes(d.id)),
  };
  return (
    <>
      <HeadingRow>
        <h1>Bank</h1>
        <DisclosureInfo disclosures={disclosures} />
      </HeadingRow>
      <DisclosureNote disclosures={disclosures} />
    </>
  );
}

let outcomes: string[] = [];
async function nextOutcome(): Promise<string> {
  return outcomes.shift() ?? "ok";
}

function note() {
  return document.querySelector("[role='note'][data-disclosure]");
}

describe("DisclosureNote", () => {
  it("shows the label, the engine's text and «Skjønner», named by its label, with no live region", () => {
    const { container } = render(<Screen initial={[D6]} />);
    const aside = screen.getByRole("note", { name: "Forenklet" });
    expect(aside).toHaveAttribute("data-disclosure", "D6");
    expect(aside).toHaveTextContent(D6.text);
    expect(within(aside).getByRole("button", { name: UNDERSTOOD_LABEL })).toBeVisible();
    expect(aside.querySelector("[data-icon='info']")?.closest("[aria-hidden='true']")).not.toBe(
      null,
    );
    // No (i) until a disclosure of the screen is seen.
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
    expect(container.querySelector("[aria-live], [role='status'], [role='alert']")).toBeNull();
  });

  it("«Skjønner» stores it: the note goes, the next one shows, focus moves to the (i)", async () => {
    const user = userEvent.setup();
    outcomes = ["ok"];
    render(<Screen initial={[D6, D24]} />);
    await user.click(screen.getByRole("button", { name: UNDERSTOOD_LABEL }));
    expect(acknowledge).toHaveBeenCalledWith("D6");
    expect(note()).toHaveAttribute("data-disclosure", "D24");
    const info = screen.getByRole("button", { name: "Forenklet: Alle satser" });
    expect(info).toHaveAttribute("aria-haspopup", "dialog");
    expect(info).toHaveFocus();
    expect(announce).toHaveBeenLastCalledWith(MOVED_ANNOUNCEMENT);
  });

  it.each([
    ["offline", OFFLINE_ERROR],
    ["transport", TRANSPORT_MESSAGE],
    ["refused", REFUSED_ERROR],
  ])(
    "%s: the note stays with the error and «Prøv igjen», which sends again",
    async (kind, line) => {
      const user = userEvent.setup();
      outcomes = [kind, "ok"];
      render(<Screen initial={[D6]} />);
      await user.click(screen.getByRole("button", { name: UNDERSTOOD_LABEL }));
      expect(note()).toHaveAttribute("data-disclosure", "D6");
      expect(screen.getByText(line)).toBeVisible();
      expect(announce).toHaveBeenLastCalledWith(line);
      const retry = screen.getByRole("button", { name: RETRY_LABEL });
      expect(retry).toHaveAccessibleDescription(line);
      expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
      // Never retried by itself: one call, until the player asks again.
      expect(acknowledge).toHaveBeenCalledTimes(1);
      await user.click(retry);
      expect(acknowledge).toHaveBeenCalledTimes(2);
      expect(note()).toBeNull();
      expect(screen.getByRole("button", { name: "Forenklet: Alle satser" })).toHaveFocus();
    },
  );

  it("is single-flight: a second click while it saves sends nothing", async () => {
    const user = userEvent.setup();
    let answer: (outcome: string) => void = () => {};
    render(<DisclosureNote disclosures={{ screen: "bank", note: D6, seen: [] }} />);
    acknowledge.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    const button = screen.getByRole("button", { name: UNDERSTOOD_LABEL });
    await user.click(button);
    await user.click(screen.getByRole("button", { name: /Lagrer/ }));
    expect(acknowledge).toHaveBeenCalledTimes(1);
    await act(async () => answer("ok"));
  });

  it("leaving while «Skjønner» is out withdraws the focus ask: a later (i) doesn't take focus", async () => {
    const user = userEvent.setup();
    let answer: (outcome: string) => void = () => {};
    acknowledge.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    const { unmount } = render(
      <DisclosureNote disclosures={{ screen: "bank", note: D6, seen: [] }} />,
    );
    await user.click(screen.getByRole("button", { name: UNDERSTOOD_LABEL }));
    unmount();
    await act(async () => answer("ok"));
    render(
      <HeadingRow>
        <h1 tabIndex={-1}>Bank</h1>
        <DisclosureInfo
          disclosures={{ screen: "bank", note: null, seen: [{ ...D6, seen: true }] }}
        />
      </HeadingRow>,
    );
    expect(screen.getByRole("button", { name: "Forenklet: Alle satser" })).not.toHaveFocus();
  });

  it("renders nothing with no note", () => {
    const { container } = render(
      <DisclosureNote disclosures={{ screen: "bank", note: null, seen: [] }} />,
    );
    expect(container).toBeEmptyDOMElement();
  });
});

describe("DisclosureInfo", () => {
  it("opens a sheet with the seen texts and the pointer to «Om tallene»", async () => {
    const user = userEvent.setup();
    const seen = [
      { ...D6, seen: true },
      { ...D24, seen: true },
    ];
    render(<DisclosureInfo disclosures={{ screen: "bank", note: null, seen }} />);
    const info = screen.getByRole("button", { name: "Forenklet: Alle satser, Starte BSU" });
    await user.click(info);
    const sheet = screen.getByRole("dialog", { name: "Forenklet" });
    expect(within(sheet).getByRole("heading", { name: "Alle satser" })).toBeVisible();
    expect(within(sheet).getByText(D24.text)).toBeVisible();
    expect(within(sheet).getByText(ABOUT_POINTER)).toBeVisible();
    await user.click(within(sheet).getByRole("button", { name: UNDERSTOOD_LABEL }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("one seen disclosure: its text without a title", async () => {
    const user = userEvent.setup();
    render(
      <DisclosureInfo
        disclosures={{ screen: "bank", note: null, seen: [{ ...D6, seen: true }] }}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Forenklet: Alle satser" }));
    const sheet = screen.getByRole("dialog", { name: "Forenklet" });
    expect(within(sheet).queryByRole("heading", { level: 3 })).toBeNull();
    expect(sheet).toHaveAccessibleDescription(`${D6.text} ${ABOUT_POINTER}`);
  });

  it("renders nothing with nothing seen", () => {
    const { container } = render(
      <DisclosureInfo disclosures={{ screen: "bank", note: D6, seen: [] }} />,
    );
    expect(container).toBeEmptyDOMElement();
  });
});
