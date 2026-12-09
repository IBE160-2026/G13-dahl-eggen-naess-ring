import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";
import { acceptEnvelope, clearStore, getSnapshot, nextSeq } from "@/shared/api/store";
import {
  EARLIER_COPY,
  LAST_MONTH_VIEW,
  NEW_COPY,
  envelope,
  withNewRows,
} from "@/shared/test/fixtures/envelopes";
import { Thread } from "./Thread";

beforeEach(() => {
  clearStore();
  acceptEnvelope(envelope(withNewRows(LAST_MONTH_VIEW, [NEW_COPY])), nextSeq());
});

describe("Thread (surface 11)", () => {
  it("shows the sender as the h1, the month and the text, with a back link", () => {
    render(<Thread row={EARLIER_COPY} />);
    expect(
      screen.getByRole("heading", { level: 1, name: EARLIER_COPY.sender_name }),
    ).toBeInTheDocument();
    expect(screen.getByText(`I ${EARLIER_COPY.month_name}`)).toBeInTheDocument();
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
    render(<Thread row={NEW_COPY} />);
    expect(getSnapshot().session?.openedMessages).toEqual([NEW_COPY.key]);
  });

  it("an unknown key: the not-found text and a link back to the inbox", () => {
    render(<Thread row={null} />);
    expect(
      screen.getByRole("heading", { level: 1, name: "Fant ikke meldingen" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Denne meldingen finnes ikke i mobilen din.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Til meldingene" })).toHaveAttribute("href", "/mobil");
    expect(getSnapshot().session?.openedMessages).toEqual([]);
  });
});
