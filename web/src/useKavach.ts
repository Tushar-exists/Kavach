import { useCallback, useEffect, useRef, useState } from "react";
import type { Throw, Verdict } from "./types";

type Status = "loading" | "ready" | "failed";
interface Request {
  text: string;
  model: string;
  policy: string;
}

export function useKavach() {
  const worker = useRef<Worker | null>(null);
  const sent = useRef<{ id: number; text: string }>({ id: 0, text: "" });
  const [status, setStatus] = useState<Status>("loading");
  const [last, setLast] = useState<Throw | null>(null);

  useEffect(() => {
    const instance = new Worker(new URL("worker.js", document.baseURI));
    instance.onmessage = ({ data }) => {
      if (data.ready) setStatus("ready");
      if (data.failed) setStatus("failed");
      if (data.result && !data.result.error && data.id === sent.current.id) {
        setLast({ ...sent.current, verdict: data.result as Verdict });
      }
    };
    worker.current = instance;
    return () => instance.terminate();
  }, []);

  const check = useCallback(({ text, model, policy }: Request) => {
    sent.current = { id: sent.current.id + 1, text };
    worker.current?.postMessage({ id: sent.current.id, text, model, policy });
  }, []);

  return { status, last, check, setLast };
}
