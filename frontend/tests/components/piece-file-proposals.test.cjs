const assert = require("node:assert/strict")
const path = require("node:path")
const { test } = require("node:test")
const { buildSync } = require("esbuild")

const result = buildSync({
  entryPoints: [
    path.resolve(__dirname, "../../src/components/Parts/pieceFileDrafts.ts"),
  ],
  bundle: true,
  write: false,
  platform: "node",
  format: "cjs",
  tsconfig: path.resolve(__dirname, "../../tsconfig.json"),
})
const compiled = { exports: {} }
new Function("module", "exports", "require", result.outputFiles[0].text)(
  compiled,
  compiled.exports,
  require,
)
const { discoveredFiles, refreshDesignFiles } = compiled.exports

test("refreshing design replaces a removed primary, updates versions and keeps manual attachments", () => {
  const files = [
    { key: "old", originalPath: "p/old.step", primary: true, kind: "part" },
    { key: "base", originalPath: "p/base.step", file_id: "base", name: "Base", primary: false, kind: "part" },
    { key: "notes", file_id: "notes", name: "Notes", kind: "document", primary: false },
  ]
  const proposal = { existing_part: {}, references: [{
    kind: "part", refresh_design: true, include_candidates: true,
    obsolete_paths: ["p/old.step"], path: "p/base.step", source_version: "v2",
    candidates: [{ path: "p/base.step", source_version: "v2" }],
  }] }
  const refreshed = refreshDesignFiles(files, proposal)
  assert.deepEqual(refreshed.map((f) => f.key), ["base", "notes"])
  assert.deepEqual(compiled.exports.fileRequest(refreshed), [
    { kind: "part", path: "p/base.step", name: "Base", source_version: "v2", primary: true },
    { kind: "document", file_id: "notes", name: "Notes", primary: false },
  ])
  assert.deepEqual(refreshDesignFiles(refreshed, proposal), refreshed)
})

test("only an edited CAD or scan with one file becomes the primary automatically", () => {
  const rows = [
    { kind: "part", key: "base", primary: false },
    { kind: "part", key: "lid", primary: false },
    { kind: "scan", key: "scan", primary: false },
    { kind: "drawing", key: "plan", primary: false },
  ]
  const primaries = (files, ...kinds) =>
    compiled.exports.normalizePrimaries(files, ...kinds).filter((f) => f.primary).map((f) => f.key)
  assert.deepEqual(primaries(rows, "part"), [])
  assert.deepEqual(primaries(rows, "scan"), ["scan"])
  assert.deepEqual(primaries(rows.slice(1), "part", "drawing"), ["lid"])
})

test("a new folder retains ambiguous drawings without a primary through editing", () => {
  const files = discoveredFiles({
    references: [
      {
        kind: "drawing",
        path: null,
        candidates: [{ path: "p/base.pdf" }, { path: "p/tapa.pdf" }],
      },
    ],
  })
  assert.deepEqual(
    compiled.exports.normalizePrimaries(files).map((f) => [f.path, f.primary]),
    [
      ["p/base.pdf", false],
      ["p/tapa.pdf", false],
    ],
  )
})

test("all drawing candidates are proposed, with one chosen primary and no duplication", () => {
  const files = discoveredFiles({
    references: [
      {
        kind: "drawing",
        path: "9000/tapa.pdf",
        source_version: "v2",
        candidates: [
          { path: "9000/base.pdf", source_version: "v1" },
          { path: "9000/tapa.pdf", source_version: "v2" },
        ],
      },
      {
        kind: "part",
        path: "9000/part.step",
        candidates: [{ path: "9000/other.step" }],
      },
    ],
  })
  assert.deepEqual(
    files.filter((f) => f.kind === "drawing").map((f) => [f.path, f.primary]),
    [
      ["9000/tapa.pdf", true],
      ["9000/base.pdf", false],
    ],
  )
  assert.equal(files.filter((f) => f.kind === "part").length, 1)
})

test("explicitly removed drawings are not restored from candidates", () => {
  assert.deepEqual(
    discoveredFiles({
      existing_part: { id: "existing" },
      references: [
        {
          kind: "drawing",
          path: null,
          candidates: [{ path: "9000/base.pdf" }],
        },
      ],
    }),
    [],
  )
})
