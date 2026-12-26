"""What to paste to put an agent behind Kavach. It prints, and never edits your settings."""

CLAUDE = """\
Claude Code: run these, then start `claude` in the same terminal.
Your own login or API key keeps working.

  {set}ANTHROPIC_BASE_URL={q}{url}{q}
  {set}ANTHROPIC_CUSTOM_HEADERS={q}x-kavach-key: {key}{q}

Let it ask Kavach too (optional):

  claude mcp add --transport http kavach {url}/mcp --header "x-kavach-key: {key}"
"""

CODEX = """\
Codex: add this to ~/.codex/config.toml. It needs OPENAI_API_KEY to be set.

  model_provider = "kavach"      # above the first [section]

  [model_providers.kavach]
  name = "Kavach"
  base_url = "{url}/v1"
  wire_api = "responses"
  env_key = "OPENAI_API_KEY"
  http_headers = {{ "x-kavach-key" = "{key}" }}

  [mcp_servers.kavach]           # optional: lets it ask Kavach too
  url = "{url}/mcp"
  http_headers = {{ "x-kavach-key" = "{key}" }}
"""

APP = """\
Your own product: set these in its environment. Its code stays the same.
The gateway needs OPENAI_API_KEY, so the product never holds it.

  {set}OPENAI_BASE_URL={q}{url}/v1{q}
  {set}OPENAI_API_KEY={q}{key}{q}
"""

AGENTS = {"claude": CLAUDE, "codex": CODEX, "app": APP}


def steps(agent: str, url: str, key: str, windows: bool) -> str:
    start = "$env:" if windows else "export "
    return AGENTS[agent].format(url=url.rstrip("/"), key=key, set=start, q='"')
