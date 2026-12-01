import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { announce } from "./announce";
import { LiveRegion } from "./LiveRegion";

function regions() {
  return document.querySelectorAll('[aria-live], [role="status"], [role="alert"]');
}

describe("LiveRegion and announce()", () => {
  it("is one polite region", () => {
    render(<LiveRegion />);
    const all = regions();
    expect(all).toHaveLength(1);
    expect(all[0]).toHaveAttribute("aria-live", "polite");
    expect(all[0]).not.toHaveAttribute("role");
  });

  it("updates the text on every call, even with the same text twice", () => {
    render(<LiveRegion />);
    const [region] = regions();
    let mutations = 0;
    const observer = new MutationObserver((records) => {
      mutations += records.length;
    });
    observer.observe(region, { childList: true, characterData: true, subtree: true });

    announce("Lagret.");
    const first = region.textContent;
    announce("Lagret.");
    const second = region.textContent;

    expect(first?.trim()).toBe("Lagret.");
    expect(second?.trim()).toBe("Lagret.");
    expect(second).not.toBe(first);
    expect(regions()).toHaveLength(1);
    return Promise.resolve().then(() => {
      expect(mutations).toBeGreaterThanOrEqual(2);
      observer.disconnect();
    });
  });

  it("keeps a message sent before the region mounts", () => {
    announce("Du er på nett igjen.");
    render(<LiveRegion />);
    expect(regions()[0].textContent?.trim()).toBe("Du er på nett igjen.");
  });
});
