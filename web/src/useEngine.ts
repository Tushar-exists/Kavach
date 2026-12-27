import { useCallback, useEffect, useRef, useState } from "react";
import { ask, LIVE } from "./live";

export type Status = "loading" | "ready" | "failed";
type Method = "validate" | "scan";
type Waiting = { resolve: (value: never) => void; reject: (error: Error) => void };

/** Kavach's Python code. The app asks the Kavach that is running, the website runs it in a worker. */
export function useEngine() {
  const worker = useRef<Worker | null>(null);
  const waiting = useRef(new Map<number, Waiting>());
  const count = useRef(0);
  const [status, setStatus] = useState<Status>(LIVE ? "ready" : "loading");

  useEffect(() => {
    if (LIVE) return;
    const instance = new Worker(new URL(`worker.js?build=${__BUILD__}`, document.baseURI));
    instance.onmessage = ({ data }) => {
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

  const call = useCallback(<T,>(method: Method, ...args: unknown[]): Promise<T> => {
    if (LIVE) return ask<T>("work", { method, args });
    return new Promise<T>((resolve, reject) => {
      const id = ++count.current;
      waiting.current.set(id, { resolve: resolve as Waiting["resolve"], reject });
      worker.current?.postMessage({ id, method, args });
    });
  }, []);

  return { status, call };
}
