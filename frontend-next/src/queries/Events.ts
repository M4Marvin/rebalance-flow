import { Query } from "@effect/ui"
import { Backend, BackendError } from "#api/Backend"
import { Events } from "#domain/Types"

export class EventsQ extends Query.Service<EventsQ>()(
  "flow/EventsQ",
  { args: {}, success: Events, error: BackendError, staleTime: "10 minutes" }
) {
  static readonly layer = this.toLayer(Backend.useSync((backend) => backend.events))
}
