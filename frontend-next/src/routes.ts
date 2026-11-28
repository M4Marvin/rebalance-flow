import { Route } from "@effect/ui"

/**
 * Typed routes. URLs built only with `print`/`printPath` — never by hand.
 * The `/*` catch-all rules out parse failures.
 */
export const AppRoute = Route.union({
  Estimate: Route.make("/"),
  Candidates: Route.make("/candidates"),
  Events: Route.make("/events"),
  System: Route.make("/system"),
  NotFound: Route.make("/*")
})

export type AppRoute = typeof AppRoute.Type
