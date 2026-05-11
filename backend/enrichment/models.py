from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class ThemeEntry(BaseModel):
    concept: str = Field(
        description=(
            "Specific thematic concept as an evocative phrase. "
            "Example: 'redemption through unlikely friendship' not just 'friendship'."
        )
    )
    saliency: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "How central this theme is: 1.0 = defines the work, "
            "0.7 = very prominent, 0.5 = clearly present, "
            "0.3 = secondary, 0.25 = minimum threshold."
        ),
    )

    @field_validator("saliency")
    @classmethod
    def clamp(cls, v: float) -> float:
        return round(max(0.0, min(1.0, v)), 3)


class CharacterEntry(BaseModel):
    role_descriptor: str = Field(
        description=(
            "Narrative role, NOT the character's name. "
            "Example: 'wrongly imprisoned man who never loses hope' not 'Andy Dufresne'."
        )
    )
    traits: list[str] = Field(
        min_length=1,
        max_length=5,
        description="2-4 specific behavioral or personality traits.",
    )
    saliency: float = Field(ge=0.0, le=1.0, description="Prominence in the story.")

    @field_validator("saliency")
    @classmethod
    def clamp(cls, v: float) -> float:
        return round(max(0.0, min(1.0, v)), 3)


class SettingEntry(BaseModel):
    description: str = Field(
        description=(
            "Specific time/place/atmosphere phrase. "
            "Example: 'grimy 1970s New York as a moral sewer' not just 'New York'."
        )
    )
    saliency: float = Field(ge=0.0, le=1.0)

    @field_validator("saliency")
    @classmethod
    def clamp(cls, v: float) -> float:
        return round(max(0.0, min(1.0, v)), 3)


class SemanticProfile(BaseModel):
    themes: list[ThemeEntry] = Field(
        min_length=2,
        description="3-8 core thematic concepts with saliency scores ≥ 0.25.",
    )
    characters: list[CharacterEntry] = Field(
        min_length=1,
        description="2-5 principal character archetypes with narrative role descriptors.",
    )
    settings: list[SettingEntry] = Field(
        min_length=1,
        description="1-3 time/place/atmosphere descriptors.",
    )
    narrative_devices: list[str] = Field(
        default_factory=list,
        description=(
            "Structural/storytelling techniques as strings. "
            "Examples: 'non-linear timeline', 'unreliable narrator', 'frame narrative'."
        ),
    )
    tone: list[str] = Field(
        min_length=1,
        max_length=6,
        description="2-5 mood/emotional-register adjectives. Examples: 'bleak', 'hopeful', 'tense'.",
    )
