import type { Step } from "./api";

function parse<T>(text: string): T | null {
  try {
    return JSON.parse(text) as T;
  } catch {
    return null;
  }
}

function Plan({ step }: { step: Step }) {
  const plan = parse<{ steps: string[]; acceptance_checks: string[] }>(step.result);
  if (!plan) return <pre>{step.result}</pre>;
  return (
    <div className="plan">
      <div>
        <h4>Plan</h4>
        <ol>{plan.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
      </div>
      <div>
        <h4>Acceptance checks</h4>
        <ul>{plan.acceptance_checks.map((c, i) => <li key={i}>{c}</li>)}</ul>
      </div>
    </div>
  );
}

function Verdict({ step }: { step: Step }) {
  const v = parse<{ verdict: string; reasons: string[] }>(step.result);
  if (!v) return <pre>{step.result}</pre>;
  const approved = v.verdict === "approve";
  return (
    <div className={`verdict ${approved ? "ok" : "back"}`}>
      <b>{approved ? "Approved" : "Changes requested"}</b>
      <ul>{v.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
    </div>
  );
}

function ToolCall({ step }: { step: Step }) {
  const args = parse<{ command?: string; path?: string }>(step.args);
  return (
    <details open={step.tool === "run_command"}>
      <summary>
        <span className="tool">{step.tool}</span>
        <code>{(args?.command ?? args?.path ?? "").slice(0, 120)}</code>
      </summary>
      <pre>{step.result.slice(0, 1500)}</pre>
    </details>
  );
}

export function StepList({ steps }: { steps: Step[] }) {
  if (!steps.length) return <p className="muted">Waiting for the planner…</p>;
  return (
    <ol className="steps">
      {steps.map((s) => (
        <li key={s.n}>
          <span className={`agent ${s.agent}`}>{s.agent}</span>
          <div className="body">
            {s.tool === "plan" ? <Plan step={s} /> : s.tool === "verdict" ? <Verdict step={s} /> : <ToolCall step={s} />}
          </div>
        </li>
      ))}
    </ol>
  );
}
