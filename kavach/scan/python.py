import ast
import re
from collections.abc import Iterator

from . import trust
from .catalogue import MODEL, component

CLIENTS = {"OpenAI", "AsyncOpenAI", "Anthropic", "AsyncAnthropic", "Groq", "AsyncGroq"}
CHAT_CLIENTS = {"ChatOpenAI", "ChatAnthropic", "ChatGoogleGenerativeAI", "ChatGroq"}  # LangChain
ADDRESSES = {"base_url", "openai_api_base", "anthropic_api_url"}
CALLS = (
    "chat.completions.create",
    "responses.create",
    "messages.create",
    "models.generate_content",
    "litellm.completion",
    "litellm.acompletion",
)
LIMITS = {"max_tokens", "max_completion_tokens", "max_output_tokens", "config"}
LOADERS = {"SentenceTransformer", "CrossEncoder", "pipeline", "from_pretrained", "hf_hub_download"}
MODEL_ARGS = {"model", "model_name", "model_id", "llm_model", "embedding_model"}
PICKLES = {
    f"{module}.{call}"
    for module in ("pickle", "joblib", "dill", "cloudpickle")
    for call in ("load", "loads")
}
RUNNERS = {"eval", "exec", "os.system", "os.popen", "import_module", "__import__"}
QUERIES = {"execute", "executemany", "executescript"}
TOOL_MARKS = ("tool", "function_tool", "ai_function")  # @tool, @mcp.tool(), @function_tool
TOOL_MAKERS = {"Tool", "StructuredTool", "FunctionTool", "from_function", "from_defaults"}
# Frameworks pass these in. The model never fills them.
INJECTED = {"self", "cls", "ctx", "context", "runtime", "state", "config", "run_manager"}
# After one of these, a value can't carry a command any more.
CLEANERS = {"quote", "int", "float", "bool", "len", "escape", "UUID", "Decimal", "literal_eval"}
_CLEANER = re.compile(r"(?:^|_)(?:saniti[sz]e|escape|wrap|validate|clean)", re.I)
REQUESTS = {"request", "req"}
ROUTES = {"get", "post", "put", "patch", "delete", "route", "websocket"}
_SEARCHES = re.compile(r"retriev|similarity_search|get_relevant_documents", re.I)
SHOWS_HTML = {"Markup", "HTMLResponse", "HTML"}
SWITCHES = {
    "share": "share=True puts the app on a public address",
    "debug": "debug=True lets a visitor see or run code",
    "allow_dangerous_requests": "allow_dangerous_requests=True turns off a safety check",
    "allow_dangerous_code": "allow_dangerous_code=True turns off a safety check",
}
LOG_METHODS = {"debug", "info", "warning", "error", "exception"}

Hit = tuple[str, int, str]


def name_of(node: ast.AST) -> str:
    """a.b.c for an attribute chain. A call or index in the middle is skipped over."""
    parts = []
    while True:
        if isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
        elif isinstance(node, ast.Call | ast.Subscript | ast.Await):
            node = node.func if isinstance(node, ast.Call) else node.value
        else:
            break
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def is_model_call(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and name_of(node.func).endswith(CALLS)


class PythonFile(ast.NodeVisitor):
    """Walks one file in order, remembering which names hold model output or a caller's text."""

    def __init__(self, tree: ast.Module):
        self.hits: list[Hit] = []
        self.models: list[tuple[str, int]] = []
        self.components: list[tuple[str, str, int]] = []
        self.tools: list[tuple[str, int, tuple[str, ...]]] = []
        self.signatures = {
            node.name: _arguments(node)
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        }
        self.constants = {
            target.id: node.value.value
            for node in tree.body
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)
            for target in node.targets
            if isinstance(target, ast.Name)
        }
        self.outputs: set[str] = set()
        self.parameters: set[str] = set()
        self.chosen: set[str] = set()  # inside a tool: what the model picked
        self.visit(tree)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self._component(alias.name, node.lineno)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module and not node.level:
            self._component(node.module, node.lineno)

    def visit_FunctionDef(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        before = self.outputs, self.parameters, self.constants, self.chosen
        arguments = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
        self.outputs, self.constants = set(self.outputs), dict(self.constants)
        self.parameters = {a.arg for a in arguments} - {"self", "cls"}
        routes = [m for m in node.decorator_list if isinstance(m, ast.Call)]
        if any(name_of(m.func).rsplit(".", 1)[-1] in ROUTES for m in routes):
            self.chosen = {a.arg for a in arguments if _is_open(a) and a.annotation}
            self.chosen -= {a.arg for a in arguments if "Depends" in ast.dump(a.annotation or a)}
        for argument, default in self._defaults(node.args):
            self.constants[argument.arg] = self._text(default)
            if argument.arg in MODEL_ARGS:
                self._model(default)
        for mark in node.decorator_list:
            if name_of(mark).rsplit(".", 1)[-1] in TOOL_MARKS:
                given = _keywords(mark) if isinstance(mark, ast.Call) else {}
                name = self._text(given["name"]) if "name" in given else None
                if isinstance(mark, ast.Call) and mark.args:
                    name = name or self._text(mark.args[0])
                self.tools.append((name or node.name, node.lineno, self.signatures[node.name]))
                self.chosen = {a.arg for a in arguments if _is_open(a)} - INJECTED
                words = ast.get_docstring(node) or ""
                self.hits += trust.described(name or node.name, node.lineno, words)
        self.generic_visit(node)
        self.outputs, self.parameters, self.constants, self.chosen = before

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Assign(self, node: ast.Assign) -> None:
        self.generic_visit(node)
        names = {n.id for t in node.targets for n in ast.walk(t) if isinstance(n, ast.Name)}
        if self._holds_output(node.value):
            self.outputs |= names
        else:
            self.outputs -= names
        if self._outside(node.value):
            self.chosen = self.chosen | names
        else:
            self.chosen = self.chosen - names
        if any(name.lower() in MODEL_ARGS for name in names):
            self._model(node.value)

    def visit_While(self, node: ast.While) -> None:
        forever = isinstance(node.test, ast.Constant) and bool(node.test.value)
        inside = list(ast.walk(node))
        ends = any(isinstance(n, ast.Break | ast.Return | ast.Raise) for n in inside)
        if forever and not ends and any(map(is_model_call, inside)):
            self._hit("KV-SCAN-19", node, "This loop calls the model and never stops")
        self.generic_visit(node)

    def visit_Dict(self, node: ast.Dict) -> None:
        fields = {
            key.value: value
            for key, value in zip(node.keys, node.values, strict=True)
            if isinstance(key, ast.Constant)
        }
        role = fields.get("role")
        if isinstance(role, ast.Constant) and role.value in ("system", "developer"):
            self._system_prompt(fields.get("content"))
        if "model" in fields:
            self._model(fields["model"])
        self._tool_schema(fields)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        name = name_of(node.func)
        last = name.rsplit(".", 1)[-1]
        given = {k.arg: k.value for k in node.keywords}

        for argument in MODEL_ARGS & given.keys():
            self._model(given[argument])
            if is_model_call(node) and self._outside(given[argument]):
                self._hit("KV-SCAN-01", node, "Whoever sends the request picks the model")
        if last in LOADERS and node.args and last != "pipeline":
            self._model(node.args[0], loaded=True)
        if is_model_call(node):
            self._model_call(node, given)
        if last in CHAT_CLIENTS and not (LIMITS | {None}) & given.keys():
            self._hit("KV-SCAN-04", node, f"{last}() sets no limit on output")
        if last in CLIENTS | CHAT_CLIENTS and not (ADDRESSES | {None}) & given.keys():
            self._hit("KV-SCAN-03", node, f"{last}() talks to the provider directly")
        if last in TOOL_MAKERS:
            self._tool_object(node, given)
        self._loading(node, name, last, given)
        self._execution(node, name, last)
        self._logging(node, name, last)
        self._switches(node, name, last, given)
        self.generic_visit(node)

    def _tool_schema(self, fields: dict) -> None:
        """The form that OpenAI and Anthropic use: a name, a description and a JSON schema."""
        name = self._text(fields["name"]) if "name" in fields else None
        schema = fields.get("parameters") or fields.get("input_schema")
        if not name or not isinstance(schema, ast.Dict):
            return
        properties = _items(schema).get("properties")
        arguments = tuple(_items(properties)) if isinstance(properties, ast.Dict) else ()
        self.tools.append((name, fields["name"].lineno, arguments))

    def _tool_object(self, node: ast.Call, given: dict) -> None:
        target = given.get("func") or given.get("fn") or (node.args[0] if node.args else None)
        function = target.id if isinstance(target, ast.Name) else None
        function = function if function in self.signatures else None
        name = (self._text(given["name"]) if "name" in given else None) or function
        if name:
            self.tools.append((name, node.lineno, self.signatures.get(function, ())))

    def _model_call(self, node: ast.Call, given: dict) -> None:
        if not (LIMITS | {None}) & given.keys():  # None means **options, which may hold a limit
            self._hit("KV-SCAN-04", node, "This call sets no limit on output")
        for prompt in ("system", "instructions"):
            self._system_prompt(given.get(prompt))

    def _loading(self, node: ast.Call, name: str, last: str, given: dict) -> None:
        remote = given.get("trust_remote_code")
        if isinstance(remote, ast.Constant) and remote.value is True:
            self._hit("KV-SCAN-07", node, "trust_remote_code runs the publisher's Python")
        loose = given.get("allow_pickle") or given.get("allow_dangerous_deserialization")
        if isinstance(loose, ast.Constant) and loose.value is True:
            self._hit("KV-SCAN-07", node, f"{last}() may run code stored in the file")
        if name in ("yaml.unsafe_load", "yaml.full_load") or (
            name == "yaml.load" and "Safe" not in ast.dump(node)
        ):
            self._hit("KV-SCAN-07", node, f"{name} can build any object the file asks for")
        if name in PICKLES:
            self._hit("KV-SCAN-07", node, f"{name} runs code stored in the file")
        safe = given.get("weights_only")
        if name == "torch.load" and isinstance(safe, ast.Constant) and safe.value is False:
            self._hit("KV-SCAN-07", node, "weights_only=False allows code in the file to run")
        if last == "from_pretrained" and "revision" not in given and node.args:
            target = self._text(node.args[0])
            if target and "/" in target and not target.startswith((".", "/")):
                self._hit("KV-SCAN-08", node, f"{target} is loaded without a revision")

    def _execution(self, node: ast.Call, name: str, last: str) -> None:
        runs = name in RUNNERS or name.startswith("subprocess.")
        if (runs or last in QUERIES) and node.args and self._holds_output(node.args[0]):
            self._hit("KV-SCAN-05", node, f"Model output reaches {name}()")
        elif (runs or last in QUERIES) and node.args:
            target = node.args[0]
            shell = any(k.arg == "shell" and _is_true(k.value) for k in node.keywords)
            # A list starts one program, so only the program's name matters.
            if isinstance(target, ast.List) and not shell:
                target = target.elts[0] if target.elts else target
            if found := self._outside(target):
                self._hit("KV-SCAN-17", node, f"{', '.join(found)} reaches {name}()")

    def _switches(self, node: ast.Call, name: str, last: str, given: dict) -> None:
        for option, detail in SWITCHES.items():
            if option in given and _is_true(given[option]):
                if (option == "debug" and last != "run") or (
                    option == "share" and last != "launch"
                ):
                    continue
                self._hit("KV-SCAN-20", node, detail)
        raw = last in SHOWS_HTML or (
            "unsafe_allow_html" in given and _is_true(given["unsafe_allow_html"])
        )
        if raw and any(
            map(self._holds_output, [*node.args, *filter(None, [given.get("content")])])
        ):
            self._hit("KV-SCAN-18", node, f"{last}() shows model output as raw HTML")
        turns = given.get("max_iterations")
        if isinstance(turns, ast.Constant) and turns.value is None:
            self._hit("KV-SCAN-19", node, "max_iterations=None lets the agent run forever")
        if name.endswith("jwt.decode"):
            kinds = given.get("algorithms")
            unsigned = kinds is not None and "'none'" in ast.dump(kinds).lower()
            options = given.get("options")
            checks = _items(options) if isinstance(options, ast.Dict) else {}
            off = [given.get("verify"), checks.get("verify_signature")]
            if unsigned or any(isinstance(v, ast.Constant) and v.value is False for v in off):
                self._hit("KV-SCAN-21", node, "The token's signature isn't checked")

    def _logging(self, node: ast.Call, name: str, last: str) -> None:
        logs = name == "print" or (last in LOG_METHODS and "log" in name.lower())
        if not logs:
            return
        for argument in node.args:
            if self._holds_output(argument) or {"messages", "prompt"} & self._loose(argument):
                self._hit("KV-SCAN-09", node, f"{name}() receives a prompt or reply")
                return

    def _system_prompt(self, content: ast.AST | None) -> None:
        if content is None or isinstance(content, ast.Constant | ast.Name):
            return
        outside = sorted({*(self._loose(content) & self.parameters), *self._outside(content)})
        if outside:
            self._hit("KV-SCAN-06", content, f"{', '.join(outside)} goes into the system prompt")

    def _model(self, node: ast.AST, loaded: bool = False) -> None:
        value = self._text(node)
        if value and (MODEL.match(value) or (loaded and value.count("/") == 1)):
            self.models.append((value, node.lineno))

    def _text(self, node: ast.AST) -> str | None:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name) and isinstance(self.constants.get(node.id), str):
            return self.constants[node.id]
        if isinstance(node, ast.Call) and name_of(node.func).endswith(("getenv", "environ.get")):
            return self._text(node.args[1]) if len(node.args) > 1 else None
        return None

    def _holds_output(self, node: ast.AST) -> bool:
        if _is_safe(node):
            return False
        if is_model_call(node) or (isinstance(node, ast.Name) and node.id in self.outputs):
            return True
        return any(map(self._holds_output, ast.iter_child_nodes(node)))

    def _outside(self, node: ast.AST) -> list[str]:
        """What a tool's caller, a web request or a document search put into this value."""
        if _is_safe(node):
            return []
        if isinstance(node, ast.Name):
            return [node.id] if node.id in self.chosen else []
        if isinstance(node, ast.Attribute | ast.Call):
            name = name_of(node)
            if name.split(".")[0] in REQUESTS and ".state" not in name and "." in name:
                return [name]
            if isinstance(node, ast.Call) and _SEARCHES.search(name):
                return ["search results"]
        inner = (self._outside(n) for n in ast.iter_child_nodes(node))
        return sorted({name for names in inner for name in names})

    def _loose(self, node: ast.AST) -> set[str]:
        """Names in a value, except those that were made safe on the way."""
        if _is_safe(node):
            return set()
        if isinstance(node, ast.Name):
            return {node.id}
        return set().union(*map(self._loose, ast.iter_child_nodes(node)))

    def _names(self, node: ast.AST) -> set[str]:
        return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}

    def _component(self, module: str, line: int) -> None:
        found = component(module, python=True)
        if found:
            self.components.append((*found, line))

    def _hit(self, rule: str, node: ast.AST, detail: str) -> None:
        self.hits.append((rule, node.lineno, detail))

    @staticmethod
    def _defaults(args: ast.arguments) -> Iterator[tuple[ast.arg, ast.AST]]:
        positional = [*args.posonlyargs, *args.args]
        with_default = positional[len(positional) - len(args.defaults) :]
        yield from zip(with_default, args.defaults, strict=True)
        yield from ((a, d) for a, d in zip(args.kwonlyargs, args.kw_defaults, strict=True) if d)


def _items(node: ast.Dict) -> dict[str, ast.AST]:
    pairs = zip(node.keys, node.values, strict=True)
    return {key.value: value for key, value in pairs if isinstance(key, ast.Constant)}


def _keywords(node: ast.Call) -> dict[str, ast.AST]:
    return {k.arg: k.value for k in node.keywords if k.arg}


def _arguments(node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[str, ...]:
    listed = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
    return tuple(a.arg for a in listed if a.arg not in INJECTED)


def _is_safe(node: ast.AST) -> bool:
    """A length, a token count, or a value picked from a fixed table carries nobody's words."""
    if isinstance(node, ast.Attribute):
        return node.attr in ("usage", "id", "status_code", "finish_reason")
    if isinstance(node, ast.Subscript):
        return name_of(node.value).rsplit(".", 1)[-1].isupper()
    if isinstance(node, ast.Compare):  # also how a database library builds a safe query
        return True
    if not isinstance(node, ast.Call):
        return False
    table, _, last = name_of(node.func).rpartition(".")
    if last == "get" and table.rsplit(".", 1)[-1].isupper():
        return True
    return last in CLEANERS or bool(_CLEANER.search(last))


def _is_true(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and node.value is True


def _is_open(argument: ast.arg) -> bool:
    """A number, a yes or no, or one of a fixed list can't carry a command."""
    kind = ast.dump(argument.annotation) if argument.annotation else ""
    return not re.search(r"id='(?:int|float|bool|Literal|UUID)'", kind) or "id='str'" in kind
