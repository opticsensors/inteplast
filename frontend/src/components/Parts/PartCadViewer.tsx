import { lazy, Suspense } from "react"
import type { FilePublic, PartCardPublic } from "@/client"
import { CoverLoading } from "@/components/Features/CoverLoading"
import { FeatureThumbnail } from "@/components/Features/FeatureCard"
import { StepCoverCanvas } from "@/components/Features/lazyStepCoverCanvas"
import { usesWebPreview } from "@/components/Features/viewers"
import { usePartPreview } from "@/hooks/usePartPreview"
import { cn } from "@/lib/utils"

const WebModelViewer = lazy(
  () => import("@/components/Features/WebModelViewer"),
)

/** A part's STEP opens with the same prepared geometry from the cover and from Archivos. */
export function PartCadViewer({
  file,
  part,
  className,
}: {
  file: FilePublic
  part?: PartCardPublic
  className?: string
}) {
  const primary = part?.cad?.id === file.id && part.cad.version === file.version
  const { viewerImage, colors, checkingLayers } = usePartPreview(
    primary ? part : undefined,
    true,
  )
  const image = viewerImage && (
    <FeatureThumbnail
      feature={{ name: file.filename, image: viewerImage }}
      className="size-full"
      fit="contain"
      cadBackground
    />
  )
  const loading = (
    <>
      {image}
      <CoverLoading />
    </>
  )
  return (
    <div className={cn("relative h-[70vh] w-full", className)}>
      <Suspense fallback={loading}>
        {checkingLayers ? (
          loading
        ) : usesWebPreview(file) ? (
          <WebModelViewer file={file} showCadEdges />
        ) : (
          <StepCoverCanvas
            key={`${file.id}:${file.version}`}
            file={file}
            wholePart
            layers={colors?.layers}
            fallback={image}
            className="size-full"
          />
        )}
      </Suspense>
    </div>
  )
}
