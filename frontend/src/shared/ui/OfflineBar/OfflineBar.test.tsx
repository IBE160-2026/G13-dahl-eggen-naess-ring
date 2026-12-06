import { render, screen } from "@testing-library/react";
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
});
