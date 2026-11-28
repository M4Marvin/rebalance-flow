/**
 * The flow backend (FastAPI) over plain fetch + Schema decoding. The one
 * module that knows about HTTP; queries and pages never touch the wire.
 */
import { Context, Effect, Layer, Schema } from "effect"
import {
  Benchmarks,
  Candidates,
  EstimateInput,
  EstimateResult,
  Events,
  Health,
  IngestResult,
  Runs
} from "#domain/Types"

export class BackendError extends Schema.TaggedError<BackendError>()(
  "BackendError",
  { reason: Schema.String }
) {}

const decodeJson = (reason = "unexpected payload shape") =>
  <A>(schema: Schema.Codec<A, unknown, never, never>) => (json: unknown) =>
    Effect.try({
      try: () => Schema.decodeUnknownSync(schema)(json),
      catch: () => new BackendError({ reason })
    })

const validationReason = (text: string): string | undefined => {
  try {
    const body = JSON.parse(text) as { detail?: Array<{ loc?: unknown[]; msg?: string }> }
    if (Array.isArray(body.detail)) {
      return body.detail
        .map((d) =>
          `${Array.isArray(d.loc) ? d.loc.filter((p) => p !== "body").join(".") : "input"}: ${d.msg ?? "invalid"}`
        )
        .join("; ")
    }
  } catch {
    // not JSON — fall back to the status line
  }
  return undefined
}

const request = (method: string, path: string, body?: string) => {
  const init: RequestInit = { method }
  if (body !== undefined) {
    init.headers = { "content-type": "application/json" }
    init.body = body
  }
  return Effect.tryPromise({
    try: () => fetch(path, init),
    catch: () => new BackendError({ reason: "network unreachable" })
  }).pipe(
    Effect.flatMap((res) => {
      if (res.ok) {
        return Effect.tryPromise({
          try: () => res.json() as Promise<unknown>,
          catch: () => new BackendError({ reason: "invalid JSON" })
        })
      }
      return Effect.flatMap(
        Effect.orDie(Effect.tryPromise({ try: () => res.text(), catch: () => "" })),
        (text) =>
          Effect.fail(
            new BackendError({ reason: validationReason(text) ?? `HTTP ${res.status}` })
          )
      )
    })
  )
}

const getJson = <A>(path: string, schema: Schema.Codec<A, unknown, never, never>): Effect.Effect<A, BackendError> =>
  request("GET", path).pipe(Effect.flatMap(decodeJson()(schema)))

const postJson = <A>(
  path: string,
  body: unknown,
  schema: Schema.Codec<A, unknown, never, never>
): Effect.Effect<A, BackendError> =>
  request("POST", path, JSON.stringify(body)).pipe(Effect.flatMap(decodeJson()(schema)))

export class Backend extends Context.Service<Backend, {
  health(): Effect.Effect<typeof Health.Type, BackendError>
  candidates(): Effect.Effect<typeof Candidates.Type, BackendError>
  estimate(
    input: typeof EstimateInput.Type
  ): Effect.Effect<typeof EstimateResult.Type, BackendError>
  events(): Effect.Effect<typeof Events.Type, BackendError>
  runs(): Effect.Effect<typeof Runs.Type, BackendError>
  benchmarks(): Effect.Effect<typeof Benchmarks.Type, BackendError>
  ingest(): Effect.Effect<typeof IngestResult.Type, BackendError>
}>()("flow/Backend") {
  static readonly layerFetch = Layer.effect(
    Backend,
    Effect.gen(function*() {
      return Backend.of({
        health: () => getJson("/api/health", Health),
        candidates: () => getJson("/api/candidates?index=sp500", Candidates),
        estimate: (input) => postJson("/api/flows/estimate", input, EstimateResult),
        events: () => getJson("/api/events/historical", Events),
        runs: () => getJson("/api/pipeline/status", Runs),
        benchmarks: () => getJson("/api/benchmarks", Benchmarks),
        ingest: () => request("POST", "/api/ingest").pipe(
          Effect.flatMap(decodeJson("ingest returned an unexpected shape")(IngestResult))
        )
      })
    })
  )
}
