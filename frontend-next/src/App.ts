import { Component, Head, Router, UiSchema } from "@effect/ui"
import { Html, HtmlHead } from "@effect/ui/html"
import { AsyncResult } from "effect/reactivity"
import { Schema } from "effect"
import { CandidatesPage } from "#pages/candidates/CandidatesPage"
import { EstimatePage } from "#pages/estimate/EstimatePage"
import { EventsPage } from "#pages/events/EventsPage"
import { SystemPage } from "#pages/system/SystemPage"
import { HealthQ } from "#queries/Health"
import { AppRoute } from "./routes.ts"

export const AppMessage = UiSchema.TaggedEnum({
  ChangedRoute: { route: AppRoute }
})

const estimateUrl = AppRoute.print(AppRoute.Estimate())
const candidatesUrl = AppRoute.print(AppRoute.Candidates())
const eventsUrl = AppRoute.print(AppRoute.Events())
const systemUrl = AppRoute.print(AppRoute.System())

export const App = Html.component({
  name: "App",
  // The root holds the route: the first one arrives through props (seeded in
  // init), every later change through the Router subscription.
  props: Schema.Struct({ route: AppRoute }),
  model: Schema.Struct({ route: AppRoute }),
  message: AppMessage,
  queries: {
    health: {
      query: HealthQ,
      args: () => ({})
    }
  }
}).make({
  init: ($) => ({ route: $.props.route }),
  update: (_, message) =>
    AppMessage.match(message, {
      ChangedRoute: ({ route }) => ({ route })
    }),
  subscriptions: ({ model }) => [
    Router.subscription(
      AppRoute,
      model.route,
      (route) => AppMessage.ChangedRoute({ route })
    )
  ],
  head: () => [
    Head.titleTemplate((title) => `${title} · rebalance-flow`),
    Head.title("Estimate"),
    HtmlHead.lang("en")
  ],
  view: (h, { route }) =>
    h.div.class("app-shell").children(
      h.nav.class("rail").attr("aria-label", "Primary").children(
        h.a.class("rail-brand").attr("href", estimateUrl).children(
          h.span.class("rail-brand-mark").attr("aria-hidden", "true").children("rf"),
          h.span.children("rebalance-flow")
        ),
        h.div.class("rail-links").children(
          [
            { label: "Estimate", url: estimateUrl, active: route._tag === "Estimate" },
            { label: "Candidates", url: candidatesUrl, active: route._tag === "Candidates" },
            { label: "Events", url: eventsUrl, active: route._tag === "Events" },
            { label: "System", url: systemUrl, active: route._tag === "System" }
          ].map((item) =>
            h.a
              .key(item.label)
              .class("rail-link", item.active && "rail-link-active")
              .attr("href", item.url)
              .attr("aria-current", item.active ? "page" : undefined)
              .children(item.label)
          )
        ),
        h.div.class("rail-foot").children(
          AsyncResult.match(h.queries.health, {
            onInitial: () => h.span.children("checking backend"),
            onFailure: () =>
              h.span.children(
                h.span.class("health-dot bg-negative").attr("aria-hidden", "true"),
                h.span.children("backend unreachable")
              ),
            onSuccess: ({ value }) =>
              value.status === "ok"
                ? h.span.children(
                    h.span.class("health-dot bg-accent").attr("aria-hidden", "true"),
                    h.span.children(`${value.instruments} instruments`)
                  )
                : h.span.children(
                    h.span.class("health-dot bg-warning").attr("aria-hidden", "true"),
                    h.span.children("degraded")
                  )
          })
        )
      ),
      h.main.class("content").children(
        AppRoute.match(route, {
          Estimate: (r) =>
            EstimatePage(h, { key: AppRoute.printPath(r), props: { route: r } }),
          Candidates: (r) => CandidatesPage(h, { key: AppRoute.printPath(r) }),
          Events: (r) => EventsPage(h, { key: AppRoute.printPath(r) }),
          System: (r) => SystemPage(h, { key: AppRoute.printPath(r) }),
          NotFound: () => h.h1.class("p-6").children("Page not found")
        })
      )
    )
}).pipe(Component.provide(HealthQ.layer))
