"""Third-party records (credit, employment, valuation): models, services, providers.

Built on data_access for storage. Independent of the pipeline: nothing here imports
agents or the graph, so other front ends (e.g. a FastAPI layer) can reuse it as-is.
"""
