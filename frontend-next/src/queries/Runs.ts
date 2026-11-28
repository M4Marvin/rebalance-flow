import { Query } from "@effect/ui"
import { Backend, BackendError } from "#api/Backend"
import { Runs } from "#domain/Types"
import { RunsTag } from "./Tags.ts"

export class RunsQ extends Query.Service<RunsQ>()(
  "flow/RunsQ",
  { args: {}, success: Runs, error: BackendError, staleTime: "30 seconds", tags: [RunsTag] }
) {
  static readonly layer = this.toLayer(Backend.useSync((backend) => backend.runs))
}
