import { Router } from "@effect/ui"
import { DevTools } from "@effect/ui-devtools"
import { BrowserHost, BrowserRouter } from "@effect/ui/html"
import { Effect, Layer } from "effect"
import { Backend } from "#api/Backend"
import { App } from "./App.ts"
import { AppRoute } from "./routes.ts"

const Main = BrowserHost.mount(
  App,
  Router.props(AppRoute),
  document.getElementById("app")!
).pipe(
  // Split provides: a single array provide with the DevTools layer infers an
  // `any` channel; separate provides keep the types exact.
  Layer.provide([BrowserRouter.layer({ routes: AppRoute }), Backend.layerFetch]),
  Layer.provide(DevTools.layer())
)

Layer.launch(Main).pipe(Effect.runFork)
