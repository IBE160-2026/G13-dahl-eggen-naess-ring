import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import ErrorPage from "./error";
import GlobalError from "./global-error";
import NotFound, { metadata } from "./not-found";

// next/font needs Next's compiler; the error pages only read the class names.
vi.mock("@/shared/fonts/fonts", () => ({
  bricolage: { variable: "" },
  kalam: { variable: "" },
}));

describe("error.tsx", () => {
  it("shows the Norwegian error page, retries with reset and links to /", async () => {
    const reset = vi.fn();
    render(<ErrorPage error={new Error("boom")} reset={reset} />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Noe gikk galt.");
    await userEvent.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(reset).toHaveBeenCalledOnce();
    expect(screen.getByRole("link", { name: "Til forsiden" })).toHaveAttribute("href", "/");
  });

  it("does not show the error's own message", () => {
    render(<ErrorPage error={new Error("secret stack detail")} reset={() => {}} />);
    expect(screen.queryByText(/secret stack detail/)).toBeNull();
  });
});

describe("not-found.tsx", () => {
  it("shows the Norwegian not-found page with a link to /", () => {
    render(<NotFound />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Denne siden finnes ikke.");
    expect(screen.getByRole("link", { name: "Til forsiden" })).toHaveAttribute("href", "/");
    expect(metadata.title).toBe("Fant ikke siden");
  });
});

describe("global-error.tsx", () => {
  it("shows the Norwegian error page, retries with reset and links to /", async () => {
    // It renders its own <html>; React warns about that inside the test container.
    const error = vi.spyOn(console, "error").mockImplementation(() => {});
    const reset = vi.fn();
    render(<GlobalError error={new Error("boom")} reset={reset} />);
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Noe gikk galt.");
    await userEvent.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(reset).toHaveBeenCalledOnce();
    expect(screen.getByRole("link", { name: "Til forsiden" })).toHaveAttribute("href", "/");
    error.mockRestore();
  });
});
