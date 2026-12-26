import yaml

from kavach.policy import Policy, parse_policy
from kavach.scan import draft, scan

AGENT = '''
from langchain.tools import tool, StructuredTool
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("bank")

@tool
def send_money(recipient: str, amount: float, state=None):
    """Send money."""

@tool("find_customer")
def lookup(name: str): ...

@mcp.tool()
async def freeze_card(card_id: str): ...

def post(url, body): ...
poster = StructuredTool.from_function(func=post, name="post_update")

SCHEMA = [{"type": "function", "function": {
    "name": "get_balance", "description": "x",
    "parameters": {"type": "object", "properties": {"account": {"type": "string"}}},
}}]

def tool_box(): ...
ORDINARY = {"name": "Ravi", "parameters": 3}
'''
SCRIPT = """
const tools = { getWeather: tool({ description: "x" }) };
const spec = [{ type: "function", function: { name: "refund", parameters: {} } }];
server.registerTool("close_ticket", {}, run);
const title = "no tool here";
"""


def found(**files):
    names = {k.replace("_", "."): v for k, v in files.items()}
    return scan(names, Policy(name="t")).tools


def test_finds_tools_in_every_common_form():
    tools = {t.name: t.arguments for t in found(agent_py=AGENT, app_js=SCRIPT)}
    assert tools == {
        "send_money": ("recipient", "amount"),
        "find_customer": ("name",),
        "freeze_card": ("card_id",),
        "post_update": ("url", "body"),
        "get_balance": ("account",),
        "getWeather": (),
        "refund": (),
        "close_ticket": (),
    }


def test_the_draft_is_careful_and_is_a_valid_policy():
    text = draft.as_yaml(found(agent_py=AGENT, app_js=SCRIPT))
    rules = parse_policy(f"name: t\n{text}".encode()).tools.rules
    assert rules["send_money"].from_user == ["recipient"]
    assert rules["post_update"].from_user == ["url"]
    assert rules["find_customer"].action == "allow"
    assert rules["freeze_card"].action == rules["refund"].action == "ask"
    assert "agent.py:8" in text


def test_a_tool_without_a_rule_is_a_finding():
    rules = yaml.safe_load(draft.as_yaml(found(agent_py=AGENT)))
    covered = Policy.model_validate({"name": "t", **rules})
    before = scan({"agent.py": AGENT}, Policy(name="t")).findings
    after = scan({"agent.py": AGENT}, covered).findings
    assert sum(f.rule == "KV-SCAN-13" for f in before) == 5
    assert not any(f.rule == "KV-SCAN-13" for f in after)
