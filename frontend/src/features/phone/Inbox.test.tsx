import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { newPageSession } from "@/shared/api/store";
import {
  EARLIER_COPY,
  NEW_COPY,
  NEW_COPY_2,
  PHONE_EMPTY,
  PHONE_LATE,
  PLAYTHROUGH_ID,
} from "@/shared/test/fixtures/envelopes";
import { Inbox } from "./Inbox";

const SESSION = newPageSession(PLAYTHROUGH_ID);

describe("Inbox (surface 10)", () => {
  it("with nothing arrived: the h1 and «Ingen meldinger ennå.»", () => {
    render(<Inbox phone={PHONE_EMPTY} session={SESSION} />);
    expect(screen.getByRole("heading", { level: 1, name: "Meldinger" })).toBeInTheDocument();
    expect(screen.getByText("Ingen meldinger ennå.")).toBeInTheDocument();
    expect(screen.queryByRole("list")).toBeNull();
  });

  it("an earlier month's copies sit under «Tidligere» with no unread mark", () => {
    render(<Inbox phone={PHONE_LATE} session={SESSION} />);
    expect(screen.queryByTestId("inbox-new")).toBeNull();
    const earlier = screen.getByRole("region", { name: PHONE_LATE.earlier_heading });
    const rows = within(earlier).getAllByRole("link");
    expect(rows).toHaveLength(PHONE_LATE.rows.length);
    expect(rows[0]).toHaveAttribute("href", `/mobil/${EARLIER_COPY.key}`);
    expect(rows[0]).toHaveTextContent(EARLIER_COPY.sender_name);
    expect(rows[0]).toHaveTextContent(EARLIER_COPY.text);
    expect(rows[0]).toHaveTextContent(EARLIER_COPY.month_label);
    expect(rows[0]).toHaveTextContent(EARLIER_COPY.age_label);
    expect(screen.queryByTestId("unread-dot")).toBeNull();
    for (const row of screen.getAllByTestId("message-row")) {
      expect(row).not.toHaveAttribute("data-unread");
    }
  });

  it("a new row has the dot, bold text and «Ny»; opened in this page it has neither", () => {
    const phone = { ...PHONE_LATE, rows: [NEW_COPY, NEW_COPY_2] };
    const { rerender } = render(<Inbox phone={phone} session={SESSION} />);
    const fresh = screen.getByRole("region", { name: phone.new_heading });
    expect(within(fresh).getAllByRole("link")).toHaveLength(2);
    expect(screen.getAllByTestId("unread-dot")).toHaveLength(2);
    expect(within(fresh).getAllByRole("link")[0]).toHaveAccessibleName(
      expect.stringMatching(/Ny$/),
    );
    const opened = { ...SESSION, openedMessages: [NEW_COPY.key] };
    rerender(<Inbox phone={phone} session={opened} />);
    const [first, second] = screen.getAllByTestId("message-row");
    expect(first).not.toHaveAttribute("data-unread");
    expect(second).toHaveAttribute("data-unread", "true");
    expect(screen.getAllByTestId("unread-dot")).toHaveLength(1);
  });

  it("the sender's initial is in an avatar hidden from screen readers, in its colour", () => {
    render(<Inbox phone={PHONE_LATE} session={SESSION} />);
    const row = screen.getAllByTestId("message-row")[0];
    const avatar = row.querySelector("[data-colour]")!;
    expect(avatar).toHaveAttribute("aria-hidden", "true");
    expect(avatar).toHaveTextContent(EARLIER_COPY.sender_initial);
    expect(avatar).toHaveAttribute("data-colour", EARLIER_COPY.sender_colour);
  });

  it("an earlier row's name says the month in full and the age; the short «jan» is hidden", () => {
    render(<Inbox phone={PHONE_LATE} session={SESSION} />);
    const row = screen.getAllByTestId("message-row")[0];
    // jsdom joins the spans with no space; a browser lays them out as blocks and adds one.
    expect(row).toHaveAccessibleName(
      `${EARLIER_COPY.sender_name}${EARLIER_COPY.text}${EARLIER_COPY.month_name}${EARLIER_COPY.age_label}`,
    );
    expect(within(row).getByText(EARLIER_COPY.month_label)).toHaveAttribute("aria-hidden", "true");
    expect(within(row).getByTestId("message-age")).not.toHaveAttribute("aria-hidden");
  });

  it("March of year 1 and March of year 3 differ by the age, never a year (issue 348)", () => {
    const year1 = {
      ...EARLIER_COPY,
      key: "m3-0",
      month: 3,
      month_label: "mar",
      month_name: "mars",
      age: 15,
      age_label: "15 år",
    };
    const year3 = { ...year1, key: "m27-0", month: 27, age: 17, age_label: "17 år" };
    render(<Inbox phone={{ ...PHONE_LATE, rows: [year3, year1] }} session={SESSION} />);
    const [first, second] = screen.getAllByTestId("message-row");
    expect(within(first).getByTestId("message-age")).toHaveTextContent("17 år");
    expect(within(second).getByTestId("message-age")).toHaveTextContent("15 år");
    for (const row of [first, second]) {
      expect(row).toHaveAccessibleName(expect.stringMatching(/mars\s*\d+ år$/));
      expect(row).not.toHaveTextContent(/\d{4}/);
    }
  });

  it("a new row has its dot and no age", () => {
    render(<Inbox phone={{ ...PHONE_LATE, rows: [NEW_COPY] }} session={SESSION} />);
    const row = screen.getByTestId("message-row");
    expect(within(row).getByTestId("unread-dot")).toBeInTheDocument();
    expect(within(row).queryByTestId("message-age")).toBeNull();
    expect(row).not.toHaveTextContent(NEW_COPY.age_label);
  });

  it("the screen has the round back link to Hjem; the pane has none", () => {
    const { rerender } = render(<Inbox phone={PHONE_LATE} session={SESSION} />);
    expect(screen.getByRole("link", { name: "Tilbake til Hjem" })).toHaveAttribute("href", "/hjem");
    rerender(<Inbox phone={PHONE_LATE} session={SESSION} inPane />);
    expect(screen.queryByRole("link", { name: "Tilbake til Hjem" })).toBeNull();
  });

  it("in the pane: the device frame, an h2 title and h3 groups", () => {
    render(<Inbox phone={PHONE_LATE} session={SESSION} inPane />);
    expect(screen.getByTestId("phone-pane")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull();
    expect(screen.getByRole("heading", { level: 2, name: "Meldinger" })).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { level: 3, name: PHONE_LATE.earlier_heading }),
    ).toBeInTheDocument();
  });
});
