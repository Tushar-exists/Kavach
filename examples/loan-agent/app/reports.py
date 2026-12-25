import sqlite3

from .agent import client


def run_report(request: str) -> list:
    """Turns a manager's question into SQL and runs it."""
    completion = client.chat.completions.create(
        model="deepseek-chat",
        messages=[{"role": "user", "content": f"Write one SQLite query for: {request}"}],
        max_tokens=200,
    )
    query = completion.choices[0].message.content
    with sqlite3.connect("loans.db") as database:
        return database.execute(query).fetchall()
