"""
query — Layer 4 (part 1): natural-language query understanding.

Modules:
    models.py           QueryPlan, HardFilter, SoftIntent, HybridResult, MatchedElement
    intent_extractor.py LLM call to decompose NL query → QueryPlan

The QueryPlan is the contract between this layer and the retrieval layer.
"""
