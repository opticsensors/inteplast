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
import { correctionTimeline, proposalParagraphs } from "./correctionTimeline"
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
  componentKey,
  correctionTexts = [],
  features = [],
  status,
  filters,
  partSelected = true,
}: {
  study?: Study
  componentKey?: string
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
  const choices = new Map(measuredChoices?.map(choice => [choice.id, choice]))
  const revision = study?.measurement_revision ?? search.revision
  const notes = correctionTexts.filter(note => note.revision === revision && note.text.trim())
  if (measuredChoices !== undefined) {
    for (const item of loaded.values()) {
      if (item.kind === "diagnostic" || !item.numbers.length) continue
      if ((item.reviewed_case && study?.cases[item.reviewed_case]) ||
          item.actions.some(id => study?.actions[id] || study?.action_index[id])) {
        choices.set(item.id, item)
      }
    }
    for (const note of notes) {
      if (!choices.has(note.cota)) choices.set(note.cota, loaded.get(note.cota) ??
        { id: note.cota, numbers: note.cota.split("/"), title: note.cota })
    }
  }
  const entries: Entry[] = measuredChoices === undefined
    ? consultationEntries(study, characteristics, scope)
    : Array.from(choices.values()).filter(choice => !componentKey || choice.numbers.some(n => n.startsWith(componentKey + ":"))).map(choice => {
        const detail = loaded.get(choice.id)
        const series = detail?.series.filter(s => Object.values(s.records).some(samples =>
          Object.values(samples).some(r => typeof r?.value === "number" && usableMeasurement(r))
        )) ?? []
        return { kind: "dimension", actions: [], reviewed_case: null, ...detail,
          ...choice, revision, series }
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
  const caseDetail = entry?.reviewed_case ? study?.cases[entry.reviewed_case] : undefined
  const correctionNotes = entry ? notes.filter(note => note.cota === entry.id) : []
  const actionIds = new Set([...(entry?.actions ?? []), ...(caseDetail?.actions ?? [])])
  const correctionActions = [...actionIds].flatMap(id => {
    const action = study?.actions[id] ?? study?.action_index[id]
    return action ? [action] : []
  })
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
      q: componentKey ? cota.split(componentKey + ":").join("") : cota,
      componente: componentKey,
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
      {measuredChoices === undefined && (scope || !code) && search.q?.trim() && entries.length > 0 && (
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
      ) : entry && !selected && (caseDetail || correctionActions.length > 0 || correctionNotes.length > 0) ? (
        <section aria-label="Correcciones de la cota" className="space-y-3 rounded-lg border p-4">
          <h3 className="font-semibold">Correcciones · {entry.id}</h3>
          {caseDetail && <p>{caseDetail.description || caseDetail.title}</p>}
          {correctionNotes.map(note => <p key={JSON.stringify([note.before, note.after, note.action])}>
            {note.before} → {note.after} · {note.text}
          </p>)}
          {correctionActions.map(action => <div key={action.id}>
            <strong>{action.title || action.id}</strong>
            {proposalParagraphs(action).map((text, i) => <p key={i}>{text}</p>)}
            {action.images.map(image => <img key={image.url} src={image.url} alt={image.label} />)}
          </div>)}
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
        </>
      )}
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
          {correctionMode && interval && entry && selected && study && (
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
    </div>
  )
}
