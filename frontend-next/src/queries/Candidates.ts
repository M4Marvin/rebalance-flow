import { Query } from "@effect/ui"
import { Backend, BackendError } from "#api/Backend"
import { Candidates } from "#domain/Types"

export class CandidatesQ extends Query.Service<CandidatesQ>()(
  "flow/CandidatesQ",
  { args: {}, success: Candidates, error: BackendError, staleTime: "5 minutes" }
) {
  static readonly layer = this.toLayer(Backend.useSync((backend) => backend.candidates))
}
