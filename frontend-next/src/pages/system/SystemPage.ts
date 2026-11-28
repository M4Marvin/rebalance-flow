import { Head } from "@effect/ui"
import { Html } from "@effect/ui/html"
import { Schema } from "effect"

export const SystemPage = Html.component({
  name: "SystemPage",
  model: Schema.Null,
  message: Schema.Never
}).make({
  init: () => null,
  update: ($) => $.model,
  head: () => [Head.title("System")],
  view: (h) =>
    h.section.class("page").children(
      h.h1.class("text-control font-medium").children("System"),
      h.p.class("muted text-control").children(
        "Health, ingest, runs, benchmarks — wired in phase 4."
      )
    )
})
