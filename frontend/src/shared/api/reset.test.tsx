import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LiveRegion } from "@/shared/ui/LiveRegion/LiveRegion";
import { reset } from "./reset";

function region() {
  return document.querySelector("[aria-live]")!;
}

// Story 2.10: on a shared PC the next player must not find the last one's words in the
// live region (a gift amount, a result), so reset() empties it.
describe("reset() and the live region", () => {
  it("empties what the last player was told", () => {
    render(<LiveRegion />);
    announce("Du har fått 11 000 kr");
    expect(region().textContent?.trim()).toBe("Du har fått 11 000 kr");
    reset();
    expect(region().textContent).toBe("");
  });

  it("lets a message announced after it through", () => {
    render(<LiveRegion />);
    reset();
    announce("Passordet er endret.");
    expect(region().textContent?.trim()).toBe("Passordet er endret.");
  });
});
