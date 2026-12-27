"""Everything around the model: packages, data, documents, cloud setup and records.

Many of these are questions more than faults, because the answer may live outside the code. Those
have a low severity. They never block a release, and the report keeps them apart.
"""

import ast
import csv
import json
import re
from collections import Counter
from collections.abc import Iterator

from .trust import described

Hit = tuple[str, int, str]

# A wrong letter in one of these is a common way to get a stranger's package installed.
_POPULAR = set(
    "accelerate aiohttp anthropic boto3 chromadb cohere crewai cryptography datasets django "
    "dspy fastapi fastmcp flask gradio httpx huggingface-hub joblib jupyter keras langchain "
    "langchain-community langchain-core langchain-openai langgraph litellm llama-index matplotlib "
    "mistralai mlflow numpy ollama openai opencv-python pandas pillow pinecone playwright psycopg2 "
    "psycopg pydantic pymongo pymssql pymysql pytest python-dotenv pytorch "
    "qdrant-client redis requests "
    "safetensors scikit-learn scipy selenium sentence-transformers sqlalchemy starlette streamlit "
    "tensorflow tiktoken tokenizers torch transformers urllib3 uvicorn vllm weaviate-client "
    "express react react-dom next typescript lodash axios webpack zod dotenv commander chalk vite "
    "eslint prettier jsonwebtoken mongoose nodemon tailwindcss".split()
)
_REQUIREMENT = re.compile(r"^([A-Za-z][\w.-]*)(?:\[[^\]]*\])?\s*(?:==\s*([\w.]+))?")
_TRAITS = re.compile(
    r"^(?:gender|sex|race|ethnicity|religion|caste|marital_status|disability|nationality"
    r"|pin_?code|zip_?code|mother_tongue|sexual_orientation)$",
    re.I,
)
_PERSONAL = re.compile(r"e_?mail|phone|mobile|aadhaa?r|\bpan_|passport|ssn|address|birth", re.I)
_SECTIONS = {"what it is for": r"intended use|purpose|use", "its limits": r"limitation|risk"}
_CARD = re.compile(r"(?:^|/)model[_-]?card[^/]*\.md$", re.I)
_ORIGIN = re.compile(
    r"(?:^|/)(?:data_?(?:sheets?|cards?|sets?)|dataset_info)[^/]*(?:/|\.\w+$)", re.I
)
_CHECKED = re.compile(r"validate|BaseModel|TypeAdapter|parse_obj|jsonschema|response_format|schema")
_LIMITER = re.compile(r"limiter|rate_?limit|throttl|quota", re.I)
_SOURCES = re.compile(r"citation|source|metadata", re.I)
_FILTERS = {"filter", "where", "expr", "namespace", "tenant", "query_filter", "partition_names"}
_SEARCH = re.compile(r"^(?:similarity_search\w*|max_marginal_relevance_search)$")
_REQUESTS = re.compile(r"^requests\.(?:get|post|put|patch|delete|request)$")
_EMBEDS = {"embed", "embed_query", "embed_documents"}
_ASKS_SECRET = re.compile(r"password|api.?key|secret|card number|cvv|\botp\b", re.I)
_NO_WAY_BACK = re.compile(r"(?:^|_)(?:delete|remove|refund|transfer|pay|wipe|close)(?:_|$)", re.I)
_DELETES = re.compile(r"\b(?:DELETE\s+FROM|DROP\s+TABLE|TRUNCATE)\b")
_APPROVED = re.compile(
    r"approv|confirm|interrupt|elicit|role|permission|authori[sz]|is_admin", re.I
)
_BODY = {"body", "data", "payload", "params", "request", "req"}
_TERRAFORM = re.compile(r'^resource\s+"([\w]+)"\s+"([\w-]+)"', re.M)


def package_files(path: str) -> bool:
    return bool(re.search(r"(?:^|/)(?:requirements[^/]*\.txt|package\.json)$", path))


def packages(path: str, text: str) -> Iterator[tuple[str, str, int]]:
    """Name, exact version if there is one, and the line."""
    if path.endswith(".json"):
        try:
            data = json.loads(text)
        except (ValueError, RecursionError):
            return
        lines = text.splitlines()
        for group in ("dependencies", "devDependencies"):
            listed = data.get(group) if isinstance(data, dict) else None
            for name, version in (listed if isinstance(listed, dict) else {}).items():
                line = next((n for n, at in enumerate(lines, 1) if f'"{name}"' in at), 1)
                exact = re.fullmatch(r"\d[\w.+-]*", str(version))
                yield name, exact.group() if exact else "", line
        return
    for number, line in enumerate(text.splitlines(), 1):
        if match := _REQUIREMENT.match(line.strip()):
            yield match[1].lower().replace("_", "-"), match[2] or "", number


def _one_apart(a: str, b: str) -> bool:
    """One letter added, dropped or changed, or two neighbours swapped."""
    if a == b or abs(len(a) - len(b)) > 1 or min(len(a), len(b)) < 5:
        return False
    i = next((n for n, (x, y) in enumerate(zip(a, b, strict=False)) if x != y), min(len(a), len(b)))
    if len(a) == len(b):
        swapped = a[i : i + 2] == b[i : i + 2][::-1] and a[i + 2 :] == b[i + 2 :]
        return a[i + 1 :] == b[i + 1 :] or swapped
    return a[i + 1 :] == b[i:] if len(a) > len(b) else a[i:] == b[i + 1 :]


def check(path: str, text: str) -> list[Hit]:
    """Files that aren't code."""
    hits: list[Hit] = []
    if package_files(path):
        for name, _, line in packages(path, text):
            near = [p for p in _POPULAR if _one_apart(name, p)] if name not in _POPULAR else []
            if near:
                hits.append(("KV-SCAN-25", line, f"{name} is one letter away from {near[0]}"))
    if path.endswith(".sha256") and text == "different":
        hits.append(("KV-SCAN-36", 1, "The file next to it has another fingerprint"))
    if _CARD.search(path):
        hits += _card(text)
    if path.endswith(".csv"):
        hits += _lopsided(text)
    if path.endswith(".tf"):
        hits += _cloud(text)
    if path.endswith((".json", ".yaml", ".yml", ".tf")):
        for number, line in enumerate(text.splitlines(), 1):
            if re.search(r"""["']?\bactions?["']?\s*[:=]\s*\[?\s*["']\*["']""", line, re.I):
                hits.append(("KV-SCAN-42", number, "This role may do everything"))
            if re.search(r"""["']?\$ref["']?\s*:\s*["']?https?://""", line):
                hits.append(("KV-SCAN-41", number, "A schema is loaded from another server"))
            if path.endswith((".yaml", ".yml")) and "feature" in line.lower():
                found = [w for w in re.findall(r"\w+", line) if _TRAITS.match(w)]
                if found:
                    hits.append(("KV-SCAN-34", number, f"{', '.join(found)} is used"))
    return hits


def _card(text: str) -> Iterator[Hit]:
    parts = re.split(r"(?m)^#+\s*(.+)$", text)
    filled = {
        title.lower(): body.strip()
        for title, body in zip(parts[1::2], parts[2::2], strict=True)
        if body.strip() and not re.fullmatch(r"(?:tbd|todo|n/?a|\W)*", body.strip(), re.I)
    }
    for what, pattern in _SECTIONS.items():
        if not any(re.search(pattern, title) for title in filled):
            yield "KV-SCAN-32", 1, f"The model card doesn't say {what}"


def _lopsided(text: str) -> Iterator[Hit]:
    rows = list(csv.reader(text.splitlines()[:20_001]))
    if len(rows) < 50:
        return
    groups = {"gender", "sex", "language", "region", "state", "religion", "caste", "age_band"}
    for column, title in enumerate(rows[0]):
        if title.strip().lower() not in groups:
            continue
        counts = Counter(row[column] for row in rows[1:] if len(row) > column and row[column])
        total = sum(counts.values())
        rare = [v for v, n in counts.items() if n < total * 0.1]
        if 1 < len(counts) <= 20 and rare:
            share = min(counts.values()) / total
            yield "KV-SCAN-35", 1, f"Only {share:.0%} of rows have {title} {rare[-1][:30]}"


def _cloud(text: str) -> Iterator[Hit]:
    needs = {
        "aws_sagemaker_notebook_instance": ("kms_key_id", "has no encryption key of its own"),
        "aws_sagemaker_domain": ("VpcOnly", "can be reached over the internet"),
        "aws_sagemaker_endpoint_configuration": ("kms_key_arn", "stores data without your key"),
        "aws_bedrockagent_agent": ("guardrail_configuration", "has no guardrail"),
        "azurerm_machine_learning_workspace": (
            "public_network_access_enabled = false",
            "can be reached over the internet",
        ),
        "google_vertex_ai_endpoint": ("network", "isn't inside a private network"),
        "google_notebooks_instance": ("no_public_ip", "has a public address"),
    }
    starts = list(_TERRAFORM.finditer(text))
    for match, after in zip(starts, [*starts[1:], None], strict=True):
        if match[1] in needs:
            wanted, problem = needs[match[1]]
            body = re.sub(r"\s+", " ", text[match.start() : after.start() if after else None])
            if wanted not in body:
                line = text.count("\n", 0, match.start()) + 1
                yield "KV-SCAN-37", line, f"{match[2]} {problem}"


def _texts(node: ast.AST) -> list[str]:
    found = [n.value for n in ast.walk(node) if isinstance(n, ast.Constant)]
    return [value for value in found if isinstance(value, str)]


def _names(node: ast.AST) -> list[str]:
    """Names in a value, but not those that go through another function first, such as mask(x)."""
    if isinstance(node, ast.Name):
        return [node.id]
    if isinstance(node, ast.Call):
        return []
    return [name for inner in ast.iter_child_nodes(node) for name in _names(inner)]


def in_python(tree: ast.Module, text: str, name_of, is_model_call) -> list[Hit]:
    """Checks that need the code's structure, but not where each value came from."""
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    uses_model = any(map(is_model_call, calls))
    callers = _callers(tree, name_of, is_model_call)
    hits = [hit for node in calls for hit in _call(node, name_of(node.func), text, uses_model)]
    hits += [hit for node in filter(is_model_call, calls) for hit in _callers_choice(node)]
    for node in ast.walk(tree):
        found = None
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            if detail := _acts_alone(node, name_of):
                hits.append(("KV-SCAN-48", node.lineno, detail))
            route = _route(node, name_of)
            if route and node.name in callers and not _LIMITER.search(text):
                found = "KV-SCAN-28", f"{route} calls the model"
            if route.endswith("/mcp") and not re.search("origin", text, re.I):
                found = "KV-SCAN-44", "Any web page could call it"
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            target = name_of(node.targets[0])
            if target.lower().endswith("description") and isinstance(node.value.value, str):
                hits += described(target, node.lineno, node.value.value)
        elif isinstance(node, ast.Assign) and isinstance(node.value, ast.List):
            target = " ".join(name_of(t) for t in node.targets).lower()
            traits = [word for word in _texts(node.value) if _TRAITS.match(word)]
            held_back = re.search(r"sensitive|protected|exclude|drop", target)
            if traits and not held_back and re.search(r"feature|column|predictor", target):
                found = "KV-SCAN-34", f"{', '.join(traits)} is used"
        elif isinstance(node, ast.Dict):
            fields = {
                getattr(k, "value", None): v for k, v in zip(node.keys, node.values, strict=True)
            }
            if str(getattr(fields.get("$ref"), "value", "")).startswith("http"):
                found = "KV-SCAN-41", "A schema is loaded from another server"
        if found:
            hits.append((found[0], node.lineno, found[1]))
    return list(dict.fromkeys(hits))


def _call(node: ast.Call, name: str, text: str, uses_model: bool) -> Iterator[Hit]:
    last, line = name.rsplit(".", 1)[-1], node.lineno
    given = {k.arg: k.value for k in node.keywords}
    if _REQUESTS.match(name) and not {"timeout", None} & given.keys():
        yield "KV-SCAN-27", line, f"{name}() can wait forever"
    retries = getattr(given.get("max_retries"), "value", 0)
    if isinstance(retries, int) and retries > 5:
        yield "KV-SCAN-27", line, f"It retries {retries} times"
    if _SEARCH.match(last) and not (_FILTERS | {None}) & given.keys():
        yield "KV-SCAN-29", line, f"{last}() searches everyone's documents"
    if _SEARCH.match(last) and not _SOURCES.search(text):
        yield "KV-SCAN-43", line, "The answer doesn't name its sources"
    if last == "add_documents" and not re.search(r"allow|valid|check|scan|metadata", text):
        yield "KV-SCAN-30", line, "Documents go in without a check"
    if last in _EMBEDS or name.endswith("embeddings.create"):
        words = [w for a in [*node.args, *given.values()] for w in _names(a)]
        if personal := next(filter(_PERSONAL.search, words), None):
            yield "KV-SCAN-31", line, f"{personal} is turned into a vector"
    if last == "encode" and getattr(given.get("allowed_special"), "value", "") == "all":
        yield "KV-SCAN-06", line, "People can type the model's own control words"
    if last == "launch_persistent_context" or (
        re.search("launch|argument", last)
        and any(t.startswith("--user-data-dir") for t in _texts(node))
    ):
        yield "KV-SCAN-39", line, "The agent browses with a saved profile"
    if "elicit" in last.lower() and _ASKS_SECRET.search(" ".join(_texts(node))):
        yield "KV-SCAN-40", line, "A tool asks the user for a secret"
    reply = last == "loads" and re.search("content|text", ast.dump(node))
    if reply and uses_model and not _CHECKED.search(text):
        yield "KV-SCAN-26", line, "The reply is used without a check"
    if (sent := given.get("headers")) and "authorization" in ast.dump(sent).lower():
        inner = {n.id for n in ast.walk(sent) if isinstance(n, ast.Name)}
        if {"authorization", "user_token", "request"} & inner:
            yield "KV-SCAN-33", line, "The user's own login is passed on"


def _acts_alone(node: ast.FunctionDef | ast.AsyncFunctionDef, name_of) -> str:
    marks = [m.func if isinstance(m, ast.Call) else m for m in node.decorator_list]
    if not any(name_of(m).rsplit(".", 1)[-1] in ("tool", "function_tool") for m in marks):
        return ""
    inside = [n for part in node.body for n in ast.walk(part)]
    asks = [name_of(n.func) for n in inside if isinstance(n, ast.Call)]
    written = [t for n in inside if isinstance(n, ast.Constant) and isinstance(t := n.value, str)]
    risky = _NO_WAY_BACK.search(node.name) or any(map(_DELETES.search, written))
    return f"{node.name}() asks nobody" if risky and not any(map(_APPROVED.search, asks)) else ""


def _callers_choice(node: ast.Call) -> Iterator[Hit]:
    for given in node.keywords:
        if given.arg not in ("model", "max_tokens"):
            continue
        value = given.value
        if isinstance(value, ast.Call) and getattr(value.func, "attr", "") == "get":
            value = value.func
        root = getattr(value, "value", None)
        if isinstance(value, ast.Attribute | ast.Subscript) and getattr(root, "id", "") in _BODY:
            yield "KV-SCAN-49", node.lineno, f"{given.arg} comes straight from the request"


def _route(node: ast.FunctionDef | ast.AsyncFunctionDef, name_of) -> str:
    for mark in node.decorator_list:
        if not isinstance(mark, ast.Call) or not mark.args:
            continue
        verb = name_of(mark.func).rsplit(".", 1)[-1]
        if verb in ("get", "post", "put", "route") and isinstance(mark.args[0], ast.Constant):
            return str(mark.args[0].value)
    return ""


def _callers(tree: ast.Module, name_of, is_model_call) -> set[str]:
    """Functions in this file that reach a model, directly or through another one."""
    bodies = {
        n.name: list(ast.walk(n))
        for n in ast.walk(tree)
        if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
    }
    found = {name for name, body in bodies.items() if any(map(is_model_call, body))}
    uses = {
        name: {name_of(n.func) for n in body if isinstance(n, ast.Call)}
        for name, body in bodies.items()
    }
    for _ in range(5):
        more = {name for name, used in uses.items() if used & found} - found
        if not more:
            break
        found |= more
    return found


def in_project(files: dict[str, str], uses_ai: bool) -> Iterator[tuple[str, Hit]]:
    """What only the whole project can show."""
    code = {p: t for p, t in files.items() if p.endswith((".py", ".ipynb", ".js", ".ts"))}
    trains = next(
        ((p, t) for p, t in code.items() if re.search(r"\bread_(?:csv|parquet|json)\(", t)
         and re.search(r"\.fit\(|Trainer\(", t)), None)  # fmt: skip
    if trains:
        path, text = trains
        line = text[: re.search(r"\bread_(?:csv|parquet|json)\(", text).start()].count("\n") + 1
        if not any(_ORIGIN.search(p) for p in files):
            yield path, ("KV-SCAN-38", line, "Nothing says where this data came from")
        if not any(_CARD.search(p) for p in files):
            yield path, ("KV-SCAN-32", line, "A model is trained here and has no model card")
    addresses = {p: dict(re.findall(r"(?m)^(\w*(?:URL|ENDPOINT|HOST))=(\S+)", t))
                 for p, t in files.items() if re.search(r"(?:^|/)\.env\.\w+$", p)}  # fmt: skip
    live = {p: v for p, v in addresses.items() if re.search(r"prod", p)}
    for path, values in live.items():
        for other, theirs in addresses.items():
            same = [k for k, v in values.items() if theirs.get(k) == v]
            if other != path and "example" not in other and same:
                yield other, ("KV-SCAN-45", 1, f"{same[0]} is the same as in production")
    if uses_ai and code:
        everything = "\n".join(code.values())
        if not re.search(r"\blog(?:ger|ging)?\b|audit|structlog|loguru", everything, re.I):
            yield "", ("KV-SCAN-46", 0, "Nothing in the code writes a log")
        agent = re.search(r"AgentExecutor|create_react_agent|StateGraph|Crew\(|Agent\(", everything)
        if agent and not re.search(r"kill_?switch|disable|enabled|feature_?flag", everything, re.I):
            yield "", ("KV-SCAN-47", 0, "Nothing in the code can switch the agent off")
