import { ChevronLeft, ChevronRight } from "lucide-react"
import {
  type KeyboardEvent,
  type MouseEvent,
  type ReactNode,
  type TouchEvent,
  useRef,
  useState,
} from "react"
import { cn } from "@/lib/utils"

/** Next index, wrapping around at both ends. */
export const step = (index: number, delta: number, count: number) =>
  count ? (((index + delta) % count) + count) % count : 0

/** Minimum horizontal travel, in px, for a finger swipe to change piece. */
const SWIPE = 40
/** A click this soon (ms) after a swipe is the end of the gesture, not a tap. */
const SWIPE_CLICK = 400

const chipStyle =
  "pointer-events-none rounded-md border bg-background/95 px-1.5 py-0.5 text-xs shadow-sm"
export const carouselChip = cn(chipStyle, "absolute top-2 z-10")

/** Keep the current slide in range as items are added or removed. */
export function useCarousel(count: number) {
  const [index, setIndex] = useState(0)
  const current = Math.min(index, Math.max(count - 1, 0))
  return {
    current,
    many: count > 1,
    go: (delta: number) => setIndex(step(current, delta, count)),
  }
}

/** ← / → change piece; used by the page, the viewer and the editor. */
export const arrowStep =
  (onStep: ((delta: number) => void) | undefined) => (event: KeyboardEvent) => {
    if (!onStep || (event.key !== "ArrowLeft" && event.key !== "ArrowRight"))
      return
    event.preventDefault()
    onStep(event.key === "ArrowLeft" ? -1 : 1)
  }

/**
 * A horizontal finger swipe changes piece. Without `onStep` it does nothing, so a 3D view
 * keeps the gesture to rotate the part.
 */
export function useSwipe(onStep: ((delta: number) => void) | undefined) {
  const touch = useRef<number | null>(null)
  // When the last swipe ended: only a click right after it belongs to the gesture.
  const swiped = useRef(0)
  return {
    onTouchStart: (event: TouchEvent) => {
      touch.current = onStep ? (event.touches[0]?.clientX ?? null) : null
    },
    onTouchEnd: (event: TouchEvent) => {
      const start = touch.current
      const end = event.changedTouches[0]?.clientX
      touch.current = null
      if (!onStep || start === null || end === undefined) return
      if (Math.abs(end - start) < SWIPE) return
      swiped.current = Date.now()
      onStep(end < start ? 1 : -1)
    },
    onClickCapture: (event: MouseEvent) => {
      // A swipe may end with a click on the capture: it must not open anything.
      if (Date.now() - swiped.current > SWIPE_CLICK) return
      swiped.current = 0
      event.preventDefault()
      event.stopPropagation()
    },
  }
}

/**
 * Page carousel with arrows, position, keyboard and swipe navigation.
 * Feature covers can also identify the piece in the top left corner.
 */
export function CarouselFrame({
  code,
  className,
  item = "Pieza",
  current,
  count,
  onStep,
  cornerAction,
  children,
}: {
  code?: string
  className: string
  item?: "Pieza" | "Foto"
  current: number
  count: number
  onStep: (delta: number) => void
  cornerAction?: ReactNode
  /** The capture button. */
  children: ReactNode
}) {
  const many = count > 1
  const swipe = useSwipe(many ? onStep : undefined)
  return (
    <section
      aria-label={
        item === "Foto"
          ? "Fotos del adjunto"
          : many
            ? "Capturas de las piezas"
            : "Captura de la pieza"
      }
      className={cn("group/cover relative shrink-0", className)}
      onKeyDown={arrowStep(many ? onStep : undefined)}
      {...swipe}
    >
      {children}
      {code && (
        <span
          title={code}
          className={cn(carouselChip, "left-2 max-w-[70%] truncate font-mono")}
        >
          {code}
        </span>
      )}
      {(many || cornerAction) && (
        <div className="pointer-events-none absolute right-2 top-2 z-10 flex items-center gap-2">
          {many && (
            <span className={cn(chipStyle, "tabular-nums")}>
              {current + 1} / {count}
            </span>
          )}
          {cornerAction && (
            <div className="pointer-events-auto flex">{cornerAction}</div>
          )}
        </div>
      )}
      {many && (
        <>
          <span className="sr-only" aria-live="polite">
            {item} {current + 1} de {count}
            {code && `: ${code}`}
          </span>
          <ArrowButton
            item={item}
            side="left"
            onClick={() => onStep(-1)}
            hover
          />
          <ArrowButton
            item={item}
            side="right"
            onClick={() => onStep(1)}
            hover
          />
        </>
      )}
    </section>
  )
}

export function ArrowButton({
  side,
  item = "Pieza",
  onClick,
  hover = false,
}: {
  side: "left" | "right"
  item?: "Pieza" | "Foto"
  onClick: () => void
  /** On the page they appear with the pointer or focus; always on touch screens. */
  hover?: boolean
}) {
  const Icon = side === "left" ? ChevronLeft : ChevronRight
  const label = `${item} ${side === "left" ? "anterior" : "siguiente"}`
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onClick}
      className={cn(
        "absolute top-1/2 z-10 flex size-8 -translate-y-1/2 cursor-pointer items-center justify-center rounded-md border bg-background/95 text-foreground shadow-sm transition-opacity hover:bg-accent focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        side === "left" ? "left-2" : "right-2",
        hover &&
          "opacity-0 group-hover/cover:opacity-100 group-focus-within/cover:opacity-100 [@media(hover:none)]:opacity-100",
      )}
    >
      <Icon className="size-4" />
    </button>
  )
}
