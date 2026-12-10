import { useQuery } from "@tanstack/react-query"
import { createFileRoute } from "@tanstack/react-router"
import { CatalogService } from "@/client"
import { partLabel } from "@/components/Features/parts"
import { isFolderAttachment } from "@/components/Parts/AttachmentActions"
import { AttachmentDetail } from "@/components/Parts/AttachmentGallery"
import { savedFiles } from "@/components/Parts/pieceFileDrafts"
import { fileErrorMessage } from "@/hooks/useFileAccess"

export const Route = createFileRoute("/_layout/parts_/$partId_/galeria/$kind")({
  component: GalleryPage,
  validateSearch: (s: Record<string, unknown>): { componente?: string } => ({ componente: typeof s.componente === "string" ? s.componente : undefined }),
})

function GalleryPage() {
  const { componente } = Route.useSearch()
  const { partId, kind } = Route.useParams()
  const part = useQuery({
    queryKey: ["parts", "detail", partId],
    queryFn: () => CatalogService.readPartDetail({ partId }),
  })
  if (part.isPending) return <p>Cargando pieza…</p>
  if (part.error) return <p role="alert">{fileErrorMessage(part.error)}</p>
  if (!isFolderAttachment(kind)) return <p>Galería no encontrada.</p>
  const component = part.data.components?.find(c => c.key === componente)
  if (componente && !component) return <p>Componente no encontrado.</p>
  const files = savedFiles(part.data).filter(f => f.kind === kind && (!component || component.files?.some(a => part.data.part.folder_path + "/" + a.path === f.originalPath)))
  return (
    <AttachmentDetail
      key={partId + kind + (componente ?? "")}
      component={componente}
      partId={partId}
      kind={kind}
      context={partLabel(part.data.part)}
      file={files.length === 1 ? files[0].file : undefined}
    />
  )
}
