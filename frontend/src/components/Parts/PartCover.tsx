import { Loader2 } from "lucide-react"
import { useState } from "react"
import type { PartCardPublic } from "@/client"
import { FaceReviewList } from "@/components/Catalog/CatalogWarnings"
import { COVER_SIZE, CoverButton } from "@/components/Features/CoverButton"
import { CoverDialog } from "@/components/Features/CoverDialog"
import { FeatureThumbnail } from "@/components/Features/FeatureCard"
import { preloadStepViewer } from "@/components/Features/lazyStepCoverCanvas"
import { partLabel } from "@/components/Features/parts"
import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { fileErrorMessage } from "@/hooks/useFileAccess"
import { usePartPreview } from "@/hooks/usePartPreview"
import { usePrepareCover } from "@/hooks/usePrepareCover"
import { cn } from "@/lib/utils"

import { PartCadViewer } from "./PartCadViewer"

export function PartThumbnail({
  part,
  className,
  wrapperClassName = "relative shrink-0 self-center",
}: {
  part: PartCardPublic
  className?: string
  wrapperClassName?: string
}) {
  const { ref, image, loading, error, checking, retry } = usePartPreview(part)
  return (
    <div
      ref={ref}
      className={wrapperClassName}
      title={error ? fileErrorMessage(error) : undefined}
    >
      <FeatureThumbnail
        feature={{ name: partLabel(part), image }}
        className={className}
        fit="contain"
        coverError={error}
        checking={checking}
        retryCover={retry}
      />
      {loading && (
        <Loader2
          aria-label="Preparando portada"
          className="absolute bottom-2 right-2 size-4 animate-spin text-muted-foreground"
        />
      )}
    </div>
  )
}

export function PartCover({ part }: { part: PartCardPublic }) {
  const [expanded, setExpanded] = useState(false)
  const { colors, image, loading } = usePartPreview(part, true)
  const cad =
    part.cad && /\.(step|stp)$/i.test(part.cad.filename) ? part.cad : undefined
  const name = partLabel(part)
  usePrepareCover(cad, part.cad_cache_key)
  const fallback = (
    <FeatureThumbnail
      feature={{ name, image }}
      fit="contain"
      className="size-full"
      cadBackground
    />
  )
  return (
    <Dialog open={expanded} onOpenChange={setExpanded}>
      <div className={cn("relative shrink-0", COVER_SIZE)}>
        {cad || image ? (
          <DialogTrigger asChild>
            <CoverButton
              image={image}
              onPointerEnter={cad ? preloadStepViewer : undefined}
              onFocus={cad ? preloadStepViewer : undefined}
              name={name}
              className="size-full sm:size-full"
            />
          </DialogTrigger>
        ) : (
          <FeatureThumbnail feature={{ name, image }} className="size-full" />
        )}
        {loading && (
          <Loader2
            aria-label="Preparando portada"
            className="absolute bottom-2 left-2 size-4 animate-spin text-muted-foreground"
          />
        )}
      </div>
      <div className="order-last empty:hidden lg:col-span-2">
        <FaceReviewList review={colors?.review} />
      </div>
      {expanded && (
        <CoverDialog aria-describedby={undefined}>
          <DialogHeader>
            <DialogTitle className="pr-6">{name}</DialogTitle>
          </DialogHeader>
          <div data-slot="cover-surface" className="relative min-h-0 w-full">
            {cad ? (
              <PartCadViewer file={cad} part={part} className="h-full" />
            ) : (
              fallback
            )}
          </div>
        </CoverDialog>
      )}
    </Dialog>
  )
}
