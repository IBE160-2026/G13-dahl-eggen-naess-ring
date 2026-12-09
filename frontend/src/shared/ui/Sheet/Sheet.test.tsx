import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { Sheet } from "./Sheet";

function Harness({ onClose = () => {} }: { onClose?: () => void }) {
  const [open, setOpen] = useState(false);
  const [openerShown, setOpenerShown] = useState(true);
  return (
    <main>
      <h1>Penger</h1>
      {openerShown && (
        <button type="button" onClick={() => setOpen(true)}>
          Rente
        </button>
      )}
      <button type="button" onClick={() => setOpenerShown(false)}>
        Fjern
      </button>
      <Sheet
        open={open}
        title="Rente"
        onClose={() => {
          setOpen(false);
          onClose();
        }}
      >
        <p>Banken betaler deg for å ha penger på sparekontoen.</p>
        <button type="button">Skjønner</button>
      </Sheet>
    </main>
  );
}

/** A sheet opened from code (the `open` prop), with no opener the user clicked. */
function OpenedFromCode({ open }: { open: boolean }) {
  return (
    <main tabIndex={-1}>
      <h1>Penger</h1>
      <button type="button">Andre</button>
      <Sheet open={open} title="Rente" onClose={() => {}}>
        <button type="button">Skjønner</button>
      </Sheet>
    </main>
  );
}

function dialog() {
  return document.querySelector("dialog") as HTMLDialogElement;
}

async function openSheet(user: ReturnType<typeof userEvent.setup>) {
  const opener = screen.getByRole("button", { name: "Rente" });
  await user.click(opener);
  return opener;
}

describe("Sheet", () => {
  it("opens as a modal dialog named by its title, with focus inside", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await openSheet(user);
    expect(dialog().open).toBe(true);
    expect(dialog()).toHaveAccessibleName("Rente");
    expect(dialog().contains(document.activeElement)).toBe(true);
  });

  it("is described by the elements `describedBy` lists, in order, so they are read on open", () => {
    render(
      <Sheet open title="Rente" describedBy="rente-intro rente-calc" onClose={() => {}}>
        <p id="rente-intro">Banken betaler deg for å ha penger på sparekontoen.</p>
        <ol id="rente-calc">
          <li>25 660 kr</li>
          <li>× 2,87 %</li>
        </ol>
        <button type="button">Skjønner</button>
      </Sheet>,
    );
    expect(dialog()).toHaveAccessibleName("Rente");
    expect(dialog()).toHaveAccessibleDescription(
      /^Banken betaler deg for å ha penger på sparekontoen\.\s*25 660 kr\s*× 2,87 %$/,
    );
  });

  it("has no description without `describedBy` (a form sheet's fields have labels)", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await openSheet(user);
    expect(dialog()).not.toHaveAttribute("aria-describedby");
    expect(dialog()).toHaveAccessibleDescription("");
  });

  it("closes on Esc and returns focus to the opener", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<Harness onClose={onClose} />);
    const opener = await openSheet(user);
    await user.keyboard("{Escape}");
    expect(dialog().open).toBe(false);
    expect(onClose).toHaveBeenCalledOnce();
    expect(opener).toHaveFocus();
  });

  it("closes on a scrim click but not on a click inside", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<Harness onClose={onClose} />);
    const opener = await openSheet(user);

    const text = screen.getByText(/Banken betaler deg/);
    fireEvent.pointerDown(text);
    fireEvent.click(text);
    expect(dialog().open).toBe(true);

    fireEvent.pointerDown(dialog());
    fireEvent.click(dialog());
    expect(dialog().open).toBe(false);
    expect(onClose).toHaveBeenCalledOnce();
    expect(opener).toHaveFocus();
  });

  it("stays open when a text drag starts inside and ends on the scrim", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<Harness onClose={onClose} />);
    await openSheet(user);
    fireEvent.pointerDown(screen.getByText(/Banken betaler deg/));
    // The browser fires the click on the common ancestor: the dialog.
    fireEvent.click(dialog());
    expect(dialog().open).toBe(true);
    expect(onClose).not.toHaveBeenCalled();
  });

  it("closes with ×", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await openSheet(user);
    await user.click(screen.getByRole("button", { name: "Lukk" }));
    expect(dialog().open).toBe(false);
  });

  it("with lockedBy, × is locked with the reason and neither ×, Esc nor the scrim closes it", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const sheet = (open: boolean, lockedBy?: string) => (
      <Sheet open={open} title="Rente" onClose={onClose} lockedBy={lockedBy}>
        <button type="button" id="saving">
          Lagrer …
        </button>
      </Sheet>
    );
    const { rerender } = render(sheet(true, "saving"));
    const close = screen.getByRole("button", { name: "Lukk" });
    expect(close).toHaveAttribute("aria-disabled", "true");
    expect(close).toHaveAccessibleDescription("Lagrer …");
    await user.click(close);
    // The key is stopped too: a browser honours a prevented `cancel` only the first times.
    expect(fireEvent.keyDown(close, { key: "Escape" })).toBe(false);
    fireEvent.pointerDown(dialog());
    fireEvent.click(dialog());
    expect(dialog().open).toBe(true);
    // Closed by the browser anyway: it opens again.
    act(() => dialog().close());
    expect(dialog().open).toBe(true);
    expect(onClose).not.toHaveBeenCalled();
    // The parent still closes it, and without the lock so does the player.
    rerender(sheet(false, "saving"));
    expect(dialog().open).toBe(false);
    expect(onClose).toHaveBeenCalledOnce();
    rerender(sheet(true));
    expect(close).not.toHaveAttribute("aria-disabled");
    await user.click(close);
    expect(dialog().open).toBe(false);
  });

  it("returns focus to the heading when the opener is gone", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await openSheet(user);
    // The opener disappears while the sheet is open (e.g. the view changed).
    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "Fjern", hidden: true }));
    });
    expect(screen.queryByRole("button", { name: "Rente", hidden: true })).toBeNull();
    await user.keyboard("{Escape}");
    expect(screen.getByRole("heading", { level: 1 })).toHaveFocus();
  });

  it("returns focus to a clicked opener that didn't get focus, as in WebKit (issue 269)", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    const opener = screen.getByRole("button", { name: "Rente" });
    // WebKit's click doesn't focus the button: a click with body focused.
    fireEvent.click(opener);
    expect(dialog().open).toBe(true);
    await user.keyboard("{Escape}");
    expect(dialog().open).toBe(false);
    expect(opener).toHaveFocus();
  });

  it("returns focus to a clicked opener when WebKit focused a container around it", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    // WebKit moves focus to the nearest focusable ancestor, such as <main tabindex="-1">.
    const main = screen.getByRole("main");
    main.setAttribute("tabindex", "-1");
    main.focus();
    const opener = screen.getByRole("button", { name: "Rente" });
    fireEvent.click(opener);
    expect(dialog().open).toBe(true);
    await user.keyboard("{Escape}");
    expect(opener).toHaveFocus();
  });

  it("returns focus to the heading when a clicked opener is gone", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    fireEvent.click(screen.getByRole("button", { name: "Rente" }));
    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "Fjern", hidden: true }));
    });
    await user.keyboard("{Escape}");
    expect(screen.getByRole("heading", { level: 1 })).toHaveFocus();
  });

  it("prefers the focused opener over an earlier click", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    // A click elsewhere first, then the opener by keyboard.
    fireEvent.click(screen.getByRole("heading", { level: 1 }));
    const opener = screen.getByRole("button", { name: "Rente" });
    opener.focus();
    await user.keyboard("{Enter}");
    expect(dialog().open).toBe(true);
    await user.keyboard("{Escape}");
    expect(opener).toHaveFocus();
  });

  it("never takes an earlier click as the opener of an open from code", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<OpenedFromCode open={false} />);
    const other = screen.getByRole("button", { name: "Andre" });
    // A click on another control in <main>, then focus on <main>, then an open from code.
    await user.click(other);
    const main = screen.getByRole("main");
    main.focus();
    rerender(<OpenedFromCode open />);
    expect(dialog().open).toBe(true);
    await user.keyboard("{Escape}");
    expect(dialog().open).toBe(false);
    expect(other).not.toHaveFocus();
    expect(main).toHaveFocus();
  });

  it("never takes a control inside a closed sheet as the opener", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<OpenedFromCode open />);
    const inside = screen.getByRole("button", { name: "Skjønner" });
    await user.click(inside);
    await user.keyboard("{Escape}");
    expect(dialog().open).toBe(false);
    rerender(<OpenedFromCode open={false} />);
    const main = screen.getByRole("main");
    main.focus();
    rerender(<OpenedFromCode open />);
    expect(dialog().open).toBe(true);
    await user.keyboard("{Escape}");
    expect(inside).not.toHaveFocus();
    expect(main).toHaveFocus();
  });

  it("does not open over another sheet", () => {
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    render(
      <>
        <Sheet open title="Første" onClose={() => {}}>
          <p>En</p>
        </Sheet>
        <Sheet open title="Andre" onClose={() => {}}>
          <p>To</p>
        </Sheet>
      </>,
    );
    const open = [...document.querySelectorAll("dialog")].filter((d) => d.open);
    expect(open).toHaveLength(1);
    expect(error).toHaveBeenCalled();
    error.mockRestore();
  });
});
