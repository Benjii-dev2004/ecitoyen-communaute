/**
 * Glissement horizontal d'un carrousel, géré directement (événements de pointeur) :
 * - le rail suit le doigt image par image, sans attendre le navigateur ;
 * - au relâchement, il se cale toujours sur un écran (jamais entre deux) ;
 * - un geste vertical est laissé au défilement normal de la page (`touch-action: pan-y`).
 * Écoute hors détection de changements : seules les décisions (écran visé) en sortent.
 */
export interface SwipeOptions {
  count: number;
  index(): number;
  /** Décalage du rail en pixels pendant le glissement (0 : écran courant bien en place). */
  drag(offset: number): void;
  /** Part visible (0 à 1) de l'écran voisin pendant le glissement. */
  reveal(neighbor: number, fraction: number): void;
  /** Écran sur lequel se caler au relâchement. */
  settle(target: number): void;
}

const START_PX = 8;
const DISTANCE_RATIO = 0.18;
const FLICK_PX_PER_MS = 0.35;
const EDGE_RESISTANCE = 0.3;

export function attachSwipe(viewport: HTMLElement, options: SwipeOptions): () => void {
  let pointerId: number | null = null;
  let startX = 0;
  let startY = 0;
  let startTime = 0;
  let offset = 0;
  let decided = false;
  let dragging = false;
  let swallowClick = false;
  let frame = 0;

  const width = () => viewport.clientWidth || 1;
  const reset = () => {
    pointerId = null;
    decided = false;
    dragging = false;
    offset = 0;
  };

  const down = (event: PointerEvent) => {
    if (pointerId !== null || (event.pointerType === 'mouse' && event.button !== 0)) return;
    pointerId = event.pointerId;
    startX = event.clientX;
    startY = event.clientY;
    startTime = performance.now();
    offset = 0;
    decided = false;
    dragging = false;
  };

  const move = (event: PointerEvent) => {
    if (event.pointerId !== pointerId) return;
    const dx = event.clientX - startX;
    const dy = event.clientY - startY;
    if (!decided) {
      if (Math.abs(dx) < START_PX && Math.abs(dy) < START_PX) return;
      decided = true;
      dragging = Math.abs(dx) > Math.abs(dy);
      if (!dragging) return;
      viewport.setPointerCapture?.(event.pointerId);
    }
    if (!dragging) return;
    const index = options.index();
    const pastEdge = (index === 0 && dx > 0) || (index === options.count - 1 && dx < 0);
    offset = pastEdge ? dx * EDGE_RESISTANCE : dx;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      options.drag(offset);
      const neighbor = index + (offset < 0 ? 1 : -1);
      if (neighbor >= 0 && neighbor < options.count) options.reveal(neighbor, Math.abs(offset) / width());
    });
  };

  const release = (event: PointerEvent, cancelled: boolean) => {
    if (event.pointerId !== pointerId) return;
    const wasDragging = dragging;
    const elapsed = Math.max(performance.now() - startTime, 1);
    const travelled = offset;
    reset();
    if (!wasDragging) return;
    cancelAnimationFrame(frame);
    swallowClick = true;
    const index = options.index();
    let target = index;
    if (!cancelled) {
      const velocity = travelled / elapsed;
      if (travelled < -width() * DISTANCE_RATIO || velocity < -FLICK_PX_PER_MS) target = index + 1;
      else if (travelled > width() * DISTANCE_RATIO || velocity > FLICK_PX_PER_MS) target = index - 1;
    }
    options.settle(Math.min(Math.max(target, 0), options.count - 1));
  };

  const up = (event: PointerEvent) => release(event, false);
  const cancel = (event: PointerEvent) => release(event, true);
  // Un glissement ne doit pas valoir un toucher sur le bouton ou le choix de langue dessous.
  const click = (event: MouseEvent) => {
    if (!swallowClick) return;
    swallowClick = false;
    event.preventDefault();
    event.stopPropagation();
  };
  const clearSwallow = () => (swallowClick = false);

  viewport.addEventListener('pointerdown', down, { passive: true });
  viewport.addEventListener('pointermove', move, { passive: true });
  viewport.addEventListener('pointerup', up, { passive: true });
  viewport.addEventListener('pointercancel', cancel, { passive: true });
  viewport.addEventListener('click', click, { capture: true });
  viewport.addEventListener('pointerdown', clearSwallow, { capture: true, passive: true });
  return () => {
    cancelAnimationFrame(frame);
    viewport.removeEventListener('pointerdown', down);
    viewport.removeEventListener('pointermove', move);
    viewport.removeEventListener('pointerup', up);
    viewport.removeEventListener('pointercancel', cancel);
    viewport.removeEventListener('click', click, { capture: true });
    viewport.removeEventListener('pointerdown', clearSwallow, { capture: true });
  };
}
