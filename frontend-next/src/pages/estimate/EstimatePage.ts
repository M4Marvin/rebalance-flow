import { Command, Component, Head, Router, UiSchema } from "@effect/ui"
import { Html } from "@effect/ui/html"
import { AsyncResult } from "effect/reactivity"
import { Schema } from "effect"
import { fmtInt, fmtNum1, fmtNum2, fmtNum4, fmtUsd } from "#components/fmt"
import { EstimateQ } from "#queries/Estimate"
import { AppRoute } from "../../routes.ts"

// A one-case subset of the union types the page's props, so it can pass its
// route to `patchSearch`.
const EstimateRoute = AppRoute.subset(["Estimate"])

type FieldKey = "price" | "cap" | "float" | "adv" | "aum" | "indexmcap" | "override"
const FieldKey = Schema.Literals([
  "price",
  "cap",
  "float",
  "adv",
  "aum",
  "indexmcap",
  "override"
])

/** Stated defaults — rendered in the form and the assumptions line, never hidden. */
const DEFAULTS: Record<FieldKey, number | undefined> = {
  price: 250,
  cap: 100,
  float: 12,
  adv: 5_000_000,
  aum: 7000,
  indexmcap: 48_000,
  override: undefined
}

const FIELDS = [
  { key: "price" as const, label: "Price", unit: "USD" },
  { key: "cap" as const, label: "Total market cap", unit: "$B" },
  { key: "float" as const, label: "Free float", unit: "%" },
  { key: "adv" as const, label: "30-day ADV", unit: "shares" }
]

const ASSUMPTION_FIELDS = [
  { key: "aum" as const, label: "Tracking AUM", unit: "$B" },
  { key: "indexmcap" as const, label: "Index float cap", unit: "$B" },
  { key: "override" as const, label: "Override weight", unit: "%" }
]

/**
 * Draft strings for in-progress typing ("1." is not a number yet). The URL is
 * still the only copy of every committed value. An empty draft string means
 * no draft. Known edge: drafts can go stale after Back/Forward mid-edit.
 */
const Draft = Schema.Struct({
  price: Schema.optional(Schema.String),
  cap: Schema.optional(Schema.String),
  float: Schema.optional(Schema.String),
  adv: Schema.optional(Schema.String),
  aum: Schema.optional(Schema.String),
  indexmcap: Schema.optional(Schema.String),
  override: Schema.optional(Schema.String)
})
type Draft = typeof Draft.Type

export const EstimatePageMessage = UiSchema.TaggedEnum({
  TypedField: { field: FieldKey, text: Schema.String },
  CommittedField: { field: FieldKey, text: Schema.String }
})

const draftPatch = (field: FieldKey, text: string): Partial<Draft> => {
  switch (field) {
    case "price":
      return { price: text }
    case "cap":
      return { cap: text }
    case "float":
      return { float: text }
    case "adv":
      return { adv: text }
    case "aum":
      return { aum: text }
    case "indexmcap":
      return { indexmcap: text }
    case "override":
      return { override: text }
  }
}

const searchPatch = (field: FieldKey, value: number | undefined) => {
  switch (field) {
    case "price":
      return { price: value }
    case "cap":
      return { cap: value }
    case "float":
      return { float: value }
    case "adv":
      return { adv: value }
    case "aum":
      return { aum: value }
    case "indexmcap":
      return { indexmcap: value }
    case "override":
      return { override: value }
  }
}

/** "" removes the param (falls back to the stated default); invalid text stays a draft. */
const parseField = (text: string): number | undefined | null => {
  const trimmed = text.trim()
  if (trimmed === "") return undefined
  const n = Number(trimmed)
  return Number.isFinite(n) ? n : null
}

export const EstimatePageNoDeps = Html.component({
  name: "EstimatePage",
  props: Schema.Struct({ route: EstimateRoute }),
  model: Draft,
  message: EstimatePageMessage,
  queries: {
    estimate: {
      query: EstimateQ,
      debounce: "300 millis",
      args: ({ props }) => {
        const s = props.route.search
        return {
          price_usd: s.price ?? DEFAULTS.price!,
          total_market_cap_bn: s.cap ?? DEFAULTS.cap!,
          free_float_pct: s.float ?? DEFAULTS.float!,
          tracking_aum_bn: s.aum ?? DEFAULTS.aum!,
          index_total_float_mcap_bn: s.indexmcap ?? DEFAULTS.indexmcap!,
          adv_30d_shares: s.adv ?? DEFAULTS.adv!,
          override_weight_pct: s.override ?? null
        }
      }
    }
  }
}).make({
  init: () => ({}),
  update: ($, message) =>
    EstimatePageMessage.match(message, {
      TypedField: ({ field, text }) => draftPatch(field, text),
      CommittedField: ({ field, text }) => {
        const value = parseField(text)
        if (value === null) return draftPatch(field, text)
        return $.evolve(draftPatch(field, "")).run(
          Router.patchSearch(AppRoute, $.props.route, searchPatch(field, value)).pipe(
            Command.asNoop
          )
        )
      }
    }),
  head: () => [Head.title("Estimate")],
  view: (h, model) => {
    const route = h.props.route
    const search = route.search

    const shownValue = (key: FieldKey): string => {
      const draft = model[key]
      if (draft !== undefined && draft !== "") return draft
      const param = search[key]
      if (param !== undefined) return String(param)
      return key === "override" ? "" : String(DEFAULTS[key])
    }

    const fieldView = (meta: { key: FieldKey; label: string; unit: string }) =>
      h.div.class("field").children(
        h.label.class("field-label").attr("for", `field-${meta.key}`).children(
          h.span.children(meta.label),
          h.span.class("field-unit").children(meta.unit)
        ),
        h.input.class("input").attrs({
          id: `field-${meta.key}`,
          type: "text",
          inputmode: "decimal",
          name: meta.key,
          autocomplete: "off",
          spellcheck: "false"
        }).value(shownValue(meta.key))
          .on(
            "input",
            ({ value }) => EstimatePageMessage.TypedField({ field: meta.key, text: value })
          )
          .on(
            "change",
            ({ value }) =>
              EstimatePageMessage.CommittedField({ field: meta.key, text: value })
          )
      )

    const metric = (label: string, text: string, primary = false) =>
      h.div.class("metric", primary && "metric-primary").children(
        h.span.class("metric-label").children(label),
        h.span.class("metric-value").children(text)
      )

    const resultsView = AsyncResult.matchWithError(h.queries.estimate, {
      onInitial: () => h.p.class("muted text-control").children("Computing…"),
      onError: (error) =>
        h.div.class("error-pane").children(
          h.p.class("error-title").children("Couldn't compute the estimate"),
          h.p.class("text-code error-reason").children(error.reason),
          h.p.class("muted text-control").children(
            "Every value must be positive, and free float at most 100%."
          )
        ),
      onDefect: () => h.p.class("muted text-control").children("Unexpected failure…"),
      onSuccess: ({ value, waiting }) => {
        const e = value.estimate
        const maxAdv = Math.max(...value.sensitivity.map((s) => s.days_of_adv))
        const override = search.override ?? null
        const price = search.price ?? DEFAULTS.price!
        const adv = search.adv ?? DEFAULTS.adv!
        // One day of trading, in dollars — the unit the demand is measured in.
        const dayDollars = price * adv
        const fullDays = Math.floor(e.days_of_adv)
        const partial = e.days_of_adv - fullDays
        const MAX_CHUNKS = 30
        const sliceSpan = e.implied_weight_pct < 1 ? 1 : Math.ceil(e.implied_weight_pct)
        const chunks: Array<{ widthPct: number; partial: boolean }> = []
        if (fullDays <= MAX_CHUNKS) {
          for (let i = 0; i < fullDays; i++) chunks.push({ widthPct: 100, partial: false })
          if (partial > 0.005) chunks.push({ widthPct: Math.max(6, partial * 100), partial: true })
        } else {
          chunks.push({ widthPct: 100, partial: false })
          chunks.push({ widthPct: 60, partial: false })
        }
        return h.div.class("results-inner").attr("aria-busy", String(waiting)).children(
          h.div.class("metric-row", waiting && "is-waiting").children(
            metric("Days of ADV", fmtNum2(e.days_of_adv), true),
            metric("Passive demand", fmtUsd(e.passive_dollar_demand_usd)),
            metric("Implied weight", `${fmtNum4(e.implied_weight_pct)}%`),
            metric("Of free float", `${fmtNum1(e.pct_of_free_float)}%`),
            metric("Shares to buy", fmtInt(e.passive_shares_to_buy))
          ),
          h.div.class("story").children(
            h.p.class("story-line").children(
              "If this stock joined the S&P 500 today, index funds would have to buy about "
                + fmtUsd(e.passive_dollar_demand_usd)
                + " of it — roughly "
                + fmtNum2(e.days_of_adv)
                + " days of normal trading — to match the index."
            ),
            h.div.class("story-block").children(
              h.span.class("story-caption").children(
                "Forced demand, in day-sized chunks — each block is one day of average trading volume ("
                  + fmtUsd(dayDollars) + ")"
              ),
              fullDays > MAX_CHUNKS
                ? h.p.class("story-scale-note").children(
                    `Too large to draw: ${fmtNum2(e.days_of_adv)} days of ADV shown at 1/10 scale.`
                  )
                : h.div.class("day-chunks").attr("role", "img").attr(
                    "aria-label",
                    `${fmtNum2(e.days_of_adv)} days of average trading volume`
                  ).children(
                    chunks.map((c, i) =>
                      h.span
                        .key(String(i))
                        .class("chunk", c.partial && "chunk-partial")
                        .attr("style", `width:${Math.max(4, Math.round((22 * c.widthPct) / 100))}px`)
                    )
                  )
            ),
            h.div.class("story-block").children(
              h.span.class("story-caption").children(
                `This stock's share of the whole index: ${fmtNum4(e.implied_weight_pct)}%`
                  + ` — the bar spans ${fmtNum1(sliceSpan)}%`
              ),
              h.div.class("index-slice").attr("role", "img").attr(
                "aria-label",
                `${fmtNum4(e.implied_weight_pct)} percent of the index`
              ).children(
                h.span
                  .class("index-slice-mark")
                  .attr("style", `width:${Math.min(100, (e.implied_weight_pct / sliceSpan) * 100)}%`)
              )
            )
          ),
          h.span.class("ladder-title").children("Days of ADV by free float"),
          h.div.class("ladder").children(
            value.sensitivity.map((s) =>
              h.div.class("ladder-row").key(String(s.free_float_pct)).children(
                h.span.class("ladder-label").children(`${fmtNum2(s.free_float_pct)}%`),
                h.div.class("ladder-track").children(
                  h.div.class("ladder-bar").attr(
                    "style",
                    `width:${fmtNum1((s.days_of_adv / maxAdv) * 100)}%`
                  )
                ),
                h.span.class("ladder-value").children(fmtNum2(s.days_of_adv))
              )
            )
          ),
          h.p.class("assumes").children(
            `Assumes tracking AUM $${fmtInt(search.aum ?? DEFAULTS.aum!)}B · `
              + `index float cap $${fmtInt(search.indexmcap ?? DEFAULTS.indexmcap!)}B · `
              + `free float ${fmtNum1(search.float ?? DEFAULTS.float!)}% from input`
              + (override === null ? "" : ` · weight override ${fmtNum2(override)}%`)
          )
        )
      }
    })

    return h.section.class("page").children(
      h.div.class("page-head").children(
        h.h1.class("text-control font-medium").children("Estimate"),
        h.p.class("muted text-control").children(
          "Passive demand one full index inclusion creates for one stock"
        )
      ),
      h.div.class("estimate-grid").children(
        h.form.class("pane form-pane").children(
          FIELDS.map(fieldView),
          h.details.class("assumptions").children(
            h.summary.class("assumptions-summary").children("Assumptions"),
            h.div.class("assumptions-fields").children(ASSUMPTION_FIELDS.map(fieldView))
          ),
          h.p.class("form-hint").children(
            "State lives in the URL — copy the address to share this estimate."
          )
        ),
        h.div.class("pane results-pane").children(resultsView)
      )
    )
  }
})

// PatchSearch comes from the Router Layer in the entry module; only the query
// is provided here.
export const EstimatePage = EstimatePageNoDeps.pipe(Component.provide(EstimateQ.layer))
