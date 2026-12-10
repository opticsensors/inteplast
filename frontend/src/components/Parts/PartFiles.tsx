import type { ComponentDefinition } from "@/client"
import { Link } from "@tanstack/react-router"
import { FolderOpen, Loader2, Plus, Trash2 } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { preloadStepViewer } from "@/components/Features/lazyStepCoverCanvas"
import { Button } from "@/components/ui/button"
import { fileErrorMessage } from "@/hooks/useFileAccess"
import { pickSourcePath } from "@/lib/sourcePicker"
import { formatFileSize } from "@/utils"
import { galleryLabels, isFolderAttachment } from "./AttachmentActions"
import {
  FILE_ICONS,
  FILE_LABELS,
  type FileDraft,
  guessFileKind,
  isCadOrScan,
  newFileKey,
  normalizePrimaries,
  PRIMARY_KINDS,
} from "./pieceFileDrafts"

export function PartFiles({
  files,
  components = [],
  folder,
  partId,
  editing,
  disabled,
  onChange,
  onPickingChange,
}: {
  components?: ComponentDefinition[]
  files: FileDraft[]
  folder: string
  partId?: string
  editing: boolean
  disabled: boolean
  onChange: (files: FileDraft[]) => void
  onPickingChange: (value: boolean) => void
}) {
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState("")
  const picker = useRef<AbortController | null>(null)
  useEffect(() => () => picker.current?.abort(), [])
  const choose = async (current?: FileDraft, kind?: FileDraft["kind"]) => {
    const controller = new AbortController()
    picker.current = controller
    setBusy(current?.key ?? "new")
    onPickingChange(true)
    setError("")
    try {
      const path = await pickSourcePath(
        "file",
        controller.signal,
        folder || undefined,
      )
      if (!path || controller.signal.aborted) return
      if (!folder || !path.startsWith(`${folder}/`))
        throw new Error(
          "Selecciona un archivo dentro de la carpeta de esta pieza.",
        )
      if (
        files.some(
          (file) =>
            (file.path ?? file.originalPath) === path &&
            file.key !== current?.key,
        )
      )
        throw new Error("Este fichero ya está añadido.")
      const filename = path.split("/").pop()!
      const draft: FileDraft = current
        ? {
            ...current,
            path,
            file_id: undefined,
            file: undefined,
            originalPath: undefined,
            source_version: null,
            name:
              isCadOrScan(current.kind) ||
              current.name ===
                (current.file?.filename ?? current.path?.split("/").pop())
                ? filename
                : current.name,
          }
        : {
            key: newFileKey(),
            path,
            kind: kind ?? guessFileKind(path),
            name: filename,
            primary: !files.some(
              (file) => file.kind === (kind ?? guessFileKind(path)),
            ),
          }
      onChange(
        normalizePrimaries(
          current
            ? files.map((file) => (file.key === current.key ? draft : file))
            : [...files, draft],
          draft.kind,
        ),
      )
    } catch (error) {
      if (!controller.signal.aborted) setError(fileErrorMessage(error))
    } finally {
      picker.current = null
      setBusy(null)
      onPickingChange(false)
    }
  }
  const multiple = components.length >= 2
  const owner = (file: FileDraft) => components.find(c => c.files?.some(f =>
    folder + "/" + f.path === (file.path ?? file.originalPath)))
  const locked = disabled || busy !== null
  return (
    <div id="archivos" className="scroll-mt-4 space-y-2">
      {files.map((file) => {
        if (!editing && partId && isFolderAttachment(file.kind)) return null
        const Icon = FILE_ICONS[file.kind]
        const component = multiple ? owner(file) : undefined
        const label = FILE_LABELS[file.kind] + (component ? ` (${component.name})` : "")
        const fileType = (
          <span className="flex min-h-8 min-w-0 items-center gap-2 px-1 font-medium">
            <Icon
              aria-hidden="true"
              className="size-5 shrink-0 text-muted-foreground"
            />
            <span className="truncate">{label}</span>
          </span>
        )
        return (
          <fieldset
            key={file.key}
            disabled={locked}
            aria-label={`Fichero ${label}`}
            className="flex min-w-0 items-center gap-1 rounded-md border px-1.5 py-1.5 text-sm"
          >
            <div className="min-w-0 flex-1">
              {!editing && file.file && partId ? (
                <Link
                  to="/parts/$partId/fichero/$fileId"
                  params={{ partId, fileId: file.file.id }}
                  onPointerEnter={
                    file.kind === "part" ? preloadStepViewer : undefined
                  }
                  onFocus={file.kind === "part" ? preloadStepViewer : undefined}
                  aria-description={file.name}
                  className="block rounded-sm hover:underline focus-visible:outline-2 focus-visible:outline-ring"
                >
                  {fileType}
                </Link>
              ) : (
                fileType
              )}
            </div>
            {file.file && (
              <span className="shrink-0 self-center px-1 text-xs tabular-nums text-muted-foreground">
                {formatFileSize(file.file.size)}
              </span>
            )}
            {editing ? (
              <>
                <Button
                  type="button"
                  variant="outline"
                  size="icon"
                  className="size-7 shrink-0"
                  disabled={locked || !folder}
                  title={`Cambiar ${label}`}
                  aria-label={`Cambiar ${label}`}
                  onClick={() => void choose(file)}
                >
                  {busy === file.key ? (
                    <Loader2 className="size-3.5 animate-spin" />
                  ) : (
                    <FolderOpen className="size-3.5" />
                  )}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  className="size-7 shrink-0 text-destructive"
                  title={`Quitar ${label}`}
                  aria-label={`Quitar ${label}`}
                  onClick={() =>
                    onChange(
                      normalizePrimaries(
                        files.filter((row) => row.key !== file.key),
                        file.kind,
                      ),
                    )
                  }
                >
                  <Trash2 className="size-3.5" />
                </Button>
              </>
            ) : null}
          </fieldset>
        )
      })}
      {multiple && !editing && partId && components.flatMap(component => (["part", "drawing"] as const)
        .filter(kind => !files.some(file => file.kind === kind && owner(file)?.key === component.key))
        .map(kind => {
          const label = `${FILE_LABELS[kind]} (${component.name})`
          const Icon = FILE_ICONS[kind]
          return <Link key={label} to="/parts/$partId/fichero/$fileId"
            params={{ partId, fileId: kind }} search={{ componente: component.key }}
            className="flex min-h-11 w-full items-center gap-2 rounded-md border px-2.5 text-sm font-medium">
            <Icon className="size-5 text-muted-foreground" />{label}
          </Link>
        }))}
      {editing &&
        PRIMARY_KINDS.filter(
          (kind) => !files.some((file) => file.kind === kind),
        ).map((kind) => {
          const Icon = FILE_ICONS[kind]
          return (
            <div
              key={kind}
              className="flex min-w-0 items-center gap-2 rounded-md border px-2 py-1.5 text-sm"
            >
              <Icon className="size-5 shrink-0 text-muted-foreground" />
              <div className="flex min-w-0 flex-1 items-center gap-2">
                <p className="shrink-0 font-medium">{FILE_LABELS[kind]}</p>
                <p className="truncate text-xs text-muted-foreground">
                  Sin archivo
                </p>
              </div>
              <Button
                type="button"
                variant="outline"
                size="icon"
                className="size-7 shrink-0"
                aria-label={`Añadir ${FILE_LABELS[kind]}`}
                disabled={locked || !folder}
                onClick={() => void choose(undefined, kind)}
              >
                <FolderOpen className="size-3.5" />
              </Button>
            </div>
          )
        })}
      {!editing &&
        partId &&
        (["mold", "moldflow", "scan"] as const).map((kind) => {
          const Icon = FILE_ICONS[kind]
          const groups = multiple && kind === "scan" ? components : [undefined]
          return groups.map(component => (
            <Link
              key={kind + (component?.key ?? "")}
              search={component ? { componente: component.key } : {}}
              to="/parts/$partId/galeria/$kind"
              params={{ partId, kind }}
              className="flex min-h-11 items-center gap-2 rounded-md border px-2.5 py-1.5 text-sm font-medium hover:bg-muted/40"
            >
              <Icon className="size-5 shrink-0 text-muted-foreground" />
              {galleryLabels[kind]}{component && ` (${component.name})`}
            </Link>
          ))
        })}
      {!files.length && !editing && !partId && (
        <p className="text-sm text-muted-foreground">Sin archivos añadidos.</p>
      )}
      {editing && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={locked || !folder}
          onClick={() => void choose()}
        >
          {busy === "new" ? (
            <Loader2 className="mr-1 size-3.5 animate-spin" />
          ) : (
            <Plus className="mr-1 size-3.5" />
          )}
          Añadir fichero
        </Button>
      )}
      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}
