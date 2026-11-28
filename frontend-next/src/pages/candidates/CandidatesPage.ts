import { Head } from "@effect/ui"
import { Html } from "@effect/ui/html"
import { Schema } from "effect"

export const CandidatesPage = Html.component({
  name: "CandidatesPage",
  model: Schema.Null,
  message: Schema.Never
}).make({
  init: () => null,
  update: ($) => $.model,
  head: () => [Head.title("Candidates")],
  view: (h) =>
    h.section.class("page").children(
      h.h1.class("text-control font-medium").children("Candidates"),
      h.p.class("muted text-control").children(
        "Screenable non-members — wired to GET /api/candidates in phase 3."
      )
    )
})
