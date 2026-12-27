import json
import subprocess
from pathlib import Path

import pytest

from kavach.policy import load_policy, parse_policy
from kavach.scan import RULES, read_project, scan
from kavach.scan.output import as_cyclonedx, as_html, as_json, as_sarif

from .test_wider import PAIRS

ROOT = Path(__file__).parents[1]
SAMPLE = ROOT / "tests/sample"
POLICY = parse_policy(b"name: t\nframeworks: [owasp-llm]\nmodels: {allow: ['good-*', 'gpt-5*']}")
CALL = "from openai import OpenAI\nc = OpenAI(base_url=URL)\n"


def rules(code: str, path: str = "app.py", policy=POLICY) -> set[str]:
    """Rules that fire on one file, leaving out the ones about the project as a whole."""
    return {f.rule for f in scan({path: code}, policy).findings if f.path}


@pytest.fixture(scope="module")
def sample():
    return scan(read_project(SAMPLE), load_policy(SAMPLE / "policy.yaml"))


def test_every_rule_has_a_trap(sample):
    looked_up = {"KV-SCAN-24"}  # test_wider.py does this one with a stand-in for the database
    assert {f.rule for f in sample.findings} | set(PAIRS) | looked_up == set(RULES)
    assert sample.blocking


def test_the_inventory_lists_models_with_their_approval(sample):
    models = {c.name: c.approved for c in sample.components if c.kind == "model"}
    assert models["sarvam-105b"] is True
    assert models["deepseek-chat"] is False
    assert {"Chroma", "loan-database"} <= {c.name for c in sample.components}


def test_kavach_passes_its_own_scan():
    # Only what git keeps, because someone can have other projects lying in this folder.
    listed = subprocess.run(
        ["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, check=True
    )
    kept = set(listed.stdout.decode().splitlines())
    files = {path: text for path, text in read_project(ROOT).items() if path in kept}
    assert len(files) > 50
    report = scan(files, load_policy(ROOT / "policy.yaml"))
    assert not report.findings
    assert report.accepted == 1


@pytest.mark.parametrize(
    "code",
    [
        CALL + "c.chat.completions.create(model='gpt-5', messages=m, max_tokens=9)",
        CALL + "c.chat.completions.create(model='gpt-5', **options)",
        "def f(q): return [{'role': 'user', 'content': f'{q}'}]",
        "import torch\ntorch.load('a.pt')",
        "KEY = 'sk-your-key-goes-here-xxxxxxxx'",
        "cursor.execute('select 1')",
        "print('done')",
        "--hash=sha256:a4539578763018299273398735b2",
        "SEEN_AT = 1735123456789",
        "SCORE = 0.4539578763018299",
    ],
)
def test_sound_code_is_left_alone(code):
    assert rules(code) == set()


@pytest.mark.parametrize(
    ("code", "rule"),
    [
        ("NAME = 'gpt-4o'\nc.chat.completions.create(model=NAME, max_tokens=1)", "KV-SCAN-01"),
        ("def f(model='gpt-4o'): ...", "KV-SCAN-01"),
        ("import os\nmodel = os.getenv('MODEL', 'gpt-4o')", "KV-SCAN-01"),
        ("def f(name='acme/tiny'):\n    SentenceTransformer(name)", "KV-SCAN-01"),
        (
            "import os\nr = c.responses.create(input=x, max_output_tokens=1)\nos.system(r.text)",
            "KV-SCAN-05",
        ),
        ("ChatGoogleGenerativeAI(model='gpt-5')", "KV-SCAN-03"),
        ("ChatGoogleGenerativeAI(model='gpt-5')", "KV-SCAN-04"),
        ("def f(q):\n    c.messages.create(system='Help ' + q, max_tokens=1)", "KV-SCAN-06"),
    ],
)
def test_mistakes_are_found(code, rule):
    assert rule in rules(code)


def test_a_name_stops_being_model_output_once_it_is_reassigned():
    code = "r = c.responses.create(input=x, max_output_tokens=1)\nr = 'select 1'\ndb.execute(r)"
    assert "KV-SCAN-05" not in rules(code)


def test_javascript_config_and_notebooks_are_read():
    script = "import OpenAI from 'openai'\nconst c = new OpenAI()\nfetch({ model: 'gpt-4o' })"
    assert {"KV-SCAN-01", "KV-SCAN-03"} <= rules(script, "app.ts")
    assert "KV-SCAN-01" in rules("MODEL_NAME=gpt-4o", ".env.example")
    cell = {"cell_type": "code", "source": ["!pip install openai\n", "model = 'gpt-4o'"]}
    assert "KV-SCAN-01" in rules(json.dumps({"cells": [cell]}), "a.ipynb")


def test_a_gateway_address_anywhere_covers_the_whole_project():
    files = {"a.py": "OpenAI()", ".env.example": "OPENAI_BASE_URL=http://kavach:8787/v1"}
    assert "KV-SCAN-03" not in {f.rule for f in scan(files, POLICY).findings}


def test_accepting_a_finding_needs_a_reason():
    code = "import pickle\n{}\npickle.load(f)"
    assert rules(code.format("# kavach: accept KV-SCAN-07 we wrote this file")) == set()
    assert rules(code.format("# kavach: accept KV-SCAN-07")) == {"KV-SCAN-07"}


def test_a_file_that_does_not_parse_is_reported():
    assert scan({"a.py": "def ("}, POLICY).unread == ["a.py"]


def test_reports_never_repeat_the_secret(sample):
    key = "sk-proj-7hQ2mZt9LrXw4KpV8sNb3YcD6fGj1TaE"
    for text in (as_json(sample), as_sarif(sample), as_html(sample, "loan-agent")):
        assert key not in text and "ABCPE1234F" not in text


def test_sarif_gives_every_result_a_file_and_a_known_rule(sample):
    run = json.loads(as_sarif(sample))["runs"][0]
    known = {rule["id"] for rule in run["tool"]["driver"]["rules"]}
    for result in run["results"]:
        place = result["locations"][0]["physicalLocation"]
        assert result["ruleId"] in known
        assert place["artifactLocation"]["uri"] and place["region"]["startLine"] > 0


def test_files_come_in_the_same_order_on_every_system(tmp_path):
    for name in ("b.py", "A.py", "aa.py", "C/z.py"):
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("x = 1\n", encoding="utf-8")
    assert list(read_project(tmp_path)) == ["A.py", "C/z.py", "aa.py", "b.py"]


def test_the_parts_list_is_cyclonedx():
    files = {
        "app.py": CALL + "c.chat.completions.create(model='gpt-5', messages=m, max_tokens=9)",
        "requirements.txt": "openai==1.2.3\nhttpx",
        "package.json": '{"dependencies": {"@scope/x": "2.0.0"}}',
    }
    bom = json.loads(as_cyclonedx(files, scan(files, POLICY), "shop"))
    assert (bom["bomFormat"], bom["specVersion"]) == ("CycloneDX", "1.6")
    model = next(p for p in bom["components"] if p["type"] == "machine-learning-model")
    noted = {p["name"]: p["value"] for p in model["properties"]}
    assert model["name"] == "gpt-5" and noted["kavach:approved"] == "true"
    assert "training data" in noted["kavach:unknown"]  # said openly instead of left out
    links = {p.get("purl") for p in bom["components"]}
    assert {"pkg:pypi/openai@1.2.3", "pkg:pypi/httpx", "pkg:npm/%40scope/x@2.0.0"} <= links
    refs = [p["bom-ref"] for p in bom["components"]]
    assert len(refs) == len(set(refs))
