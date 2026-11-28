import { Route } from "@effect/ui"
import { Schema } from "effect"

/**
 * Typed routes. URLs built only with `print`/`printPath` — never by hand.
 * The `/*` catch-all rules out parse failures.
 *
 * Estimate page state lives in the URL (shareable, back-friendly). `Schema.Number`
 * decodes the string search params; absent params fall back to stated defaults
 * in the page, never invented values.
 */
export const AppRoute = Route.union({
  Estimate: Route.make("/", {
    search: {
      price: Schema.optional(Schema.Number),
      cap: Schema.optional(Schema.Number),
      float: Schema.optional(Schema.Number),
      adv: Schema.optional(Schema.Number),
      aum: Schema.optional(Schema.Number),
      indexmcap: Schema.optional(Schema.Number),
      override: Schema.optional(Schema.Number)
    }
  }),
  Candidates: Route.make("/candidates"),
  Events: Route.make("/events"),
  System: Route.make("/system"),
  NotFound: Route.make("/*")
})

export type AppRoute = typeof AppRoute.Type
