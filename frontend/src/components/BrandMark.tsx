import { useId } from "react";

export function BrandMark({ size = 30, className }: { size?: number; className?: string }) {
  const uid = useId().replace(/:/g, "");
  const bgId = `rs-bg-${uid}`;
  const threadId = `rs-thread-${uid}`;

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
      style={{ flexShrink: 0, display: "block" }}
    >
      <defs>
        <linearGradient id={bgId} x1="2" y1="2" x2="30" y2="30" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#1e8263" />
          <stop offset="100%" stopColor="#0d4a37" />
        </linearGradient>
        <linearGradient id={threadId} x1="5" y1="24" x2="27" y2="8" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#6ee7b7" stopOpacity="0.7" />
          <stop offset="55%" stopColor="#a7f3d0" />
          <stop offset="100%" stopColor="#fde68a" />
        </linearGradient>
      </defs>

      <rect x="1" y="1" width="30" height="30" rx="8.5" fill={`url(#${bgId})`} />
      <rect x="1.5" y="1.5" width="29" height="29" rx="8" stroke="#6ee7b7" strokeOpacity="0.24" />

      {/* Connecting Sutra thread from checkout to verified bank credit */}
      <path
        d="M5.5 24C10 24 11.2 17.5 16 16C20.8 14.5 22 8.5 26.5 8.5"
        stroke={`url(#${threadId})`}
        strokeWidth="1.65"
        strokeLinecap="round"
        strokeOpacity="0.88"
      />
      <circle cx="5.5" cy="24" r="1.6" fill="#6ee7b7" />
      <circle cx="26.5" cy="8.5" r="1.9" fill="#fde68a" />

      {/* Geometric Rupee glyph */}
      <path
        d="M11 9.5H20.5M11 13.5H20.5M15 9.5C17.2 9.5 18.4 10.8 18.4 12.6C18.4 14.5 16.9 15.9 14.2 15.9H11.8L18.2 22.8"
        stroke="#FFFFFF"
        strokeWidth="2.15"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
