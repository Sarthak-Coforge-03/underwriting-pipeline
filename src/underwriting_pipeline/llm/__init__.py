"""LLM access through the adapter pattern: agents depend on the LlmAdapter port only.

Each provider (Anthropic, a test fake, a fault injector) is one adapter class, so
no agent ever imports a vendor SDK.
"""
