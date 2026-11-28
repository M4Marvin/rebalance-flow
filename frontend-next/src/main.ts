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
  Layer.provide([
    BrowserRouter.layer({ routes: AppRoute }),
    Backend.layerFetch,
    DevTools.layer() as Layer.Layer<never>
  ])
)

Layer.launch(Main).pipe(Effect.runFork)
