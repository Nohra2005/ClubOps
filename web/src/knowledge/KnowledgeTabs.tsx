import { useLayoutEffect, useRef } from 'react';
import './knowledge-motion.css';

export default function KnowledgeTabs<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T;
  options: { value: T; label: string }[];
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
    <div ref={root} className="filter-tabs knowledge-tabs" role="group" aria-label={label}>
      <div className="knowledge-tab-pill" aria-hidden="true" />
      {options.map((option) => (
        <button
          type="button"
          key={option.value}
          aria-pressed={value === option.value}
          className={value === option.value ? 'selected' : ''}
          onClick={() => {
            if (value !== option.value) onChange(option.value);
          }}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
