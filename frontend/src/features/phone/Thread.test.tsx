import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { acceptEnvelope, clearStore, getSnapshot, nextSeq } from "@/shared/api/store";
import {
  EARLIER_COPY,
  EXPERIENCE,
  LAST_MONTH_VIEW,
  NEW_COPY,
  envelope,
  offerRow,
  plain,
  withNewRows,
} from "@/shared/test/fixtures/envelopes";
import { Thread } from "./Thread";

// An offer's option sends from the thread (Story 5.4); these tests send nothing.
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }) }));

beforeEach(() => {
  clearStore();
  acceptEnvelope(envelope(withNewRows(LAST_MONTH_VIEW, [NEW_COPY])), nextSeq());
});

describe("Thread (surface 11)", () => {
  it("shows the sender as the h1, the month and the text, with a back link", () => {
    render(<Thread row={EARLIER_COPY} view={LAST_MONTH_VIEW} saving={false} offline={false} />);
    expect(
      screen.getByRole("heading", { level: 1, name: EARLIER_COPY.sender_name }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(`I ${EARLIER_COPY.month_name} · ${EARLIER_COPY.age_label}`),
    ).toBeInTheDocument();
    expect(screen.getByText(EARLIER_COPY.text)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Tilbake til meldingene" })).toHaveAttribute(
      "href",
      "/mobil",
    );
    // Read-only: nothing to answer with.
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("opens the row in this page's session only", () => {
    expect(getSnapshot().session?.openedMessages).toEqual([]);
    render(<Thread row={NEW_COPY} view={LAST_MONTH_VIEW} saving={false} offline={false} />);
    expect(getSnapshot().session?.openedMessages).toEqual([NEW_COPY.key]);
  });

  it("an unknown key: the not-found text and a link back to the inbox", () => {
    render(<Thread row={null} view={LAST_MONTH_VIEW} saving={false} offline={false} />);
    expect(
      screen.getByRole("heading", { level: 1, name: "Fant ikke meldingen" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Denne meldingen finnes ikke i mobilen din.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Til meldingene" })).toHaveAttribute("href", "/mobil");
    expect(getSnapshot().session?.openedMessages).toEqual([]);
  });

  it("an offer shows its open option under the bubble, with the tip and «Kjøp» (Story 5.4)", () => {
    const row = offerRow(EXPERIENCE.available);
    render(<Thread row={row} view={LAST_MONTH_VIEW} saving={false} offline={false} />);
    expect(screen.getByText(row.text)).toBeInTheDocument();
    expect(screen.getByText(plain(EXPERIENCE.available.price_text!))).toBeInTheDocument();
    expect(screen.getByText(EXPERIENCE.available.tip!)).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Kjøp opplevelsen Den store opplevelsen" }),
    ).toHaveAttribute("aria-haspopup", "dialog");
  });

  it("an expired offer shows as expired, with no button (Story 5.4)", () => {
    render(
      <Thread
        row={offerRow(EXPERIENCE.expired)}
        view={LAST_MONTH_VIEW}
        saving={false}
        offline={false}
      />,
    );
    expect(screen.getByText("Tilbudet varte ut august.")).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
  });
});
