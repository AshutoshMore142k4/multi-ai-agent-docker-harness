// DLC: live step log over Neon Realtime. Used only when the realtime + function URLs are configured.
import { createRealtimeClient, type SealedLiveQuery } from "@neon/realtime/client";
import { RealtimeProvider, useLiveQuery } from "@neon/realtime-react";
import { useCallback, useEffect, useState } from "react";
import { api, REALTIME_URL, type Step } from "./api";
import { StepList } from "./StepList";

const client = REALTIME_URL ? createRealtimeClient({ url: REALTIME_URL }) : null;

function Live({ sealed, projectId }: { sealed: SealedLiveQuery<Step>; projectId: string }) {
  const refreshQuery = useCallback(
    () => api.sealSteps(projectId) as Promise<SealedLiveQuery<Step>>,
    [projectId],
  );
  const { data, status, error } = useLiveQuery(sealed, { refreshQuery });
  if (status === "error") return <p className="error">Live updates stopped: {error?.message}</p>;
  if (data === undefined) return <p>Connecting…</p>;
  return <StepList steps={[...data].sort((a, b) => a.n - b.n)} />;
}

export function LiveSteps({ projectId }: { projectId: string }) {
  const [sealed, setSealed] = useState<SealedLiveQuery<Step> | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    setSealed(null);
    api.sealSteps(projectId).then((s) => setSealed(s as SealedLiveQuery<Step>), (e) => setErr(String(e)));
  }, [projectId]);
  if (!client) return null;
  if (err) return <p className="error">{err}</p>;
  if (!sealed) return <p>Connecting…</p>;
  return (
    <RealtimeProvider client={client}>
      <Live key={projectId} sealed={sealed} projectId={projectId} />
    </RealtimeProvider>
  );
}
