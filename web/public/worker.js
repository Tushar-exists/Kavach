importScripts("https://cdn.jsdelivr.net/pyodide/v0.28.3/full/pyodide.js");

const ready = (async () => {
  const say = (text) => postMessage({ progress: text });
  say("Starting Python");
  const py = await loadPyodide();
  say("Loading scikit-learn");
  await py.loadPackage(["pyyaml", "pydantic", "scikit-learn"]);
  say("Training the detector");
  const fresh = { cache: "no-cache" }; // a cached engine could disagree with a newer page
  const [code, bridge] = await Promise.all([
    fetch("kavach.zip", fresh).then((r) => r.arrayBuffer()),
    fetch("bridge.py", fresh).then((r) => r.text()),
  ]);
  py.unpackArchive(code, "zip");
  await py.runPythonAsync(bridge);
  postMessage({ ready: true });
  return py.globals.get("call");
})();

ready.catch((error) => postMessage({ failed: String(error) }));

onmessage = async ({ data: { id, method, args } }) => {
  try {
    const call = await ready;
    postMessage({ id, result: JSON.parse(call(method, JSON.stringify(args))) });
  } catch (error) {
    postMessage({ id, error: String(error).trim().split("\n").at(-1) });
  }
};
