import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { COMPLETED_VIEW, ROOM_ALT } from "@/shared/test/fixtures/envelopes";
import { EndingScreen, type Ending } from "./EndingScreen";

const NBSP = "\u00a0";
const kr = (amount: string) => `${amount.replace(" ", NBSP)}${NBSP}kr`;

// The real win of the AC, with v1's words (`backend/tests/test_ending.py` checks the engine
// writes them).
const REAL_WIN: Ending = {
  kind: "real_win",
  heading: "Du klarte målet",
  lead: "Du nådde livsmålet og har det bra.",
  scene: { alt: "Speilbildet smiler.", marker: "20 år" },
  scene_art: "glad",
  facts: [
    {
      id: "goal",
      label: "Spart",
      sub: `Livsmålet var ${kr("100 000")}`,
      text: kr("100 000"),
      band: null,
    },
    {
      id: "wellbeing",
      label: "Trivsel i snitt",
      sub: "Trivselsmålet var 50",
      text: "62 · Det gikk bra",
      band: "good",
    },
    { id: "debt", label: "Gjeld", sub: null, text: kr("0"), band: null },
  ],
  note: null,
  choices_heading: "Valgene som betydde mest",
  choices: [],
};

// Two choices with v1's words (`backend/tests/test_ending.py` checks the pengegave's line),
// the second a hollow win's wellbeing entry with no kroner effect.
const CHOICES: Ending["choices"] = [
  {
    id: "choice:1",
    title: "Pengegaven",
    amount: -15000,
    amount_text: `−${kr("15 000")}`,
    line: `Hadde du valgt «Sett alt på sparekontoen», ville du hatt ${kr("17 270")} mer da du fylte 20.`,
    tip: "Sett av en del før du handler.",
  },
  {
    id: "rule:free_time",
    title: "Lite fritid",
    amount: 0,
    amount_text: "Trivsel −14",
    line: "Mange timer med skole og jobb ga lite fritid, og det økte stresset.",
    tip: null,
  },
];

function show(ending: Ending = COMPLETED_VIEW.year!.ending!, onPlayAgain = vi.fn()) {
  render(<EndingScreen view={COMPLETED_VIEW} ending={ending} onPlayAgain={onPlayAgain} />);
  return onPlayAgain;
}

describe("EndingScreen (surface 25)", () => {
  it("shows the real win: the glad mirror, the heading, its lead and the three facts", () => {
    show(REAL_WIN);
    expect(screen.getByRole("heading", { level: 1, name: "Du klarte målet" })).toBeInTheDocument();
    expect(screen.getByText("Du nådde livsmålet og har det bra.")).toBeInTheDocument();
    // The mirror with the player's look and room, and «20 år» as its marker.
    expect(screen.getByRole("img")).toHaveAccessibleName(`Speilbildet smiler. ${ROOM_ALT}`);
    expect(screen.getByTestId("scene-marker")).toHaveTextContent("20 år");
    const terms = screen.getAllByRole("term").map((term) => term.textContent);
    const values = screen.getAllByRole("definition").map((value) => value.textContent);
    expect(terms).toEqual([
      `Spart Livsmålet var ${kr("100 000")}`,
      "Trivsel i snitt Trivselsmålet var 50",
      "Gjeld",
    ]);
    expect(values).toEqual([kr("100 000"), "62 · Det gikk bra", kr("0")]);
    expect(screen.queryByText(/minus/)).toBeNull();
  });

  it("marks the wellbeing status with its band, the dot hidden and the word always there", () => {
    show(REAL_WIN);
    const pill = screen.getByText("62 · Det gikk bra");
    expect(pill).toHaveAttribute("data-band", "good");
    const dot = pill.querySelector("[aria-hidden='true']");
    expect(dot).toHaveAttribute("data-band", "good");
  });

  it("shows the engine's ending as dumped for the CI life (ci-ferdig)", () => {
    const ending = COMPLETED_VIEW.year!.ending!;
    show(ending);
    expect(screen.getByRole("heading", { level: 1, name: ending.heading })).toBeInTheDocument();
    expect(screen.getByText(ending.lead)).toBeInTheDocument();
    expect(screen.getByRole("img")).toHaveAccessibleName(`${ending.scene.alt} ${ROOM_ALT}`);
    // The mirror wears the player's stored look (FR-10; ci-ferdig has look-4).
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-4-hoodie)",
    );
    const values = screen.getAllByRole("definition").map((value) => value.textContent);
    expect(values).toEqual(ending.facts.map((fact) => fact.text));
  });

  it("names a trigger first true in month 60 in its note", () => {
    show({ ...REAL_WIN, note: "Brukskontoen var i minus da du fylte 20." });
    expect(screen.getByText("Brukskontoen var i minus da du fylte 20.")).toBeInTheDocument();
  });

  it("lists the choices that mattered most under their heading, each closed at first", () => {
    show({ ...REAL_WIN, choices: CHOICES });
    const section = screen.getByRole("region", { name: "Valgene som betydde mest" });
    expect(
      within(section).getByRole("heading", { level: 2, name: "Valgene som betydde mest" }),
    ).toBeInTheDocument();
    const rows = section.querySelectorAll("details");
    expect(rows).toHaveLength(2);
    expect([...rows].map((row) => row.querySelector("summary")?.textContent)).toEqual([
      `Pengegaven−${kr("15 000")}`,
      "Lite fritidTrivsel −14",
    ]);
    expect([...rows].every((row) => !row.open)).toBe(true);
    // The chevron is decoration; the summary's words name the row.
    expect(rows[0]!.querySelector('[data-icon="chev"]')).toHaveAttribute("aria-hidden", "true");
  });

  it("opens a choice to its line and its tip, and a rule has no tip", async () => {
    const user = userEvent.setup();
    show({ ...REAL_WIN, choices: CHOICES });
    const [gift, rule] = screen.getByRole("region").querySelectorAll("details");
    await user.click(gift!.querySelector("summary")!);
    expect(gift!.open).toBe(true);
    // The amounts keep their no-break spaces, so the paragraphs are compared as written.
    const texts = [...gift!.querySelectorAll("p")].map((p) => p.textContent);
    expect(texts).toEqual([CHOICES[0]!.line, "Sett av en del før du handler."]);
    expect(within(gift!).getByText("Sett av en del før du handler.")).toBeVisible();
    await user.click(rule!.querySelector("summary")!);
    expect([...rule!.querySelectorAll("p")].map((p) => p.textContent)).toEqual([CHOICES[1]!.line]);
  });

  it("shows no choice section when the engine lists none", () => {
    show(REAL_WIN);
    expect(screen.queryByRole("region")).toBeNull();
    expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  });

  it("shows ci-ferdig's choices as the engine dumped them", () => {
    const ending = COMPLETED_VIEW.year!.ending!;
    show(ending);
    const section = screen.getByRole("region", { name: ending.choices_heading });
    const summaries = [...section.querySelectorAll("summary")].map((row) => row.textContent);
    expect(summaries).toEqual(ending.choices.map((c) => `${c.title}${c.amount_text}`));
  });

  it("has «Meny», no tabs, and one live «Spill på nytt» that asks for play again (Story 4.6)", async () => {
    const user = userEvent.setup();
    const onPlayAgain = show(REAL_WIN);
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(screen.queryByRole("navigation")).toBeNull();
    const buttons = screen.getAllByRole("button");
    expect(buttons).toHaveLength(1);
    const again = screen.getByRole("button", { name: "Spill på nytt" });
    expect(again).not.toHaveAttribute("aria-disabled");
    await user.click(again);
    expect(onPlayAgain).toHaveBeenCalledOnce();
  });
  it("lists the activities month 60's end dropped as «Ble ikke noe av» notes (Story 6.2)", () => {
    const text = `Kafé med en venn ble ikke noe av. Du manglet 29${NBSP}kr da desember var over.`;
    const view = {
      ...COMPLETED_VIEW,
      plan: {
        ...COMPLETED_VIEW.plan!,
        dropped: [{ activity: "A-005", title: "Kafé med en venn", label: "Ble ikke noe av", text }],
      },
    };
    render(<EndingScreen view={view} ending={REAL_WIN} onPlayAgain={vi.fn()} />);
    const list = screen.getByRole("list", { name: "Aktiviteter som ikke ble noe av" });
    expect(list.textContent).toBe(`Ble ikke noe av${text}`);
  });

  it("shows no notes when month 60 dropped nothing", () => {
    show(REAL_WIN);
    expect(screen.queryByRole("list", { name: "Aktiviteter som ikke ble noe av" })).toBeNull();
  });
});

describe("EndingScreen, «Forenklet» (Story 9.3)", () => {
  const item = COMPLETED_VIEW.explain!.disclosures.find((d) => d.id === "D15")!;

  it("shows D15 as a note under the lead when /hjem passes it, with no (i)", () => {
    render(
      <EndingScreen
        view={COMPLETED_VIEW}
        ending={COMPLETED_VIEW.year!.ending!}
        onPlayAgain={vi.fn()}
        disclosures={{ screen: item.screen, note: item, seen: [] }}
      />,
    );
    const note = screen.getByRole("note", { name: "Forenklet" });
    expect(note).toHaveTextContent(item.text);
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
  });

  it("once seen, D15 is behind the (i) beside the h1", () => {
    render(
      <EndingScreen
        view={COMPLETED_VIEW}
        ending={COMPLETED_VIEW.year!.ending!}
        onPlayAgain={vi.fn()}
        disclosures={{ screen: item.screen, note: null, seen: [{ ...item, seen: true }] }}
      />,
    );
    const h1 = screen.getByRole("heading", { level: 1 });
    const info = screen.getByRole("button", { name: `Forenklet: ${item.title}` });
    expect(info.parentElement).toBe(h1.parentElement);
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
  });

  it("shows neither when left out", () => {
    render(
      <EndingScreen
        view={COMPLETED_VIEW}
        ending={COMPLETED_VIEW.year!.ending!}
        onPlayAgain={vi.fn()}
      />,
    );
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
  });
});

// #378: the gate's chrome line, which FocusManager reads after the heading, shows on the
// ending too, under «Spill på nytt», with no «Prøv igjen» (the ending sends nothing).
describe("EndingScreen, the chrome line (AD-17)", () => {
  const OTHER_DEVICE = "Spillet ble oppdatert på en annen enhet.";

  it("shows the chrome line under «Spill på nytt»", () => {
    render(
      <EndingScreen
        view={COMPLETED_VIEW}
        ending={REAL_WIN}
        onPlayAgain={vi.fn()}
        chrome={OTHER_DEVICE}
      />,
    );
    const button = screen.getByRole("button", { name: "Spill på nytt" });
    const line = screen.getByText(OTHER_DEVICE);
    expect(button.compareDocumentPosition(line) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Prøv igjen" })).toBeNull();
  });

  it("shows none without one", () => {
    show(REAL_WIN);
    expect(screen.queryByText(OTHER_DEVICE)).toBeNull();
  });
});
