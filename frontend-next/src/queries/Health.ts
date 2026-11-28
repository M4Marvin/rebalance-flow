import { Query } from "@effect/ui"
import { Backend, BackendError } from "#api/Backend"
import { Health } from "#domain/Types"
import { HealthTag } from "./Tags.ts"

export class HealthQ extends Query.Service<HealthQ>()(
  "flow/HealthQ",
  { args: {}, success: Health, error: BackendError, staleTime: "30 seconds", tags: [HealthTag] }
) {
  static readonly layer = this.toLayer(Backend.useSync((backend) => backend.health))
}
