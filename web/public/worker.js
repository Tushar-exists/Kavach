importScripts("https://cdn.jsdelivr.net/pyodide/v0.28.3/full/pyodide.js");

const BRIDGE = `
import json, time
from pydantic import ValidationError
from kavach.classifier import classify, screen
from kavach.guard import Guard
from kavach.policy import parse_policy

def check(text, model, policy_text):
    try:
        policy = parse_policy(policy_text.encode())
    except ValidationError as error:
        return json.dumps({"error": error.errors()[0]["msg"]})
    start = time.perf_counter()
    body = {"model": model, "messages": [{"role": "user", "content": text}]}
    review = Guard(policy).check_request(body)
    ms = (time.perf_counter() - start) * 1000
    return json.dumps({
        "action": review.action,
        "sees": None if review.blocked else review.body["messages"][-1]["content"],
        "found": [
            {
                "check": f.check,
                "words": [w for w in f.evidence if not w.startswith("model ")],
                "confidence": next((w[6:] for w in f.evidence if w.startswith("model ")), None),
            }
            for f in screen(text, policy.attack_threshold)
        ],
        "rules": [{"id": r.id, "check": r.check, "action": r.action, "clauses": r.clauses} for r in review.fired],
        "version": policy.version,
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
  postMessage({ id: data.id, result: JSON.parse(check(data.text, data.model, data.policy)) });
};
