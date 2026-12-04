import { render, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("@/shared/ui/LiveRegion/announce", () => ({ announce: () => {} }));

const { FocusManager } = await import("./FocusManager");

/** What Next.js does when it commits the page's static metadata title again (#215). */
function writeMetadataTitle(text: string): void {
  document.head.querySelector("title")!.textContent = text;
}

function gate(title: string) {
  return (
    <FocusManager gateKey={title} title={title}>
      <h1>{title}</h1>
    </FocusManager>
  );
}

beforeEach(() => {
  document.head.innerHTML = "<title>Hjem · LifeMode</title>";
});

describe("FocusManager and the page title", () => {
  it("keeps the gate's title when the page's metadata title is written back", async () => {
    render(gate("Livsmål"));
    expect(document.title).toBe("Livsmål · LifeMode");

    writeMetadataTitle("Hjem · LifeMode");
    await waitFor(() => expect(document.title).toBe("Livsmål · LifeMode"));
  });

  it("follows the gate when it changes", async () => {
    const { rerender } = render(gate("Livsmål"));
    rerender(gate("Pengegave"));
    expect(document.title).toBe("Pengegave · LifeMode");

    writeMetadataTitle("Hjem · LifeMode");
    await waitFor(() => expect(document.title).toBe("Pengegave · LifeMode"));
  });

  it("lets the next page's title stand once the gate has left", async () => {
    const { unmount } = render(gate("Livsmål"));
    unmount();

    writeMetadataTitle("Meny · LifeMode");
    await Promise.resolve();
    expect(document.title).toBe("Meny · LifeMode");
  });

  it("stops watching the head when the gate leaves", () => {
    const disconnect = vi.spyOn(MutationObserver.prototype, "disconnect");
    const { unmount } = render(gate("Livsmål"));
    unmount();
    expect(disconnect).toHaveBeenCalled();
    disconnect.mockRestore();
  });
});
