import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import LoggInn, { metadata } from "./page";

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }) }));
vi.mock("@/features/account/EntryCheck", () => ({ EntryCheck: () => null }));

const NOTE = "Du ble logget ut. Logg inn igjen for å spille videre.";

async function renderWith(params: Record<string, string | string[]>) {
  render(await LoggInn({ searchParams: Promise.resolve(params) }));
}

describe("/logg-inn", () => {
  it("is titled «Logg inn» and shows no note without ?utlogget=1", async () => {
    await renderWith({});
    expect(metadata.title).toBe("Logg inn");
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Logg inn");
    expect(screen.queryByText(NOTE)).toBeNull();
  });

  it.each<[string, Record<string, string | string[]>]>([
    ["?utlogget=1", { utlogget: "1" }],
    ["a repeated ?utlogget", { utlogget: ["0", "1"] }],
  ])("says the player was logged out after %s", async (_, params) => {
    await renderWith(params);
    expect(screen.getByText(NOTE)).toBeInTheDocument();
  });

  it("ignores any other value", async () => {
    await renderWith({ utlogget: "ja" });
    expect(screen.queryByText(NOTE)).toBeNull();
  });
});
