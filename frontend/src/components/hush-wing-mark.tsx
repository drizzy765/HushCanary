export function HushWingMark({
  size = 26,
  className,
}: {
  size?: number;
  className?: string;
}) {
  return (
    <span className={`hc-wing-swap ${className ?? ""}`} style={{ width: size, height: size }}>
      <svg
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 64 64"
        width={size}
        height={size}
        role="img"
        aria-label="HushCanary hush wing"
        className="hc-wing hc-wing-light"
      >
        <path
          fill="#0F172A"
          d="M10.5 36.8 C14.2 20.6 27.4 10.4 48.8 8.6 c1.8-.2 2.6 1.8 1.2 2.9 L42.6 17.6 c3.4-.2 5.2 1.8 3.6 3.6 l-6.2 5.2 c3.2.2 4.6 2.1 2.8 3.8 l-6.4 4.6 c2.6.6 3.4 2.4 1.4 3.8 C31.2 43.2 23.4 46.2 14.2 47.4 c-1.6.2-2.4-1.2-1.6-2.6 c-1.6-.2-2.4-1.6-2.1-3.2 Z"
        />
        <rect x="12.5" y="52.2" width="26.5" height="3.4" rx="1.7" fill="#E5A910" />
        <path
          d="M45.5 46.2 55.2 38.4"
          stroke="#E5A910"
          strokeWidth="3"
          strokeLinecap="round"
        />
      </svg>
      <svg
        xmlns="http://www.w3.org/2000/svg"
        viewBox="0 0 64 64"
        width={size}
        height={size}
        aria-hidden="true"
        className="hc-wing hc-wing-dark"
      >
        <path
          fill="#F4F5F7"
          d="M10.5 36.8 C14.2 20.6 27.4 10.4 48.8 8.6 c1.8-.2 2.6 1.8 1.2 2.9 L42.6 17.6 c3.4-.2 5.2 1.8 3.6 3.6 l-6.2 5.2 c3.2.2 4.6 2.1 2.8 3.8 l-6.4 4.6 c2.6.6 3.4 2.4 1.4 3.8 C31.2 43.2 23.4 46.2 14.2 47.4 c-1.6.2-2.4-1.2-1.6-2.6 c-1.6-.2-2.4-1.6-2.1-3.2 Z"
        />
        <rect x="12.5" y="52.2" width="26.5" height="3.4" rx="1.7" fill="#F5B82E" />
        <path
          d="M45.5 46.2 55.2 38.4"
          stroke="#F5B82E"
          strokeWidth="3"
          strokeLinecap="round"
        />
      </svg>
    </span>
  );
}
