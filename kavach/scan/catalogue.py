"""Names the scanner recognises: model families, providers, frameworks and stores."""

import re

MODEL = re.compile(
    r"^(?:[\w.-]+/)*(?:"
    r"(?:gpt|chatgpt|claude|gemini|gemma|llama|codellama|mistral|mixtral|codestral|deepseek|qwen"
    r"|qwq|phi|grok|command|sarvam|glm|kimi|falcon|bulbul|saaras|saarika)-?[\w.:-]*\d[\w.:-]*"
    r"|(?:deepseek|sarvam|claude|gemini|grok)-[\w.:-]+"
    r"|o[1345](?:-[\w.-]+)?|text-embedding-[\w.-]+|whisper-[\w.-]+|dall-e-[\w.-]+"
    r")$",
    re.I,
)
PACKAGES = {
    "provider": {
        "openai": "OpenAI",
        "anthropic": "Anthropic",
        "google.generativeai": "Google Gemini",
        "google.genai": "Google Gemini",
        "sarvamai": "Sarvam AI",
        "groq": "Groq",
        "mistralai": "Mistral AI",
        "cohere": "Cohere",
        "together": "Together AI",
        "ollama": "Ollama",
        "litellm": "LiteLLM",
        "transformers": "Hugging Face Transformers",
        "sentence_transformers": "Sentence Transformers",
        "huggingface_hub": "Hugging Face Hub",
        "vllm": "vLLM",
        "@anthropic-ai/sdk": "Anthropic",
        "@google/generative-ai": "Google Gemini",
        "@google/genai": "Google Gemini",
        "groq-sdk": "Groq",
    },
    "framework": {
        "langchain": "LangChain",
        "langgraph": "LangGraph",
        "llama_index": "LlamaIndex",
        "crewai": "CrewAI",
        "autogen": "AutoGen",
        "dspy": "DSPy",
        "haystack": "Haystack",
        "agents": "OpenAI Agents SDK",
        "livekit": "LiveKit",
        "pipecat": "Pipecat",
        "ai": "Vercel AI SDK",
        "gradio": "Gradio",
    },
    "store": {
        "faiss": "FAISS",
        "chromadb": "Chroma",
        "pinecone": "Pinecone",
        "qdrant_client": "Qdrant",
        "weaviate": "Weaviate",
        "pymilvus": "Milvus",
        "pgvector": "pgvector",
        "lancedb": "LanceDB",
    },
}
# "agents" and "ai" are also ordinary folder names, so they only count in their own language.
JS_ONLY, PYTHON_ONLY = {"ai"}, {"agents"}


def component(module: str, python: bool) -> tuple[str, str] | None:
    """The catalogue entry for an import, matching the longest known prefix."""
    parts = re.split(r"[./]", module) if python else [module]
    names = [".".join(parts[:n]) for n in range(len(parts), 0, -1)]
    if python:
        names += [n.split("_")[0] for n in names if n.startswith("langchain_")]
    skip = JS_ONLY if python else PYTHON_ONLY
    for name in names:
        for kind, packages in PACKAGES.items():
            if name in packages and name not in skip:
                return kind, packages[name]
    return None
