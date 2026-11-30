import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  Outlet,
  RouterProvider,
  stringifySearchWith,
} from "@tanstack/react-router"
import { createRoot } from "react-dom/client"
import { Toaster } from "sonner"
import {
  CatalogService,
  EvidenceService,
  FeaturesService,
  UsersService,
} from "@/client"
import { Route as Layout } from "../../../src/routes/_layout"
import { Route as Catalog } from "../../../src/routes/_layout/features"
import { Route as Detail } from "../../../src/routes/_layout/features_.$featureId"
import { Route as FeatureFile } from "../../../src/routes/_layout/features_.$featureId_.fichero.$assetId"
import { Route as NewFeature } from "../../../src/routes/_layout/features_.nuevo"
import { Route as Home } from "../../../src/routes/_layout/index"
import { Route as PartDetail } from "../../../src/routes/_layout/parts_.$partId"
import { Route as NewPart } from "../../../src/routes/_layout/parts_.nueva"

localStorage.setItem(
  "access_token",
  `x.${btoa(JSON.stringify({ exp: Date.now() / 1000 + 3600 }))}.x`,
)
window.review = {
  sharepoint: Boolean(window.catalogOriginalsUrl),
  originalsUrl: window.catalogOriginalsUrl,
  feature: {
    id: "feature-one",
    name: "Bolt Eye",
    description: "Referencia de diseño para el 3212 Pump Housing",
    owner_id: "test-user",
    image: null,
    notes: [],
    parts: [{ id: "part-one", code: "3212", name: "Pump Housing" }],
    assets: [],
  },
  user: { id: "test-user", email: "review@example.com", is_superuser: false },
  requests: [],
  accessRequests: [],
  searchRequests: [],
  deleted: false,
  parts: [
    {
      id: "part-one",
      code: "3212",
      name: "Pump Housing",
      family_id: "family-pump",
      customer_id: "customer-bosch",
      material_id: "material-pa",
      characteristic_count: 2,
    },
  ],
  materials: [{ id: "material-pa", name: "PA66" }],
  families: [{ id: "family-pump", name: "Pump Housing" }],
  customers: [{ id: "customer-bosch", name: "Bosch" }],
}
const clone = (value) => structuredClone(value)
FeaturesService.readFeatures = async (params = {}) => {
  window.review.searchRequests.push(clone(params))
  const found =
    !window.review.deleted &&
    (!params.featureId || params.featureId === window.review.feature.id) &&
    (!params.partId ||
      window.review.feature.parts.some((part) => part.id === params.partId))
  return {
    data: found ? [clone(window.review.feature)] : [],
    count: found ? 1 : 0,
  }
}
FeaturesService.readFeatureFilters = async () => ({
  parts: clone(window.review.parts),
  features: [
    {
      id: window.review.feature.id,
      name: window.review.feature.name,
      part_ids: window.review.feature.parts.map((part) => part.id),
    },
  ],
})
FeaturesService.createFeature = async ({ requestBody }) => {
  Object.assign(window.review.feature, requestBody)
  return clone(window.review.feature)
}
FeaturesService.deleteFeature = async () => {
  window.review.deleted = true
  return { message: "Deleted" }
}
UsersService.readUserMe = async () => clone(window.review.user)
EvidenceService.readPartEvidence = async ({ partId }) => ({
  part: clone(window.review.parts.find((part) => part.id === partId)),
  features: [],
  characteristics: [],
  documents: [],
  measurement_revisions: [],
  study: { state: "empty", payload: {} },
})
const originalSearch = CatalogService.searchCatalog
CatalogService.searchCatalog = async (params) => {
  const result = await originalSearch(params)
  // `window.review.cotaCount`: that many matching cotas, paged like the server.
  if (window.review.cotaCount && params.q && params.kind !== "feature") {
    const all = Array.from({ length: window.review.cotaCount }, (_, index) => ({
      id: `cota-${index}`,
      code: `N${1000 + index}`,
      title: "",
      revision: "06",
      part: clone(window.review.parts[0]),
    }))
    const skip = params.skip ?? 0
    return {
      ...result,
      cotas: all.slice(skip, skip + (params.limit ?? 40)),
      cota_count: all.length,
    }
  }
  const cotas =
    params.q?.toUpperCase().includes("170") && params.kind !== "feature"
      ? [
          {
            id: "cota-one",
            code: "N170",
            title: "",
            revision: "06",
            part: clone(window.review.parts[0]),
          },
        ]
      : []
  return { ...result, cotas, cota_count: cotas.length }
}

const root = createRootRoute({ component: () => <Outlet /> })
const layout = Layout.update({ id: "/_layout", getParentRoute: () => root })
const routes = [
  [Home, "/", "/"],
  [Catalog, "/features", "/features"],
  [Detail, "/features_/$featureId", "/features/$featureId"],
  [
    FeatureFile,
    "/features_/$featureId_/fichero/$assetId",
    "/features/$featureId/fichero/$assetId",
  ],
  [NewFeature, "/features_/nuevo", "/features/nuevo"],
  [PartDetail, "/parts_/$partId", "/parts/$partId"],
  [NewPart, "/parts_/nueva", "/parts/nueva"],
].map(([route, id, path]) =>
  route.update({ id, path, getParentRoute: () => layout }),
)
const client = new QueryClient({
  defaultOptions: { queries: { retry: false } },
})
const router = createRouter({
  routeTree: root.addChildren([layout.addChildren(routes)]),
  history: createMemoryHistory({
    initialEntries: [window.catalogInitialPath ?? "/"],
  }),
  stringifySearch: stringifySearchWith(JSON.stringify),
})
window.review.location = () => router.state.location
window.review.navigate = (options) => router.navigate(options)
window.review.back = () => router.history.back()
window.review.refreshCatalog = () =>
  client.invalidateQueries({ queryKey: ["features", "catalog"] })
window.review.refreshUser = () =>
  client.invalidateQueries({ queryKey: ["currentUser"] })

createRoot(document.getElementById("root")).render(
  <QueryClientProvider client={client}>
    <RouterProvider router={router} />
    <Toaster />
  </QueryClientProvider>,
)
