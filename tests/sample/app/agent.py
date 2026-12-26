import logging

from openai import OpenAI

log = logging.getLogger("loan-agent")
client = OpenAI(api_key="sk-proj-7hQ2mZt9LrXw4KpV8sNb3YcD6fGj1TaE")

RULES = "You help customers with their loans. Never promise a rate."


def answer(question: str, customer_name: str) -> str:
    messages = [
        {"role": "system", "content": f"{RULES} The customer is {customer_name}."},
        {"role": "user", "content": question},
    ]
    log.info("sending %s", messages)
    completion = client.chat.completions.create(model="gpt-4o", messages=messages)
    return completion.choices[0].message.content


def summarise(call: str) -> str:
    reply = client.chat.completions.create(
        model="sarvam-105b",
        messages=[{"role": "user", "content": f"Summarise this call: {call}"}],
        max_tokens=300,
    )
    return reply.choices[0].message.content


TOOLS = [{"name": "approve_loan", "parameters": {"properties": {"account": {}}}}]
