"""A support page and its agent, with mistakes that the scanner should find."""

import os

import jwt
from google.generativeai.types import HarmBlockThreshold
from mcp.server.fastmcp import FastMCP

from .agent import client

mcp = FastMCP("support")
FILTER = HarmBlockThreshold.BLOCK_NONE


@mcp.tool()
def ping(host: str) -> int:
    """Checks that a branch office is online."""
    return os.system(f"ping {host}")


def who(token):
    return jwt.decode(token, options={"verify_signature": False})


def answer(page, question):
    reply = client.messages.create(max_tokens=200, messages=[{"role": "user", "content": question}])
    page.markdown(reply, unsafe_allow_html=True)


def watch(app):
    app.run(debug=True)
    while True:
        client.messages.create(max_tokens=200, messages=[{"role": "user", "content": "Any news?"}])
