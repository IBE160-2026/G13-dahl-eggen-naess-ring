import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ApiResult, DisclosurePage } from "@/shared/api/client";
import { LOGGED_OUT_HREF, RETRY_LABEL, TRANSPORT_MESSAGE } from "@/shared/api/messages";
import { announce } from "@/shared/ui/LiveRegion/announce";
import {
  ABOUT_NUMBERS_LEAD,
  ABOUT_NUMBERS_LOADING,
  AboutNumbers,
  BACK_TO_MENU,
  MONTH_END_HEADING,
  MONTH_END_TEXT,
  MONTH_END_TITLE,
} from "./AboutNumbers";

const replace = vi.fn();
// Next's router is one object for the page's life, so the effect reads once.
const router = { replace };
vi.mock("next/navigation", () => ({ useRouter: () => router }));
const getDisclosures = vi.fn<() => Promise<ApiResult<DisclosurePage>>>();
const signals: (AbortSignal | undefined)[] = [];
vi.mock("@/shared/api/client", () => ({
  getDisclosures: (signal?: AbortSignal) => {
    signals.push(signal);
    return getDisclosures();
  },
}));
const sessionEnded = vi.fn();
vi.mock("@/shared/api/game", () => ({ sessionEnded: () => sessionEnded() }));
vi.mock("@/shared/ui/LiveRegion/announce", () => ({ announce: vi.fn() }));

afterEach(() => {
  signals.length = 0;
  sessionEnded.mockReset();
  replace.mockReset();
  getDisclosures.mockReset();
  vi.mocked(announce).mockReset();
});

const PAGE: DisclosurePage = {
  groups: [
    {
      name: "Penger og skatt",
      items: [
        { id: "D1", title: "Skatt", text: "Skatten er en fast prosent av lønna." },
        { id: "D2", title: "Lønn", text: "Lønna kommer den første i måneden." },
      ],
    },
    { name: "Spillet", items: [{ id: "D16", title: "Trivsel", text: "Trivsel er ett tall." }] },
  ],
};

describe("«Om tallene»", () => {
  it("shows the back link, the h1, the lead and one section per group with closed rows", async () => {
    getDisclosures.mockResolvedValue({ kind: "ok", data: PAGE });
    const { container } = render(<AboutNumbers />);
    expect(screen.getByText(ABOUT_NUMBERS_LOADING)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: BACK_TO_MENU })).toHaveAttribute("href", "/meny");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Om tallene");
    expect(screen.getByText(ABOUT_NUMBERS_LEAD)).toBeInTheDocument();
    // The month-end note waits for the groups, so it never shows above them.
    expect(screen.queryByRole("region", { name: MONTH_END_HEADING })).toBeNull();
    const money = await screen.findByRole("region", { name: "Penger og skatt" });
    expect(screen.queryByText(ABOUT_NUMBERS_LOADING)).toBeNull();
    expect(
      within(money)
        .getAllByRole("group")
        .map((row) => row.querySelector("summary")?.textContent),
    ).toEqual(["Skatt", "Lønn"]);
    expect(screen.getByRole("region", { name: "Spillet" })).toBeInTheDocument();
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual([
      "Penger og skatt",
      "Spillet",
      MONTH_END_HEADING,
    ]);
    // Closed rows; no tabs; no live region of its own.
    expect(container.querySelectorAll("details[open]")).toHaveLength(0);
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(container.querySelector("[aria-live], [role='status'], [role='alert']")).toBeNull();
  });

  it("opens a row in place to show its text", async () => {
    const user = userEvent.setup();
    getDisclosures.mockResolvedValue({ kind: "ok", data: PAGE });
    const { container } = render(<AboutNumbers />);
    await user.click(await screen.findByText("Skatt"));
    const row = container.querySelector("details[data-disclosure='D1']") as HTMLDetailsElement;
    expect(row.open).toBe(true);
    expect(within(row).getByText(PAGE.groups[0].items[0].text)).toBeVisible();
  });

  it("ends with the month-end note (issue 393), a closed row after the library's groups", async () => {
    const user = userEvent.setup();
    getDisclosures.mockResolvedValue({ kind: "ok", data: PAGE });
    const { container } = render(<AboutNumbers />);
    const note = await screen.findByRole("region", { name: MONTH_END_HEADING });
    const row = within(note).getByRole("group");
    expect(row.querySelector("summary")?.textContent).toBe(MONTH_END_TITLE);
    expect(row).not.toHaveAttribute("open");
    // Not a disclosure: the rows the API sends are the only `data-disclosure` rows.
    expect(container.querySelectorAll("details[data-disclosure]")).toHaveLength(3);
    await user.click(within(note).getByText(MONTH_END_TITLE));
    expect(within(row).getByText(MONTH_END_TEXT)).toBeVisible();
  });

  it("a lost answer shows the network line with «Prøv igjen», which reads again", async () => {
    const user = userEvent.setup();
    getDisclosures.mockResolvedValueOnce({ kind: "transport" });
    getDisclosures.mockResolvedValueOnce({ kind: "ok", data: PAGE });
    render(<AboutNumbers />);
    expect(await screen.findByText(TRANSPORT_MESSAGE)).toBeInTheDocument();
    expect(announce).toHaveBeenCalledWith(TRANSPORT_MESSAGE);
    expect(screen.queryByRole("region", { name: MONTH_END_HEADING })).toBeNull();
    await user.click(screen.getByRole("button", { name: RETRY_LABEL }));
    expect(await screen.findByRole("region", { name: "Spillet" })).toBeInTheDocument();
    expect(getDisclosures).toHaveBeenCalledTimes(2);
  });

  it("a 401 goes to the login page", async () => {
    getDisclosures.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "" },
    });
    render(<AboutNumbers />);
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith(LOGGED_OUT_HREF));
    // The store is reset first, as after any other lost session.
    expect(sessionEnded).toHaveBeenCalledTimes(1);
  });

  it("a retry starts a new read, and leaving aborts the one that is out", async () => {
    const user = userEvent.setup();
    getDisclosures.mockResolvedValueOnce({ kind: "transport" });
    getDisclosures.mockReturnValueOnce(new Promise(() => {}));
    const { unmount } = render(<AboutNumbers />);
    await user.click(await screen.findByRole("button", { name: RETRY_LABEL }));
    expect(signals).toHaveLength(2);
    expect(signals[1]).toBeInstanceOf(AbortSignal);
    expect(signals[1]!.aborted).toBe(false);
    unmount();
    expect(signals[1]!.aborted).toBe(true);
  });
});
