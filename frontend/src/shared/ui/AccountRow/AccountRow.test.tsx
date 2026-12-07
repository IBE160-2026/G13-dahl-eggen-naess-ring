import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AccountRow, accountListClass } from "./AccountRow";

describe("AccountRow", () => {
  it("shows the icon, the title, the sub line and the engine's amount", () => {
    const { container } = render(
      <ul className={accountListClass}>
        <AccountRow
          icon="piggy"
          title="Sparekonto"
          sub="Gir 2,87 % rente i året"
          amount="9 000 kr"
        />
      </ul>,
    );
    const row = screen.getByRole("listitem");
    expect(row).toHaveTextContent("SparekontoGir 2,87 % rente i året9 000 kr");
    expect(container.querySelector("[data-icon='piggy']")).toHaveAttribute("aria-hidden", "true");
  });

  it("leaves the sub line out when there is none", () => {
    render(
      <ul>
        <AccountRow icon="wallet" title="Brukskonto" amount="0 kr" />
      </ul>,
    );
    expect(screen.getByRole("listitem")).toHaveTextContent(/^Brukskonto0 kr$/);
  });
});
