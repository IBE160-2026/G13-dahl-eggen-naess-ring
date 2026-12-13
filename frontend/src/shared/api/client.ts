// The only code that talks to the server (AD-18). Types come from schema.d.ts, which
// `npm run api:types` generates from the committed openapi.json; never write them by hand.
// Account calls are never retried: a lost response is handled by the caller (AD-18). Game
// requests carry a client sequence number and time out after 15 s; ./game.ts retries a
// game action with the same request_id and a failed `GET` (Story 2.8).
import createClient, { type Client } from "openapi-fetch";
import { beginRequest, currentEpoch } from "./reset";
import type { components, paths } from "./schema";
import { acceptEnvelope, actionSettled, nextSeq, setChrome, type GameEnvelope } from "./store";

export type ErrorEnvelope = components["schemas"]["ErrorEnvelope"];
export type FieldCode = components["schemas"]["FieldCode"];
export type SignUpBody = components["schemas"]["SignUpRequest"];
export type LogInBody = components["schemas"]["LogInRequest"];
export type GameErrorEnvelope = components["schemas"]["GameErrorEnvelope"];
export type GameRequest = components["schemas"]["GameRequest"];
export type GameAction = GameRequest["action"];
export type { GameEnvelope, PlayerView } from "./store";
export type NicknameBody = components["schemas"]["NicknameRequest"];
export type DeleteAccountBody = components["schemas"]["DeleteAccountRequest"];
export type ChangePasswordBody = components["schemas"]["ChangePasswordRequest"];
export type ResetRequestBody = components["schemas"]["ResetRequest"];
export type ResetRequested = components["schemas"]["ResetRequested"];
export type ResetCompleteBody = components["schemas"]["ResetComplete"];
export type SeenBody = components["schemas"]["SeenRequest"];
/** «Om tallene» (surface 27, Story 9.3): every disclosure, grouped by theme. */
export type DisclosurePage = components["schemas"]["DisclosurePage"];
/** A consumer loan's quote (Story 7.3): the engine's figures, raw and formatted. */
export type LoanQuote = components["schemas"]["LoanQuote"];
/** `GET /api/game/quote`'s answer: the quote and when the server made it. */
export type QuoteAnswer = components["schemas"]["QuoteAnswer"];
/** Who gives the player a reset link: an email, or the team in the playtest (AD-11). */
export type ResetBy = ResetRequested["reset_by"];

/**
 * - `ok`: a 2xx, with its body.
 * - `refused`: the server answered with the envelope and a code the player can act on.
 * - `transport`: no answer, no envelope, a timeout, or `unavailable` / `origin_refused`
 *   (AD-13). `internal_error` is a transport failure too, marked `internalError`, so the
 *   game client can tell it apart: it never sets offline, and a second one ends the
 *   operation (Story 2.8, herding 6).
 * - `aborted`: reset() ran, or the caller's own signal aborted, while the request was out;
 *   ignore the result.
 */
export type ApiResult<T, E extends ErrorEnvelope | GameErrorEnvelope = ErrorEnvelope> =
  | { kind: "ok"; data: T }
  | { kind: "refused"; status: number; error: E }
  | { kind: "transport"; internalError?: true }
  | { kind: "aborted" };

/** What a game call answers. */
export type GameApiResult = ApiResult<GameEnvelope, GameErrorEnvelope>;

/** A game call's answer with its request's client sequence number (AD-18). */
export type SequencedResult = GameApiResult & { seq: number };

/** Every game request is aborted after this long, which counts as a transport failure. It is
 *  above NFR-10's 10 s wake-up, so a cold start isn't cut off (Story 2.8). */
export const GAME_TIMEOUT_MS = 15_000;

// Infrastructure faults, not refusals: shown as a connection problem. `origin_refused` is
// Caddy's answer when the Vercel proxy didn't send the origin secret (AD-12).
// `internal_error` is handled below: ./game.ts counts it per action.
const TRANSPORT_CODES: ReadonlySet<string> = new Set(["unavailable", "origin_refused"]);

let client: Client<paths> | null = null;

// Made on first use, in the browser: one origin, so the page's own origin is the API's.
function api(): Client<paths> {
  client ??= createClient<paths>({
    baseUrl: globalThis.location.origin,
    fetch: (request) => fetch(request),
  });
  return client;
}

function isEnvelope<E>(value: unknown): value is E {
  if (typeof value !== "object" || value === null) return false;
  const { code, message } = value as { code?: unknown; message?: unknown };
  return typeof code === "string" && typeof message === "string";
}

type Sent<T> = { data?: T; error?: unknown; response: Response };

/** A signal that aborts as soon as either input does, also when one already has. Not
 *  AbortSignal.any: it is missing from browsers Next 16 still targets (Safari < 17.4). */
function eitherSignal(first: AbortSignal, second: AbortSignal): AbortSignal {
  const controller = new AbortController();
  const abort = () => controller.abort();
  if (first.aborted || second.aborted) {
    abort();
  } else {
    first.addEventListener("abort", abort, { once: true });
    second.addEventListener("abort", abort, { once: true });
  }
  return controller.signal;
}

/** Sends one request in the current epoch. `external` lets the caller abort it too (the
 *  entry check, AD-18; «Prøv igjen»); reset() always can. A request still out after
 *  `timeoutMs` is aborted and answers `transport`. */
async function send<T, E extends ErrorEnvelope | GameErrorEnvelope = ErrorEnvelope>(
  call: (signal: AbortSignal) => Promise<Sent<T>>,
  external?: AbortSignal,
  timeoutMs?: number,
): Promise<ApiResult<T, E>> {
  const request = beginRequest();
  const aborted = () => request.stale() || external?.aborted === true;
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    if (aborted()) return { kind: "aborted" };
    let signal = external ? eitherSignal(request.signal, external) : request.signal;
    if (timeoutMs !== undefined) {
      const timeout = new AbortController();
      timer = setTimeout(() => timeout.abort(), timeoutMs);
      signal = eitherSignal(signal, timeout.signal);
    }
    const { data, error, response } = await call(signal);
    if (aborted()) return { kind: "aborted" };
    if (response.ok) return { kind: "ok", data: data as T };
    if (isEnvelope<E>(error)) {
      if (error.code === "internal_error") return { kind: "transport", internalError: true };
      if (!TRANSPORT_CODES.has(error.code)) {
        return { kind: "refused", status: response.status, error };
      }
    }
    return { kind: "transport" };
  } catch {
    return aborted() ? { kind: "aborted" } : { kind: "transport" };
  } finally {
    clearTimeout(timer);
    request.done();
  }
}

/** Sends one game request with its sequence number, taken when it is sent, and the timeout. */
async function sendGame(
  call: (signal: AbortSignal) => Promise<Sent<GameEnvelope>>,
  external?: AbortSignal,
): Promise<SequencedResult> {
  const seq = nextSeq();
  const result = await send<GameEnvelope, GameErrorEnvelope>(call, external, GAME_TIMEOUT_MS);
  return { ...result, seq };
}

/** `POST /api/account`: create a user; a 204 sets the session cookie. */
export function signUp(body: SignUpBody): Promise<ApiResult<undefined>> {
  return send((signal) => api().POST("/api/account", { body, signal }));
}

/** `PATCH /api/account`: change the player's nickname (FR-1). `422 invalid_input` carries the
 *  nickname's field code; afterwards the caller fetches `GET /api/game` (AD-18). */
export function changeNickname(body: NicknameBody): Promise<ApiResult<undefined>> {
  return send((signal) => api().PATCH("/api/account", { body, signal }));
}

/** `DELETE /api/account`: delete the player's user with the current password (FR-44); a 204
 *  clears the cookie. `403 wrong_password` carries the password's field code, `429
 *  rate_limited` means logins for the address are paused here (the session stays, #246), and a
 *  `401` means the session is gone. Never retried. */
export function deleteAccount(body: DeleteAccountBody): Promise<ApiResult<undefined>> {
  return send((signal) => api().DELETE("/api/account", { body, signal }));
}

/** `PUT /api/account/password`: change the player's password with the current one (FR-4). A
 *  204 gives this device a new session and cookie and logs every other device out, so a
 *  request with the old cookie that the server checks after the change gets a `401`.
 *  `403 wrong_password` carries the current password's field code, `422 invalid_input` the
 *  new password's, `429 rate_limited` means logins for the address are paused here (the session
 *  stays, #246), and a `401` means the session is gone. Never retried. */
export function changePassword(body: ChangePasswordBody): Promise<ApiResult<undefined>> {
  return send((signal) => api().PUT("/api/account/password", { body, signal }));
}

/** `POST /api/session`: log in; a 204 sets the session cookie. `401 login_failed` is a form
 *  refusal, and `429 rate_limited` means logins for the address are paused here. */
export function logIn(body: LogInBody): Promise<ApiResult<undefined>> {
  return send((signal) => api().POST("/api/session", { body, signal }));
}

/** `DELETE /api/session`: log this device out; a 204 clears the cookie. */
export function logOut(): Promise<ApiResult<undefined>> {
  return send((signal) => api().DELETE("/api/session", { signal }));
}

/** `DELETE /api/sessions`: log every device of the player out, this one included. */
export function logOutEverywhere(): Promise<ApiResult<undefined>> {
  return send((signal) => api().DELETE("/api/sessions", { signal }));
}

/** `POST /api/disclosures/seen`: mark a «Forenklet» disclosure as seen for the account
 *  (FR-40, Story 9.3). Idempotent on the server, but never retried here: after a lost
 *  answer the caller fetches `GET /api/game` once (AD-18). Only ./disclosures.ts calls it. */
export function markDisclosureSeen(body: SeenBody): Promise<ApiResult<undefined>> {
  return send((signal) => api().POST("/api/disclosures/seen", { body, signal }));
}

/** `GET /api/disclosures`: «Om tallene»'s 26 texts from the shown playthrough's library (AD-13).
 *  A plain read: the page keeps the answer in its own state, never in the store. */
export function getDisclosures(signal?: AbortSignal): Promise<ApiResult<DisclosurePage>> {
  return send((inner) => api().GET("/api/disclosures", { signal: inner }), signal);
}

/** `GET /api/game/quote?kind=loan&amount=&term=` (FR-25, AD-13, Story 7.3): what a consumer
 *  loan of `amount` kroner over `term` months costs, from the engine. A plain typed read made
 *  when the player asks for a price: never retried, and the caller keeps the answer in the
 *  loan sheet's own state, never in the store (AD-18). */
export function getLoanQuote(
  amount: number,
  term: number,
  signal?: AbortSignal,
): Promise<ApiResult<QuoteAnswer>> {
  return send(
    (inner) =>
      api().GET("/api/game/quote", {
        params: { query: { kind: "loan", amount, term } },
        signal: inner,
      }),
    signal,
    GAME_TIMEOUT_MS,
  );
}

/** `POST /api/password-reset`: ask for a reset link. Always `200 {reset_by}`, the same for
 *  every address (FR-3). */
export function requestReset(body: ResetRequestBody): Promise<ApiResult<ResetRequested>> {
  return send((signal) => api().POST("/api/password-reset", { body, signal }));
}

/** `POST /api/password-reset/complete`: set a new password with a link's token; a 204 sets
 *  the session cookie. `410 reset_link_invalid` carries `reset_by`. */
export function completeReset(body: ResetCompleteBody): Promise<ApiResult<undefined>> {
  return send((signal) => api().POST("/api/password-reset/complete", { body, signal }));
}

/** `GET /api/game` once, leaving the store alone: ./game.ts decides what the answer does
 *  (the check before an input, AD-18). */
export function fetchGame(signal?: AbortSignal): Promise<SequencedResult> {
  return sendGame((inner) => api().GET("/api/game", { signal: inner }), signal);
}

/** Waits until no game action is out, at most `GAME_TIMEOUT_MS`, or until `signal` aborts.
 *  Answers false when it aborted. */
async function waitForAction(signal?: AbortSignal): Promise<boolean> {
  if (signal?.aborted) return false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let onAbort: (() => void) | undefined;
  const outcome = await Promise.race([
    actionSettled().then(() => true),
    new Promise<boolean>((resolve) => {
      timer = setTimeout(() => resolve(true), GAME_TIMEOUT_MS);
    }),
    new Promise<boolean>((resolve) => {
      onAbort = () => resolve(false);
      signal?.addEventListener("abort", onAbort, { once: true });
    }),
  ]);
  clearTimeout(timer);
  if (onAbort) signal?.removeEventListener("abort", onAbort);
  return outcome;
}

/** `GET /api/game`: the game, or `401 not_logged_in`. Also the session check (AD-18).
 *  It waits while a game action is out, so it doesn't overtake it, but at most the request
 *  timeout or until `signal` aborts (Story 2.8); the sequence and `state_version` checks
 *  still order the answers. Every `200` goes into the game store, the entry check's and
 *  login's included, unless a newer one is held. `signal` lets the entry check be
 *  cancelled when a form is submitted. `raise` lets the answer raise the recap after a
 *  break (Story 4.3: a bfcache restore, or a retry of a raising check); the rule is
 *  `acceptEnvelope`'s. */
export async function getGame(
  signal?: AbortSignal,
  options: { raise?: boolean } = {},
): Promise<SequencedResult> {
  const epoch = currentEpoch();
  const waited = await waitForAction(signal);
  if (!waited || epoch !== currentEpoch()) return { kind: "aborted", seq: 0 };
  const result = await fetchGame(signal);
  if (result.kind === "ok" && acceptEnvelope(result.data, result.seq, undefined, options.raise)) {
    // A fresh game replaces any earlier refusal or network line.
    setChrome(null);
  }
  return result;
}

/** `POST /api/game/actions`: one game request (AD-4). Only ./game.ts calls it, with the
 *  same body for every retry of an action; it decides what the answer does to the store.
 *  `signal` lets «Prøv igjen» abort an attempt that is still out. */
export function postAction(body: GameRequest, signal?: AbortSignal): Promise<SequencedResult> {
  return sendGame((inner) => api().POST("/api/game/actions", { body, signal: inner }), signal);
}
