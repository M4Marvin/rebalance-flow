import { Head } from "@effect/ui"
import { Html } from "@effect/ui/html"
import { Schema } from "effect"

export const EventsPage = Html.component({
  name: "EventsPage",
  model: Schema.Null,
  message: Schema.Never
}).make({
  init: () => null,
  update: ($) => $.model,
  head: () => [Head.title("Events")],
  view: (h) =>
    h.section.class("page").children(
      h.h1.class("text-control font-medium").children("Events"),
      h.p.class("muted text-control").children(
        "Historical inclusions — wired to GET /api/events/historical in phase 3."
      )
    )
})
