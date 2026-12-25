import { useCallback, useEffect, useRef, useState } from "react";
import type { Decision, Verdict } from "./types";

export type Status = "loading" | "ready" | "failed";
type Pending = Omit<Decision, "verdict">;

export function useKavach() {
  const worker = useRef<Worker | null>(null);
  const pending = useRef<Pending | null>(null);
  const count = useRef(0);
  const [status, setStatus] = useState<Status>("loading");
  const [progress, setProgress] = useState("Starting");
  const [log, setLog] = useState<Decision[]>([]);

  useEffect(() => {
    const instance = new Worker(new URL("worker.js", document.baseURI));
    instance.onmessage = ({ data }) => {
      if (data.progress) setProgress(data.progress);
      if (data.ready) setStatus("ready");
      if (data.failed) setStatus("failed");
      const asked = pending.current;
      if (data.result && !data.result.error && asked && data.id === asked.id) {
        setLog((old) => [{ ...asked, verdict: data.result as Verdict }, ...old].slice(0, 200));
        pending.current = null;
      }
    };
    worker.current = instance;
    return () => instance.terminate();
  }, []);

  const check = useCallback((text: string, model: string, policy: string) => {
    pending.current = { id: ++count.current, at: new Date(), text, model };
    worker.current?.postMessage({ id: count.current, text, model, policy });
  }, []);

  return { status, progress, log, check };
}
