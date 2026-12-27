import type { Files } from "./types";

const WANTED = /\.(py|ipynb|jsx?|tsx?|mjs|ya?ml|toml|json|env|ini|cfg|csv|txt|sh|md|mdc)$|(^|\/)(\.env[\w.]*|Dockerfile[\w.]*|Jenkinsfile|\.(cursor|windsurf|cline)rules)$/;
const SKIPPED = /(^|\/)(\.git|node_modules|\.?venv|dist|build|__pycache__|vendor|site)\/|\.min\.js$|-lock\.json$|\.lock$/;
const MAX_FILES = 800;
const MAX_BYTES = 400_000;

export const wanted = (path: string, size: number) => size <= MAX_BYTES && WANTED.test(path) && !SKIPPED.test(path);

/** Accepts owner/name or any GitHub link to a repository. */
export function repository(input: string): string | null {
  const link = input.trim().match(/^(?:https?:\/\/)?(?:www\.)?github\.com\/([\w.-]+)\/([\w.-]+?)(?:\.git)?(?:[/?#].*)?$/);
  const [, owner, name] = link ?? input.trim().match(/^([\w-]+)\/([\w.-]+)$/) ?? [];
  return owner ? `${owner}/${name}` : null;
}

async function github(path: string, token: string, accept = "application/vnd.github+json") {
  const headers: HeadersInit = { Accept: accept, ...(token && { Authorization: `Bearer ${token}` }) };
  const response = await fetch(`https://api.github.com/repos/${path}`, { headers });
  if (response.ok) return response;
  if (response.status === 404) throw new Error("GitHub can't find that repository. If it's private, add an access token.");
  if (response.status === 401) throw new Error("GitHub didn't accept that token.");
  if (response.status === 403 || response.status === 429) throw new Error("GitHub's hourly limit is used up. Add an access token, or open a folder.");
  throw new Error(`GitHub answered with an error (${response.status}).`);
}

export async function fromGitHub(repo: string, token: string, onProgress: (text: string) => void): Promise<Files> {
  const { default_branch: branch } = await (await github(repo, token)).json();
  const { tree } = await (await github(`${repo}/git/trees/${encodeURIComponent(branch)}?recursive=1`, token)).json();
  const paths = (tree as { path: string; type: string; size?: number }[])
    .filter(({ path, type, size }) => type === "blob" && wanted(path, size ?? 0))
    .map(({ path }) => path);
  if (paths.length > MAX_FILES) throw new Error(`That's ${paths.length} files, and the browser version stops at ${MAX_FILES}. Use the command line instead.`);

  const files: Files = {};
  let done = 0;
  const waiting = [...paths];
  const encode = (path: string) => path.split("/").map(encodeURIComponent).join("/");
  await Promise.all(Array.from({ length: 12 }, async () => {
    for (let path = waiting.pop(); path; path = waiting.pop()) {
      const response = token
        ? await github(`${repo}/contents/${encode(path)}?ref=${encodeURIComponent(branch)}`, token, "application/vnd.github.raw+json")
        : await fetch(`https://raw.githubusercontent.com/${repo}/${encodeURIComponent(branch)}/${encode(path)}`);
      if (!response.ok) throw new Error(`Couldn't read ${path}.`);
      files[path] = await response.text();
      onProgress(`Reading ${++done} of ${paths.length} files`);
    }
  }));
  return files;
}

export async function fromFolder(chosen: FileList): Promise<{ name: string; files: Files }> {
  const all = [...chosen];
  const name = all[0].webkitRelativePath.split("/")[0];
  const kept = all.map((file) => ({ file, path: file.webkitRelativePath.slice(name.length + 1) }))
    .filter(({ file, path }) => wanted(path, file.size));
  return { name, files: Object.fromEntries(await Promise.all(kept.map(async ({ file, path }) => [path, await file.text()]))) };
}
