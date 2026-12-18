'use client';

// Every screenshot of a docs page opens large on a click, and the page's screenshots form one loop: the left and
// right arrow keys (or the chevrons) go to the previous and next one, Esc or a click outside closes. The title is the
// picture's alt text, which in these docs is its caption. mdx.tsx marks each <img> with data-lightbox; the list is
// read from the page when a picture is clicked, so nothing has to be declared per page.
//
// It listens on document rather than wrapping the page body in an element of its own: DocsBody's prose styles trim the
// margins of their first and last direct child, and a wrapper would take that place.
import { type MouseEvent as ReactMouseEvent, type ReactNode, useCallback, useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight, X } from 'lucide-react';

type Item = { src: string; alt: string };
type State = { items: Item[]; index: number };

const NAV = 'absolute top-1/2 z-10 -translate-y-1/2 rounded-full bg-white/10 p-3 text-white hover:bg-white/25 focus-visible:outline-2 focus-visible:outline-white';

export function LightboxProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State | null>(null);
  const opener = useRef<HTMLElement | null>(null);
  const closeButton = useRef<HTMLButtonElement>(null);

  const close = useCallback(() => {
    setState(null);
    opener.current?.focus({ preventScroll: true });
  }, []);
  const step = useCallback((d: number) => {
    setState((s) => (s ? { ...s, index: (s.index + d + s.items.length) % s.items.length } : s));
  }, []);

  useEffect(() => {
    const open = (target: Element) => {
      const els = Array.from(document.querySelectorAll<HTMLImageElement>('img[data-lightbox]'));
      const index = els.indexOf(target as HTMLImageElement);
      if (index === -1) return;
      opener.current = target as HTMLElement;
      setState({ items: els.map((el) => ({ src: el.currentSrc || el.src, alt: el.alt })), index });
    };
    const onClick = (e: MouseEvent) => {
      const target = (e.target as HTMLElement).closest?.('img[data-lightbox]');
      if (target) open(target);
    };
    // the pictures can be reached with Tab (tabIndex in mdx.tsx): Enter or Space opens the one in focus
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      if ((e.key === 'Enter' || e.key === ' ') && target.matches?.('img[data-lightbox]')) {
        e.preventDefault();
        open(target);
      }
    };
    document.addEventListener('click', onClick);
    document.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('click', onClick);
      document.removeEventListener('keydown', onKeyDown);
    };
  }, []);

  const isOpen = state !== null;
  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close();
      else if (e.key === 'ArrowLeft') { e.preventDefault(); step(-1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); step(1); }
    };
    window.addEventListener('keydown', onKeyDown);
    // the page behind does not scroll while a picture is open
    const html = document.documentElement;
    const before = html.style.overflow;
    html.style.overflow = 'hidden';
    closeButton.current?.focus();
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      html.style.overflow = before;
    };
  }, [isOpen, close, step]);

  const current = state?.items[state.index];
  const many = (state?.items.length ?? 0) > 1;
  const stop = (e: ReactMouseEvent) => e.stopPropagation();

  return (
    <>
      {children}
      {state && current && (
        // three rows, each with a height of its own (title, picture, counter), so a wide picture never runs under
        // the title or the counter
        <div role="dialog" aria-modal="true" aria-label="Screenshot" className="not-prose fixed inset-0 z-50 flex flex-col bg-black/85" onClick={close}>
          <button ref={closeButton} type="button" aria-label="Close" onClick={close} className="absolute top-3 right-3 z-10 rounded-full bg-white/10 p-2 text-white hover:bg-white/25 focus-visible:outline-2 focus-visible:outline-white">
            <X size={20} aria-hidden="true" />
          </button>
          <div className="flex min-h-14 shrink-0 items-center justify-center px-16 py-3">
            <p className="m-0 max-h-24 max-w-5xl overflow-y-auto text-center text-sm leading-snug text-white/90" aria-live="polite" onClick={stop}>
              {current.alt}
            </p>
          </div>
          <div className="relative min-h-0 flex-1 px-16">
            {many && (
              <>
                <button type="button" aria-label="Previous screenshot" onClick={(e) => { stop(e); step(-1); }} className={`${NAV} left-3`}>
                  <ChevronLeft size={24} aria-hidden="true" />
                </button>
                <button type="button" aria-label="Next screenshot" onClick={(e) => { stop(e); step(1); }} className={`${NAV} right-3`}>
                  <ChevronRight size={24} aria-hidden="true" />
                </button>
              </>
            )}
            <div className="flex h-full w-full items-center justify-center">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img key={current.src} src={current.src} alt={current.alt} onClick={stop} className="m-0 max-h-full max-w-full rounded-lg object-contain" />
            </div>
          </div>
          <div className="flex h-10 shrink-0 items-center justify-center text-sm text-white/70">
            {many ? `${state.index + 1} / ${state.items.length} · left and right arrows` : null}
          </div>
        </div>
      )}
    </>
  );
}
