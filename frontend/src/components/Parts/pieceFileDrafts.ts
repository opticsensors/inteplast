import { FileText } from "lucide-react"
import type {
  FilePublic,
  FolderDiscovery,
  PartDetailPublic,
  PartFileInput,
} from "@/client"
import { ASSET_ICONS, ASSET_KIND_LABELS } from "@/components/Features/constants"

export const FILE_LABELS = {
  ...ASSET_KIND_LABELS,
  document: "Documento / Otro",
  header_excel: "Excel de cabecera",
}
export const FILE_ICONS = { ...ASSET_ICONS, document: FileText, header_excel: FileText }
export const PRIMARY_KINDS = ["part", "scan", "mold", "drawing"] as const
export const canBePrimary = (kind: PartFileInput["kind"]) =>
  PRIMARY_KINDS.some((value) => value === kind)
export const isCadOrScan = (kind: PartFileInput["kind"]) =>
  kind === "part" || kind === "scan"
export type FileDraft = PartFileInput & {
  key: string
  file?: FilePublic
  originalPath?: string | null
}

let nextDraftId = 0
// These keys identify unsaved UI rows, including installations served over LAN HTTP.
export const newFileKey = () => `draft-file-${++nextDraftId}`

export function normalizePrimaries(
  files: FileDraft[],
  ...editedKinds: FileDraft["kind"][]
): FileDraft[] {
  const chosen = new Map<string, string>()
  for (const file of files)
    if (canBePrimary(file.kind) && file.primary && !chosen.has(file.kind))
      chosen.set(file.kind, file.key)
  for (const kind of editedKinds.filter(isCadOrScan)) {
    const remaining = files.filter((file) => file.kind === kind)
    if (remaining.length === 1) chosen.set(kind, remaining[0].key)
  }
  return files.map((file) => ({
    ...file,
    primary: chosen.get(file.kind) === file.key,
  }))
}

export function savedFiles(data?: PartDetailPublic): FileDraft[] {
  const files =
    data?.files ??
    data?.references.map(({ kind, file }) => ({
      kind,
      file,
      name: file.filename,
      primary: canBePrimary(kind),
      path: undefined,
    })) ??
    []
  return files.map(({ file, name, kind, primary, path }) => ({
    key: file.id,
    file_id: file.id,
    file,
    name,
    kind,
    primary,
    originalPath: path,
  }))
}

export function discoveredFiles(folder: FolderDiscovery): FileDraft[] {
  return folder.references.flatMap(
    ({ kind, path, source_version, candidates, include_candidates }) => {
      // Keep additional attachments when the folder proposal includes them.
      // An existing piece already records the user's selection, including removals.
      const includeAll = kind === "drawing" || include_candidates
      if (!path && (!includeAll || (folder.existing_part && !include_candidates))) return []
      const choices =
        includeAll
          ? [
              ...(path ? [{ path, source_version }] : []),
              ...(candidates ?? []).filter(
                (candidate) => candidate.path !== path,
              ),
            ]
          : path
            ? [{ path, source_version }]
            : []
      return choices.map((choice) => ({
        key: newFileKey(),
        kind,
        path: choice.path,
        source_version: choice.source_version,
        name: choice.path.split("/").pop()!,
        primary: choice.path === path,
      }))
    },
  )
}

export function refreshDesignFiles(files: FileDraft[], folder: FolderDiscovery): FileDraft[] {
  const design = folder.references.filter((reference) => reference.refresh_design)
  const obsolete = new Set(design.flatMap((reference) => reference.obsolete_paths ?? []))
  const next = files.filter((file) => !obsolete.has(file.originalPath ?? file.path ?? ""))
  for (const draft of discoveredFiles({ ...folder, references: design })) {
    const index = next.findIndex((file) => (file.originalPath ?? file.path) === draft.path)
    if (index < 0) {
      next.push(draft)
    } else if (design.some((reference) => reference.candidates?.some((c) => c.path === draft.path))) {
      // A replacement may have the same filename. Save its current source version
      // while retaining the user's display name and primary selection.
      const current = next[index]
      const lostPrimary = files.some((file) => file.kind === draft.kind && file.primary &&
        obsolete.has(file.originalPath ?? file.path ?? ""))
      next[index] = { ...draft, key: current.key, name: current.name,
        primary: lostPrimary ? draft.primary : current.primary }
    }
  }
  return normalizePrimaries(next)
}

export function guessFileKind(path: string): PartFileInput["kind"] {
  const ext = path.split(".").pop()?.toLowerCase()
  if (ext === "pdf") return "drawing"
  if (["stp", "step", "igs", "iges"].includes(ext ?? ""))
    return /mold|molde|mould/i.test(path) ? "mold" : "part"
  if (["stl", "obj", "ply", "glb", "gltf"].includes(ext ?? "")) return "scan"
  if (["mfr", "mpi"].includes(ext ?? "")) return "moldflow"
  return "document"
}

export const fileRequest = (files: FileDraft[]): PartFileInput[] =>
  files.map(({ key: _key, file: _file, originalPath: _path, ...choice }) => ({
    ...choice,
    name: choice.name.trim(),
  }))
