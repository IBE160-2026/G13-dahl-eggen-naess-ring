// The setup's frame tracking (#492): a frame a test leaves pending never runs in the next
// test, and a frame a test waits for still runs.
import { describe, expect, it } from "vitest";

const ran: string[] = [];
let leftOne = false;

function nextFrame(): Promise<void> {
  return new Promise((resolve) => requestAnimationFrame(() => resolve()));
}

describe("the unit setup's frames", () => {
  it("lets a test end with a frame still pending", () => {
    requestAnimationFrame(() => ran.push("left by the first test"));
    leftOne = true;
  });

  it("never runs the frame a test before it left pending", async () => {
    // Several frame intervals (jsdom draws at 60 fps), by timers and by frames.
    await new Promise((resolve) => setTimeout(resolve, 100));
    for (let frame = 0; frame < 3; frame += 1) await nextFrame();
    expect(leftOne, "the test before this one left no frame (run alone?)").toBe(true);
    expect(ran).toEqual([]);
  });

  it("runs a frame the test waits for, and cancels one the test cancels", async () => {
    const inside: string[] = [];
    const cancelled = requestAnimationFrame(() => inside.push("cancelled"));
    cancelAnimationFrame(cancelled);
    await new Promise<void>((resolve) =>
      requestAnimationFrame(() => {
        inside.push("awaited");
        resolve();
      }),
    );
    await nextFrame();
    expect(inside).toEqual(["awaited"]);
  });
});
