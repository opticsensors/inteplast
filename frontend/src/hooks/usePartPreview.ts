import type { PartCardPublic } from "@/client"
import { useCatalogCover } from "./useCatalogCover"
import { useFaceImage } from "./useFaceImage"
import { useGrayImage } from "./useGrayImage"

export function usePartPreview(part?: PartCardPublic, immediate = false) {
  const check = useCatalogCover(
    part?.deferred_cover_part_id ??
      (part?.has_face_marks ? part.id : undefined),
    immediate,
  )
  const checked = check.settledCover
  const sameRevision =
    checked?.cad?.id === part?.cad?.id &&
    checked?.cad?.version === part?.cad?.version &&
    (!part?.cad_cache_key || checked?.cad_cache_key === part.cad_cache_key)
  const cover = sameRevision ? checked : undefined
  const gray = useGrayImage({ ...part, ...cover, id: part?.id ?? "" })
  const colored = useFaceImage(part?.id, cover)
  const needsLayers = Boolean(part?.has_face_marks && !cover)
  const useGray = !needsLayers && !colored.hasLayer
  return {
    ref: check.ref,
    image: colored.image ?? (useGray ? gray.image : undefined),
    viewerImage: colored.image ?? (useGray ? gray.currentImage : undefined),
    colors: cover?.face_colors,
    checkingLayers: needsLayers && check.checking,
    checking: check.checking,
    loading: gray.loading || colored.loading,
    error: check.error || colored.error || (!gray.image && gray.error),
    retry: check.error
      ? check.retry
      : colored.error
        ? colored.retry
        : gray.retry,
  }
}
