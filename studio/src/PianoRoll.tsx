import { useEffect, useMemo, useRef } from "react";
import type { GmrView } from "./api";

export const ROLE_COLORS: Record<string, string> = {
  melody: "#f2b35b",
  counterpoint: "#c58cf2",
  chords: "#5bb8f2",
  harmony: "#5bb8f2",
  pad: "#5bb8f2",
  bass: "#63d69a",
  drums: "#f2736b",
};
export const roleColor = (role: string) => ROLE_COLORS[role] ?? "#9aa4b2";

const GUTTER = 44;
const SECTION_H = 22;
const CHORD_H = 24;
const KEY_H = 18;
const ROW_H = 7;
const DRUM_H = 46;
const BLACK = new Set([1, 3, 6, 8, 10]);
const NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];

interface Props {
  gmr: GmrView;
  beat: number;
  hidden: Set<string>;
  pxPerBeat: number;
  following: boolean;
  onSeek: (beat: number) => void;
}

export function PianoRoll({ gmr, beat, hidden, pxPerBeat, following, onSeek }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const scroller = useRef<HTMLDivElement>(null);

  const layout = useMemo(() => {
    const pitched = gmr.tracks.filter((t) => !t.is_drum).flatMap((t) => t.notes.map((n) => n[0]));
    const lo = Math.floor((pitched.length ? Math.min(...pitched) : 48) - 2);
    const hi = Math.ceil((pitched.length ? Math.max(...pitched) : 84) + 2);
    const hasDrums = gmr.tracks.some((t) => t.is_drum && t.notes.length);
    const top = KEY_H + SECTION_H + CHORD_H;
    const rollH = (hi - lo + 1) * ROW_H;
    return { lo, hi, top, rollH, hasDrums, height: top + rollH + (hasDrums ? DRUM_H : 0) };
  }, [gmr]);

  const width = GUTTER + Math.ceil(gmr.beats) * pxPerBeat + 8;
  const beatsPerBar = gmr.time_signature[0];

  useEffect(() => {
    const c = canvas.current;
    if (!c) return;
    const dpr = window.devicePixelRatio || 1;
    c.width = width * dpr;
    c.height = layout.height * dpr;
    c.style.width = `${width}px`;
    c.style.height = `${layout.height}px`;
    const ctx = c.getContext("2d");
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    const { lo, hi, top, rollH } = layout;
    const x = (b: number) => GUTTER + b * pxPerBeat;
    const y = (p: number) => top + (hi - p) * ROW_H;

    ctx.fillStyle = "#12151b";
    ctx.fillRect(0, 0, width, layout.height);

    // linhas do piano
    for (let p = lo; p <= hi; p++) {
      ctx.fillStyle = BLACK.has(((p % 12) + 12) % 12) ? "#161a21" : "#1b2029";
      ctx.fillRect(GUTTER, y(p), width - GUTTER, ROW_H);
      if (p % 12 === 0) {
        ctx.fillStyle = "#2a3140";
        ctx.fillRect(GUTTER, y(p) + ROW_H - 1, width - GUTTER, 1);
      }
    }

    // regiões tonais
    gmr.key_regions.forEach((r, i) => {
      const x0 = x(r.start_bar * beatsPerBar);
      const x1 = x((r.start_bar + r.bars) * beatsPerBar);
      ctx.fillStyle = i % 2 ? "#232a36" : "#1d232d";
      ctx.fillRect(x0, 0, x1 - x0, KEY_H);
      ctx.fillStyle = "#8b96a8";
      ctx.font = "11px system-ui, sans-serif";
      ctx.fillText(r.key_name + (r.modulation ? ` · ${r.modulation}` : ""), x0 + 4, 13);
    });

    // seções (cor = tensão)
    for (const s of gmr.sections) {
      const x0 = x(s.start_bar * beatsPerBar);
      const x1 = x((s.start_bar + s.bars) * beatsPerBar);
      const a = 0.15 + 0.55 * s.tension;
      ctx.fillStyle = `rgba(242,115,107,${a.toFixed(2)})`;
      ctx.fillRect(x0, KEY_H, x1 - x0 - 1, SECTION_H - 2);
      ctx.fillStyle = "#e9edf3";
      ctx.font = "600 12px system-ui, sans-serif";
      ctx.fillText(s.name, x0 + 5, KEY_H + 15);
    }

    // acordes (grafia enarmônica da API)
    gmr.chords.forEach((ch, i) => {
      const x0 = x(ch.start);
      const w = ch.duration * pxPerBeat;
      ctx.fillStyle = i % 2 ? "#202734" : "#252d3b";
      ctx.fillRect(x0, KEY_H + SECTION_H, w - 1, CHORD_H - 2);
      ctx.fillStyle = "#cfd6e2";
      ctx.font = "12px ui-monospace, Consolas, monospace";
      const label = gmr.progression[i] ?? ch.symbol;
      if (ctx.measureText(label).width < w - 4) ctx.fillText(label, x0 + 3, KEY_H + SECTION_H + 16);
    });

    // grade de tempos e compassos
    for (let b = 0; b <= Math.ceil(gmr.beats); b++) {
      const bar = b % beatsPerBar === 0;
      if (!bar && pxPerBeat < 10) continue;
      ctx.fillStyle = bar ? "#343d4e" : "#222834";
      ctx.fillRect(x(b), top, 1, layout.height - top);
      if (bar && pxPerBeat * beatsPerBar > 26) {
        ctx.fillStyle = "#5d6878";
        ctx.font = "10px system-ui, sans-serif";
        ctx.fillText(String(b / beatsPerBar + 1), x(b) + 3, top + 10);
      }
    }

    // notas
    for (const t of gmr.tracks) {
      if (hidden.has(t.name) || !t.notes.length) continue;
      const color = roleColor(t.role);
      if (t.is_drum) {
        const pitches = [...new Set(t.notes.map((n) => n[0]))].sort((a, b) => a - b);
        const laneH = DRUM_H / Math.max(pitches.length, 1);
        for (const [p, s, , v] of t.notes) {
          const row = pitches.indexOf(p);
          ctx.fillStyle = color;
          ctx.globalAlpha = 0.35 + 0.65 * (v / 127);
          ctx.fillRect(x(s), top + rollH + row * laneH + 1, Math.max(2, pxPerBeat * 0.12), laneH - 2);
        }
        ctx.globalAlpha = 1;
        continue;
      }
      for (const [p, s, d, v] of t.notes) {
        ctx.fillStyle = color;
        ctx.globalAlpha = 0.45 + 0.55 * (v / 127);
        ctx.fillRect(x(s) + 0.5, y(p) + 0.5, Math.max(2, d * pxPerBeat - 1), ROW_H - 1);
      }
      ctx.globalAlpha = 1;
    }

    // teclado (gutter)
    ctx.fillStyle = "#0e1116";
    ctx.fillRect(0, top, GUTTER, layout.height - top);
    ctx.font = "10px system-ui, sans-serif";
    for (let p = lo; p <= hi; p++) {
      if (p % 12 !== 0) continue;
      ctx.fillStyle = "#7a8496";
      ctx.fillText(`${NAMES[0]}${Math.floor(p / 12) - 1}`, 6, y(p) + ROW_H);
    }
    if (layout.hasDrums) {
      ctx.fillStyle = "#7a8496";
      ctx.fillText("bat.", 6, top + rollH + DRUM_H / 2 + 4);
    }
  }, [gmr, hidden, pxPerBeat, layout, width, beatsPerBar]);

  // mantém o cursor visível durante a reprodução
  useEffect(() => {
    const s = scroller.current;
    if (!s || !following) return;
    const px = GUTTER + beat * pxPerBeat;
    if (px < s.scrollLeft + GUTTER || px > s.scrollLeft + s.clientWidth - 60) {
      s.scrollLeft = Math.max(0, px - s.clientWidth * 0.25);
    }
  }, [beat, pxPerBeat, following]);

  const seek = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const b = (e.clientX - rect.left - GUTTER) / pxPerBeat;
    if (b >= 0) onSeek(Math.min(b, gmr.beats));
  };

  return (
    <div className="roll-scroller" ref={scroller}>
      <div className="roll-inner" style={{ width, height: layout.height }} onClick={seek}>
        <canvas ref={canvas} aria-label="Piano roll" />
        <div className="playhead" style={{ transform: `translateX(${GUTTER + beat * pxPerBeat}px)` }} />
      </div>
    </div>
  );
}
