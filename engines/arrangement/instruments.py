"""Catalogo de instrumentos do arranjador: extensao em altura real (MIDI, C4 = 60), programa General
MIDI e capacidade polifonica.

Fonte das extensoes: Symphony Orchestra Library Center, "Ranges of Orchestral Instruments"
(https://www.orchestralibrary.com/reftables/rang.html, consultada em 2026-12-04), que da extensoes
ESCRITAS (C4 = do central) e a transposicao de cada instrumento; aqui convertidas para altura real.
O proprio site avisa que a tabela da "informacao geral" sobre as extensoes. Excecoes anotadas em
`note`. Nenhuma "regiao confortavel" foi inventada: o arranjador usa so a extensao e o centro dela.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Instrument:
    key: str
    name: str
    program: int  # General MIDI
    low: int  # altura real (MIDI)
    high: int
    polyphonic: bool
    family: str
    note: str = ""

    @property
    def center(self) -> float:
        return (self.low + self.high) / 2


_I = Instrument
CATALOG: dict[str, Instrument] = {i.key: i for i in (
    _I("violin", "Violin", 40, 55, 105, False, "strings", "escrita G3-A7, sem transposicao"),
    _I("viola", "Viola", 41, 48, 88, False, "strings", "escrita C3-E6"),
    _I("cello", "Cello", 42, 36, 84, False, "strings", "escrita C2-C6"),
    _I("double_bass", "Contrabass", 43, 28, 60, False, "strings",
       "escrita E2-C5, soa 8a abaixo (E1-C4); a fonte cita extensao mecanica ate C (nao usada)"),
    _I("flute", "Flute", 73, 60, 98, False, "woodwinds", "escrita C4-D7, em do"),
    _I("oboe", "Oboe", 68, 58, 93, False, "woodwinds", "escrita Bb3-A6"),
    _I("clarinet", "Clarinet", 71, 50, 94, False, "woodwinds", "Bb: escrita E3-C7, soa 2a maior abaixo"),
    _I("bassoon", "Bassoon", 70, 34, 75, False, "woodwinds", "escrita Bb1-Eb5"),
    _I("horn", "French Horn", 60, 35, 77, False, "brass", "F: escrita F#2-C6, soa 5a justa abaixo"),
    _I("trumpet", "Trumpet", 56, 52, 84, False, "brass", "Bb: escrita F#3-D6, soa 2a maior abaixo"),
    _I("trombone", "Trombone", 57, 40, 77, False, "brass", "E2-F5 (pedais G1-Bb1 nao usados)"),
    _I("tuba", "Tuba", 58, 26, 65, False, "brass", "D1-F4, altura real"),
    _I("alto_sax", "Alto Sax", 65, 49, 82, False, "woodwinds", "Eb: escrita Bb3-G6, soa 6a maior abaixo"),
    _I("tenor_sax", "Tenor Sax", 66, 44, 75, False, "woodwinds", "Bb: escrita Bb3-G6, soa 9a maior abaixo"),
    _I("piano", "Piano", 0, 21, 108, True, "keyboard", "A0-C8"),
    _I("harp", "Harp", 46, 23, 104, True, "plucked", "Cb1-G#7 (harpa de dupla acao)"),
    _I("guitar", "Guitar", 24, 40, 76, True, "plucked", "escrita E3-E6, soa 8a abaixo"),
    _I("electric_bass", "Electric Bass", 33, 28, 63, False, "plucked",
       "fora da fonte: calculado da afinacao padrao E1-A1-D2-G2 com 20 trastes (G2 + 20 = D#4)"),
    _I("strings", "Strings", 48, 28, 105, True, "strings",
       "naipe de cordas: uniao das extensoes de contrabaixo a violino"),
)}

ENSEMBLES: dict[str, list[str]] = {
    "string_quartet": ["violin", "violin", "viola", "cello"],
    "piano_trio": ["violin", "cello", "piano"],
    "wind_quintet": ["flute", "oboe", "clarinet", "horn", "bassoon"],
    "brass_quintet": ["trumpet", "trumpet", "horn", "trombone", "tuba"],
    "chamber_orchestra": ["flute", "oboe", "clarinet", "bassoon", "horn", "violin", "violin", "viola",
                          "cello", "double_bass"],
}


def by_program(program: int) -> Instrument | None:
    """Instrumento do catalogo com o programa GM dado (o primeiro, se houver mais de um)."""
    return next((i for i in CATALOG.values() if i.program == program), None)
