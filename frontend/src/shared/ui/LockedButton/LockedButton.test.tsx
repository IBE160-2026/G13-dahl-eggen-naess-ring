import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { LockedButton } from "./LockedButton";

function setup() {
  const onSubmit = vi.fn((event: { preventDefault: () => void }) => event.preventDefault());
  const onParentClick = vi.fn();
  render(
    <div onClick={onParentClick}>
      <form onSubmit={onSubmit}>
        <LockedButton reason="Svar på tilbudet først.">Spør om flere timer</LockedButton>
      </form>
    </div>,
  );
  const button = screen.getByRole("button", { name: "Spør om flere timer" });
  return { button, onSubmit, onParentClick };
}

describe("LockedButton", () => {
  it("is aria-disabled, never disabled, and reads its reason", () => {
    const { button } = setup();
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).not.toBeDisabled();
    expect(button).not.toHaveAttribute("disabled");
    expect(button).toHaveAccessibleDescription("Svar på tilbudet først.");
  });

  it("stays focusable, and a click or Enter fires no action", async () => {
    const user = userEvent.setup();
    const { button, onSubmit, onParentClick } = setup();

    await user.tab();
    expect(button).toHaveFocus();

    await user.keyboard("{Enter}");
    await user.click(button);
    fireEvent.click(button);

    expect(button).toHaveFocus();
    expect(onSubmit).not.toHaveBeenCalled();
    expect(onParentClick).not.toHaveBeenCalled();
  });
});
