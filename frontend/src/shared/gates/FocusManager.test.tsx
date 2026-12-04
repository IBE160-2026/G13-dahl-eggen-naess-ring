import { render, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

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

afterEach(() => {
  vi.restoreAllMocks();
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
    const observe = vi.spyOn(MutationObserver.prototype, "observe");
    const disconnect = vi.spyOn(MutationObserver.prototype, "disconnect");
    const { unmount } = render(gate("Livsmål"));
    const head = observe.mock.contexts.filter((_, i) => observe.mock.calls[i][0] === document.head);
    expect(head).toHaveLength(1);
    expect(disconnect.mock.contexts).not.toContain(head[0]);

    unmount();
    expect(disconnect.mock.contexts).toContain(head[0]);
  });

  it("settles on a title with a double space instead of rewriting it without end", async () => {
    // document.title reads back with whitespace collapsed. Count the writes, and stop a
    // runaway loop after 20 so the test fails instead of hanging.
    const native = Object.getOwnPropertyDescriptor(Document.prototype, "title")!;
    let writes = 0;
    vi.spyOn(document, "title", "set").mockImplementation(function (this: Document, value) {
      if (++writes > 20) throw new Error("the title is rewritten without end");
      native.set!.call(this, value);
    });
    render(gate("Hei,  Mak"));
    for (let i = 0; i < 5; i++) await Promise.resolve();

    expect(document.title).toBe("Hei, Mak · LifeMode");
    expect(writes).toBe(1);
  });
});
