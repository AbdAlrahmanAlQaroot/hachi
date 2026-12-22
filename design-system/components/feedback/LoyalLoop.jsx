import React from "react";

/**
 * LoyalLoop — the loading spinner. A figure-8 / infinity in Torii red.
 * 8 = ∞ = always on; "hachi" means eight.
 */
export function LoyalLoop({ size = 48, color = "var(--hachi-brand)", speed = 1.4, style = {} }) {
  const loop = "M50 28 C39 15 34 10 24 10 A18 18 0 0 0 24 46 C34 46 39 41 50 28 C61 15 66 10 76 10 A18 18 0 0 1 76 46 C66 46 61 41 50 28Z";
  return (
    <svg
      viewBox="0 0 100 56"
      width={size}
      height={size * 0.6}
      role="img"
      aria-label="Loading"
      style={style}
      fill="none"
      stroke={color}
      strokeWidth="9"
      strokeLinecap="round"
    >
      <path d={loop} opacity="0.32" />
      <path
        d={loop}
        pathLength="240"
        className="hachi-loop-trace"
        style={{ animationDuration: `${speed}s` }}
      />
    </svg>
  );
}
