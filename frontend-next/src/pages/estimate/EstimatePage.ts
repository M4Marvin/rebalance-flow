import { Head } from "@effect/ui"
import { Html } from "@effect/ui/html"
import { Schema } from "effect"

export const EstimatePage = Html.component({
  name: "EstimatePage",
  model: Schema.Null,
  message: Schema.Never
}).make({
  init: () => null,
  update: ($) => $.model,
  head: () => [Head.title("Estimate")],
  view: (h) =>
    h.section.class("page").children(
      h.h1.class("text-control font-medium").children("Estimate"),
      h.p.class("muted text-control").children(
        "Passive-flow estimator — wired to POST /api/flows/estimate in phase 2."
      )
    )
})
