import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { OFFLINE_MESSAGE, RETRY_LABEL } from "@/shared/api/messages";
import { OFFLINE_BAR_ID, OfflineBar } from "./OfflineBar";

describe("OfflineBar", () => {
  it("shows the offline text under its id, with an icon and no live region", () => {
    const { container } = render(<OfflineBar />);
    const text = screen.getByText(OFFLINE_MESSAGE);
    expect(text).toHaveAttribute("id", OFFLINE_BAR_ID);
    expect(container.querySelector('[data-icon="off"]')).not.toBeNull();
    expect(container.querySelector('[aria-live], [role="status"], [role="alert"]')).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("«Prøv igjen» calls onRetry", async () => {
    const onRetry = vi.fn();
    render(<OfflineBar onRetry={onRetry} />);
    await userEvent.setup().click(screen.getByRole("button", { name: RETRY_LABEL }));
    expect(onRetry).toHaveBeenCalledOnce();
  });

  it("a focused «Prøv igjen» that goes away hands focus to the page's h1 (issue 259)", async () => {
    // The game answered: the bar goes, the gate stays.
    const page = (bar: boolean) => (
      <>
        {bar && <OfflineBar onRetry={() => {}} />}
        <h1>Hva gjør du?</h1>
      </>
    );
    const { rerender } = render(page(true));
    screen.getByRole("button", { name: RETRY_LABEL }).focus();
    rerender(page(false));
    await waitFor(() => expect(screen.getByRole("heading", { level: 1 })).toHaveFocus());
  });

  it("leaves focus alone when «Prøv igjen» goes away without focus", async () => {
    const page = (bar: boolean) => (
      <>
        {bar && <OfflineBar onRetry={() => {}} />}
        <h1>Hva gjør du?</h1>
        <button type="button">Et valg</button>
      </>
    );
    const { rerender } = render(page(true));
    screen.getByRole("button", { name: "Et valg" }).focus();
    rerender(page(false));
    await Promise.resolve();
    expect(screen.getByRole("button", { name: "Et valg" })).toHaveFocus();
  });
});
