import { Component, Head, UiSchema } from "@effect/ui"
import { Html } from "@effect/ui/html"
import { AsyncResult } from "effect/reactivity"
import { Schema } from "effect"
import { fmtNum1, fmtNum2 } from "#components/fmt"
import { EventsQ } from "#queries/Events"

type Event = {
  readonly id: number
  readonly ticker: string
  readonly company_name: string
  readonly action: string
  readonly announce_date: string | null
  readonly effective_date: string
  readonly est_passive_days_adv: number | null
  readonly drift_series: ReadonlyArray<{
    readonly day_offset: number
    readonly cum_return_pct: number
    readonly vol_ratio: number
  }>
}

const Metric = Schema.Literals(["cum", "vol"])
type Metric = typeof Metric.Type

export const EventsPageMessage = UiSchema.TaggedEnum({
  SelectedEvent: { id: Schema.Number },
  ClickedMetric: { metric: Metric },
  HoveredDay: { index: Schema.Number } // -1 = pointer left the chart
})

// Chart geometry — one scale, no DOM reads, hit rects instead of measuring.
const W = 360
const H = 180
const PAD = { l: 38, r: 12, t: 16, b: 24 }
const IW = W - PAD.l - PAD.r
const IH = H - PAD.t - PAD.b
const N = 21

const xOf = (i: number) => PAD.l + (i / (N - 1)) * IW

const yOf = (v: number, min: number, max: number) => {
  if (max === min) return PAD.t + IH / 2
  return PAD.t + (1 - (v - min) / (max - min)) * IH
}

const pathOf = (values: ReadonlyArray<number>, min: number, max: number) =>
  values
    .map((v, i) => `${i === 0 ? "M" : "L"}${xOf(i).toFixed(1)},${yOf(v, min, max).toFixed(1)}`)
    .join(" ")

const chartView = (
  h: Html.H<typeof EventsPageMessage.Type>,
  event: Event,
  metric: Metric,
  hovered: number
) => {
  const values = event.drift_series.map((p) => (metric === "cum" ? p.cum_return_pct : p.vol_ratio))
  const min = Math.min(...values)
  const max = Math.max(...values)
  const zeroY = min <= 0 && max >= 0 ? yOf(0, min, max) : null
  const hoveredValue = hovered >= 0 ? values[hovered] : null
  const label =
    metric === "cum"
      ? `Cumulative return by trading day offset for ${event.ticker}`
      : `Volume ratio by trading day offset for ${event.ticker}`
  const fmt = (v: number) => (metric === "cum" ? `${fmtNum2(v)}%` : `${fmtNum2(v)}×`)

  return h.svg.class("drift-chart").attrs({
    viewBox: `0 0 ${W} ${H}`,
    role: "img",
    "aria-label": label
  }).children(
    zeroY !== null && h.g.children(
      h.line.class("chart-zero").attrs({
        x1: String(PAD.l),
        x2: String(W - PAD.r),
        y1: String(zeroY),
        y2: String(zeroY)
      })
    ),
    h.line.class("chart-day0").attrs({
      x1: String(xOf(10)),
      x2: String(xOf(10)),
      y1: String(PAD.t),
      y2: String(H - PAD.b)
    }),
    h.path.class(metric === "cum" ? "chart-line" : "chart-line chart-line-alt").attrs({
      d: pathOf(values, min, max)
    }),
    [-10, 0, 10].map((d) =>
      h.svgText.key(`t${d}`).class("chart-tick").attrs({
        x: String(xOf(d + 10)),
        y: String(H - 8),
        "text-anchor": "middle"
      }).children(d === 0 ? "eff." : `${d > 0 ? "+" : ""}${d}d`)
    ),
    hovered >= 0 && hoveredValue !== null && h.g.children(
      h.circle.class("chart-dot").attrs({
        cx: String(xOf(hovered)),
        cy: String(yOf(hoveredValue, min, max)),
        r: "3"
      }),
      h.svgText.class("chart-readout").attrs({
        x: String(Math.min(Math.max(xOf(hovered), PAD.l + 24), W - PAD.r - 24)),
        y: String(PAD.t - 4),
        "text-anchor": "middle"
      }).children(`${event.drift_series[hovered].day_offset > 0 ? "+" : ""}${event.drift_series[hovered].day_offset}d · ${fmt(hoveredValue)}`)
    ),
    event.drift_series.map((_, i) =>
      h.rect.key(`hit${i}`).class("chart-hit").attrs({
        x: String(PAD.l + (i - 0.5) * (IW / (N - 1))),
        y: String(PAD.t),
        width: String(IW / (N - 1)),
        height: String(IH)
      }).on("mouseenter", EventsPageMessage.HoveredDay({ index: i }))
    )
  ).on("mouseleave", EventsPageMessage.HoveredDay({ index: -1 }))
}

const fmtIso = (iso: string) => iso // compare-safe mono; formatted variant only where noted

export const EventsPageNoDeps = Html.component({
  name: "EventsPage",
  model: Schema.Struct({
    selectedId: Schema.optional(Schema.Number),
    metric: Metric,
    hovered: Schema.Number
  }),
  message: EventsPageMessage,
  queries: {
    events: {
      query: EventsQ,
      args: () => ({})
    }
  }
}).make({
  init: () => ({ metric: "cum", hovered: -1 }),
  update: ($, message) =>
    EventsPageMessage.match(message, {
      SelectedEvent: ({ id }) => $.evolve({ selectedId: id, hovered: -1 }),
      ClickedMetric: ({ metric }) => $.evolve({ metric }),
      HoveredDay: ({ index }) => $.evolve({ hovered: index })
    }),
  head: () => [Head.title("Events")],
  view: (h, model) =>
    h.section.class("page").children(
      h.div.class("page-head").children(
        h.h1.class("text-control font-medium").children("Past additions"),
        h.p.class("muted text-control").children(
          "Real past additions to the S&P 500, with price and volume from 10 trading days before to 10 after the effective date. Announcement dates are not public, so they show as —."
        )
      ),
      AsyncResult.matchWithError(h.queries.events, {
        onInitial: () => h.p.class("muted text-control").children("Loading events…"),
        onError: (error) =>
          h.div.class("error-pane").children(
            h.p.class("error-title").children("Couldn't load events"),
            h.p.class("text-code error-reason").children(error.reason)
          ),
        onDefect: () => h.p.class("muted text-control").children("Unexpected failure…"),
        onSuccess: ({ value }) => {
          const events = [...value.events].sort((a, b) =>
            b.effective_date.localeCompare(a.effective_date)
          )
          if (events.length === 0) {
            return h.p.class("muted text-control").children("No events recorded yet.")
          }
          const selected =
            events.find((e) => e.id === model.selectedId) ?? events[0]
          return h.div.class("events-grid").children(
            h.nav.class("pane event-list").attr("aria-label", "Events").children(
              events.map((e) =>
                h.button
                  .key(String(e.id))
                  .class("event-row", e.id === selected.id && "glass-chosen")
                  .attr("type", "button")
                  .attr("aria-pressed", String(e.id === selected.id))
                  .on("click", EventsPageMessage.SelectedEvent({ id: e.id }))
                  .children(
                    h.span.class("event-head").children(
                      h.span.class("ticker").children(e.ticker),
                      h.span.class("badge").children(e.action)
                    ),
                    h.span.class("event-company").children(e.company_name),
                    h.span.class("event-date").children(fmtIso(e.effective_date))
                  )
              )
            ),
            h.div.class("pane event-detail").children(
              h.div.class("event-head-row").children(
                h.span.class("ticker ticker-lg").children(selected.ticker),
                h.span.class("badge").children(selected.action),
                h.span.class("muted text-control event-company-full").children(
                  selected.company_name
                )
              ),
              h.dl.class("event-facts").children(
                h.div.children(
                  h.dt.children("Effective"),
                  h.dd.children(fmtIso(selected.effective_date))
                ),
                h.div.children(
                  h.dt.children("Announced"),
                  h.dd.attrs({
                    title: "Announcement dates are not public, so this always shows as —."
                  }).children("—")
                ),
                h.div.children(
                  h.dt.children("Passive flow"),
                  h.dd.attrs({
                    title: "Passive flow is money that index funds send to a stock. It is estimated, not published, so this always shows as —."
                  }).children("—")
                )
              ),
              h.div.class("chart-head").children(
                h.div.class("segmented").attr("role", "group").attr(
                  "aria-label",
                  "Chart metric"
                ).children(
                  h.button
                    .class("segment", model.metric === "cum" && "segment-active")
                    .attr("type", "button")
                    .attr("aria-pressed", String(model.metric === "cum"))
                    .on("click", EventsPageMessage.ClickedMetric({ metric: "cum" }))
                    .children("Cumulative return"),
                  h.button
                    .class("segment", model.metric === "vol" && "segment-active")
                    .attr("type", "button")
                    .attr("aria-pressed", String(model.metric === "vol"))
                    .on("click", EventsPageMessage.ClickedMetric({ metric: "vol" }))
                    .children("Volume ratio")
                )
              ),
              chartView(h, selected, model.metric, model.hovered),
              h.div.class("chart-legend").children(
                h.span.children(
                  h.span.class("legend-swatch").attr("aria-hidden", "true"),
                  h.span.children(
                    model.metric === "cum" ? "Return since day −10" : "Volume vs. 30-day average"
                  )
                ),
                h.span.children(
                  h.span.class("legend-swatch legend-dashed").attr("aria-hidden", "true"),
                  h.span.children("Effective date")
                ),
                h.span.children(
                  h.span.class("legend-swatch legend-dot").attr("aria-hidden", "true"),
                  h.span.children("Hovered day")
                )
              ),
              h.p.class("assumes").children(
                "The axis runs from 10 trading days before to 10 trading days after the effective date. Weekends and holidays do not stretch the axis."
                  + (selected.est_passive_days_adv === null
                    ? " Passive flow is estimated, not published, so it stays empty."
                    : ` Estimated passive flow: ${fmtNum1(selected.est_passive_days_adv)} days of volume.`)
              )
            )
          )
        }
      })
    )
})

export const EventsPage = EventsPageNoDeps.pipe(Component.provide(EventsQ.layer))
