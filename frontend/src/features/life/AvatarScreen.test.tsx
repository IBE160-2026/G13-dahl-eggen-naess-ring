import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import type { PendingAction } from "@/shared/api/store";
import { AVATAR_VIEW } from "@/shared/test/fixtures/envelopes";
import { pendingAction } from "@/shared/test/fixtures/pending";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { AvatarScreen } from "./AvatarScreen";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));
const sendAction = vi.fn();
const retryNow = vi.fn();
vi.mock("@/shared/api/game", () => ({
  sendAction: (...args: unknown[]) => sendAction(...args),
  retryNow: () => retryNow(),
}));

afterEach(() => {
  replace.mockReset();
  sendAction.mockReset();
  retryNow.mockReset();
});

const NAMES = [
  "Blå genser",
  "Gul genser",
  "Grønn genser",
  "Lilla genser",
  "Svart genser",
  "Rød genser",
];

type Props = {
  view?: PlayerView;
  pendingAction?: PendingAction | null;
  offline?: boolean;
  chrome?: string | null;
};

function screenWith(props: Props = {}) {
  const view = props.view ?? AVATAR_VIEW;
  return (
    <>
      <p id={OFFLINE_BAR_ID}>Ingen nett.</p>
      <AvatarScreen
        view={view}
        room={null}
        avatar={view.avatar!}
        pendingAction={props.pendingAction ?? null}
        offline={props.offline ?? false}
        chrome={props.chrome ?? null}
      />
    </>
  );
}

function show(props: Props = {}) {
  return render(screenWith(props));
}

function hoodie(): string {
  return screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie");
}

describe("the look screen", () => {
  it("shows six looks named by colour in one radio group «Utseende», and no text input", () => {
    const { container } = show();
    expect(screen.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeVisible();
    const group = screen.getByRole("group", { name: "Utseende" });
    const radios = within(group).getAllByRole("radio");
    expect(radios).toHaveLength(6);
    radios.forEach((radio, index) => expect(radio).toHaveAccessibleName(NAMES[index]));
    expect(new Set(radios.map((r) => r.getAttribute("name")))).toEqual(new Set(["look"]));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(container.querySelectorAll("input:not([type=radio])")).toHaveLength(0);
    // One image, named by the engine's text alternative; no timeline on this step.
    const images = screen.getAllByRole("img");
    expect(images).toHaveLength(1);
    expect(images[0]).toHaveAccessibleName("Speilet: Mak ser seg selv.");
    expect(screen.getByTestId("scene-marker")).toHaveTextContent("Mak");
    expect(screen.queryByTestId("timeline")).toBeNull();
  });

  it("starts on the view's look, its name as text, and the confirm live", () => {
    show();
    expect(screen.getByRole("radio", { name: "Blå genser" })).toBeChecked();
    expect(screen.getByTestId("look-name")).toHaveTextContent("Blå genser");
    expect(hoodie()).toBe("var(--sc-look-1-hoodie)");
    expect(screen.getByRole("button", { name: /Start som 15-åring/ })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("ignores a selected look the view doesn't list", () => {
    show({ view: { ...AVATAR_VIEW, avatar: { ...AVATAR_VIEW.avatar!, selected: "look-9" } } });
    expect(screen.getByRole("radio", { name: "Blå genser" })).toBeChecked();
    expect(hoodie()).toBe("var(--sc-look-1-hoodie)");
  });

  it("can be tabbed through: Meny, the look group, then the confirm", async () => {
    const user = userEvent.setup();
    show();
    await user.tab();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("radio", { name: "Blå genser" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("button", { name: /Start som 15-åring/ })).toHaveFocus();
  });

  it("recolours the mirror on a pick, before anything is sent, and keeps focus", async () => {
    const user = userEvent.setup();
    show();
    const green = screen.getByRole("radio", { name: "Grønn genser" });
    await user.click(green);
    expect(green).toBeChecked();
    expect(green).toHaveFocus();
    expect(hoodie()).toBe("var(--sc-look-3-hoodie)");
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie-shade")).toBe(
      "var(--sc-look-3-shade)",
    );
    expect(screen.getByTestId("look-name")).toHaveTextContent("Grønn genser");
    expect(sendAction).not.toHaveBeenCalled();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("radio", { name: "Lilla genser" })).toBeChecked();
    expect(hoodie()).toBe("var(--sc-look-4-hoodie)");
  });

  it("sends the picked look once on a double tap", async () => {
    const user = userEvent.setup();
    let pending: PendingAction | null = null;
    sendAction.mockImplementation((action) => {
      pending = pendingAction(action);
      return new Promise(() => {});
    });
    const { rerender } = show();
    await user.click(screen.getByRole("radio", { name: "Rød genser" }));
    const confirm = screen.getByRole("button", { name: /Start som 15-åring/ });
    await user.click(confirm);
    rerender(screenWith({ pendingAction: pending }));
    await user.click(screen.getByRole("button", { name: "Lagrer …" }));
    expect(sendAction).toHaveBeenCalledExactlyOnceWith(
      { type: "avatar_choice", look: "look-6" },
      AVATAR_VIEW,
    );
  });

  it("while saving: «Lagrer …» with focus kept, every look locked, changes ignored", async () => {
    const user = userEvent.setup();
    const { rerender } = show();
    await user.click(screen.getByRole("radio", { name: "Gul genser" }));
    const confirm = screen.getByRole("button", { name: /Start som 15-åring/ });
    confirm.focus();
    rerender(
      screenWith({ pendingAction: pendingAction({ type: "avatar_choice", look: "look-2" }) }),
    );
    const saving = screen.getByRole("button", { name: "Lagrer …" });
    expect(saving).toHaveFocus();
    expect(saving).toHaveAttribute("aria-disabled", "true");
    for (const radio of screen.getAllByRole("radio")) {
      expect(radio).toHaveAttribute("aria-disabled", "true");
    }
    await user.click(screen.getByRole("radio", { name: "Svart genser" }));
    expect(screen.getByRole("radio", { name: "Gul genser" })).toBeChecked();
    expect(hoodie()).toBe("var(--sc-look-2-hoodie)");
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
  });

  it("shows the chrome line of a refusal", () => {
    show({ chrome: "Det valget finnes ikke her. Velg et av alternativene du ser." });
    expect(
      screen.getByText("Det valget finnes ikke her. Velg et av alternativene du ser."),
    ).toBeInTheDocument();
  });

  it("goes to the login page when the look finds the player logged out", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("logged-out");
    show();
    await user.click(screen.getByRole("button", { name: /Start som 15-åring/ }));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
  });

  it("a remount mid-save shows the look being saved and «Prøver fortsatt …» when still trying", async () => {
    const user = userEvent.setup();
    show({ pendingAction: pendingAction({ type: "avatar_choice", look: "look-5" }, true) });
    expect(screen.getByRole("radio", { name: "Svart genser" })).toBeChecked();
    expect(hoodie()).toBe("var(--sc-look-5-hoodie)");
    expect(screen.getByRole("button", { name: "Prøver fortsatt …" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(retryNow).toHaveBeenCalledOnce();
  });

  it("offline: the looks and the confirm are locked, described by the bar, and send nothing", async () => {
    const user = userEvent.setup();
    show({ offline: true });
    for (const radio of screen.getAllByRole("radio")) {
      expect(radio).toHaveAttribute("aria-disabled", "true");
      expect(radio).toHaveAccessibleDescription("Ingen nett.");
    }
    await user.click(screen.getByRole("radio", { name: "Svart genser" }));
    expect(screen.getByRole("radio", { name: "Blå genser" })).toBeChecked();
    const confirm = screen.getByRole("button", { name: /Start som 15-åring/ });
    expect(confirm).toHaveAttribute("aria-disabled", "true");
    expect(confirm).toHaveAccessibleDescription("Ingen nett.");
    await user.click(confirm);
    expect(sendAction).not.toHaveBeenCalled();
  });
});
