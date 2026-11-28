import { Query } from "@effect/ui"
import { Backend, BackendError } from "#api/Backend"
import { EstimateInput, EstimateResult } from "#domain/Types"

export class EstimateQ extends Query.Service<EstimateQ>()(
  "flow/EstimateQ",
  {
    args: EstimateInput.fields,
    success: EstimateResult,
    error: BackendError,
    staleTime: "5 minutes"
  }
) {
  static readonly layer = this.toLayer(Backend.useSync((backend) => backend.estimate))
}
