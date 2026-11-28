import { Query } from "@effect/ui"
import { Backend, BackendError } from "#api/Backend"
import { Benchmarks } from "#domain/Types"

export class BenchmarksQ extends Query.Service<BenchmarksQ>()(
  "flow/BenchmarksQ",
  { args: {}, success: Benchmarks, error: BackendError, staleTime: "10 minutes" }
) {
  static readonly layer = this.toLayer(Backend.useSync((backend) => backend.benchmarks))
}
