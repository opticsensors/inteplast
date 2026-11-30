import { type ReactNode, Suspense, useMemo, useState } from "react"

import type { FeatureCover3D, FeatureDetail, FilePublic } from "@/client"
import { FeatureFaceWarning } from "@/components/Catalog/CatalogWarnings"
import {
  ArrowButton,
  arrowStep,
  CarouselFrame,
  carouselChip,
  useCarousel,
  useSwipe,
} from "@/components/Common/CarouselFrame"
import {
  Dialog,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { useFeaturePreview } from "@/hooks/useFeaturePreview"
import { usePrepareCover } from "@/hooks/usePrepareCover"
import { cn } from "@/lib/utils"
import { COVER_SIZE, CoverButton, RetryCoverButton } from "./CoverButton"
import { CoverDialog } from "./CoverDialog"
import { CoverLoading } from "./CoverLoading"
import { coverAsset } from "./cadCover"
import { coverPieceLabel, coverSlides } from "./coverSlides"
import { FeatureThumbnail } from "./FeatureCard"
import { preloadStepViewer, StepCoverCanvas } from "./lazyStepCoverCanvas"

/** What one view of the cover shows: a piece's capture, or the feature image. */
interface CoverView {
  image: FilePublic | null
  cover: FeatureCover3D | null
  cadBackground: boolean
  code?: string
}

/**
 * Cover of the feature page: one capture per piece (decisions 1 and 5 of
 * docs/plan-portadas-por-pieza-2026-11-18.md). With one piece, only its code; with
 * more, the position and arrows too. Without pieces, the feature image as before.
 */
export function FeatureCover({ feature }: { feature: FeatureDetail }) {
  const slides = useMemo(() => coverSlides(feature), [feature])
  const [expanded, setExpanded] = useState(false)
  const { current, many, go } = useCarousel(slides.length)
  const slide = slides[current]
  const preview = useFeaturePreview({
    featureId: feature.id,
    markedPartId:
      slide && feature.marked_part_ids?.includes(slide.part.id)
        ? slide.part.id
        : undefined,
    original: slide?.image,
    immediate: true,
  })
  const view: CoverView = slide
    ? {
        image: preview.image ?? null,
        cover: preview.review ? null : slide.cover,
        cadBackground: Boolean(slide.cover || !slide.own),
        code: coverPieceLabel(feature, slide),
      }
    : { image: feature.image ?? null, cover: null, cadBackground: false }
  usePrepareCover(
    view.cover ? coverAsset(feature, view.cover)?.file : null,
    view.cover?.source_sha256,
  )

  if (!slide && !feature.image)
    return <FeatureThumbnail feature={feature} className={COVER_SIZE} />

  return (
    <Dialog open={expanded} onOpenChange={setExpanded}>
      <div className="flex w-fit shrink-0 flex-col">
        <CarouselFrame
          className={COVER_SIZE}
          code={view.code}
          current={current}
          count={slides.length}
          onStep={go}
        >
          {view.image || view.cover ? (
            <DialogTrigger asChild>
              <CoverButton
                image={view.image}
                cadBackground={view.cadBackground}
                checking={preview.checking}
                onPointerEnter={view.cover ? preloadStepViewer : undefined}
                onFocus={view.cover ? preloadStepViewer : undefined}
                name={
                  view.code ? `${feature.name} · ${view.code}` : feature.name
                }
                className="size-full sm:size-full"
              />
            </DialogTrigger>
          ) : (
            // A piece without any capture shows the image icon, with nothing to enlarge;
            // never the feature's own image, which is only for features without pieces.
            <FeatureThumbnail
              feature={{ image: null, name: feature.name }}
              className="size-full"
            />
          )}
        </CarouselFrame>
        {preview.error && <RetryCoverButton onRetry={preview.retry} />}
        <FeatureFaceWarning feature={feature} />
      </div>
      {expanded && (
        <CoverViewer
          feature={feature}
          view={view}
          position={many ? `${current + 1} / ${slides.length}` : undefined}
          onStep={many ? go : undefined}
        />
      )}
    </Dialog>
  )
}

function CoverViewer({
  feature,
  view,
  position,
  onStep,
}: {
  feature: FeatureDetail
  view: CoverView
  position?: string
  onStep?: (delta: number) => void
}) {
  const cover = view.cover
  const asset = cover ? coverAsset(feature, cover) : undefined
  // Swipe only over a still image: on the 3D view the finger rotates the part.
  const swipe = useSwipe(cover && asset?.file ? undefined : onStep)
  const image = (
    <FeatureThumbnail
      feature={{ image: view.image, name: feature.name }}
      fit="contain"
      className="size-full bg-white"
      cadBackground={view.cadBackground}
    />
  )
  let content: ReactNode = image
  if (cover)
    content = asset?.file ? (
      <Suspense
        fallback={
          <>
            {image}
            <CoverLoading />
          </>
        }
      >
        {/* Only the visible piece loads its STEP; changing piece unmounts it and
            cancels its worker, as closing does. */}
        <StepCoverCanvas
          key={asset.id}
          file={asset.file}
          initial={cover}
          color={feature.color}
          fallback={image}
          className="size-full"
        />
      </Suspense>
    ) : (
      <div className="relative size-full">
        {image}
        <p
          role="alert"
          className="absolute inset-x-2 bottom-2 rounded bg-background/95 p-3 text-sm"
        >
          El CAD vinculado ha cambiado o ya no está disponible. Revisa la
          portada desde Editar.
        </p>
      </div>
    )

  return (
    <CoverDialog onKeyDown={arrowStep(onStep)}>
      <DialogHeader>
        <DialogTitle className="pr-6">{feature.name}</DialogTitle>
        <DialogDescription className="sr-only">
          {cover ? "Portada 3D de la pieza." : "Imagen de portada ampliada."}
        </DialogDescription>
      </DialogHeader>
      <div
        data-slot="cover-surface"
        className="relative min-h-0 w-full"
        {...swipe}
      >
        <div key={view.code ?? "feature"} className="size-full">
          {content}
        </div>
        {/* Top right belongs to the 3D tools: code and position go together on the left. */}
        {view.code && (
          <span
            className={cn(carouselChip, "left-2 flex max-w-[72%] items-center")}
          >
            <span className="truncate font-mono" title={view.code}>
              {view.code}
            </span>
            {position && (
              <span className="ml-2 shrink-0 tabular-nums text-muted-foreground">
                {position}
              </span>
            )}
          </span>
        )}
        {onStep && (
          <>
            <ArrowButton side="left" onClick={() => onStep(-1)} />
            <ArrowButton side="right" onClick={() => onStep(1)} />
          </>
        )}
      </div>
    </CoverDialog>
  )
}
