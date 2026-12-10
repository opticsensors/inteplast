import type { ReactNode } from "react"
import type {
  CharacteristicPublic,
  CorrectionText,
  MetrologyFeature,
} from "@/client"
import { FilterSelect } from "@/components/Common/FilterSelect"
import { SearchToolbar } from "@/components/Common/SearchToolbar"
import { Button } from "@/components/ui/button"
import { CorrectionDetails } from "./Corrections"
import { CotaChoices } from "./CotaChoices"
import { CotaSearch } from "./CotaSearch"
import {
  consultationEntries,
  consultationScope,
  hasFeatureFilters,
} from "./consultationEntries"
import { correctionTimeline } from "./correctionTimeline"
import { DrawingToggle } from "./DrawingToggle"
import {
  MeasurementPlot,
  type PlotLine,
  type PlotPoint,
} from "./MeasurementPlot"
import {
  findEntries,
  type PartSearch,
  selectEvaluation,
  visibleCavities,
} from "./measurementSelection"
import { usableMeasurement, type Entry, type Study } from "./types"

export function Measurements({
  study,
  search,
  onChange,
  onDrawing,
  onSource,
  characteristics = [],
  measuredChoices,
  correctionTexts = [],
  features = [],
  status,
  filters,
  partSelected = true,
}: {
  study?: Study
  measuredChoices?: Study["measured_choices"]
  characteristics?: CharacteristicPublic[]
  correctionTexts?: CorrectionText[]
  features?: MetrologyFeature[]
  status?: string | null
  filters?: ReactNode
  partSelected?: boolean
  search: PartSearch
  onChange: (values: Partial<PartSearch>, replace?: boolean) => void
  onDrawing?: (code: string) => void
  onSource?: (point: PlotPoint, cavity: string) => void
}) {
  const scope = consultationScope(features, search)
  const filtered = hasFeatureFilters(search)
  const loaded = new Map(study?.catalog.entries.map(entry => [entry.id, entry]))
  const entries: Entry[] = measuredChoices === undefined
    ? consultationEntries(study, characteristics, scope)
    : measuredChoices.map(choice => {
        const detail = loaded.get(choice.id)
        const series = detail?.series.filter(s => Object.values(s.records).some(samples =>
          Object.values(samples).some(r => typeof r?.value === "number" && usableMeasurement(r))
        )) ?? []
        return { kind: "dimension", actions: [], reviewed_case: null, ...detail,
          ...choice, revision: study?.measurement_revision, series }
      }).sort((a,b) => a.id.localeCompare(b.id, "es", { numeric: true }))
  const entry = search.cota
    ? entries.find(
        (item) =>
          item.id === search.cota || item.numbers.includes(search.cota!),
      )
    : undefined
  const code = search.cota ?? ""
  const revisionMatches =
    !search.revision || search.revision === study?.measurement_revision
  const selection =
    entry && revisionMatches ? selectEvaluation(entry, search) : undefined
  const selected = selection?.selected
  const correctionMode = search.view === "correcciones"
  const visible = visibleCavities(study?.cavities ?? [], search.cavities)
  const recordedSamples = new Set(
    entry?.series.flatMap((series) =>
      Object.values(series.records).flatMap((records) => Object.keys(records)),
    ),
  )
  const timelineSamples = (study?.samples ?? []).filter(
    (sample) => recordedSamples.has(sample),
  )
  const samples = timelineSamples.filter(sample => visible.some(cavity => {
    const point = selected?.series.records[cavity]?.[sample]
    return Number.isFinite(point?.value) && usableMeasurement(point)
  }))
  const positions = new Map(samples.map((sample, index) => [sample, index]))
  const intervals =
    study && entry && selected
      ? correctionTimeline({ ...study, samples: timelineSamples }, entry, selected)
      : []
  const plotIntervals = intervals.flatMap(interval => {
    const from = positions.get(interval.before)
    const to = positions.get(interval.after)
    return from === undefined || to === undefined ? [] : [{ ...interval, from, to }]
  })
  const interval =
    intervals.find((item) => item.id === search.interval) ??
    intervals.find((item) => item.comparison) ??
    intervals.find((item) => item.actions.length) ??
    intervals[0]
  const labels = samples.map((sample) => `intern.${sample}`)
  const lines: PlotLine[] = (study?.cavities ?? []).map((cavity) => ({
    name: cavity,
    points: samples.map((sample) => selected?.series.records[cavity]?.[sample]),
  }))
  const drawingCode = entry?.numbers.includes(code)
    ? code
    : (entry?.numbers[0] ?? code)
  const choose = (cota: string) =>
    onChange({
      cota,
      q: cota,
      revision: entries.find((item) => item.id === cota)?.revision,
      element: undefined,
      height: undefined,
      evaluation: undefined,
      interval: undefined,
      action: undefined,
    })
  return (
    <div className="space-y-5">
      <SearchToolbar
        action={
          <DrawingToggle
            disabled={!onDrawing || entry?.kind === "diagnostic"}
            onClick={() => onDrawing?.(drawingCode)}
          />
        }
      >
        <CotaSearch
          disabled={!partSelected}
          allowUnknown={!filtered && measuredChoices === undefined}
          entries={entries}
          query={search.q ?? code}
          onQuery={(q) => onChange({ q }, true)}
          onSelect={choose}
        />
      </SearchToolbar>
      {filters}
      <div className="flex justify-start">
        <Button
          size="sm"
          variant={correctionMode ? "secondary" : "outline"}
          aria-pressed={correctionMode}
          disabled={!interval && !correctionMode}
          onClick={() =>
            onChange({
              cota: code,
              interval: interval?.id,
              view: correctionMode ? undefined : "correcciones",
            })
          }
        >
          Correcciones
        </Button>
      </div>
      {(scope || !code) && (search.q?.trim() || measuredChoices !== undefined) && entries.length > 0 && (
        <CotaChoices
          key={`${search.feature ?? "all"}-${code ? "selected" : (search.q ?? "")}`}
          entries={code ? entries : findEntries(entries, search.q ?? "")}
          selected={code}
          onSelect={choose}
        />
      )}
      {!code && partSelected && entries.length > 0 ? (
        <section
          className="space-y-3 rounded-lg border p-4 sm:p-5"
          aria-label="Evolución de mediciones"
        >
          <MeasurementPlot empty labels={labels} lines={[]} visible={[]} />
        </section>
      ) : !entry || !selected ? (
        <div className="rounded-lg border p-8 text-center text-sm text-muted-foreground">
          {!partSelected
            ? "Selecciona una pieza para consultar sus cotas."
            : status && !entries.length
              ? status
              : scope === null
                ? "Este feature no está asociado a esta pieza."
                : scope && !entries.length
                  ? "Este feature está presente en la pieza, pero todavía no tiene cotas vinculadas."
                  : filtered && code && !entry
                    ? "Esta cota no está vinculada a los filtros seleccionados."
                    : code && !revisionMatches
                      ? "No hay mediciones de esta cota para la revisión vinculada. Puedes consultarla en el plano."
                      : code
                        ? "Esta cota no tiene mediciones incorporadas. Puedes consultarla en el plano."
                        : entries.length
                          ? "Selecciona una cota para consultar sus mediciones."
                          : status ||
                            "Todavía no hay cotas disponibles para esta pieza."}
        </div>
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            {selection!.elements.length > 1 && (
              <FilterSelect
                label="Elemento"
                value={selected.element}
                options={selection!.elements.map((value) => ({
                  value,
                  label: value,
                }))}
                onChange={(element) =>
                  onChange(
                    {
                      cota: code,
                      element,
                      interval: correctionMode ? interval?.id : search.interval,
                    },
                    true,
                  )
                }
              />
            )}
            {selected.height && selection!.heights.length > 1 && (
              <FilterSelect
                label="Altura"
                value={selected.height}
                options={selection!.heights.map((value) => ({
                  value,
                  label: `${value.replace(".", ",")} mm`,
                }))}
                onChange={(height) =>
                  onChange(
                    {
                      cota: code,
                      element: selected.element,
                      height,
                      interval: correctionMode ? interval?.id : search.interval,
                    },
                    true,
                  )
                }
              />
            )}
            {selection!.evaluations.length > 1 && (
              <FilterSelect
                label="Evaluación"
                value={selected.metric}
                options={selection!.evaluations.map((item) => ({
                  value: item.metric,
                  label: item.label,
                }))}
                onChange={(evaluation) =>
                  onChange(
                    {
                      cota: code,
                      element: selected.element,
                      height: selected.height || undefined,
                      evaluation,
                      interval: correctionMode ? interval?.id : search.interval,
                    },
                    true,
                  )
                }
              />
            )}
          </div>
          <section
            className="space-y-3 rounded-lg border p-4 sm:p-5"
            aria-label={
              correctionMode
                ? "Evolución con correcciones"
                : "Evolución de mediciones"
            }
          >
            <MeasurementPlot
              key={`${code}-${selected.series.id}`}
              labels={labels}
              lines={lines}
              unit={selected.series.unit}
              visible={visible}
              onSource={onSource}
              intervals={plotIntervals}
              selectedInterval={correctionMode ? interval?.id : undefined}
              onInterval={(id) =>
                onChange(
                  { view: "correcciones", interval: id, action: undefined },
                  correctionMode,
                )
              }
              onVisible={(names) =>
                onChange({ cota: code, cavities: names.join(",") }, true)
              }
            />
          </section>
          {correctionMode && interval && (
            <CorrectionDetails
              interval={interval}
              cota={entry.id}
              revision={study!.measurement_revision}
              correctionTexts={correctionTexts}
              evaluation={selected}
              cavities={study?.cavities ?? []}
              visible={visible}
              onVisible={(names) =>
                onChange({ cavities: names.join(",") }, true)
              }
              actionId={search.action}
              onAction={(action) => onChange({ action }, true)}
            />
          )}
        </>
      )}
    </div>
  )
}
