import React, { useRef } from "react";

interface BaseProps {
  className?: string;
  maxTilt?: number;
  children: React.ReactNode;
  style?: React.CSSProperties;
}

type DivTiltProps = BaseProps & {
  as?: "div" | "section";
  onClick?: React.MouseEventHandler<HTMLDivElement>;
  "aria-label"?: string;
};

type ButtonTiltProps = BaseProps & {
  as: "button";
  type?: "button" | "submit" | "reset";
  onClick?: React.MouseEventHandler<HTMLButtonElement>;
  "aria-label"?: string;
};

type Props = DivTiltProps | ButtonTiltProps;

function shouldDisableTilt(): boolean {
  if (typeof window === "undefined" || !window.matchMedia) return true;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return true;
  if (window.matchMedia("(pointer: coarse)").matches) return true;
  return false;
}

export function TiltCard(props: Props) {
  const { className = "", maxTilt = 5.5, children, style } = props;
  const elRef = useRef<HTMLElement | null>(null);

  function handleMouseMove(e: React.MouseEvent<HTMLElement>) {
    if (shouldDisableTilt()) return;
    const el = elRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;

    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;
    const rotY = (px - 0.5) * 2 * maxTilt;
    const rotX = (0.5 - py) * 2 * maxTilt;

    el.style.setProperty("--spot-x", `${(px * 100).toFixed(1)}%`);
    el.style.setProperty("--spot-y", `${(py * 100).toFixed(1)}%`);
    el.style.setProperty("--spot-opacity", "1");
    el.style.transform = `perspective(1000px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg) translateZ(0)`;
  }

  function handleMouseLeave() {
    const el = elRef.current;
    if (!el) return;
    el.style.setProperty("--spot-opacity", "0");
    el.style.transform = "perspective(1000px) rotateX(0deg) rotateY(0deg) translateZ(0)";
  }

  const combinedClass = `tilt-surface ${className}`.trim();

  if (props.as === "button") {
    return (
      <button
        ref={(node) => { elRef.current = node; }}
        type={props.type ?? "button"}
        className={combinedClass}
        style={style}
        aria-label={props["aria-label"]}
        onClick={props.onClick}
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
      >
        {children}
      </button>
    );
  }

  if (props.as === "section") {
    return (
      <section
        ref={(node) => { elRef.current = node; }}
        className={combinedClass}
        style={style}
        aria-label={props["aria-label"]}
        onClick={props.onClick}
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
      >
        {children}
      </section>
    );
  }

  return (
    <div
      ref={(node) => { elRef.current = node; }}
      className={combinedClass}
      style={style}
      aria-label={props["aria-label"]}
      onClick={props.onClick}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
    >
      {children}
    </div>
  );
}
