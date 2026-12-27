importScripts("https://cdn.jsdelivr.net/pyodide/v0.28.3/full/pyodide.js");

const ready = (async () => {
  // The page passes its build number, so a cached engine never answers for a newer page.
  const zip = fetch(`kavach.zip${self.location.search}`).then((r) => r.arrayBuffer());
  const py = await loadPyodide();
  await py.loadPackage(["pyyaml", "pydantic"]);
  py.unpackArchive(await zip, "zip");
  const call = await py.runPythonAsync("from kavach.bridge import call\ncall");
  postMessage({ ready: true });
  return call;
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
