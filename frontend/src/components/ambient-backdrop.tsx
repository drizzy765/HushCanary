export function AmbientBackdrop({ className = "" }: { className?: string }) {
  return <div aria-hidden="true" className={`hc-ambient-field ${className}`} />;
}
