/**
 * Relay's mark: two arcs passing a dot between them, the hand-off from an
 * agent to a person. Drawn in SVG so it takes the current text colour.
 */
export function Mark({ size = 32, className = "" }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden className={className}>
      <rect width="32" height="32" rx="9" fill="#0b0d12" stroke="rgba(255,255,255,.08)" />
      <path d="M9 20a7 7 0 0 1 7-7" fill="none" stroke="#22e5a5" strokeWidth="2.6" strokeLinecap="round" />
      <path d="M23 12a7 7 0 0 1-7 7" fill="none" stroke="#a594ff" strokeWidth="2.6" strokeLinecap="round" />
      <circle cx="16" cy="16" r="2.4" fill="#ffffff" />
    </svg>
  );
}

export function Wordmark({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <Mark size={30} />
      <span className="text-[19px] font-semibold tracking-[-0.03em]">Relay</span>
    </span>
  );
}
