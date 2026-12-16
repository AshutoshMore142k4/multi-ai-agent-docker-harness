import { useEffect, useState, type FormEvent } from "react";
import { api, authClient, LIVE_URL, REALTIME_URL, type Project } from "./api";
import { LiveSteps } from "./LiveSteps";
import { StepList } from "./StepList";

const LIVE = Boolean(LIVE_URL && REALTIME_URL);

// ---------- DLC: login with Neon Auth ----------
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
      <input type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} required />
      <input type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
      {error && <p className="error">{error}</p>}
      <button>{mode === "in" ? "Sign in" : "Sign up"}</button>
      <a onClick={() => setMode(mode === "in" ? "up" : "in")}>
        {mode === "in" ? "No account? Sign up" : "Have an account? Sign in"}
      </a>
    </form>
  );
}

// ---------- One project: status, steps, answer, download ----------
function ProjectView({ id, onFinished }: { id: string; onFinished: () => void }) {
  const [project, setProject] = useState<Project | null>(null);

  useEffect(() => {
    let stop = false;
    async function poll() {
      const p = await api.get(id);
      if (stop) return;
      setProject(p);
      if (p.status === "queued" || p.status === "running") setTimeout(poll, 1500);
      else onFinished();
    }
    poll();
    return () => { stop = true; };
  }, [id]);

  if (!project) return <p>Loading…</p>;
  const finished = project.status !== "queued" && project.status !== "running";
  return (
    <div className="card">
      <p className="muted">{project.prompt}</p>
      <p>Status: <b className={project.status}>{project.status}</b></p>
      {LIVE && !finished ? <LiveSteps projectId={id} /> : <StepList steps={project.steps ?? []} />}
      {project.answer && <pre className="answer">{project.answer}</pre>}
      {project.status === "done" && (
        <button onClick={async () => (window.location.href = (await api.download(id)).url)}>
          Download files (.zip)
        </button>
      )}
    </div>
  );
}

// ---------- Main screen ----------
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
        <textarea rows={3} placeholder="e.g. Build a Flask todo API with tests" value={prompt} onChange={(e) => setPrompt(e.target.value)} required />
        <button>Run agent</button>
        {error && <p className="error">{error}</p>}
      </form>
      {openId && <ProjectView key={openId} id={openId} onFinished={refresh} />}
      <h3>Your projects</h3>
      <ul className="projects">
        {projects.map((p) => (
          <li key={p.id} onClick={() => setOpenId(p.id)}>
            <span className={p.status}>{p.status}</span> {p.prompt.slice(0, 80)}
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
        <h1>Forge</h1>
        {authClient && signedIn && (
          <span>
            {email} <button onClick={async () => { await authClient!.signOut(); window.location.reload(); }}>Sign out</button>
          </span>
        )}
      </header>
      {signedIn === null ? <p>Loading…</p> : signedIn ? <Workspace /> : <Login onDone={check} />}
    </main>
  );
}
