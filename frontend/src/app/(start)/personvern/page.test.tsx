import { render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PRIVACY_ITEMS } from "@/features/account/privacy";
import Personvern, { metadata } from "./page";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("/personvern", () => {
  it("shows every item of the player information and fetches nothing", () => {
    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);
    render(<Personvern />);

    expect(metadata.title).toBe("Personvern");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Personvern");
    for (const item of PRIVACY_ITEMS) {
      expect(screen.getByRole("heading", { level: 2, name: item.title })).toBeInTheDocument();
      expect(screen.getByText(item.short)).toBeInTheDocument();
      if (item.more) expect(screen.getByText(item.more)).toBeInTheDocument();
    }
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});
