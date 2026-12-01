const assert = require("node:assert/strict")
const fs = require("node:fs")
const os = require("node:os")
const path = require("node:path")
const { before, after, test } = require("node:test")
const { chromium, expect } = require("@playwright/test")
const { warmUp } = require("./vite-warm-up.cjs")

const frontend = path.resolve(__dirname, "../..")
const artifacts = path.join(
  os.homedir(),
  ".codex",
  "scratch",
  "inteplast-cotas-ui",
)
let server, browser, origin, serveCad
before(async () => {
  const [{ createServer }, { default: tailwindcss }] = await Promise.all([
    import("vite"),
    import("@tailwindcss/vite"),
  ])
  server = await createServer({
    configFile: false,
    root: frontend,
    logLevel: "error",
    cacheDir: path.join(artifacts, "vite", String(process.pid)),
    optimizeDeps: {
      entries: [path.join(__dirname, "fixtures/part-evidence.jsx")],
      include: ["occt-import-js", "three", "three/examples/jsm/controls/ArcballControls.js"],
    },
    esbuild: { jsx: "automatic" },
    resolve: {
      alias: [
        {
          find: "./PdfViewer",
          replacement: path.join(__dirname, "fixtures/evidence-drawing.jsx"),
        },
        {
          find: "@/client",
          replacement: path.join(__dirname, "fixtures/api.js"),
        },
        { find: "@", replacement: path.join(frontend, "src") },
      ],
    },
    server: { host: "127.0.0.1", port: 0 },
    plugins: [
      tailwindcss(),
      {
        name: "evidence-page",
        configureServer(vite) {
          vite.middlewares.use("/api/v1/files/test-step/preview", (req, res, next) =>
            serveCad ? serveCad(req, res) : next(),
          )
          vite.middlewares.use("/evidence-test", async (_req, res, next) => {
            try {
              const html = await vite.transformIndexHtml(
                "/evidence-test",
                '<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/src/index.css"></head><body><main id="root" style="max-width:1120px;margin:24px auto;padding:0 20px"></main><script type="module" src="/tests/components/fixtures/part-evidence.jsx"></script></body></html>',
              )
              res.setHeader("Content-Type", "text/html")
              res.end(html)
            } catch (error) {
              next(error)
            }
          })
        },
      },
    ],
  })
  await server.listen()
  origin = `http://127.0.0.1:${server.httpServer.address().port}`
  browser = await chromium.launch({ headless: true })
  await warmUp(browser, `${origin}/evidence-test`)
  fs.mkdirSync(artifacts, { recursive: true })
})
after(async () => {
  await browser?.close()
  await server?.close()
})

async function mount(
  t,
  initial = "/parts/part-one?cota=N170",
  mobile = false,
  separateCavities = false,
) {
  const page = await browser.newPage({
    viewport: mobile
      ? { width: 390, height: 844 }
      : { width: 1200, height: 950 },
    hasTouch: mobile,
  })
  t.after(() => page.close())
  const errors = []
  page.on("pageerror", (error) => errors.push(error.message))
  t.after(() => assert.deepEqual(errors, []))
  await page.route("**/*", (route) =>
    route.request().url().startsWith(origin) ? route.continue() : route.abort(),
  )
  await page.addInitScript(
    ({ initial, separateCavities }) => {
      window.evidenceInitialPath = initial
      window.evidenceSeparateCavities = separateCavities
    },
    { initial, separateCavities },
  )
  await page.goto(`${origin}/evidence-test`)
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible()
  return page
}
const state = (page) => page.evaluate(() => window.review.location().search)

function galleryPhoto(name) {
  return {
    name,
    mimeType: "image/png",
    buffer: Buffer.from(
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/r8sAAAAASUVORK5CYII=",
      "base64",
    ),
  }
}

test("correction text uses the piece editor and keeps drafts for each sample pair", async (t) => {
  const page = await mount(t)
  const button = (name) => page.getByRole("button", { name, exact: true })
  const field = page.getByRole("textbox", {
    name: "Cambio propuesto en el molde",
  })
  const detail = page.getByRole("region", { name: "Detalle del tramo" })
  const first = button("Tramo intern.01 a intern.03")
  const second = button("Tramo intern.03 a intern.05")

  await second.click()
  await expect(
    detail.getByText("No hay una acción vinculada a N170."),
  ).toBeVisible()
  await button("Editar pieza").click()
  await expect(field).toHaveValue("")
  await field.fill("Texto del segundo tramo")
  await first.click()
  await expect(field).toHaveValue(/expulsores/)
  await field.fill("Texto del primer tramo\nSegunda línea")
  await second.click()
  await expect(field).toHaveValue("Texto del segundo tramo")
  await page.evaluate(() => {
    window.review.failSave = true
  })
  await button("Guardar").click()
  await expect(
    page.getByRole("alert").filter({ hasText: "No se pudo guardar" }),
  ).toBeVisible()
  await expect(field).toHaveValue("Texto del segundo tramo")
  await page.evaluate(() => {
    window.review.failSave = false
  })
  await button("Guardar").click()
  await expect(detail.getByText("Texto del segundo tramo")).toBeVisible()
  await expect(field).toHaveCount(0)
  await button("Correcciones").click()
  await button("Correcciones").click()
  await first.click()
  await expect(
    detail.getByText("Texto del primer tramo Segunda línea"),
  ).toBeVisible()
  await button("Editar pieza").click()
  await field.fill("")
  await button("Cancelar").click()
  await expect(
    detail.getByText("Texto del primer tramo Segunda línea"),
  ).toBeVisible()
  assert.deepEqual(
    Object.keys(await page.evaluate(() => window.review.requests.at(-1))),
    ["correction_texts"],
  )
})

test("a manual interval text remains editable beside an imported proposal on mobile", async (t) => {
  const page = await mount(t, "/parts/part-one?cota=N170", true)
  await page.evaluate(async () => {
    window.review.correctionTexts.push({
      revision: "06",
      cota: "N170",
      before: "01",
      after: "03",
      action: "",
      text: "Texto anterior a la propuesta",
    })
    await window.review.refetchEvidence()
  })
  const button = (name) => page.getByRole("button", { name, exact: true })
  const field = page.getByRole("textbox", {
    name: "Cambio propuesto en el molde",
  })
  await button("Correcciones").tap()
  await expect(page.getByText("Texto anterior a la propuesta")).toBeVisible()
  await button("Editar pieza").tap()
  await field.fill("Texto revisado del tramo")
  await button("Acción 1.33").tap()
  await expect(field).toHaveValue(/expulsores/)
  await field.fill("Texto revisado de la propuesta")
  await button("Guardar").tap()
  await expect(page.getByText("Texto revisado de la propuesta")).toBeVisible()
  await button("Texto del tramo").tap()
  await expect(page.getByText("Texto revisado del tramo")).toBeVisible()
})

test("revision and historical import survive revision changes and browser navigation", async (t) => {
  const page = await mount(
    t,
    "/parts/part-one?revision=06&snapshot=older-import",
  )
  await page.evaluate(async () => {
    window.review.measurementRevisions = ["06", "07"]
    await window.review.refetchEvidence()
  })
  await expect(
    page.getByText("Consulta de una importación anterior."),
  ).toBeVisible()
  assert.deepEqual(
    await page.evaluate(() => window.review.evidenceRequests.at(-1)),
    {
      partId: "part-one",
      revision: "06",
      snapshotId: "older-import",
      cota: "",
    },
  )
  assert.equal((await state(page)).snapshot, "older-import")
  await page
    .getByRole("combobox", { name: "Revisión de mediciones", exact: true })
    .click()
  await page.getByRole("option", { name: "07", exact: true }).click()
  await expect(
    page.getByText("Consulta de una importación anterior."),
  ).toHaveCount(0)
  await expect
    .poll(() =>
      page.evaluate(() => window.review.evidenceRequests.at(-1).revision),
    )
    .toBe("07")
  assert.equal((await state(page)).snapshot, undefined)
  await page.evaluate(() => window.review.back())
  await expect(
    page.getByText("Consulta de una importación anterior."),
  ).toBeVisible()
  assert.equal((await state(page)).revision, "06")
})

test("a single consultation can start with a feature and then choose its piece", async (t) => {
  const page = await mount(t, "/parts")
  await expect(page.getByRole("heading", { name: "Catálogo" })).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Abrir 3212 Pump Housing" }),
  ).toBeVisible()
  await expect(
    page.getByRole("combobox", { name: "Buscar cota", exact: true }),
  ).toHaveCount(0)
  await page.getByRole("button", { name: "Filtros", exact: true }).click()
  await page.getByRole("combobox", { name: "Feature", exact: true }).click()
  const featureSearch = page.getByRole("combobox", {
    name: "Buscar feature",
    exact: true,
  })
  await featureSearch.fill("bolt")
  await featureSearch.press("Enter")
  await page.getByRole("button", { name: "Abrir 3212 Pump Housing" }).click()
  await expect(
    page.getByRole("heading", { name: "3212 Pump Housing", exact: true }),
  ).toBeVisible()
  await expect(page.getByRole("combobox", { name: "Buscar cota" })).toHaveValue(
    "",
  )
  assert.equal((await state(page)).feature, "bolt-eye")
  await expect(
    page.getByRole("region", { name: "Evolución de mediciones" }),
  ).toBeVisible()
  const choices = page.getByRole("group", { name: "Cotas disponibles" })
  await expect(choices).toHaveCount(0)
  await page.getByRole("combobox", { name: "Buscar cota" }).fill("N")
  assert.deepEqual(await choices.getByRole("button").allTextContents(), [
    "N113",
    "N161",
    "N165",
    "N170",
    "N240",
    "N288",
  ])
  await page.getByRole("option", { name: /^N170/ }).click()
  await expect(
    page.getByRole("region", { name: "Evolución de mediciones" }),
  ).toBeVisible()
  await page.getByRole("button", { name: "Correcciones", exact: true }).click()
  const selected = await state(page)
  await page.screenshot({
    path: path.join(artifacts, "metrology-feature-detail.png"),
    fullPage: true,
  })
  await page.getByRole("button", { name: "Plano", exact: true }).click()
  await expect(page.getByRole("status")).toHaveText("3 resultados")
  await page
    .getByRole("textbox", { name: "Buscar cota en el plano" })
    .fill("N113")
  await expect(page.getByRole("status")).toHaveText("2 resultados")
  await page.evaluate(() => window.review.back())
  await expect(
    page.getByRole("combobox", { name: "Buscar cota" }),
  ).toBeVisible()
  assert.deepEqual(await state(page), selected)
  await page.evaluate(() => window.review.forward())
  await expect(
    page.getByRole("textbox", { name: "Buscar cota en el plano" }),
  ).toHaveValue("N113")
  await page.evaluate(() => window.review.back())
  assert.deepEqual(await state(page), selected)
  await page
    .getByRole("region", { name: "Feature Bolt Eye", exact: true })
    .getByRole("button", { name: "N288", exact: true })
    .click()
  await expect(
    page.getByText(
      "Esta cota no tiene mediciones incorporadas. Puedes consultarla en el plano.",
    ),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Plano", exact: true }),
  ).toBeEnabled()
  const search = page.getByRole("combobox", {
    name: "Buscar cota",
    exact: true,
  })
  await search.fill("N240")
  await search.press("Enter")
  await expect(
    page.getByRole("region", { name: "Evolución de mediciones" }),
  ).toBeVisible()
  assert.equal((await state(page)).feature, undefined)
  await expect(
    page
      .getByRole("region", { name: "Feature Rib", exact: true })
      .getByText("Sin cotas vinculadas"),
  ).toBeVisible()
})

test("a piece starts without an arbitrary cota and includes unassigned cotas on mobile", async (t) => {
  const page = await mount(t, "/parts/part-one", true)
  const search = page.getByRole("combobox", { name: "Buscar cota" })
  await expect(search).toHaveValue("")
  const chart = page.getByRole("region", { name: "Evolución de mediciones" })
  const emptyPlot = chart.getByRole("img", {
    name: "Gráfica de mediciones sin cota seleccionada",
  })
  await expect(emptyPlot).toBeVisible()
  await expect(
    page.getByRole("group", { name: "Cotas disponibles" }),
  ).toHaveCount(0)
  await expect(
    chart.getByRole("group", { name: "Cavidades visibles" }),
  ).toHaveCount(0)
  await expect(emptyPlot.locator("circle, rect")).toHaveCount(0)
  assert.deepEqual(await emptyPlot.locator("text").allTextContents(), [
    "intern.01",
    "intern.03",
    "intern.05",
    "intern.08",
  ])
  await expect(
    page.getByRole("combobox", { name: /^(Elemento|Altura|Evaluación)$/ }),
  ).toHaveCount(0)
  const emptySize = await emptyPlot.boundingBox()
  await page.screenshot({
    path: path.join(artifacts, "piece-empty-plot-mobile.png"),
    fullPage: true,
  })
  await page.evaluate(async () => {
    const entry = window.review.study.catalog.entries.find(
      (entry) => entry.id === "N240",
    )
    for (const series of entry.series)
      for (const records of Object.values(series.records)) delete records["08"]
    await window.review.refetchEvidence()
  })
  await search.fill("N240")
  await page.getByRole("option", { name: /^N240/ }).click()
  await expect(search).toHaveValue("N240")
  assert.deepEqual(await chart.locator("svg text[y='263']").allTextContents(), [
    "intern.01",
    "intern.03",
    "intern.05",
  ])
  const feature = page.getByRole("region", {
    name: "Feature Bolt Eye",
    exact: true,
  })
  await feature.getByRole("button", { name: "N170", exact: true }).click()
  await expect(search).toHaveValue("N170")
  const selectedPlot = chart.getByRole("img", {
    name: "Gráfica de mediciones en mm",
  })
  await expect(selectedPlot).toBeVisible()
  const selectedSize = await selectedPlot.boundingBox()
  assert.equal(selectedSize.width, emptySize.width)
  assert.equal(selectedSize.height, emptySize.height)
  assert.deepEqual(
    await selectedPlot.locator("text[y='263']").allTextContents(),
    ["intern.01", "intern.03", "intern.05", "intern.08"],
  )
  await expect(
    chart.getByRole("group", { name: "Cavidades visibles" }),
  ).toBeVisible()
  await expect(
    page.getByRole("combobox", { name: "Feature", exact: true }),
  ).toHaveCount(0)
  await expect(
    page.getByRole("button", { name: "Más filtros", exact: true }),
  ).toHaveCount(0)
  await page.screenshot({
    path: path.join(artifacts, "piece-features-mobile.png"),
    fullPage: true,
  })
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  )
  await search.fill("N240")
  await search.press("Enter")
  assert.equal((await state(page)).cota, "N240")
  await expect(
    page.getByRole("region", { name: "Evolución de mediciones" }),
  ).toBeVisible()
  await feature
    .getByRole("link", { name: "Buscar N170 en el plano", exact: true })
    .click()
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "3212-07.pdf",
  )
  await expect(
    page.getByRole("textbox", { name: "Buscar cota en el plano" }),
  ).toHaveValue("N170")
  assert.equal(
    await page.evaluate(() => window.review.location().pathname),
    "/parts/part-one/fichero/linked-drawing",
  )
  assert.equal((await state(page)).revision, "06")
  assert.equal((await state(page)).feature, "bolt-eye")
  await page.evaluate(() => window.review.back())
  await expect(search).toHaveValue("N240")
})

test("identical numbers in another piece do not use an incompatible measurement revision", async (t) => {
  const page = await mount(
    t,
    "/parts/part-two?feature=bolt-eye&cota=N170&revision=04",
  )
  await expect(
    page.getByRole("heading", { name: "3197 Connector", exact: true }),
  ).toBeVisible()
  assert.equal((await state(page)).revision, "04")
  await expect(
    page.getByText(/No hay mediciones de esta cota para la revisión vinculada/),
  ).toBeVisible()
  await expect(
    page.getByRole("region", { name: "Evolución de mediciones" }),
  ).toHaveCount(0)
  await expect(
    page.getByRole("combobox", { name: "Pieza", exact: true }),
  ).toHaveCount(0)
})

test("legacy feature filters do not hide an unassigned cota in the piece", async (t) => {
  const page = await mount(t, "/parts/part-one?feature=bolt-eye&cota=N240")
  await expect(
    page.getByRole("region", { name: "Evolución de mediciones" }),
  ).toBeVisible()
})

async function choose(page, label, value) {
  await page.getByRole("combobox", { name: label, exact: true }).click()
  await page.getByRole("option", { name: value, exact: true }).click()
}

test("the piece's drawing file opens its own page and Back restores the piece", async (t) => {
  const page = await mount(
    t,
    "/parts/part-one?cota=N170&view=correcciones&interval=03-05",
  )
  const previous = await state(page)
  await expect(page.getByText("DRW_3212.pdf", { exact: true })).toHaveCount(0)
  await page.evaluate(() => {
    window.review.attachmentFolders = { drawing: "https://example.invalid/design" }
    window.review.attachmentHistory = { drawing: [{ name: "Revisiones", url: "https://example.invalid/design/old" }] }
  })
  await page.getByRole("link", { name: "Plano 2D", exact: true }).click()
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "DRW_3212.pdf",
  )
  const actions = page.getByRole("group", { name: "Acciones del adjunto" })
  const folder = actions.getByRole("link", { name: "Abrir carpeta en SharePoint" })
  await expect(folder).toHaveAttribute("href", "https://example.invalid/design")
  await expect(folder).toHaveText("")
  await expect(actions.getByRole("link", { name: "Abrir histórico en SharePoint" })).toHaveAttribute("href", "https://example.invalid/design/old")
  await expect(actions.getByRole("link").last()).toHaveAccessibleName("Editar archivos de la pieza")
  await expect(
    page.getByRole("link", { name: "Abrir en pestaña" }),
  ).toHaveCount(0)
  await expect(
    page.getByRole("region", { name: "Plano de prueba" }),
  ).toBeVisible()
  assert.equal(
    await page.evaluate(() => window.review.location().pathname),
    "/parts/part-one/fichero/drawing",
  )
  await expect(
    page.getByRole("region", { name: "Cotas de la pieza" }),
  ).toHaveCount(0)
  await expect(
    page.getByRole("textbox", { name: "Buscar cota en el plano" }),
  ).toHaveValue("")
  await page.evaluate(() => window.review.back())
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "3212 Pump Housing",
  )
  assert.deepEqual(await state(page), previous)
})

test("opening a marked CAD waits for the piece cover and keeps the folder action", async (t) => {
  const page = await mount(t, "/features")
  await page.route("**/api/v1/files/test-step/preview*", () => {})
  await page.route("**/api/v1/files/colored-png?*", (route) =>
    route.fulfill({
      contentType: "image/png",
      body: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aOioAAAAASUVORK5CYII=", "base64"),
    }),
  )
  await page.evaluate(async () => {
    const { CatalogService, OpenAPI } = await import("/tests/components/fixtures/api.js")
    OpenAPI.BASE = location.origin
    localStorage.setItem("access_token", "gallery-test")
    const file = { id: "test-step", filename: "cube.stp", version: "v1", size: 1000, content_type: "model/step" }
    window.review.attachments = [{ kind: "part", name: file.filename, primary: true, file }]
    window.review.attachmentFolders = { part: "https://example.invalid/cad" }
    const detail = await CatalogService.readPartDetail({ partId: "part-one" })
    detail.part.has_face_marks = true
    detail.part.image = { id: "gray-png", content_type: "image/png" }
    CatalogService.readPartDetail = async () => detail
    window.review.pendingCover = new Promise((resolve) => {
      window.review.finishCover = () => resolve({
        cad: file,
        image: detail.part.image,
        face_colors: {
          key: "marks", layers: [{ feature_id: "feature-one" }], review: {},
          images: { part: { id: "colored-png", content_type: "image/png" } },
        },
      })
    })
    return window.review.navigate({
      to: "/parts/$partId/fichero/$fileId", params: { partId: "part-one", fileId: file.id },
    })
  })
  await expect(page.getByText("Cargando modelo CAD…")).toBeVisible()
  await expect(page.getByRole("link", { name: "Abrir carpeta en SharePoint" })).toHaveAttribute("href", "https://example.invalid/cad")
  await expect(page.getByRole("link", { name: "Editar archivos de la pieza" })).toHaveCount(0)
  await page.evaluate(() => window.review.finishCover())
  const poster = page.locator('img[src*="colored-png"]')
  await expect(poster).toBeVisible()
  const src = await poster.getAttribute("src")
  assert.ok(!(await page.evaluate(() => window.review.accessRequests)).includes("gray-png"))
  await page.evaluate(() => window.review.navigate({ to: "/parts/$partId", params: { partId: "part-one" } }))
  await expect(page.getByRole("button", { name: "Ampliar portada" }).locator("img")).toHaveAttribute("src", src)
})

test("the cover and the CAD attachment in another tab reuse the prepared STEP", async (t) => {
  const cube = require("./prepared-cube.cjs")(path.join(artifacts, String(process.pid), "cad"))
  const glb = fs.readFileSync(cube)
  const responses = []
  serveCad = (req, res) => {
    assert.equal(req.headers.authorization, "Bearer gallery-test")
    const cached = req.headers["if-none-match"] === '"cube-v1"'
    responses.push(cached ? 304 : 200)
    res.writeHead(cached ? 304 : 200, {
      ETag: '"cube-v1"',
      Vary: "Authorization",
      "Cache-Control": "private, no-cache",
      "Content-Type": "model/gltf-binary",
    })
    res.end(cached ? undefined : glb)
  }
  const context = await browser.newContext()
  t.after(async () => {
    serveCad = undefined
    await context.close()
  })
  await context.addInitScript(() => { window.evidenceInitialPath = "/features" })
  for (const entry of ["cover", "attachment"]) {
    const page = await context.newPage()
    await page.goto(origin + "/evidence-test")
    await page.waitForFunction(() => window.review?.navigate)
    await page.evaluate(async (entry) => {
      const { OpenAPI } = await import("/tests/components/fixtures/api.js")
      OpenAPI.BASE = location.origin
      localStorage.setItem("access_token", "gallery-test")
      window.review.attachments = [{
        kind: "part", name: "CAD prueba", primary: true,
        file: {
          id: "test-step", filename: "cube.stp", version: "v1",
          source: "upload", content_type: "model/step", size: 1000,
        },
      }]
      const route = entry === "cover"
        ? {to: "/parts/$partId", params: {partId: "part-one"}}
        : {to: "/parts/$partId/fichero/$fileId", params: {partId: "part-one", fileId: "test-step"}}
      return window.review.navigate(route)
    }, entry)
    if (entry === "cover")
      await page.getByRole("button", {name: "Ampliar portada"}).click()
    await expect(page.locator("canvas"), entry).toBeVisible({timeout: 20000})
    if (entry === "attachment")
      assert.deepEqual(await page.evaluate(() => window.review.evidenceRequests ?? []), [])
  }
  assert.deepEqual(responses, [200, 304])
})

test("Moldflow opens its folder and puts the edit pencil last in the header", async (t) => {
  const page = await mount(t, "/features")
  await page.evaluate(() => {
    window.review.attachments = [
      {
        kind: "moldflow",
        name: "Simulación de llenado",
        primary: false,
        file: {
          id: "moldflow",
          filename: "simulacion.mfr",
          content_type: "application/octet-stream",
          size: 18,
          source: "upload",
          version: "v1",
        },
      },
    ]
    window.review.attachmentFolders = {
      moldflow: "https://example.invalid/studies",
      mold: "https://example.invalid/tools",
    }
    return window.review.navigate({
      to: "/parts/$partId",
      params: { partId: "part-one" },
    })
  })
  const link = page.getByRole("link", { name: "Moldflow", exact: true })
  await expect(link).toHaveAttribute("href", "/parts/part-one/galeria/moldflow")
  await link.click()
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Moldflow")
  const folder = page.getByRole("link", { name: "Abrir carpeta en SharePoint" })
  await expect(folder).toHaveAttribute(
    "href",
    "https://example.invalid/studies",
  )
  await expect(folder).toHaveAttribute("target", "_blank")
  await expect(
    page.getByRole("button", { name: "Añadir fotos" }),
  ).toHaveCount(0)
  const actions = page.getByRole("group", { name: "Acciones del adjunto" })
  const pencil = actions.getByRole("button", { name: "Editar galería" })
  await expect(folder).toHaveText("")
  await expect(folder).toHaveAttribute("title", "Abrir carpeta en SharePoint")
  await expect(pencil).toHaveText("")
  await expect(actions.locator(":scope > :last-child")).toHaveAccessibleName("Editar galería")
  await expect(actions.locator("[download]")).toHaveCount(0)
  await expect(actions.getByRole("link", {name: /histórico/i})).toHaveCount(0)
  await pencil.click()
  const gallery = page.getByRole("group", {name: "Galería de imágenes"})
  await gallery.locator("input").setInputFiles([galleryPhoto("llenado.png"), galleryPhoto("presion.png")])
  await page.getByRole("button", {name: "Guardar", exact: true}).click()
  await expect(gallery).toContainText("1 / 2")
  await gallery.getByRole("button", {name: "Foto siguiente"}).click()
  await expect(gallery.getByRole("button", {name: "Ampliar presion.png"})).toBeVisible()
  await expect(page.getByRole("dialog")).toHaveCount(0)
})

test("Pieza real links to the shared scan folder in the mobile gallery", async (t) => {
  const page = await mount(t, "/features", true)
  await page.evaluate(() => {
    window.review.attachments = ["base", "tapa"].map((component) => ({
      kind: "scan",
      name: component,
      primary: false,
      file: {
        id: component,
        filename: component + ".stl",
        source: "upload",
        content_type: "model/stl",
        size: 10,
      },
    }))
    window.review.attachmentFolders = { scan: "https://example.invalid/scans" }
    return window.review.navigate({
      to: "/parts/$partId",
      params: { partId: "part-one" },
    })
  })
  await page.getByRole("link", { name: "Pieza real", exact: true }).click()
  const gallery = page.getByRole("group", { name: "Galería de imágenes" })
  await expect(gallery.getByText("Sin fotos", { exact: true })).toBeVisible()
  await expect(gallery.getByRole("button")).toHaveCount(0)
  await expect(
    page.getByRole("link", { name: "Abrir carpeta en SharePoint" }),
  ).toHaveAttribute("href", "https://example.invalid/scans")
  const actions = page.getByRole("group", { name: "Acciones del adjunto" })
  await expect(actions.getByRole("button", { name: "Editar galería" })).toBeVisible()
  await expect(actions.getByText("Descargar original")).toHaveCount(0)
  await actions.getByRole("button", { name: "Editar galería" }).click()
  await expect(gallery.getByRole("button", { name: "Seleccionar fotos" })).toBeVisible()
  await expect(gallery.getByRole("button", { name: "Añadir fotos" })).toHaveCount(0)
  await expect(gallery.getByText(/arrastra y suelta.*Ctrl\+C.*Ctrl\+V/i)).toBeVisible()
  await gallery.locator("input").setInputFiles(
    Array.from({ length: 8 }, (_, i) => galleryPhoto(`pieza-${i}.png`)),
  )
  await expect(gallery).toContainText("1 / 8")
  await expect(gallery.getByRole("button", { name: "Añadir fotos" })).toHaveCount(0)
  const carousel = gallery.getByRole("region", {name: "Fotos del adjunto"})
  await carousel.evaluate((element) => {
    const touch = (clientX) => new Touch({identifier: 1, target: element, clientX, clientY: 60})
    element.dispatchEvent(new TouchEvent("touchstart", {bubbles: true, touches: [touch(50)]}))
    element.dispatchEvent(new TouchEvent("touchend", {bubbles: true, changedTouches: [touch(200)]}))
  })
  await expect(carousel).toContainText("8 / 8")
  await expect(gallery.getByRole("button", { name: "Ampliar pieza-7.png" })).toBeVisible()
  const frame = await carousel.boundingBox()
  const remove = await gallery.getByRole("button", {name: "Quitar pieza-7.png"}).boundingBox()
  const counter = await gallery.getByText("8 / 8", {exact: true}).boundingBox()
  assert.ok(remove.y <= frame.y + 12)
  assert.ok(frame.x + frame.width - (remove.x + remove.width) <= 12)
  assert.ok(counter.x + counter.width < remove.x)
  assert.ok(Math.abs(counter.y + counter.height / 2 - remove.y - remove.height / 2) <= 1)
  await expect(page.getByRole("dialog")).toHaveCount(0)
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
})

test("Molde edits and saves its gallery without loading the STEP viewer", async (t) => {
  const page = await mount(t, "/features")
  await page.evaluate(() => {
    window.review.uploadRequests = []
    window.review.attachments = [
      {
        kind: "mold",
        name: "Molde completo",
        primary: true,
        file: {
          id: "fixture-mold",
          filename: "tool.step",
          content_type: "model/step",
          size: 98,
          source: "upload",
        },
      },
    ]
    return window.review.navigate({
      to: "/parts/$partId/fichero/$fileId",
      params: { partId: "part-one", fileId: "fixture-mold" },
    })
  })
  await expect(
    page.getByRole("heading", { name: "Molde", exact: true }),
  ).toBeVisible()
  await expect(page.locator("canvas")).toHaveCount(0)
  const gallery = page.getByRole("group", { name: "Galería de imágenes" })
  const next = gallery.getByRole("button", { name: "Foto siguiente" })
  const plus = gallery.getByRole("button", { name: "Añadir fotos" })
  const select = gallery.getByRole("button", { name: "Seleccionar fotos" })
  const save = page.getByRole("button", { name: "Guardar", exact: true })
  let chooserCount = 0
  page.on("filechooser", () => { chooserCount++ })
  await expect(gallery.getByText("Sin fotos", { exact: true })).toBeVisible()
  await expect(next).toHaveCount(0)
  await expect(plus).toHaveCount(0)
  await page.getByRole("button", { name: "Editar galería" }).click()
  await expect(select).toBeVisible()
  await expect(plus).toHaveCount(0)
  const [chooser] = await Promise.all([
    page.waitForEvent("filechooser"),
    select.click(),
  ])
  await chooser.setFiles(galleryPhoto("molde.png"))
  await expect(gallery.getByRole("button", { name: "Ampliar molde.png" })).toBeVisible()
  await expect(next).toHaveCount(0)
  await expect(select).toHaveCount(0)
  await expect(plus).toBeVisible()
  await save.click()
  await expect(plus).toHaveCount(0)
  await expect(next).toHaveCount(0)
  await expect(gallery.getByRole("button")).toHaveCount(1)
  await page.getByRole("button", { name: "Editar galería" }).click()
  await expect(select).toHaveCount(0)
  const photoBox = await gallery.getByRole("button", { name: "Ampliar molde.png" }).boundingBox()
  await plus.click()
  await expect(select).toBeFocused()
  await expect(gallery.getByRole("button", {name: /^Ampliar /})).toHaveCount(0)
  assert.deepEqual(await select.boundingBox(), photoBox)
  await expect(gallery).toContainText("2 / 2")
  await expect(select).toContainText(/arrastra y suelta.*Ctrl\+C.*Ctrl\+V/i)
  await page.keyboard.press("ArrowLeft")
  await expect(select).toHaveCount(0)
  await expect(gallery).toContainText("1 / 2")
  await expect(gallery.getByRole("button", {name: "Ampliar molde.png"})).toBeFocused()
  await next.click()
  await expect(select).toBeFocused()
  await expect(gallery).toContainText("2 / 2")
  await page.keyboard.press("ArrowLeft")
  await plus.click()
  await expect(gallery).toContainText("2 / 2")
  await expect(plus).toHaveCount(0)
  assert.equal(chooserCount, 1)
  const [another] = await Promise.all([page.waitForEvent("filechooser"), select.click()])
  await another.setFiles(galleryPhoto("cavidades.png"))
  await expect(gallery).toContainText("2 / 2")
  await expect(gallery.getByRole("button", { name: "Ampliar cavidades.png" })).toBeVisible()
  for (const gesture of ["paste", "drop"]) {
    await plus.click()
    await expect(select).toBeFocused()
    await select.evaluate((element, action) => {
      const data = new DataTransfer()
      data.items.add(
        new File(["capture"], action + ".png", { type: "image/png" }),
      )
      element.dispatchEvent(
        action === "paste"
          ? new ClipboardEvent("paste", { clipboardData: data, bubbles: true })
          : new DragEvent("drop", { dataTransfer: data, bubbles: true }),
      )
    }, gesture)
    await expect(select).toHaveCount(0)
    await expect(plus).toBeVisible()
    await expect(gallery.getByRole("button", {name: "Ampliar " + gesture + ".png"})).toBeVisible()
  }
  await gallery
    .locator("input")
    .setInputFiles([1, 2, 3, 4, 5].map((i) => galleryPhoto(i + ".png")))
  await expect(page.getByRole("alert")).toContainText("hasta 8 fotos")
  await gallery
    .locator("input")
    .setInputFiles([1, 2, 3, 4].map((i) => galleryPhoto(i + ".png")))
  await expect(plus).toHaveCount(0)
  await expect(select).toHaveCount(0)
  await save.click()
  await expect(gallery).toContainText("5 / 8")
  await expect(plus).toHaveCount(0)
  for (let i = 0; i < 4; i++) await next.click()
  await expect(gallery).toContainText("1 / 8")
  await gallery.getByRole("button", { name: "Ampliar molde.png" }).click()
  await expect(page.getByRole("dialog")).toBeVisible()
  await page.keyboard.press("Escape")
  await page.getByRole("button", { name: "Editar galería" }).click()
  await next.click()
  await page.getByRole("button", { name: "Quitar cavidades.png" }).click()
  await expect(gallery).toContainText("2 / 7")
  await expect(plus).toBeVisible()
  await page.getByRole("button", { name: "Cancelar" }).click()
  await expect(gallery).toContainText("1 / 8")
  await expect(gallery.getByRole("button", { name: "Ampliar molde.png" })).toBeVisible()
  await page.evaluate(() =>
    window.review.navigate({
      to: "/parts/$partId/galeria/$kind",
      params: { partId: "part-one", kind: "scan" },
    }),
  )
  await expect(page.getByRole("heading", { name: "Pieza real" })).toBeVisible()
  await expect(gallery.getByText("Sin fotos", { exact: true })).toBeVisible()
})

test("a denied original keeps the screenshot frame in consultation mode", async (t) => {
  const page = await mount(t, "/features")
  await page.evaluate(() => {
    window.review.deniedCapture = "blocked"
    window.review.attachments = [
      {
        kind: "moldflow",
        name: "Estudio",
        primary: false,
        file: {
          id: "blocked",
          filename: "llenado.mfr",
          source: "local",
          size: 12,
          content_type: "application/octet-stream",
        },
      },
    ]
    return window.review.navigate({
      to: "/parts/$partId/fichero/$fileId",
      params: { partId: "part-one", fileId: "blocked" },
    })
  })
  await expect(page.getByRole("alert")).toContainText("Sin acceso")
  await expect(
    page.getByRole("group", { name: "Galería de imágenes" }),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Editar galería" }),
  ).toHaveCount(0)
  await expect(page.locator('input[type="file"]')).toHaveCount(0)
})

test("an explicitly removed drawing is not recovered automatically from historical documents", async (t) => {
  const page = await mount(t)
  const drawing = page.getByRole("button", { name: "Plano", exact: true })
  await expect(drawing).toBeEnabled()
  await page.evaluate(async () => {
    window.review.drawingRemoved = true
    await window.review.refetchEvidence()
  })
  await expect(drawing).toBeDisabled()
})

test("a feature's drawing link keeps the actual PDF even when its filename lacks a drawing label", async (t) => {
  const page = await mount(
    t,
    "/parts/part-one?feature=bolt-eye&cota=N170&plano=true&drawingFile=linked-drawing",
  )
  await expect(
    page.getByRole("region", { name: "Plano de prueba" }),
  ).toBeVisible()
  await expect(page.getByRole("status")).toHaveText("3 resultados")
  assert.equal(
    await page.evaluate(() => window.review.drawingFile),
    "linked-drawing",
  )
  assert.equal(
    await page.evaluate(() => window.review.location().pathname),
    "/parts/part-one/fichero/linked-drawing",
  )
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "3212-07.pdf",
  )
  await expect(
    page.getByRole("region", { name: "Cotas de la pieza" }),
  ).toHaveCount(0)
  assert.equal((await state(page)).drawingFile, "linked-drawing")
})

async function pointPosition(page, sample, cavity = "C13") {
  const point = page.getByRole("button", {
    name: `Consultar ${cavity} · ${sample}`,
    exact: true,
  })
  await point.scrollIntoViewIfNeeded()
  const bounds = await point.boundingBox()
  return { x: bounds.x + bounds.width / 2, y: bounds.y + bounds.height / 2 }
}
async function hoverPoint(page, sample, cavity) {
  const position = await pointPosition(page, sample, cavity)
  await page.mouse.move(position.x, position.y)
  return position
}

async function correctionValue(page, sample, kind, change) {
  const detail = page.getByRole("region", { name: "Detalle del tramo" })
  const point = detail.getByRole("button", {
    name: `Consultar C13 · ${sample} · ${kind}`,
    exact: true,
  })
  await point.scrollIntoViewIfNeeded()
  const bounds = await point.boundingBox()
  await page.mouse.move(
    bounds.x + bounds.width / 2,
    bounds.y + bounds.height / 2,
  )
  await expect(
    detail
      .getByRole("tooltip")
      .getByText(`Variación: ${change} mm`, { exact: true })
      .first(),
  ).toBeVisible()
  await page.mouse.move(0, 0)
}

async function searchHeader(page, search) {
  const input = await search.boundingBox()
  const button = await page
    .getByRole("button", { name: "Plano", exact: true })
    .boundingBox()
  assert.ok(Math.abs(input.y - button.y) <= 1)
  assert.ok(Math.abs(input.height - button.height) <= 1)
  assert.ok(button.x > input.x + input.width)
  const scrollY = await page.evaluate(() => window.scrollY)
  return {
    input: { ...input, y: input.y + scrollY },
    button: { ...button, y: button.y + scrollY },
  }
}

test("part opens a single consultation with independent filters and no raw document sections", async (t) => {
  const page = await mount(t)
  await expect(
    page.getByRole("combobox", { name: "Buscar cota" }),
  ).toBeVisible()
  const header = await searchHeader(
    page,
    page.getByRole("combobox", { name: "Buscar cota" }),
  )
  const correctionButton = await page
    .getByRole("button", { name: "Correcciones", exact: true })
    .boundingBox()
  assert.equal(correctionButton.x, header.input.x)
  assert.ok(correctionButton.y > header.input.y + header.input.height)
  for (const label of ["Elemento", "Altura", "Evaluación"])
    await expect(
      page.getByRole("combobox", { name: label, exact: true }),
    ).toBeVisible()
  assert.equal(await page.getByRole("tab").count(), 0)
  assert.equal(await page.getByRole("table").count(), 0)
  assert.equal(await page.locator("aside").count(), 0)
  for (const text of [
    "Documentos",
    "Nubes de puntos y PUNTS_NOUS",
    "Perfiles A/B",
    "Acciones documentadas",
    "← Piezas",
    "Cotas y mediciones · revisión 06",
    "Banda de tolerancia",
    "Pasa el cursor o toca un muestreo para consultar sus valores.",
    "Incorporar mediciones",
    "Reimportar archivos",
  ])
    assert.equal(await page.getByText(text, { exact: true }).count(), 0)
  await choose(page, "Elemento", "B2")
  await choose(page, "Altura", "5,0 mm")
  await choose(page, "Evaluación", "LP máximo")
  const selected = await state(page)
  assert.equal(selected.element, "B2")
  assert.equal(String(selected.height), "5.0")
  assert.equal(String(selected.evaluation), "2")
  await page.screenshot({
    path: path.join(artifacts, "measurements-desktop.png"),
    fullPage: true,
  })
})

test("graph tooltips appear only at points, follow the point and contain only cavity values", async (t) => {
  const page = await mount(t)
  const sample = page.getByRole("button", {
    name: "Consultar C13 · intern.03",
    exact: true,
  })
  const position = await hoverPoint(page, "intern.03")
  const values = page.getByRole("tooltip")
  await expect(values).toBeVisible()
  await expect(values.getByText("3,976 mm", { exact: true })).toBeVisible()
  await expect(values.getByText("C16", { exact: true })).toBeVisible()
  assert.equal(await values.getByRole("link").count(), 0)
  assert.doesNotMatch(await values.innerText(), /Dentro|Fuera|Fuente|3,900/)
  let bounds = await values.boundingBox()
  assert.ok(bounds.x > position.x && bounds.x - position.x < 20)
  await page.mouse.move(position.x, position.y + 60)
  await expect(values).toHaveCount(0)
  const last = await hoverPoint(page, "intern.08")
  await expect(values.getByText("intern.08", { exact: true })).toBeVisible()
  bounds = await values.boundingBox()
  assert.ok(
    bounds.x + bounds.width < last.x && last.x - bounds.x - bounds.width < 20,
  )
  await page.getByRole("button", { name: "C16", exact: true }).click()
  await sample.focus()
  await expect(values).toBeVisible()
  assert.equal(await values.getByText("C16", { exact: true }).count(), 0)
  assert.equal(await page.getByRole("table").count(), 0)
  await page.screenshot({
    path: path.join(artifacts, "values-desktop.png"),
    fullPage: true,
  })
})

test("corrections preserve layout, evaluation and browser history, including the drawing", async (t) => {
  const page = await mount(t)
  await page.getByRole("combobox", { name: "Buscar cota" }).fill("170")
  await page.keyboard.press("Enter")
  await choose(page, "Elemento", "B2")
  await choose(page, "Altura", "5,0 mm")
  await choose(page, "Evaluación", "LP máximo")
  await page.getByRole("button", { name: "C16", exact: true }).click()
  const original = await state(page)
  const bounds = await page
    .getByRole("region", { name: "Evolución de mediciones" })
    .boundingBox()
  const documentTop = bounds.y + (await page.evaluate(() => window.scrollY))
  await page.getByRole("button", { name: "Correcciones", exact: true }).click()
  const comparison = page.getByRole("region", {
    name: "Evolución con correcciones",
  })
  await expect(comparison).toBeVisible()
  assert.equal((await state(page)).view, "correcciones")
  assert.equal(
    (await comparison.boundingBox()).y +
      (await page.evaluate(() => window.scrollY)),
    documentTop,
  )
  await expect(
    page.getByRole("combobox", { name: "Elemento", exact: true }),
  ).toHaveText("B2")
  await expect(
    page.getByRole("combobox", { name: "Evaluación", exact: true }),
  ).toHaveText("LP máximo")
  for (const sample of ["intern.01", "intern.03", "intern.05", "intern.08"]) {
    await expect(
      page.getByRole("button", {
        name: `Consultar C13 · ${sample}`,
        exact: true,
      }),
    ).toBeVisible()
  }
  await hoverPoint(page, "intern.08")
  await expect(
    page.getByRole("tooltip").getByText("intern.08", { exact: true }),
  ).toBeVisible()
  await page.mouse.move(0, 0)
  await correctionValue(page, "intern.03", "Predicción", "+0,500")
  await page
    .getByRole("region", { name: "Detalle del tramo" })
    .getByRole("button", { name: "C14", exact: true })
    .click()
  await expect(
    comparison.getByRole("button", { name: "C14", exact: true }),
  ).toHaveAttribute("aria-pressed", "false")
  const selectedCorrection = await state(page)
  await searchHeader(page, page.getByRole("combobox", { name: "Buscar cota" }))
  await page.screenshot({
    path: path.join(artifacts, "correction-desktop.png"),
    fullPage: true,
  })
  await page.getByRole("button", { name: "Plano", exact: true }).click()
  await expect(page.getByText("Plano · N170", { exact: true })).toBeVisible()
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "DRW_3212.pdf",
  )
  const drawingQuery = page.getByRole("textbox", {
    name: "Buscar cota en el plano",
  })
  assert.equal(
    await page.evaluate(() => window.review.location().pathname),
    "/parts/part-one/fichero/drawing",
  )
  await expect(
    page.getByRole("region", { name: "Cotas de la pieza" }),
  ).toHaveCount(0)
  await expect(
    page.getByRole("button", { name: "Plano", exact: true }),
  ).toHaveCount(0)
  await drawingQuery.fill("N11")
  await expect(page.getByRole("status")).toHaveText("2 resultados")
  assert.equal((await state(page)).drawingQ, "N11")
  await page.evaluate(() => window.review.back())
  await expect(comparison).toBeVisible()
  assert.deepEqual(await state(page), selectedCorrection)
  await expect(
    page.getByRole("button", { name: "Plano", exact: true }),
  ).toHaveAttribute("aria-pressed", "false")
  await page.evaluate(() => window.review.forward())
  await expect(drawingQuery).toHaveValue("N11")
  assert.equal(await page.getByRole("link", { name: /←|Volver/ }).count(), 0)
  await page.evaluate(() => window.review.back())
  await expect(comparison).toBeVisible()
  assert.deepEqual(await state(page), selectedCorrection)
  await page.evaluate(() => window.review.back())
  await expect(
    page.getByRole("region", { name: "Evolución de mediciones" }),
  ).toBeVisible()
  assert.deepEqual(await state(page), original)
  await page.evaluate(() => window.review.forward())
  await expect(comparison).toBeVisible()
})

test("search and corrections never substitute another cota or a local point for GLOBAL", async (t) => {
  const page = await mount(t, "/parts/part-one?tab=correcciones&caso=N165")
  await expect(
    page.getByRole("region", { name: "Evolución con correcciones" }),
  ).toBeVisible()
  await choose(page, "Elemento", "P01")
  await expect(
    page.getByText("Sin previsión documentada para esta evaluación."),
  ).toHaveCount(0)
  assert.equal(
    await page
      .getByRole("button", { name: /Consultar .*Previsión XLS/ })
      .count(),
    0,
  )
  await page.getByRole("combobox", { name: "Buscar cota" }).fill("240")
  await page.keyboard.press("Enter")
  assert.equal(
    await page.getByRole("combobox", { name: "Altura", exact: true }).count(),
    0,
  )
  assert.equal(
    await page.getByRole("combobox", { name: "Elemento", exact: true }).count(),
    0,
  )
  await expect(
    page.getByRole("button", { name: "Correcciones", exact: true }),
  ).toBeEnabled()
  await page.getByRole("combobox", { name: "Buscar cota" }).fill("288")
  await page.keyboard.press("Enter")
  await expect(page.getByRole("combobox", { name: "Buscar cota" })).toHaveValue(
    "N288",
  )
  await expect(
    page.getByText(/Esta cota no tiene mediciones incorporadas/),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Plano", exact: true }),
  ).toBeEnabled()
})

test("mobile layout and touch values remain within the viewport", async (t) => {
  const page = await mount(t, "/parts/part-one?cota=N170", true)
  const position = await pointPosition(page, "intern.03")
  await page.touchscreen.tap(position.x, position.y)
  await expect(
    page.getByRole("dialog", { name: "Valores de intern.03" }),
  ).toBeVisible()
  await page.screenshot({
    path: path.join(artifacts, "measurements-mobile.png"),
    fullPage: true,
  })
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  )
  await page.getByRole("heading", { name: "Cotas", exact: false }).first().tap()
  await expect(
    page.getByRole("dialog", { name: "Valores de intern.03" }),
  ).toHaveCount(0)
  await page.getByRole("button", { name: "Correcciones", exact: true }).tap()
  await expect(
    page.getByRole("region", { name: "Evolución con correcciones" }),
  ).toBeVisible()
  const interval = page.getByRole("button", {
    name: "Tramo intern.03 a intern.05",
  })
  await interval.tap()
  await expect(interval).toHaveAttribute("aria-pressed", "true")
  await expect(
    page
      .getByRole("region", { name: "Detalle del tramo" })
      .getByText(/No hay una acción vinculada a N170/),
  ).toBeVisible()
  const current = await state(page)
  await page.getByRole("button", { name: "Plano", exact: true }).tap()
  await expect(
    page.getByRole("textbox", { name: "Buscar cota en el plano" }),
  ).toHaveValue("N170")
  await expect(
    page.getByRole("region", { name: "Cotas de la pieza" }),
  ).toHaveCount(0)
  await page.evaluate(() => window.review.back())
  await expect(interval).toHaveAttribute("aria-pressed", "true")
  assert.deepEqual(await state(page), current)
  await page.screenshot({
    path: path.join(artifacts, "correction-mobile.png"),
    fullPage: true,
  })
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  )
})

test("changing pieces clears the measurement and browser Back restores the previous consultation", async (t) => {
  const page = await mount(
    t,
    "/parts/part-one?feature=bolt-eye&cota=N170&view=correcciones&interval=03-05",
  )
  await expect(
    page.getByRole("region", { name: "Evolución con correcciones" }),
  ).toBeVisible()
  const previous = await state(page)
  await page.evaluate(() =>
    window.review.navigate({
      to: "/parts/$partId",
      params: { partId: "part-two" },
      search: { feature: "bolt-eye" },
    }),
  )
  await expect(
    page.getByRole("combobox", { name: "Buscar cota", exact: true }),
  ).toHaveValue("")
  assert.equal((await state(page)).cota, undefined)
  assert.equal((await state(page)).view, undefined)
  assert.equal((await state(page)).feature, "bolt-eye")
  await expect(
    page.getByRole("region", { name: "Evolución con correcciones" }),
  ).toHaveCount(0)
  await page.evaluate(() => window.review.back())
  await expect(
    page.getByRole("heading", { name: "3212 Pump Housing", exact: true }),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Tramo intern.03 a intern.05" }),
  ).toHaveAttribute("aria-pressed", "true")
  assert.deepEqual(await state(page), previous)
})

test("legacy catalogue filters leave all piece cotas available and are cleared when opening the drawing", async (t) => {
  const page = await mount(t, "/parts/part-one?category=hole&tag=critical")
  const choices = page.getByRole("group", { name: "Cotas disponibles" })
  await expect(choices).toHaveCount(0)
  await page.getByRole("combobox", { name: "Buscar cota" }).fill("N")
  await expect(
    choices.getByRole("button", { name: "N240", exact: true }),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Más filtros", exact: true }),
  ).toHaveCount(0)
  await page.getByRole("option", { name: /^N170/ }).click()
  await page.getByRole("button", { name: "Plano", exact: true }).click()
  await expect(
    page.getByRole("heading", { name: "DRW_3212.pdf", exact: true }),
  ).toBeVisible()
  assert.equal((await state(page)).category, undefined)
  assert.equal((await state(page)).tag, undefined)
  await page
    .getByRole("textbox", { name: "Buscar cota en el plano" })
    .fill("N113")
  await expect(page.getByRole("status")).toHaveText("2 resultados")
  await page.evaluate(() => window.review.back())
  await expect(page.getByRole("combobox", { name: "Buscar cota" })).toHaveValue(
    "N170",
  )
})

test("feature subcards only show their own cotas and do not repeat thumbnails", async (t) => {
  const page = await mount(t, "/parts/part-one?category=hole&tag=stiffness")
  const bolt = page.getByRole("region", {
    name: "Feature Bolt Eye",
    exact: true,
  })
  const seal = page.getByRole("region", { name: "Feature Seal", exact: true })
  await expect(
    bolt.getByRole("button", { name: "N170", exact: true }),
  ).toBeVisible()
  await expect(
    bolt.getByRole("button", { name: "N113", exact: true }),
  ).toHaveCount(0)
  await expect(
    seal.getByRole("button", { name: "N113", exact: true }),
  ).toBeVisible()
  await expect(bolt.getByRole("img")).toHaveCount(0)
  await expect(
    bolt.getByRole("link", { name: "Abrir Bolt Eye", exact: true }),
  ).toHaveAttribute("href", "/features/bolt-eye")
  await page.getByRole("combobox", { name: "Buscar cota" }).fill("N240")
  await expect(
    page
      .getByRole("group", { name: "Cotas disponibles" })
      .getByRole("button", { name: "N240", exact: true }),
  ).toBeVisible()
})

test("N170 describes the first proposal and keeps later intervals without inventing actions", async (t) => {
  const page = await mount(t, "/parts/part-one?cota=N170&view=correcciones")
  const detail = page.getByRole("region", { name: "Detalle del tramo" })
  const chart = page.getByRole("region", { name: "Evolución con correcciones" })
  await expect(
    chart.getByRole("group", { name: "Tramos entre muestreos" }),
  ).toBeVisible()
  assert.equal(await chart.getByRole("button", { name: /^Tramo / }).count(), 3)
  assert.equal(await detail.getByRole("img").count(), 1)
  assert.equal(await detail.getByRole("link").count(), 0)
  assert.equal(await detail.locator("details").count(), 0)
  assert.equal(
    await page.getByText("Documentos y valores de origen").count(),
    0,
  )
  await expect(detail.getByText(/expulsores de Ø4 mm/)).toBeVisible()
  await correctionValue(page, "intern.03", "Predicción", "+0,500")
  await correctionValue(page, "intern.03", "Cambio medido", "+0,547")
  assert.deepEqual(
    await detail.locator("svg text[y='263']").allTextContents(),
    ["intern.01", "intern.03"],
  )
  await page
    .getByRole("button", { name: "Tramo intern.03 a intern.05" })
    .click()
  await expect(
    detail.getByText("No hay una acción vinculada a N170."),
  ).toBeVisible()
  await expect(
    detail.getByText("Sin previsión documentada para esta evaluación."),
  ).toHaveCount(0)
  await correctionValue(page, "intern.05", "Cambio medido", "+0,001")
  await page
    .getByRole("button", { name: "Tramo intern.05 a intern.08" })
    .click()
  await expect(
    detail.getByText("No hay una acción vinculada a N170."),
  ).toBeVisible()
  await expect(
    page.getByRole("button", { name: "Tramo intern.03 a intern.05" }),
  ).toHaveAttribute("aria-pressed", "false")
  assert.equal((await state(page)).interval, "05-08")
  const lastRegion = page.getByRole("button", {
    name: "Tramo intern.05 a intern.08",
  })
  const regionBounds = await lastRegion.boundingBox()
  const plotBounds = await chart.getByRole("img").boundingBox()
  assert.ok(regionBounds.x > plotBounds.x && regionBounds.y >= plotBounds.y)
  assert.ok(
    regionBounds.y + regionBounds.height < plotBounds.y + plotBounds.height,
  )
  await page.mouse.move(
    regionBounds.x + regionBounds.width / 2,
    regionBounds.y + 180,
  )
  await expect(page.getByRole("tooltip")).toHaveCount(0)
  const firstRegion = page.getByRole("button", {
    name: "Tramo intern.01 a intern.03",
  })
  await firstRegion.focus()
  await firstRegion.press("Enter")
  await expect(firstRegion).toHaveAttribute("aria-pressed", "true")
  await expect(detail.getByText(/expulsores de Ø4 mm/)).toBeVisible()
  await lastRegion.focus()
  await lastRegion.press("Space")
  await expect(lastRegion).toHaveAttribute("aria-pressed", "true")
  await hoverPoint(page, "intern.03")
  await expect(page.getByRole("tooltip")).toBeVisible()
  assert.equal((await state(page)).interval, "05-08")
  await page.mouse.move(0, 0)
  await page.getByRole("button", { name: "Plano", exact: true }).click()
  await page.evaluate(() => window.review.back())
  await expect(
    page.getByRole("button", { name: "Tramo intern.05 a intern.08" }),
  ).toHaveAttribute("aria-pressed", "true")
  assert.equal(await page.getByRole("table").count(), 0)
})

test("both documented plans of a cota are accessible without assigning unvalidated forecasts", async (t) => {
  const page = await mount(t, "/parts/part-one?cota=N161&view=correcciones")
  const detail = page.getByRole("region", { name: "Detalle del tramo" })
  await expect(
    page.getByRole("button", { name: "Tramo intern.03 a intern.05" }),
  ).toHaveAttribute("aria-pressed", "true")
  await expect(
    detail.getByText(/reducir 0,305 mm en diámetro total/),
  ).toBeVisible()
  await correctionValue(page, "intern.05", "Predicción", "−0,305")
  await correctionValue(page, "intern.05", "Cambio medido", "−0,335")
  await page
    .getByRole("button", { name: "Tramo intern.01 a intern.03" })
    .click()
  await expect(
    detail.getByText("Ajustar el diámetro interior según la zona marcada."),
  ).toBeVisible()
  await expect(
    detail.getByText("Sin previsión documentada para esta evaluación."),
  ).toHaveCount(0)
  await correctionValue(page, "intern.03", "Cambio medido", "−0,089")
})

test("unfinished numbers suggest cotas and the selected number stays only in the search", async (t) => {
  const page = await mount(t)
  const search = page.getByRole("combobox", { name: "Buscar cota" })
  await expect(search).toHaveValue("N170")
  for (const prefix of ["N1", "N11", "11", "n 11"]) {
    await search.fill(prefix)
    await expect(page.getByRole("option", { name: /^N113/ })).toBeVisible()
  }
  await page.getByRole("option", { name: /^N113/ }).click()
  await expect(search).toHaveValue("N113")
  assert.equal((await state(page)).cota, "N113")
  assert.equal(
    await page.getByText("N113 3+0.1 A 1", { exact: true }).count(),
    0,
  )
  assert.equal(await page.getByRole("heading", { name: /^N113/ }).count(), 0)
  await page.getByRole("button", { name: "Limpiar busqueda" }).click()
  await expect(search).toHaveValue("")
  await search.fill("N113")
  await page.keyboard.press("Enter")
  await expect(search).toHaveValue("N113")
})

for (const mobile of [false, true]) {
  test(`pinned measurements open their raw CSV and restore the consultation (${mobile ? "mobile" : "desktop"})`, async (t) => {
    const page = await mount(t, "/parts/part-one?cota=N170", mobile)
    const previous = await state(page)
    const position = await pointPosition(page, "intern.03")
    if (mobile) await page.touchscreen.tap(position.x, position.y)
    else await page.mouse.click(position.x, position.y)
    const dialog = page.getByRole("dialog", { name: "Valores de intern.03" })
    await expect(dialog).toBeVisible()
    await expect(
      dialog.getByRole("button", { name: /^Ver origen / }),
    ).toHaveCount(4)
    await page.mouse.move(0, 0)
    await expect(dialog).toBeVisible()
    await dialog
      .getByRole("button", { name: "Ver origen C13 · 3,976 mm", exact: true })
      .click()
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(
      "measurement.csv",
    )
    const search = page.getByRole("textbox", { name: "Buscar en el archivo" })
    await expect(search).toHaveValue("Línea 2 · N170")
    await expect(page.locator("td[aria-current='true']")).toHaveText("3.976")
    await search.fill("3.977")
    await expect(page.locator("td[aria-current='true']")).toHaveText("3.977")
    await search.fill("inexistente")
    await expect(page.getByRole("status")).toHaveText("Sin resultados")
    await page
      .getByRole("button", { name: "Volver al origen de la medición" })
      .click()
    await expect(page.locator("td[aria-current='true']")).toHaveText("3.976")
    await page.screenshot({
      path: path.join(
        artifacts,
        `source-csv-${mobile ? "mobile" : "desktop"}.png`,
      ),
      fullPage: true,
    })
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    )
    await page.evaluate(() => window.review.back())
    await expect(
      page.getByRole("combobox", { name: "Buscar cota" }),
    ).toHaveValue("N170")
    assert.deepEqual(await state(page), previous)
    const point = page.getByRole("button", {
      name: "Consultar C13 · intern.03",
      exact: true,
    })
    await point.focus()
    await point.press("Enter")
    await expect(dialog).toBeVisible()
    await point.press("Escape")
    await expect(dialog).toHaveCount(0)
  })
}

test("Excel origin selects its sheet and cell beyond the first page", async (t) => {
  const page = await mount(t)
  await page.evaluate(async () => {
    window.review.study.catalog.entries.find(
      (e) => e.id === "N170",
    ).series[0].records.c13["03"].source = {
      file_id: "excel",
      path: "report.xlsx",
      locator: "DR_PAR!H90",
    }
    await window.review.refetchEvidence()
  })
  const position = await pointPosition(page, "intern.03")
  await page.mouse.click(position.x, position.y)
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Ver origen C13 · 3,976 mm" })
    .click()
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "report.xlsx",
  )
  await expect(
    page.getByRole("textbox", { name: "Buscar en el archivo" }),
  ).toHaveValue("DR_PAR!H90")
  await expect(page.getByRole("tab", { name: "DR_PAR" })).toHaveAttribute(
    "aria-selected",
    "true",
  )
  await expect(page.locator("td[aria-current='true']")).toHaveAttribute(
    "title",
    "DR_PAR!H90",
  )
  await expect(page.locator("td[aria-current='true']")).toHaveText("3.976")
  await page.getByRole("tab", { name: "INTRO" }).click()
  await expect(
    page.getByRole("cell", { name: "Informe", exact: true }),
  ).toBeVisible()
  await page
    .getByRole("textbox", { name: "Buscar en el archivo" })
    .fill("3.976")
  await expect(page.getByRole("tab", { name: "DR_PAR" })).toHaveAttribute(
    "aria-selected",
    "true",
  )
  await page.screenshot({
    path: path.join(artifacts, "source-excel-desktop.png"),
    fullPage: true,
  })
})

test("source preview shows an unavailable original without attributing another file", async (t) => {
  const page = await mount(t)
  await page.evaluate(() => {
    window.review.tableError = "El original ha cambiado."
  })
  const position = await pointPosition(page, "intern.03")
  await page.mouse.click(position.x, position.y)
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Ver origen C13 · 3,976 mm" })
    .click()
  await expect(page.getByRole("alert")).toHaveText("El original ha cambiado.")
  await expect(page.getByRole("table")).toHaveCount(0)
})

test("a tooltip does not include distant cavities from the same sampling", async (t) => {
  const page = await mount(t, "/parts/part-one?cota=N170", false, true)
  await hoverPoint(page, "intern.03", "C13")
  const tooltip = page.getByRole("tooltip")
  await expect(tooltip.getByText("C13", { exact: true })).toBeVisible()
  assert.equal(await tooltip.getByText("C16", { exact: true }).count(), 0)
  await hoverPoint(page, "intern.03", "C16")
  await expect(tooltip.getByText("4,300 mm", { exact: true })).toBeVisible()
  assert.equal(await tooltip.getByText("C13", { exact: true }).count(), 0)
  const point = page.getByRole("button", {
    name: "Consultar C13 · intern.03",
    exact: true,
  })
  await point.focus()
  await expect(tooltip.getByText("C13", { exact: true })).toBeVisible()
  await point.press("Escape")
  await expect(tooltip).toHaveCount(0)
})

test("a drawing offers the full search only for a missing cota after quick preparation", async (t) => {
  const page = await mount(t)
  await page.evaluate(() => {
    const review = window.review
    review.drawingIndex = { state: "empty", payload: {}, reviews: [] }
    review.drawingRequests = []
    review.prepareDrawing = async ({ fullOcr }) => {
      review.drawingRequests.push(fullOcr)
      const word = (text) => ({ id: text, text, method: "pdf", page: 1, box: [0, 0, 0.1, 0.1] })
      if (fullOcr) {
        await new Promise((resolve) => { review.finishDrawing = resolve })
      }
      review.drawingIndex = {
        state: "ready", reviews: [],
        payload: {
          signature: fullOcr ? {} : { search_mode: "vector_numbers" },
          words: fullOcr ? [word("N170"), word("N999")] : [word("N170")],
          balloons: [], notices: [],
        },
      }
      return review.drawingIndex
    }
  })
  await page.getByRole("button", { name: "Plano", exact: true }).click()
  const prepare = page.getByRole("button", { name: "Localizar cotas", exact: true })
  const search = page.getByRole("textbox", { name: "Buscar cota en el plano" })
  const expand = page.getByRole("button", { name: "Buscar esta cota en el plano completo" })
  await expect(prepare).toBeEnabled()
  await expect(search).toHaveCount(0)
  await expect(expand).toHaveCount(0)
  await prepare.click()
  await expect(search).toHaveValue("N170")
  await expect(prepare).toHaveCount(0)
  await expect(page.getByRole("status")).toHaveText("1 resultado")
  await expect(expand).toHaveCount(0)
  for (const query of ["", "pieza", "N"]) {
    await search.fill(query)
    await expect(expand).toHaveCount(0)
  }
  await search.fill("999")
  await expect(expand).toBeEnabled()
  assert.deepEqual(await page.evaluate(() => window.review.drawingRequests), [false])
  await expand.click()
  await expect(page.getByRole("button", { name: "Buscando en el plano completo…" })).toBeDisabled()
  await search.fill("N170")
  await expect(page.getByRole("status")).toHaveText("1 resultado")
  await page.evaluate(() => window.review.finishDrawing())
  await search.fill("N999")
  await expect(page.getByRole("status")).toHaveText("1 resultado")
  await search.fill("N888")
  await expect(page.getByRole("status")).toHaveText("0 resultados")
  await expect(expand).toHaveCount(0)
  assert.deepEqual(await page.evaluate(() => window.review.drawingRequests), [false, true])
})

for (const mobile of [false, true]) {
  test(`drawing results appear above the full-width plan (${mobile ? "mobile" : "desktop"})`, async (t) => {
    const page = await mount(
      t,
      mobile
        ? "/parts/part-one?cota=N170&view=correcciones&interval=03-05"
        : "/parts/part-one?cota=N170",
      mobile,
    )
    await page.getByRole("button", { name: "Plano", exact: true }).click()
    const search = page.getByRole("textbox", {
      name: "Buscar cota en el plano",
    })
    await expect(search).toHaveValue("N170")
    const results = page.getByRole("group", {
      name: "Coincidencias en el plano",
    })
    await expect(page.getByRole("status")).toHaveText("3 resultados")
    for (const label of [
      "N170 · OCR · sin verificar",
      "N170.5 · OCR · sin verificar",
      "N170.3 · Revisada",
    ])
      await expect(
        results.getByRole("button", { name: label, exact: true }),
      ).toBeVisible()
    assert.equal(await page.locator("aside").count(), 0)
    for (const text of [
      "Incluir subcotas",
      "Sin lectura",
      "Descargar original",
      "Número de esta ubicación",
      "Guardar revisión",
      "3 ubicaciones · plano 07",
    ]) {
      assert.equal(await page.getByText(text, { exact: true }).count(), 0)
    }
    const plan = page.getByRole("region", { name: "Plano de prueba" })
    const bounds = await plan.boundingBox()
    const resultBounds = await results.boundingBox()
    const searchBounds = await search.boundingBox()
    assert.ok(resultBounds.y + resultBounds.height <= bounds.y)
    assert.equal(searchBounds.x, bounds.x)
    assert.ok(Math.abs(searchBounds.width - bounds.width) <= 2)
    await results
      .getByRole("button", {
        name: "N170.5 · OCR · sin verificar",
        exact: true,
      })
      .click()
    await expect(plan).toHaveText("Plano · N170.5")
    assert.deepEqual(
      await page.evaluate(() => window.review.drawingFocus.box),
      [80, 100, 100, 120],
    )
    await results
      .getByRole("button", { name: "N170.3 · Revisada", exact: true })
      .click()
    await expect(plan).toHaveText("Plano · N170.3")
    assert.equal(await page.evaluate(() => window.review.drawingFocus.page), 2)
    await page.screenshot({
      path: path.join(
        artifacts,
        `drawing-${mobile ? "mobile" : "desktop"}.png`,
      ),
      fullPage: true,
    })
    await search.fill("N11")
    await expect(page.getByRole("status")).toHaveText("2 resultados")
    await results
      .getByRole("button", {
        name: "N113 · 2/2 · OCR · sin verificar",
        exact: true,
      })
      .click()
    assert.equal(
      await page.evaluate(() => window.review.drawingFocus.id),
      "113-copy",
    )
    await search.fill("999")
    await expect(page.getByRole("status")).toHaveText("0 resultados")
    assert.equal(await results.getByRole("button").count(), 0)
    await page.getByRole("button", { name: "Limpiar busqueda" }).click()
    await expect(search).toHaveValue("")
    await expect(results).toHaveCount(0)
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    )
    await page.evaluate(() => window.review.back())
    await expect(
      page.getByRole("combobox", { name: "Buscar cota" }),
    ).toHaveValue("N170")
    if (mobile)
      await expect(
        page.getByRole("button", { name: "Tramo intern.03 a intern.05" }),
      ).toHaveAttribute("aria-pressed", "true")
  })

  test(`drawing results state whether a location is reviewed, PDF text or unverified OCR (${mobile ? "mobile" : "desktop"})`, async (t) => {
    const page = await mount(t, "/parts/part-one?cota=N170", mobile)
    await page.evaluate(() => {
      window.evidenceDrawingWords = [
        {
          id: "pdf-text",
          page: 1,
          box: [400, 420, 420, 440],
          text: "N170.7",
          method: "pdf",
        },
        {
          id: "ocr-text",
          page: 1,
          box: [440, 460, 460, 480],
          text: "N170.8",
          method: "ocr",
        },
        {
          id: "pdf-reviewed",
          page: 2,
          box: [480, 500, 500, 520],
          text: "N170.9",
          method: "pdf",
        },
      ]
      window.evidenceDrawingReviews = [
        { candidate_id: "pdf-reviewed", label: "N170.6" },
      ]
    })
    await page.getByRole("button", { name: "Plano", exact: true }).click()
    const search = page.getByRole("textbox", {
      name: "Buscar cota en el plano",
    })
    await expect(search).toHaveValue("N170")
    const results = page.getByRole("group", {
      name: "Coincidencias en el plano",
    })
    await expect(page.getByRole("status")).toHaveText("6 resultados")
    for (const name of [
      "N170 · OCR · sin verificar",
      "N170.5 · OCR · sin verificar",
      "N170.8 · OCR · sin verificar",
      "N170.3 · Revisada",
      "N170.6 · Revisada",
      "N170.7 · Texto del PDF",
    ])
      await expect(
        results.getByRole("button", { name, exact: true }),
      ).toBeVisible()
    const notice = page.getByText(
      "Las lecturas OCR son propuestas automáticas sin verificar.",
    )
    // No explanatory text on the drawing (Eduard, 18/11/2026).
    await expect(notice).toHaveCount(0)
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    )
    // A review replaces the OCR reading (N178) and the PDF text (N170.9) it corrects.
    for (const query of ["N178", "N170.9"]) {
      await search.fill(query)
      await expect(page.getByRole("status")).toHaveText("0 resultados")
    }
    await search.fill("N170.7")
    await expect(page.getByRole("status")).toHaveText("1 resultado")
    await expect(
      results.getByRole("button", {
        name: "N170.7 · Texto del PDF",
        exact: true,
      }),
    ).toBeVisible()
    await expect(notice).toHaveCount(0)
    await search.fill("N170.3")
    await expect(page.getByRole("status")).toHaveText("1 resultado")
    await expect(
      results.getByRole("button", { name: "N170.3 · Revisada", exact: true }),
    ).toBeVisible()
    await expect(notice).toHaveCount(0)
  })

  test(`balloons numbered from the .icp of the drawing are told apart from OCR readings (${mobile ? "mobile" : "desktop"})`, async (t) => {
    const page = await mount(t, "/parts/part-one?cota=N170", mobile)
    await page.evaluate(() => {
      window.evidenceDrawingBalloons = [
        {
          id: "icp-drawn",
          page: 1,
          box: [400, 420, 420, 440],
          candidates: [{ label: "N113.1" }],
          method: "icp",
        },
        {
          id: "icp-clean",
          page: 1,
          box: [460, 480, 480, 500],
          candidates: [{ label: "N113.2" }],
          method: "icp",
          approximate: true,
        },
      ]
    })
    await page.getByRole("button", { name: "Plano", exact: true }).click()
    const search = page.getByRole("textbox", {
      name: "Buscar cota en el plano",
    })
    const results = page.getByRole("group", {
      name: "Coincidencias en el plano",
    })
    const ocrNotice = page.getByText(
      "Las lecturas OCR son propuestas automáticas sin verificar.",
    )
    const approximateNotice = page.getByText("Su posición es aproximada")
    await search.fill("N113.1")
    await expect(page.getByRole("status")).toHaveText("1 resultado")
    await expect(
      results.getByRole("button", {
        name: "N113.1 · Globo del plano (.icp)",
        exact: true,
      }),
    ).toBeVisible()
    // Its number is exact and a drawn balloon confirms its position: no warning.
    await expect(ocrNotice).toHaveCount(0)
    await expect(approximateNotice).toHaveCount(0)
    await search.fill("N113.2")
    await expect(
      results.getByRole("button", {
        name: "N113.2 · .icp · posición aproximada",
        exact: true,
      }),
    ).toBeVisible()
    await expect(approximateNotice).toHaveCount(0)
    await expect(ocrNotice).toHaveCount(0)
  })

  test(`reviews without a detected balloon remain searchable at their saved positions (${mobile ? "mobile" : "desktop"})`, async (t) => {
    const page = await mount(t, "/parts/part-one?cota=N170", mobile)
    await page.evaluate(() => {
      window.evidenceDrawingWords = [
        {
          id: "misread-text",
          page: 2,
          box: [0.2, 0.3, 0.25, 0.35],
          text: "?",
          method: "pdf",
        },
      ]
      window.evidenceDrawingReviews = [
        {
          candidate_id: "old-a",
          label: "N170.11",
          page: 3,
          box: [0.1, 0.2, 0.15, 0.25],
        },
        {
          candidate_id: "old-b",
          label: "N170.12",
          page: 4,
          box: [0.6, 0.7, 0.65, 0.75],
        },
        {
          candidate_id: "misread-text",
          label: "N170.13",
          page: 2,
          box: [0.2, 0.3, 0.25, 0.35],
        },
      ]
    })
    await page.getByRole("button", { name: "Plano", exact: true }).click()
    const search = page.getByRole("textbox", {
      name: "Buscar cota en el plano",
    })
    for (const [label, id, number, box] of [
      ["N170.11", "old-a", 3, [0.1, 0.2, 0.15, 0.25]],
      ["N170.12", "old-b", 4, [0.6, 0.7, 0.65, 0.75]],
      ["N170.13", "misread-text", 2, [0.2, 0.3, 0.25, 0.35]],
    ]) {
      await search.fill(label)
      await expect(page.getByRole("status")).toHaveText("1 resultado")
      // A single match is framed on the drawing at once, without a button to press.
      await expect(
        page.getByRole("button", { name: `${label} · Revisada`, exact: true }),
      ).not.toBeInViewport()
      await page.waitForFunction(
        (expected) => window.review.drawingFocus?.id === expected,
        id,
      )
      const focus = await page.evaluate(() => window.review.drawingFocus)
      assert.equal(focus.id, id)
      assert.equal(focus.page, number)
      assert.deepEqual(focus.box, box)
    }
  })
}
