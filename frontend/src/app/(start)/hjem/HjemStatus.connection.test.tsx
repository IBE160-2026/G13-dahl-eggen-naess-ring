import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { GameApiResult } from "@/shared/api/client";
import { OFFLINE_MESSAGE, STILL_TRYING_MESSAGE, TRANSPORT_MESSAGE } from "@/shared/api/messages";
import { NONE_ENVELOPE, RESULT_ENVELOPE, SETUP_ENVELOPE } from "@/shared/test/fixtures/envelopes";
import {
  GIFT_HEADING,
  replace,
  getGameAnswer,
  postAction,
  announce,
  HjemStatus,
} from "./hjemStatusTestkit";

describe("/hjem on a bad connection (Story 2.8)", () => {
  it("a failed load shows the offline bar with «Prøv igjen» in place of «Laster …»", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValueOnce({ kind: "transport" });
    getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: NONE_ENVELOPE });
    render(<HjemStatus />);
    expect(await screen.findByText(OFFLINE_MESSAGE)).toBeInTheDocument();
    expect(screen.queryByText("Laster …")).toBeNull();
    expect(announce).toHaveBeenCalledWith(OFFLINE_MESSAGE);
    await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Hei, Mak" })).toBeInTheDocument();
    expect(screen.queryByText(OFFLINE_MESSAGE)).toBeNull();
    expect(replace).not.toHaveBeenCalled();
  });

  it("a load the server keeps answering with internal_error: the h1 and the transport line", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      getGameAnswer.mockResolvedValueOnce({ kind: "transport", internalError: true });
      getGameAnswer.mockResolvedValueOnce({ kind: "transport", internalError: true });
      getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: NONE_ENVELOPE });
      render(<HjemStatus />);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2000);
      });
      expect(await screen.findByText(TRANSPORT_MESSAGE)).toBeInTheDocument();
      expect(screen.getByRole("heading", { level: 1, name: "Hjem" })).toBeInTheDocument();
      expect(screen.queryByTestId("offline-bar")).toBeNull();
      expect(screen.queryByText("Laster …")).toBeNull();
      expect(announce).not.toHaveBeenCalledWith(OFFLINE_MESSAGE);
      await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
      // The button went with the line: focus is on the new view's h1.
      expect(await screen.findByRole("heading", { level: 1, name: "Hei, Mak" })).toHaveFocus();
      expect(screen.queryByText(TRANSPORT_MESSAGE)).toBeNull();
      expect(getGameAnswer).toHaveBeenCalledTimes(3);
    } finally {
      vi.useRealTimers();
    }
  });

  it("offline: the bar above the gate, every option locked and described by it", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });
    let online = true;
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => online);
    try {
      online = false;
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      const bar = screen.getByTestId("offline-bar");
      // Above the gate: the bar comes before the gate's heading.
      expect(
        bar.compareDocumentPosition(screen.getByRole("heading", { level: 1 })) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      const options = screen.getAllByRole("button", { name: /kr/ });
      expect(options).toHaveLength(4);
      for (const option of options) {
        expect(option).toHaveAttribute("aria-disabled", "true");
        expect(option).toHaveAccessibleDescription(OFFLINE_MESSAGE);
      }
      await user.click(options[1]);
      expect(postAction).not.toHaveBeenCalled();
      // The screen stays readable.
      expect(screen.getByText("Hva gjør du med pengegaven?")).toBeVisible();

      online = true;
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
      expect(screen.queryByTestId("offline-bar")).toBeNull();
      expect(options[1]).not.toHaveAttribute("aria-disabled");
    } finally {
      onLine.mockRestore();
    }
  });

  it("a slow save reads «Prøver fortsatt …» with «Prøv igjen» in the chrome line", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
      postAction.mockReturnValueOnce(new Promise(() => {}));
      postAction.mockResolvedValueOnce({ kind: "ok", data: RESULT_ENVELOPE });
      render(<HjemStatus />);
      const half = await screen.findByRole("button", { name: /Spar halvparten/ });
      await user.click(half);
      expect(half).toHaveTextContent("Lagrer …");
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(half).toHaveTextContent(STILL_TRYING_MESSAGE);
      expect(announce).toHaveBeenCalledWith(STILL_TRYING_MESSAGE);
      await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
      expect(
        await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." }),
      ).toHaveFocus();
      expect(postAction).toHaveBeenCalledTimes(2);
      expect(postAction.mock.calls[1][0]).toEqual(postAction.mock.calls[0][0]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("a screen that remounts mid-save shows «Lagrer …» on the chosen option", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    const first = render(<HjemStatus />);
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    first.unmount();

    // Back from «Meny»: a new page instance, while the choice is still out.
    render(<HjemStatus />);
    const half = await screen.findByRole("button", { name: /Spar halvparten/ });
    expect(half).toHaveTextContent("Lagrer …");
    expect(screen.getAllByText("Lagrer …")).toHaveLength(1);
    for (const button of screen.getAllByRole("button")) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    await act(async () => answer({ kind: "ok", data: RESULT_ENVELOPE }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." }),
    ).toBeInTheDocument();
    expect(postAction).toHaveBeenCalledOnce();
  });
});
