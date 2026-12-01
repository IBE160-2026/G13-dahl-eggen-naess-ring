// The only code that talks to the server (AD-18). Types come from schema.d.ts, which
// `npm run api:types` generates from the committed openapi.json; never write them by hand.
// Account calls are never retried: a lost response is handled by the caller (AD-18).
import createClient, { type Client } from "openapi-fetch";
import { beginRequest } from "./reset";
import type { components, paths } from "./schema";

export type ErrorEnvelope = components["schemas"]["ErrorEnvelope"];
export type FieldCode = components["schemas"]["FieldCode"];
export type SignUpBody = components["schemas"]["SignUpRequest"];
export type GameView = components["schemas"]["GameView"];

/**
 * - `ok`: a 2xx, with its body.
 * - `refused`: the server answered with the envelope and a code the player can act on.
 * - `transport`: no answer, no envelope, or `unavailable` / `internal_error` (AD-13).
 * - `aborted`: reset() ran while the request was out; ignore the result.
 */
export type ApiResult<T> =
  | { kind: "ok"; data: T }
  | { kind: "refused"; status: number; error: ErrorEnvelope }
  | { kind: "transport" }
  | { kind: "aborted" };

const TRANSPORT_CODES: ReadonlySet<string> = new Set(["unavailable", "internal_error"]);

let client: Client<paths> | null = null;

// Made on first use, in the browser: one origin, so the page's own origin is the API's.
function api(): Client<paths> {
  client ??= createClient<paths>({
    baseUrl: globalThis.location.origin,
    fetch: (request) => fetch(request),
  });
  return client;
}

function isEnvelope(value: unknown): value is ErrorEnvelope {
  if (typeof value !== "object" || value === null) return false;
  const { code, message } = value as { code?: unknown; message?: unknown };
  return typeof code === "string" && typeof message === "string";
}

type Sent<T> = { data?: T; error?: unknown; response: Response };

async function send<T>(call: (signal: AbortSignal) => Promise<Sent<T>>): Promise<ApiResult<T>> {
  const request = beginRequest();
  try {
    const { data, error, response } = await call(request.signal);
    if (request.stale()) return { kind: "aborted" };
    if (response.ok) return { kind: "ok", data: data as T };
    if (isEnvelope(error) && !TRANSPORT_CODES.has(error.code)) {
      return { kind: "refused", status: response.status, error };
    }
    return { kind: "transport" };
  } catch {
    return request.stale() ? { kind: "aborted" } : { kind: "transport" };
  } finally {
    request.done();
  }
}

/** `POST /api/account`: create a user; a 204 sets the session cookie. */
export function signUp(body: SignUpBody): Promise<ApiResult<undefined>> {
  return send((signal) => api().POST("/api/account", { body, signal }));
}

/** `GET /api/game`: the game, or `401 not_logged_in`. Also the session check (AD-18). */
export function getGame(): Promise<ApiResult<GameView>> {
  return send((signal) => api().GET("/api/game", { signal }));
}
