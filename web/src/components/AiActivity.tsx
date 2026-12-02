/** A waiting indicator, not a claim that a particular model step completed. */
export function AiActivity({ label }: { label: string }) {
  return (
    <div className="ai-activity" role="status" aria-live="polite">
      <span className="ai-activity-dots" aria-hidden="true">
        <i />
        <i />
        <i />
      </span>
      <span>{label}</span>
    </div>
  );
}
