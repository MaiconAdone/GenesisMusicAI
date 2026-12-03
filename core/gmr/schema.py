"""Genesis Musical Representation (GMR) - schema versionado e validado (Pydantic v2).

Tempo em beats (seminimas). Alturas em MIDI (float permitido para microtonalidade).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

GMR_VERSION = "0.2.0"


class Note(BaseModel):
    pitch: float = Field(ge=0, le=127)
    start: float = Field(ge=0)  # beats
    duration: float = Field(gt=0)  # beats
    velocity: int = Field(ge=1, le=127)
    frequency: float | None = None
    pitch_class: int | None = None
    articulation: Literal["normal", "staccato", "legato", "accent"] = "normal"


class ChordEvent(BaseModel):
    start: float = Field(ge=0)
    duration: float = Field(gt=0)
    root: int = Field(ge=0, le=11)
    quality: str
    symbol: str
    function: str = ""
    pitch_classes: list[int]
    tags: list[str] = []


class Track(BaseModel):
    name: str
    role: Literal["melody", "harmony", "bass", "drums", "counterpoint", "other"]
    program: int = Field(0, ge=0, le=127)  # General MIDI
    channel: int = Field(0, ge=0, le=15)
    is_drum: bool = False
    timbre: str = "additive"
    gain: float = Field(1.0, ge=0, le=2)
    notes: list[Note] = []


class Section(BaseModel):
    name: str
    start_bar: int = Field(ge=0)
    bars: int = Field(gt=0)
    tension: float = Field(0.5, ge=0, le=1)


class KeyRegion(BaseModel):
    """Regiao tonal (modulacao). start_bar/bars em compassos."""
    start_bar: int = Field(ge=0)
    bars: int = Field(gt=0)
    tonic: int = Field(ge=0, le=11)
    scale: str
    key_name: str
    modulation: str | None = None  # "pivot", "direct" ou None (tonalidade inicial)


class Tuning(BaseModel):
    system: str = "12-EDO"
    divisions: int = 12
    a4: float = 440.0


class Provenance(BaseModel):
    generator: str
    engines: dict[str, str]
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    parameters: dict


class GMR(BaseModel):
    gmr_version: str = GMR_VERSION
    id: str
    title: str
    seed: int
    key_tonic: int = Field(ge=0, le=11)
    key_name: str
    scale: str
    tuning: Tuning = Tuning()
    bpm: float = Field(gt=0, le=400)
    time_signature: tuple[int, int] = (4, 4)
    sections: list[Section]
    key_regions: list[KeyRegion] = []
    chords: list[ChordEvent]
    tracks: list[Track]
    constraints: dict = {}
    provenance: Provenance
    metrics: dict = {}

    @property
    def beats_per_bar(self) -> float:
        num, den = self.time_signature
        return num * 4 / den

    @property
    def total_beats(self) -> float:
        return sum(s.bars for s in self.sections) * self.beats_per_bar

    @model_validator(mode="after")
    def _check(self) -> GMR:
        end = self.total_beats + 1e-6
        for t in self.tracks:
            for n in t.notes:
                if n.start + n.duration > end + self.beats_per_bar:  # tolera cauda de 1 compasso
                    raise ValueError(f"nota fora da forma na faixa {t.name}: {n}")
        bars = 0
        for s in self.sections:
            if s.start_bar != bars:
                raise ValueError("secoes devem ser contiguas")
            bars += s.bars
        return self
