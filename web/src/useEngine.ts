import { useCallback, useEffect, useRef, useState } from "react";

export type Status = "loading" | "ready" | "failed";
type Waiting = { resolve: (value: never) => void; reject: (error: Error) => void };

/** Kavach's Python code, running in a worker so the page never freezes. */
export function useEngine() {
  const worker = useRef<Worker | null>(null);
  const waiting = useRef(new Map<number, Waiting>());
  const count = useRef(0);
  const [status, setStatus] = useState<Status>("loading");
  const [progress, setProgress] = useState("Starting");

  useEffect(() => {
    const instance = new Worker(new URL(`worker.js?build=${__BUILD__}`, document.baseURI));
    instance.onmessage = ({ data }) => {
      if (data.progress) setProgress(data.progress);
      if (data.ready) setStatus("ready");
      if (data.failed) setStatus("failed");
      const call = waiting.current.get(data.id);
      if (!call) return;
      waiting.current.delete(data.id);
      if (data.error) call.reject(new Error(data.error));
      else call.resolve(data.result as never);
    };
    worker.current = instance;
    return () => instance.terminate();
  }, []);

  const call = useCallback(<T,>(method: "validate" | "scan" | "check" | "attack" | "agent", ...args: unknown[]) =>
    new Promise<T>((resolve, reject) => {
      const id = ++count.current;
      waiting.current.set(id, { resolve: resolve as Waiting["resolve"], reject });
      worker.current?.postMessage({ id, method, args });
    }), []);

  return { status, progress, call };
}

export type Engine = ReturnType<typeof useEngine>;
