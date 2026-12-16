import { useEffect, useState, type FormEvent } from "react";
import { api, authClient, isActive, LIVE_URL, REALTIME_URL, type Project, type Status } from "./api";
import { LiveSteps } from "./LiveSteps";
import { StepList } from "./StepList";

const LIVE = Boolean(LIVE_URL && REALTIME_URL);
const EXAMPLES = [
  "Write FizzBuzz to 15, add a pytest test and run it",
  "Build a Flask todo API with tests",
  "Parse a CSV of sales and print the top 3 products",
];

const Pill = ({ status }: { status: Status }) => <span className={`pill ${status}`}>{status.replace("_", " ")}</span>;

function Login({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<"in" | "up">("in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    const res =
      mode === "up"
        ? await authClient!.signUp.email({ email, password, name: email.split("@")[0] })
        : await authClient!.signIn.email({ email, password });
    if (res.error) setError(res.error.message ?? "Something went wrong");
    else onDone();
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2>{mode === "in" ? "Sign in" : "Create account"}</h2>
      <input type="email" placeholder="Email" aria-label="Email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      <input type="password" placeholder="Password" aria-label="Password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
      {error && <p className="error" role="alert">{error}</p>}
      <button>{mode === "in" ? "Sign in" : "Sign up"}</button>
      <button type="button" className="link" onClick={() => setMode(mode === "in" ? "up" : "in")}>
        {mode === "in" ? "No account? Sign up" : "Have an account? Sign in"}
      </button>
    </form>
  );
}

// One run: status, agent steps, answer, download
function ProjectView({ id, onFinished }: { id: string; onFinished: () => void }) {
  const [project, setProject] = useState<Project | null>(null);
  const [error, setError] = useState("");
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => {
    let stop = false;
    async function poll() {
      try {
        const p = await api.get(id);
        if (stop) return;
        setProject(p);
        setError("");
        if (isActive(p.status)) setTimeout(poll, 1500);
        else onFinished();
      } catch (err) {
        if (stop) return;
        setError(String(err));
        setTimeout(poll, 5000);
      }
    }
    poll();
    return () => { stop = true; };
  }, [id]);

  if (!project) return <p className={error ? "error" : "muted"}>{error || "Loading…"}</p>;
  const active = isActive(project.status);
  return (
    <section className="card" aria-live="polite">
      <div className="run-head">
        <Pill status={project.status} />
        {Boolean(project.tokens) && <span className="muted">{project.tokens!.toLocaleString("en-US")} tokens</span>}
        {Boolean(project.revisions) && <span className="muted">{project.revisions} revision{project.revisions! > 1 ? "s" : ""}</span>}
        {active && (
          <button className="secondary" disabled={cancelling} onClick={() => { setCancelling(true); api.cancel(id).catch((e) => setError(String(e))); }}>
            {cancelling ? "Cancelling…" : "Cancel"}
          </button>
        )}
      </div>
      <p className="prompt">{project.prompt}</p>
      {error && <p className="error" role="alert">{error}</p>}
      {LIVE && active ? <LiveSteps projectId={id} /> : <StepList steps={project.steps ?? []} />}
      {project.answer && <pre className="answer">{project.answer}</pre>}
      {!active && project.status !== "failed" && (
        <button onClick={async () => { try { window.location.href = (await api.download(id)).url; } catch (e) { setError(String(e)); } }}>
          Download files (.zip)
        </button>
      )}
    </section>
  );
}

function Workspace() {
  const [prompt, setPrompt] = useState("");
  const [projects, setProjects] = useState<Project[]>([]);
  const [openId, setOpenId] = useState<string | null>(null);
  const [error, setError] = useState("");

  const refresh = () => api.list().then(setProjects).catch((e) => setError(String(e)));
  useEffect(() => { refresh(); }, []);

  async function run(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const { id } = await api.create(prompt);
      setPrompt("");
      setOpenId(id);
      refresh();
    } catch (err) {
      setError(String(err));
    }
  }

  return (
    <>
      <form className="card" onSubmit={run}>
        <textarea rows={3} maxLength={4000} aria-label="Task" placeholder="Describe what to build…" value={prompt} onChange={(e) => setPrompt(e.target.value)} required />
        <div className="examples">
          {EXAMPLES.map((x) => <button type="button" className="chip" key={x} onClick={() => setPrompt(x)}>{x}</button>)}
        </div>
        <button>Run agents</button>
        {error && <p className="error" role="alert">{error}</p>}
      </form>
      {openId && <ProjectView key={openId} id={openId} onFinished={refresh} />}
      {projects.length > 0 && <h3>Your runs</h3>}
      <ul className="projects">
        {projects.map((p) => (
          <li key={p.id}>
            <button aria-current={p.id === openId} onClick={() => setOpenId(p.id)}>
              <Pill status={p.status} />
              <span>{p.prompt.slice(0, 80)}</span>
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}

export default function App() {
  const [signedIn, setSignedIn] = useState<boolean | null>(authClient ? null : true);
  const [email, setEmail] = useState("");

  async function check() {
    if (!authClient) return;
    const { data } = await authClient.getSession();
    setSignedIn(Boolean(data?.user));
    setEmail(data?.user?.email ?? "");
  }
  useEffect(() => { check(); }, []);

  return (
    <main>
      <header>
        <div>
          <h1>Forge</h1>
          <p className="muted">Planner, coder and reviewer agents in a sealed sandbox</p>
        </div>
        {authClient && signedIn && (
          <span>
            {email} <button className="secondary" onClick={async () => { await authClient!.signOut(); window.location.reload(); }}>Sign out</button>
          </span>
        )}
      </header>
      {signedIn === null ? <p>Loading…</p> : signedIn ? <Workspace /> : <Login onDone={check} />}
    </main>
  );
}
