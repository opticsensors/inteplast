import { useQuery } from "@tanstack/react-query"
import { Download } from "lucide-react"
import { useState } from "react"

import { CopilotService } from "@/client"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { fileErrorMessage } from "@/hooks/useFileAccess"

export default function CopilotStudio() {
  const [open, setOpen] = useState(false)
  const { data, error, isPending } = useQuery({
    queryKey: ["copilot-configuration"],
    queryFn: () => CopilotService.connectorConfiguration(),
    enabled: open,
  })
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline">Copilot Studio</Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Copilot Studio</DialogTitle>
          <DialogDescription>
            Importa el conector en Copilot Studio y añádelo a los agentes que
            necesiten consultar el catálogo.
          </DialogDescription>
        </DialogHeader>
        {isPending && <p>Cargando configuración…</p>}
        {error && <p role="alert">{fileErrorMessage(error)}</p>}
        {data &&
          (data.specification ? (
            <>
              <dl className="space-y-2 text-sm">
                <div>
                  <dt className="font-medium">ID de cliente del conector</dt>
                  <dd className="break-all">{data.client_id}</dd>
                </div>
                <div>
                  <dt className="font-medium">Permiso delegado de lectura</dt>
                  <dd className="break-all">{data.scope}</dd>
                </div>
              </dl>
              <Button asChild>
                <a
                  download="inteplast-copilot.json"
                  href={`data:application/json;charset=utf-8,${encodeURIComponent(JSON.stringify(data.specification, null, 2))}`}
                >
                  <Download /> Descargar OpenAPI
                </a>
              </Button>
            </>
          ) : (
            <div className="space-y-2 text-sm">
              <p>
                Falta configurar la conexión con Microsoft Entra en este
                servidor.
              </p>
              <ul className="list-disc pl-5">
                {data.missing.map((name) => (
                  <li key={name}>
                    <code>{name}</code>
                  </li>
                ))}
              </ul>
            </div>
          ))}
      </DialogContent>
    </Dialog>
  )
}
