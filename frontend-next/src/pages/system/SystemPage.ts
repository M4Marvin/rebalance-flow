import { Command, Component, Head, UiSchema } from "@effect/ui"
import { Html } from "@effect/ui/html"
import { AsyncResult } from "effect/reactivity"
import { Effect, Schema } from "effect"
import { Backend } from "#api/Backend"
import { fmtInt, fmtNum1, fmtTime } from "#components/fmt"
import { IngestResult, Run } from "#domain/Types"
import { BenchmarksQ } from "#queries/Benchmarks"
import { HealthQ } from "#queries/Health"
import { RunsQ } from "#queries/Runs"
import { HealthTag, RunsTag } from "#queries/Tags"

export const SystemPageMessage = UiSchema.TaggedEnum({
  ClickedRunIngest: {},
  SucceededIngest: { result: IngestResult },
  FailedIngest: { reason: Schema.String }
})

/** One ingest pass; invalidates the runs list and the health dot on completion. */
export class RunIngest extends Command.Service<RunIngest>()(
  "system/RunIngest",
  {
    args: {},
    success: SystemPageMessage,
    mode: "queue",
    invalidates: () => [RunsTag, HealthTag]
  }
) {
  static readonly layer = this.toLayer(
    Effect.gen(function*() {
      const backend = yield* Backend
      return () =>
        backend.ingest().pipe(
          Effect.match({
            onSuccess: (result) => SystemPageMessage.SucceededIngest({ result }),
            onFailure: (error) => SystemPageMessage.FailedIngest({ reason: error.reason })
          })
        )
    })
  )
}

const COUNTER_COLUMNS: Array<{ key: keyof Run; label: string; format: (n: number) => string }> = [
  { key: "instruments_upserted", label: "Instruments", format: fmtInt },
  { key: "bars_upserted", label: "Bars", format: fmtInt },
  { key: "events_upserted", label: "Events", format: fmtInt },
  { key: "duration_ms", label: "Duration", format: (n) => `${fmtNum1(n)}ms` }
]

export const SystemPageNoDeps = Html.component({
  name: "SystemPage",
  model: Schema.Struct({
    ingesting: Schema.Boolean,
    lastRun: Schema.NullOr(IngestResult),
    lastError: Schema.NullOr(Schema.String)
  }),
  message: SystemPageMessage,
  queries: {
    health: { query: HealthQ, args: () => ({}) },
    runs: { query: RunsQ, args: () => ({}) },
    benchmarks: { query: BenchmarksQ, args: () => ({}) }
  }
}).make({
  init: () => ({ ingesting: false, lastRun: null, lastError: null }),
  update: ($, message) =>
    SystemPageMessage.match(message, {
      ClickedRunIngest: () =>
        $.model.ingesting
          ? $.model
          : $.evolve({ ingesting: true }).run(RunIngest.make()),
      SucceededIngest: ({ result }) =>
        $.evolve({ ingesting: false, lastRun: result, lastError: null }),
      FailedIngest: ({ reason }) =>
        $.evolve({ ingesting: false, lastError: reason })
    }),
  head: () => [Head.title("System")],
  view: (h, model) => {
    const healthView = AsyncResult.matchWithError(h.queries.health, {
      onInitial: () => h.p.class("muted text-control").children("Checking health…"),
      onError: () =>
        h.div.class("health-line").children(
          h.span.class("health-dot bg-negative").attr("aria-hidden", "true"),
          h.span.class("text-control").children("Backend unreachable")
        ),
      onDefect: () => h.p.class("muted text-control").children("Unexpected failure…"),
      onSuccess: ({ value }) =>
        h.div.class("health-line").children(
          h.span
            .class("health-dot", value.status === "ok" ? "bg-accent" : "bg-warning")
            .attr("aria-hidden", "true"),
          h.span.class("text-control font-medium").children(
            value.status === "ok" ? "Healthy" : "Degraded"
          ),
          h.span.class("muted text-control").children(
            `db ${value.db} · ${value.instruments === null ? "—" : fmtInt(value.instruments)} instruments`
          ),
          h.span.class("text-code text-faint mono-truncate").children(
            value.last_run_id === null ? "no runs yet" : `last run ${value.last_run_id.slice(0, 8)}`
          )
        )
    })

    const ingestView = h.div.class("ingest-line").children(
      h.button
        .class("btn btn-primary", model.ingesting && "is-running")
        .attr("type", "button")
        .disabled(model.ingesting)
        .on("click", SystemPageMessage.ClickedRunIngest())
        .children(model.ingesting ? "Running ingest…" : "Run ingest")
    )

    return h.section.class("page").children(
      h.div.class("page-head").children(
        h.h1.class("text-control font-medium").children("System"),
        h.p.class("muted text-control").children(
          "Backend health, the ingest pipeline, and real query timings."
        )
      ),
      h.div.class("system-grid").children(
        h.div.class("pane").children(healthView),
        h.div.class("pane ingest-pane").children(
          ingestView,
          model.lastError !== null && h.div.class("error-pane").children(
            h.p.class("error-title").children("Ingest failed"),
            h.p.class("text-code error-reason").children(model.lastError)
          ),
          model.lastRun !== null && h.div.class("ingest-result").children(
            h.p.class("text-control").children(
              `Run ${model.lastRun.run_id.slice(0, 8)} finished — status ${model.lastRun.status}`
            ),
            h.div.class("counter-row").children(
              [
                ["Instruments", model.lastRun.instruments_upserted],
                ["Bars", model.lastRun.bars_upserted],
                ["Events", model.lastRun.events_upserted],
                ["QC passed", model.lastRun.qc_passed],
                ["QC flagged", model.lastRun.qc_flagged]
              ].map(([label, n]) =>
                h.span.key(String(label)).class("counter").children(
                  h.span.class("metric-label").children(String(label)),
                  h.span.class("metric-value").children(fmtInt(n as number))
                )
              )
            )
          )
        )
      ),
      h.div.class("pane table-pane").children(
        h.span.class("ladder-title").children("Ingest runs (latest 15)"),
        AsyncResult.matchWithError(h.queries.runs, {
          onInitial: () => h.p.class("muted text-control").children("Loading runs…"),
          onError: (error) =>
            h.div.class("error-pane").children(
              h.p.class("error-title").children("Couldn't load runs"),
              h.p.class("text-code error-reason").children(error.reason)
            ),
          onDefect: () => h.p.class("muted text-control").children("Unexpected failure…"),
          onSuccess: ({ value }) =>
            value.runs.length === 0
              ? h.p.class("muted text-control").children("No runs recorded yet.")
              : h.table.class("data-table").children(
                  h.thead.children(
                    h.tr.children(
                      ["Started", "Source", ...COUNTER_COLUMNS.map((c) => c.label), "Rows", "Status"].map(
                        (label) => h.th.key(label).attr("scope", "col").children(label)
                      )
                    )
                  ),
                  h.tbody.children(
                    value.runs.map((run) =>
                      h.tr.key(run.run_id).children(
                        h.td.class("numeric").children(fmtTime(new Date(run.started_at))),
                        h.td.children(h.span.class("mono-truncate").children(run.source)),
                        COUNTER_COLUMNS.map((c) =>
                          h.td.key(c.key).class("numeric").children(c.format(run[c.key] as number))
                        ),
                        h.td.class("numeric").children(fmtInt(run.rows_upserted)),
                        h.td.children(
                          h.span.class("badge", run.status === "warn" && "badge-warn").children(
                            run.status
                          )
                        )
                      )
                    )
                  )
                )
        })
      ),
      h.div.class("pane table-pane").children(
        h.span.class("ladder-title").children("Query benchmarks (EXPLAIN ANALYZE)"),
        AsyncResult.matchWithError(h.queries.benchmarks, {
          onInitial: () => h.p.class("muted text-control").children("Measuring…"),
          onError: (error) =>
            h.div.class("error-pane").children(
              h.p.class("error-title").children("Couldn't measure benchmarks"),
              h.p.class("text-code error-reason").children(error.reason)
            ),
          onDefect: () => h.p.class("muted text-control").children("Unexpected failure…"),
          onSuccess: ({ value }) =>
            h.table.class("data-table").children(
              h.thead.children(
                h.tr.children(
                  ["Query", "Execution", "Planning", "Rows", "Scan"].map((label) =>
                    h.th.key(label).attr("scope", "col").children(label)
                  )
                )
              ),
              h.tbody.children(
                value.benchmarks.map((b) =>
                  h.tr.key(b.query).children(
                    h.td.children(h.span.class("mono-truncate").children(b.query)),
                    h.td.class("numeric").children(`${fmtNum1(b.execution_time_ms)}ms`),
                    h.td.class("numeric").children(`${fmtNum1(b.planning_time_ms)}ms`),
                    h.td.class("numeric").children(fmtInt(b.rows_returned)),
                    h.td.children(
                      h.span.class("text-code text-muted-foreground mono-truncate").children(
                        `${b.scan} · ${b.index_used}`
                      )
                    )
                  )
                )
              )
            )
        })
      )
    )
  }
})

export const SystemPage = SystemPageNoDeps.pipe(
  Component.provide(RunIngest.layer),
  Component.provide(BenchmarksQ.layer),
  Component.provide(RunsQ.layer),
  // HealthQ.layer is provided at the root; the shared cache serves this read.
  Component.provide(HealthQ.layer)
)
