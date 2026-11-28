import { Component, Head, UiSchema } from "@effect/ui"
import { Html } from "@effect/ui/html"
import { AsyncResult } from "effect/reactivity"
import { Schema } from "effect"
import { fmtNum2, fmtNum4, fmtUsd } from "#components/fmt"
import { CandidatesQ } from "#queries/Candidates"

const SortKey = Schema.Literals(["ticker", "weight", "demand", "days"])
type SortKey = typeof SortKey.Type

type Candidate = {
  readonly ticker: string
  readonly assumed_free_float_pct: number
  readonly implied_weight_pct: number
  readonly passive_dollar_demand_usd: number
  readonly days_of_adv: number
}

const sortCandidates = (
  candidates: ReadonlyArray<Candidate>,
  key: SortKey,
  dir: "asc" | "desc"
) => {
  const value = (c: Candidate): string | number =>
    key === "ticker" ? c.ticker
    : key === "weight" ? c.implied_weight_pct
    : key === "demand" ? c.passive_dollar_demand_usd
    : c.days_of_adv
  const sorted = [...candidates].sort((a, b) => {
    const av = value(a)
    const bv = value(b)
    if (typeof av === "number" && typeof bv === "number") return av - bv
    return String(av).localeCompare(String(bv))
  })
  return dir === "asc" ? sorted : sorted.reverse()
}

const COLUMNS: Array<{
  key: SortKey
  label: string
  format?: (c: Candidate) => string
}> = [
  { key: "ticker", label: "Ticker" },
  { key: "weight", label: "Implied weight", format: (c) => `${fmtNum4(c.implied_weight_pct)}%` },
  { key: "demand", label: "Passive demand", format: (c) => fmtUsd(c.passive_dollar_demand_usd) },
  { key: "days", label: "Days of ADV", format: (c) => fmtNum2(c.days_of_adv) }
]

export const CandidatesPageMessage = UiSchema.TaggedEnum({
  ClickedSort: { key: SortKey }
})

export const CandidatesPageNoDeps = Html.component({
  name: "CandidatesPage",
  model: Schema.Struct({
    sortKey: SortKey,
    sortDir: Schema.Literals(["asc", "desc"])
  }),
  message: CandidatesPageMessage,
  queries: {
    candidates: {
      query: CandidatesQ,
      args: () => ({})
    }
  }
}).make({
  init: () => ({ sortKey: "days", sortDir: "desc" }),
  update: ($, message) =>
    CandidatesPageMessage.match(message, {
      ClickedSort: ({ key }) =>
        $.model.sortKey === key
          ? $.evolve({ sortDir: $.model.sortDir === "asc" ? "desc" : "asc" })
          : $.evolve({ sortKey: key, sortDir: key === "ticker" ? "asc" : "desc" })
    }),
  head: () => [Head.title("Candidates")],
  view: (h, model) =>
    h.section.class("page").children(
      h.div.class("page-head").children(
        h.h1.class("text-control font-medium").children("Candidates"),
        h.p.class("muted text-control").children(
          "Non-members clearing the $20.5B cap and $50M dollar-ADV band — free float is unknown from public sources, so screening assumes 50%."
        )
      ),
      AsyncResult.matchWithError(h.queries.candidates, {
        onInitial: () => h.p.class("muted text-control").children("Loading candidates…"),
        onError: (error) =>
          h.div.class("error-pane").children(
            h.p.class("error-title").children("Couldn't load candidates"),
            h.p.class("text-code error-reason").children(error.reason)
          ),
        onDefect: () => h.p.class("muted text-control").children("Unexpected failure…"),
        onSuccess: ({ value }) => {
          const rows = sortCandidates(value.candidates, model.sortKey, model.sortDir)
          return h.div.class("pane table-pane").children(
            value.candidates.length === 0
              ? h.p.class("muted text-control").children(
                  "No non-members clear the band today."
                )
              : h.table.class("data-table").children(
                  h.thead.children(
                    h.tr.children(
                      COLUMNS.map((col) =>
                        h.th.key(col.key).attrs({
                          scope: "col",
                          "aria-sort":
                            model.sortKey === col.key
                              ? model.sortDir === "asc" ? "ascending" : "descending"
                              : undefined
                        }).children(
                          h.button.class("th-sort").attr("type", "button")
                            .on("click", CandidatesPageMessage.ClickedSort({ key: col.key }))
                            .children(
                              h.span.children(col.label),
                              h.span
                                .class("th-arrow", model.sortKey === col.key && "is-active")
                                .attr("aria-hidden", "true")
                                .children(
                                  model.sortKey === col.key && model.sortDir === "asc" ? "↑" : "↓"
                                )
                            )
                        )
                      )
                    )
                  ),
                  h.tbody.children(
                    rows.map((c) =>
                      h.tr.key(c.ticker).children(
                        h.td.children(h.span.class("ticker").children(c.ticker)),
                        COLUMNS.slice(1).map((col) =>
                          h.td.key(col.key).class("numeric").children(
                            col.format ? col.format(c) : ""
                          )
                        )
                      )
                    )
                  )
                )
          )
        }
      })
    )
})

export const CandidatesPage = CandidatesPageNoDeps.pipe(
  Component.provide(CandidatesQ.layer)
)
