"""
enrichment — Layer 2: LLM-based semantic profile extraction.

For each title, sends a structured prompt to the LLM (Gemini 2.0 Flash) and
parses the JSON response into a SemanticProfile stored on the Title row.

Modules:
    models.py          SemanticProfile, Theme, CharacterProfile, SettingDescriptor,
                       NarrativeDevice — all pydantic BaseModels
    prompt_builder.py  Builds the extraction prompt from a TitleRecord
    response_parser.py Parses and validates raw LLM JSON → SemanticProfile
    pipeline.py        Batch enrichment with rate-limiting + retry

Entry point: scripts/run_enrichment.py
"""
