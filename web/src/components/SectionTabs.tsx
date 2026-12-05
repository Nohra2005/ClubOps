import { useLayoutEffect, useRef } from 'react';
import './section-tabs.css';

export default function SectionTabs<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: { value: T; label: string; count?: number }[];
  onChange: (value: T) => void;
  label: string;
}) {
  const root = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const element = root.current;
    if (!element) return;
    const measure = () => {
      const selected = element.querySelector<HTMLButtonElement>('[aria-pressed="true"]');
      if (!selected) return;
      element.style.setProperty('--pill-x', `${selected.offsetLeft}px`);
      element.style.setProperty('--pill-y', `${selected.offsetTop}px`);
      element.style.setProperty('--pill-width', `${selected.offsetWidth}px`);
      element.style.setProperty('--pill-height', `${selected.offsetHeight}px`);
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    for (const button of element.querySelectorAll('button')) observer.observe(button);
    return () => observer.disconnect();
  }, [value, options]);
  return (
    <div ref={root} className="section-tabs" role="group" aria-label={label}>
      {options.some((option) => option.value === value) && (
        <div className="section-tab-pill" aria-hidden="true" />
      )}
      {options.map((option) => (
        <button
          type="button"
          key={option.value}
          aria-pressed={value === option.value}
          onClick={() => {
            if (value !== option.value) onChange(option.value);
          }}
        >
          {option.label}
          {option.count !== undefined && <span>{option.count}</span>}
        </button>
      ))}
    </div>
  );
}
