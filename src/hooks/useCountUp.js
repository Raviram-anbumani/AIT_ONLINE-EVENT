import { useEffect, useRef, useState } from 'react';

function parseFiniteOrNull(val) {
  if (val === null || val === undefined || val === '') return null;
  const num = Number(val);
  return Number.isFinite(num) ? num : null;
}

export function useCountUp(target, duration = 650) {
  const prefersReduced =
    typeof window !== 'undefined' &&
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

  const numericTarget = parseFiniteOrNull(target);
  const [value, setValue] = useState(numericTarget);
  const prevTargetRef = useRef(numericTarget ?? 0);

  useEffect(() => {
    if (numericTarget === null) {
      setValue(null);
      return undefined;
    }

    if (prefersReduced) {
      prevTargetRef.current = numericTarget;
      setValue(numericTarget);
      return undefined;
    }

    const startValue = Number.isFinite(prevTargetRef.current) ? prevTargetRef.current : 0;
    const endValue = numericTarget;
    if (startValue === endValue) {
      setValue(endValue);
      return undefined;
    }

    const startTime = performance.now();
    let frameId;

    const step = (now) => {
      const progress = Math.min(1, (now - startTime) / duration);
      const eased = 1 - (1 - progress) ** 3;
      const next = Math.round(startValue + (endValue - startValue) * eased);
      setValue(next);
      if (progress < 1) {
        frameId = window.requestAnimationFrame(step);
      } else {
        prevTargetRef.current = endValue;
      }
    };

    frameId = window.requestAnimationFrame(step);
    return () => window.cancelAnimationFrame(frameId);
  }, [numericTarget, duration, prefersReduced]);

  return prefersReduced ? numericTarget : value;
}
