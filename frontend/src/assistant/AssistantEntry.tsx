import { useQuery } from "@tanstack/react-query"
import { ExternalLink, MessageCircle } from "lucide-react"
import { lazy, Suspense } from "react"
import { ErrorBoundary } from "react-error-boundary"
import { Button } from "@/components/ui/button"
import { getStatus } from "./api"

const AssistantWidget = lazy(() => import("./AssistantWidget"))

/** The only application mount. History survives route changes, not logout/reload. */
export function AssistantEntry() {
  const { data } = useQuery({
    queryKey: ["assistant-status"],
    queryFn: ({ signal }) => getStatus(signal),
    staleTime: 60_000,
    retry: false,
  })
  if (data?.copilot_agent_url)
    return (
      <Button
        asChild
        className="fixed bottom-4 right-4 z-40 h-11 gap-2 rounded-full shadow-lg"
      >
        <a
          href={data.copilot_agent_url}
          target="_blank"
          rel="noopener noreferrer"
        >
          <MessageCircle /> Asistente <ExternalLink className="size-3.5" />
          <span className="sr-only">
            Abrir en Microsoft Copilot o Teams en otra pestaña
          </span>
        </a>
      </Button>
    )
  if (!data?.enabled) return null
  return (
    <ErrorBoundary
      fallback={
        <p className="fixed bottom-4 right-4 z-40 rounded-lg border bg-background p-3 text-sm">
          El asistente no está disponible. Recarga la página para reintentarlo.
        </p>
      }
    >
      <Suspense fallback={null}>
        <AssistantWidget />
      </Suspense>
    </ErrorBoundary>
  )
}
