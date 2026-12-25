importScripts("https://cdn.jsdelivr.net/pyodide/v0.28.3/full/pyodide.js");

const BRIDGE = `
import json, time
from kavach.classifier import classify, screen
from kavach.guard import Guard
from kavach.policy import load_policy

guard = Guard(load_policy("policy.yaml"))

def check(text):
    start = time.perf_counter()
    review = guard.check_request({"model": "demo", "messages": [{"role": "user", "content": text}]})
    findings = screen(text, guard.policy.attack_threshold)
    ms = (time.perf_counter() - start) * 1000
    return json.dumps({
        "action": review.action,
        "sees": None if review.blocked else review.body["messages"][-1]["content"],
        "findings": [{"check": f.check, "evidence": f.evidence} for f in findings],
        "rules": [{"id": r.id, "clauses": r.clauses} for r in review.fired],
        "masked": review.vault.counts(),
        "policy": f"{guard.policy.name}@{guard.policy.version}",
        "ms": round(ms, 1),
    })

classify("warm up")
check
`;

const ready = (async () => {
  const say = (text) => postMessage({ progress: text });
  say("Starting Python in your browser");
  const py = await loadPyodide();
  say("Loading scikit-learn");
  await py.loadPackage(["pyyaml", "pydantic", "scikit-learn"]);
  say("Training Kavach's model");
  const code = await fetch("kavach.zip").then((r) => r.arrayBuffer());
  py.unpackArchive(code, "zip");
  const check = await py.runPythonAsync(BRIDGE);
  postMessage({ ready: true });
  return check;
})();

ready.catch((error) => postMessage({ failed: String(error) }));

onmessage = async ({ data }) => {
  const check = await ready;
  postMessage({ id: data.id, result: JSON.parse(check(data.text)) });
};
