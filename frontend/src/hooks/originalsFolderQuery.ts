import { queryOptions } from "@tanstack/react-query"
import { OriginalsService } from "@/client"

export const originalsFolderQuery = queryOptions({
  queryKey: ["originals-folder"],
  queryFn: () => OriginalsService.readOriginals(),
})
