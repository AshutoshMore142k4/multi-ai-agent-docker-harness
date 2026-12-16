import type { Step } from "./api";

export function StepList({ steps }: { steps: Step[] }) {
  if (!steps.length) return <p className="muted">No steps yet.</p>;
  return (
    <ol className="steps">
      {steps.map((s) => (
        <li key={s.n}>
          <b>{s.tool}</b> <code>{s.args.slice(0, 120)}</code>
          <pre>{s.result.slice(0, 1500)}</pre>
        </li>
      ))}
    </ol>
  );
}
