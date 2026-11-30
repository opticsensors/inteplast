import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { type ReactNode, useEffect, useMemo, useState } from "react"
import { ApiError, EvidenceService, type FilePublic } from "@/client"
import { SearchField } from "@/components/Common/SearchField"
import { SearchToolbar } from "@/components/Common/SearchToolbar"
import { Button } from "@/components/ui/button"
import { fileErrorMessage } from "@/hooks/useFileAccess"
import { matchesCotaPrefix, normalizeCota } from "./drawingSearchHelpers"
import PdfViewer from "./PdfViewer"

export type DrawingFocus = { id: string; page: number; box: number[] }
/**
 * A human review prevails over everything else. A balloon numbered from the drawing's
 * infra-CONVERT project (.icp) is exact; its position is only approximate when no drawn
 * balloon confirms it.
 */
type Origin = "review" | "pdf" | "icp" | "icp_approximate" | "ocr"
const ORIGIN_LABELS: Record<Origin, string> = {
  review: "Revisada",
  pdf: "Texto del PDF",
  icp: "Globo del plano (.icp)",
  icp_approximate: ".icp · posición aproximada",
  ocr: "OCR · sin verificar",
}
type Candidate = DrawingFocus & {
  candidates?: { label: string }[]
  text?: string
  method?: string
  approximate?: boolean
}
type Index = {
  signature?: { search_mode?: string }
  balloons: Candidate[]
  words: Candidate[]
  notices: string[]
}

export default function DrawingSearch({
  file,
  title,
  initialQuery = "",
  searchAction,
  onQueryChange,
  allowedCotas,
  context,
  searchFilters,
}: {
  file: FilePublic
  title: string
  initialQuery?: string
  searchAction?: ReactNode
  onQueryChange?: (query: string) => void
  allowedCotas?: string[]
  context?: string
  searchFilters?: ReactNode
}) {
  const client = useQueryClient()
  const [query, setQuery] = useState(initialQuery)
  const [selectedId, setSelectedId] = useState("")
  const key = ["drawing-index", file.id, file.version]
  const index = useQuery({
    queryKey: key,
    queryFn: () => EvidenceService.readDrawingIndex({ fileId: file.id }),
    refetchInterval: (q) =>
      ["queued", "processing"].includes(q.state.data?.state ?? "")
        ? q.state.data?.payload?.balloons
          ? 15000
          : 2000
        : false,
    retry: false,
  })
  const prepare = useMutation({
    mutationFn: (fullOcr: boolean) =>
      EvidenceService.indexDrawing({ fileId: file.id, fullOcr }),
    retry: (attempt, error) =>
      error instanceof ApiError && error.status === 429 && attempt < 60,
    retryDelay: 3000,
    onSuccess: () => client.invalidateQueries({ queryKey: key }),
  })
  const data = Array.isArray(index.data?.payload?.balloons)
    ? (index.data.payload as Index)
    : undefined
  const results = useMemo(() => {
    if (!data || !query.trim()) return []
    const reviews = new Map(
      (index.data?.reviews ?? []).map((r) => [r.candidate_id, r]),
    )
    const candidateIds = new Set(
      [...data.balloons, ...data.words].map((candidate) => candidate.id),
    )
    const needle = normalizeCota(query)
    return [
      ...data.balloons,
      ...data.words.filter(
        (word) =>
          reviews.has(word.id) ||
          (/^N?\d+(?:\.\d+)?$/.test((word.text ?? "").trim()) &&
            (word.method === "pdf" || /^N\d/.test(word.text ?? ""))),
      ),
      // A detector update must not hide a human review without a unique match.
      ...[...reviews.values()]
        .filter((review) => !candidateIds.has(review.candidate_id))
        .map(
          (review): Candidate => ({
            id: review.candidate_id,
            page: review.page,
            box: review.box,
          }),
        ),
    ]
      .flatMap((candidate) => {
        const review = reviews.get(candidate.id)
        const labels = review
          ? [review.label]
          : (candidate.candidates?.map((item) => item.label) ?? [
              normalizeCota(candidate.text ?? ""),
            ])
        const matches = labels.filter(
          (label) =>
            matchesCotaPrefix(label, needle) &&
            (!allowedCotas ||
              allowedCotas.some(
                (code) => label === code || label.startsWith(`${code}.`),
              )),
        )
        const origin: Origin = review
          ? "review"
          : candidate.method === "pdf"
            ? "pdf"
            : candidate.method === "icp"
              ? candidate.approximate
                ? "icp_approximate"
                : "icp"
              : "ocr"
        return matches.length
          ? [
              {
                ...candidate,
                label: matches.join(" / "),
                exact: matches.includes(needle),
                origin,
              },
            ]
          : []
      })
      .sort(
        (a, b) =>
          Number(b.exact) - Number(a.exact) ||
          a.page - b.page ||
          a.box[1] - b.box[1],
      )
  }, [data, index.data?.reviews, query, allowedCotas])
  const selected =
    results.find((result) => result.id === selectedId) ?? results[0]
  // biome-ignore lint/correctness/useExhaustiveDependencies: Each document starts with its own search.
  useEffect(() => {
    setQuery(initialQuery)
    setSelectedId("")
  }, [initialQuery, file.id])
  const working =
    prepare.isPending ||
    ["queued", "processing"].includes(index.data?.state ?? "")
  const needle = normalizeCota(query)
  const offerFullSearch =
    data?.signature?.search_mode === "vector_numbers" &&
    results.length === 0 &&
    /^N\d+(?:\.\d+)?$/.test(needle) &&
    (!allowedCotas ||
      allowedCotas.some(
        (code) =>
          matchesCotaPrefix(code, needle) ||
          needle.startsWith(`${normalizeCota(code)}.`),
      ))
  const changeQuery = (value: string) => {
    setQuery(value)
    setSelectedId("")
    onQueryChange?.(value)
  }
  return (
    <div className="flex flex-col gap-3">
      <SearchToolbar action={searchAction}>
        {data ? (
          <SearchField
            aria-label="Buscar cota en el plano"
            placeholder="Buscar cota por número…"
            value={query}
            onValueChange={changeQuery}
            onClear={() => changeQuery("")}
          />
        ) : (
          <Button
            variant="outline"
            size="sm"
            disabled={working || index.isPending}
            onClick={() => prepare.mutate(false)}
          >
            {index.data?.state === "queued"
              ? "En cola…"
              : working
                ? "Localizando cotas…"
                : "Localizar cotas"}
          </Button>
        )}
      </SearchToolbar>
      {data && searchFilters}
      {context && <p className="text-sm text-muted-foreground">{context}</p>}
      {offerFullSearch && (
        <div>
          <Button
            variant="outline"
            size="sm"
            disabled={working}
            onClick={() => prepare.mutate(true)}
          >
            {working
              ? "Buscando en el plano completo…"
              : "Buscar esta cota en el plano completo"}
          </Button>
        </div>
      )}
      {(index.error || prepare.error) && (
        <p role="alert" className="text-sm text-destructive">
          {fileErrorMessage(index.error || prepare.error)}
        </p>
      )}
      {index.data?.message && (
        <p className="text-sm text-muted-foreground">{index.data.message}</p>
      )}
      {data && working && query.trim() && !results.length && (
        <p className="text-sm text-muted-foreground">
          Puedes buscar entre las cotas ya localizadas mientras se lee el resto
          del plano.
        </p>
      )}
      {data && query.trim() && (
        <div className="flex flex-wrap items-start gap-3">
          {/* The box on the drawing says it all: the count and origins are only read
              aloud, and the buttons show up only to move between several matches. */}
          <output className="sr-only">
            {results.length} {results.length === 1 ? "resultado" : "resultados"}
          </output>
          <fieldset
            className={
              results.length > 1
                ? "flex max-h-28 min-w-0 flex-1 flex-wrap gap-2 overflow-y-auto p-1"
                : "sr-only"
            }
          >
            <legend className="sr-only">Coincidencias en el plano</legend>
            {results.map((result) => {
              const repeated = results.filter(
                (item) => item.label === result.label,
              )
              const label =
                repeated.length > 1
                  ? `${result.label} · ${repeated.findIndex((item) => item.id === result.id) + 1}/${repeated.length}`
                  : result.label
              return (
                <Button
                  key={result.id}
                  type="button"
                  variant={result.id === selected?.id ? "secondary" : "outline"}
                  size="sm"
                  onClick={() => setSelectedId(result.id)}
                  aria-pressed={result.id === selected?.id}
                  aria-label={`${label} · ${ORIGIN_LABELS[result.origin]}`}
                  title={`Página ${result.page}`}
                >
                  {label}
                </Button>
              )
            })}
          </fieldset>
        </div>
      )}
      <PdfViewer file={file} title={title} focus={selected} />
      {data?.notices?.length ? (
        <details className="text-xs text-muted-foreground">
          <summary className="cursor-pointer">
            Notas de lectura ({data.notices.length})
          </summary>
          {data.notices.map((notice) => (
            <p className="mt-1" key={notice}>
              {notice}
            </p>
          ))}
        </details>
      ) : null}
    </div>
  )
}
