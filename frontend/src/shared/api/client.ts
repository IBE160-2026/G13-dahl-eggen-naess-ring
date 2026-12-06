// The only code that talks to the server (AD-18). Types come from schema.d.ts, which
// `npm run api:types` generates from the committed openapi.json; never write them by hand.
// Account calls are never retried: a lost response is handled by the caller (AD-18). No game
// request is retried yet either; retries with the same request_id come with Story 2.8.
import createClient, { type Client } from "openapi-fetch";
import { beginRequest } from "./reset";
import type { components, paths } from "./schema";
import { acceptEnvelope, setChrome, type GameEnvelope } from "./store";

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
/** Who gives the player a reset link: an email, or the team in the playtest (AD-11). */
export type ResetBy = ResetRequested["reset_by"];

/**
 * - `ok`: a 2xx, with its body.
 * - `refused`: the server answered with the envelope and a code the player can act on.
 * - `transport`: no answer, no envelope, or `unavailable` / `internal_error` (AD-13).
 * - `aborted`: reset() ran, or the caller's own signal aborted, while the request was out;
 *   ignore the result.
 */
export type ApiResult<T, E extends ErrorEnvelope | GameErrorEnvelope = ErrorEnvelope> =
  | { kind: "ok"; data: T }
  | { kind: "refused"; status: number; error: E }
  | { kind: "transport" }
  | { kind: "aborted" };

/** What a game call (`getGame`, `postAction`) answers. */
export type GameApiResult = ApiResult<GameEnvelope, GameErrorEnvelope>;

// Infrastructure faults, not refusals: shown as a connection problem. `origin_refused` is
// Caddy's answer when the Vercel proxy didn't send the origin secret (AD-12).
const TRANSPORT_CODES: ReadonlySet<string> = new Set([
  "unavailable",
  "internal_error",
  "origin_refused",
]);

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
 *  entry check, AD-18); reset() always can. */
async function send<T, E extends ErrorEnvelope | GameErrorEnvelope = ErrorEnvelope>(
  call: (signal: AbortSignal) => Promise<Sent<T>>,
  external?: AbortSignal,
): Promise<ApiResult<T, E>> {
  const request = beginRequest();
  const aborted = () => request.stale() || external?.aborted === true;
  try {
    if (aborted()) return { kind: "aborted" };
    const signal = external ? eitherSignal(request.signal, external) : request.signal;
    const { data, error, response } = await call(signal);
    if (aborted()) return { kind: "aborted" };
    if (response.ok) return { kind: "ok", data: data as T };
    if (isEnvelope<E>(error) && !TRANSPORT_CODES.has(error.code)) {
      return { kind: "refused", status: response.status, error };
    }
    return { kind: "transport" };
  } catch {
    return aborted() ? { kind: "aborted" } : { kind: "transport" };
  } finally {
    request.done();
  }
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
 *  clears the cookie. `403 wrong_password` carries the password's field code, and a `401`
 *  means the session is gone (also when too many wrong passwords ended it). Never retried. */
export function deleteAccount(body: DeleteAccountBody): Promise<ApiResult<undefined>> {
  return send((signal) => api().DELETE("/api/account", { body, signal }));
}

/** `PUT /api/account/password`: change the player's password with the current one (FR-4). A
 *  204 gives this device a new session and cookie and logs every other device out, so a
 *  request with the old cookie that the server checks after the change gets a `401`.
 *  `403 wrong_password` carries the current password's field code, `422 invalid_input` the
 *  new password's, and a `401` means the session is gone (also when too many wrong passwords
 *  ended it). Never retried. */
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

/** `GET /api/game`: the game, or `401 not_logged_in`. Also the session check (AD-18).
 *  Every `200` goes into the game store, the entry check's and login's included.
 *  `signal` lets the entry check be cancelled when a form is submitted. */
export async function getGame(signal?: AbortSignal): Promise<GameApiResult> {
  const result = await send<GameEnvelope, GameErrorEnvelope>(
    (inner) => api().GET("/api/game", { signal: inner }),
    signal,
  );
  if (result.kind === "ok") {
    acceptEnvelope(result.data);
    // A fresh game replaces any earlier refusal or network line.
    setChrome(null);
  }
  return result;
}

/** `POST /api/game/actions`: one game request, sent once (AD-4). Only sendAction in
 *  ./game.ts calls it; it decides what the answer does to the store. */
export function postAction(body: GameRequest): Promise<GameApiResult> {
  return send<GameEnvelope, GameErrorEnvelope>((signal) =>
    api().POST("/api/game/actions", { body, signal }),
  );
}
