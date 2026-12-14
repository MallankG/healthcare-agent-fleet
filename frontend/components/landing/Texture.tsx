/**
 * Decorative backdrop for the dark scenes: aurora washes, a faint grid, film
 * grain and an edge vignette (layers described in globals.css). Purely visual;
 * the section needs `relative` and its content a stacking context above z-0.
 */
export function Texture({ variant = "full", seam = false }: { variant?: "full" | "quiet"; seam?: boolean }) {
  return (
    <div aria-hidden className="tex">
      {variant === "full" && (
        <>
          <div className="tex-aurora absolute inset-0" />
          <div className="tex-grid" />
        </>
      )}
      <div className="tex-grain" />
      <div className="tex-vignette" />
      {seam && <div className="tex-seam" />}
    </div>
  );
}
