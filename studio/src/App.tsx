import { useCallback, useEffect, useRef, useState } from "react";
import {
  api,
  type CompositionDetail,
  type CompositionSummary,
  type CriticScore,
  type Experiment,
  type Resources,
} from "./api";
import { ABPanel } from "./ABPanel";
import { PianoRoll, roleColor } from "./PianoRoll";

const CRITERIA_LABELS: Record<string, string> = {
  overall: "Geral",
  melody: "Melodia",
  harmony: "Harmonia",
  rhythm: "Ritmo",
  form: "Forma",
  originality: "Originalidade",
};
const DECISION_LABELS: Record<string, string> = {
  approved: "Aprovar",
  neutral: "Neutro",
  rejected: "Rejeitar",
};
const KEYS = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"];

const fmtTime = (s: number) =>
  `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

export default function App() {
  const [view, setView] = useState<"studio" | "ab" | "dashboard">("studio");
  const [list, setList] = useState<CompositionSummary[]>([]);
  const [resources, setResources] = useState<Resources | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [l, r] = await Promise.all([api.compositions(), api.resources()]);
      setList(l);
      setResources(r);
      setSelected((cur) => cur ?? l[0]?.id ?? null);
    } catch (e) {
      setError(String(e));
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          Genesis <span>Studio</span>
        </div>
        <nav>
          <button className={view === "studio" ? "tab on" : "tab"} onClick={() => setView("studio")}>
            Estúdio
          </button>
          <button className={view === "ab" ? "tab on" : "tab"} onClick={() => setView("ab")}>
            A/B cego
          </button>
          <button
            className={view === "dashboard" ? "tab on" : "tab"}
            onClick={() => setView("dashboard")}
          >
            Painel
          </button>
        </nav>
        <div className="mem">
          {resources ? `${resources.memory.compositions} composições · ${resources.memory.evaluations} avaliações` : ""}
        </div>
      </header>
      {error && (
        <div className="error" role="alert">
          {error} <button onClick={() => setError(null)}>×</button>
        </div>
      )}
      {view === "studio" ? (
        <div className="studio">
          <aside className="sidebar">
            <ComposePanel
              resources={resources}
              onDone={async (id) => {
                await refresh();
                setSelected(id);
              }}
              onError={setError}
            />
            <Library list={list} selected={selected} onSelect={setSelected} />
          </aside>
          <main className="main">
            {selected ? (
              <CompositionView
                key={selected}
                id={selected}
                criteria={resources?.criteria ?? Object.keys(CRITERIA_LABELS)}
                onRated={refresh}
                onError={setError}
              />
            ) : (
              <div className="empty">Nenhuma composição na memória. Componha a primeira ao lado.</div>
            )}
          </main>
        </div>
      ) : view === "ab" ? (
        <ABPanel onError={setError} onChanged={refresh} />
      ) : (
        <Dashboard resources={resources} onError={setError} />
      )}
    </div>
  );
}

function ComposePanel({
  resources,
  onDone,
  onError,
}: {
  resources: Resources | null;
  onDone: (id: string) => void;
  onError: (e: string) => void;
}) {
  const [mode, setMode] = useState<"prompt" | "params">("prompt");
  const [prompt, setPrompt] = useState("uma peça lírica em ré menor, 90 bpm, com modulação");
  const [key, setKey] = useState("C");
  const [scale, setScale] = useState("major");
  const [bpm, setBpm] = useState(100);
  const [seed, setSeed] = useState(42);
  const [harmony, setHarmony] = useState("heuristic");
  const [rhythm, setRhythm] = useState("cells");
  const [brain, setBrain] = useState(false);
  const [ensemble, setEnsemble] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setNote(null);
    try {
      const r = await api.compose({
        ...(mode === "prompt" ? { prompt } : { key, scale, bpm }),
        seed,
        harmony_model: harmony,
        rhythm_model: rhythm,
        brain,
        ensemble: ensemble || null,
      });
      const uns = r.request?.unsupported ?? [];
      setNote(`Pronta em ${r.seconds}s` + (uns.length ? ` · não suportado: ${uns.join(", ")}` : ""));
      onDone(r.id);
    } catch (err) {
      onError(String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="panel compose" onSubmit={submit}>
      <div className="panel-title">Compor</div>
      <div className="seg">
        <button type="button" className={mode === "prompt" ? "on" : ""} onClick={() => setMode("prompt")}>
          Texto
        </button>
        <button type="button" className={mode === "params" ? "on" : ""} onClick={() => setMode("params")}>
          Parâmetros
        </button>
      </div>
      {mode === "prompt" ? (
        <textarea
          aria-label="Pedido em linguagem natural"
          value={prompt}
          rows={3}
          onChange={(e) => setPrompt(e.target.value)}
        />
      ) : (
        <div className="grid3">
          <label>
            Tom
            <select value={key} onChange={(e) => setKey(e.target.value)}>
              {KEYS.map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <label>
            Modo
            <select value={scale} onChange={(e) => setScale(e.target.value)}>
              <option value="major">maior</option>
              <option value="minor">menor</option>
            </select>
          </label>
          <label>
            BPM
            <input type="number" min={30} max={240} value={bpm} onChange={(e) => setBpm(+e.target.value)} />
          </label>
        </div>
      )}
      <div className="grid3">
        <label>
          Seed
          <input type="number" min={0} value={seed} onChange={(e) => setSeed(+e.target.value)} />
        </label>
        <label>
          Harmonia
          <select value={harmony} onChange={(e) => setHarmony(e.target.value)}>
            {(resources?.harmony_models ?? ["heuristic"]).map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </label>
        <label>
          Ritmo
          <select value={rhythm} onChange={(e) => setRhythm(e.target.value)}>
            {(resources?.rhythm_models ?? ["cells"]).map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </label>
      </div>
      <label>
        Formação
        <select value={ensemble} onChange={(e) => setEnsemble(e.target.value)}>
          <option value="">{mode === "prompt" ? "a do pedido (ou faixas padrão)" : "faixas padrão"}</option>
          {(resources?.ensembles ?? []).map((en) => (
            <option key={en.key} value={en.key} title={en.instruments.join(", ")}>
              {en.label}
            </option>
          ))}
        </select>
      </label>
      {ensemble && (
        <div className="hint">
          {resources?.ensembles.find((en) => en.key === ensemble)?.instruments.join(" · ")}
          {mode === "prompt" ? " — substitui instrumentos citados no texto" : ""}
        </div>
      )}
      <label className="check">
        <input type="checkbox" checked={brain} onChange={(e) => setBrain(e.target.checked)} />
        Genesis Brain (gera candidatos, avalia e escolhe)
      </label>
      <button className="primary" disabled={busy}>
        {busy ? "Compondo…" : "Compor"}
      </button>
      {note && <div className="hint">{note}</div>}
    </form>
  );
}

function Library({
  list,
  selected,
  onSelect,
}: {
  list: CompositionSummary[];
  selected: string | null;
  onSelect: (id: string) => void;
}) {
  return (
    <div className="panel library">
      <div className="panel-title">Biblioteca</div>
      <ul>
        {list.map((c) => (
          <li key={c.id}>
            <button className={c.id === selected ? "item on" : "item"} onClick={() => onSelect(c.id)}>
              <span className="t">{c.title}</span>
              <span className="m">
                {c.key_name} · {Math.round(c.bpm)} bpm · {c.bars} comp. · seed {c.seed}
              </span>
              <span className="m">
                {c.n_evals ? `★ ${c.mean_overall?.toFixed(1)} (${c.n_evals})` : "sem avaliação"}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

function CompositionView({
  id,
  criteria,
  onRated,
  onError,
}: {
  id: string;
  criteria: string[];
  onRated: () => void;
  onError: (e: string) => void;
}) {
  const [detail, setDetail] = useState<CompositionDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [beat, setBeat] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [zoom, setZoom] = useState(18);
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const audio = useRef<HTMLAudioElement>(null);

  useEffect(() => {
    api.composition(id).then(setDetail, (e) => setLoadError(String(e)));
  }, [id]);

  // cursor sincronizado com o áudio
  useEffect(() => {
    if (!playing || !detail) return;
    let raf = 0;
    const tick = () => {
      const a = audio.current;
      if (a) setBeat((a.currentTime * detail.gmr.bpm) / 60);
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, detail]);

  if (loadError) return <div className="empty">Não foi possível abrir: {loadError}</div>;
  if (!detail) return <div className="empty">Carregando…</div>;
  const g = detail.gmr;
  const secPerBeat = 60 / g.bpm;

  const toggle = () => {
    const a = audio.current;
    if (!a) return;
    if (a.paused) a.play().catch((e) => onError(String(e)));
    else a.pause();
  };
  const seek = (b: number) => {
    setBeat(b);
    if (audio.current) audio.current.currentTime = b * secPerBeat;
  };

  return (
    <div className="comp">
      <div className="comp-head">
        <div>
          <h1>{g.title}</h1>
          <div className="meta">
            {g.key} · {Math.round(g.bpm)} bpm · {g.time_signature.join("/")} ·{" "}
            {Math.round(g.beats / g.time_signature[0])} compassos · seed {String(detail.record.seed)}
            <span className={detail.origin.verified ? "badge ok" : "badge warn"}>
              {detail.origin.source}
              {detail.origin.verified ? " · conferida" : " · não conferida"}
            </span>
          </div>
        </div>
        <code className="cid">{g.id}</code>
      </div>

      <div className="transport">
        <button className="play" onClick={toggle} aria-label={playing ? "Pausar" : "Tocar"}>
          {playing ? "❚❚" : "▶"}
        </button>
        <button className="ghost" onClick={() => seek(0)} aria-label="Voltar ao início">
          ⏮
        </button>
        <span className="time">
          {fmtTime(beat * secPerBeat)} / {fmtTime(g.beats * secPerBeat)}
        </span>
        <span className="time">
          compasso {Math.floor(beat / g.time_signature[0]) + 1}
        </span>
        <div className="tracks">
          {g.tracks.map((t) => (
            <button
              key={t.name}
              className={hidden.has(t.name) ? "trk off" : "trk"}
              style={{ borderColor: roleColor(t.role) }}
              onClick={() => {
                const h = new Set(hidden);
                if (h.has(t.name)) h.delete(t.name);
                else h.add(t.name);
                setHidden(h);
              }}
              aria-pressed={!hidden.has(t.name)}
              title={`Mostrar/ocultar ${t.name} no piano roll`}
            >
              <i style={{ background: roleColor(t.role) }} />
              {t.name}
            </button>
          ))}
        </div>
        <label className="zoom">
          zoom
          <input type="range" min={6} max={60} value={zoom} onChange={(e) => setZoom(+e.target.value)} />
        </label>
        <audio
          ref={audio}
          src={api.audioUrl(id)}
          preload="auto"
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onEnded={() => setPlaying(false)}
          onTimeUpdate={(e) => !playing && setBeat((e.currentTarget.currentTime * g.bpm) / 60)}
        />
      </div>

      <PianoRoll gmr={g} beat={beat} hidden={hidden} pxPerBeat={zoom} following={playing} onSeek={seek} />

      <div className="lower">
        <RatingForm
          id={id}
          criteria={criteria}
          onSaved={(evs) => {
            setDetail({ ...detail, evaluations: evs });
            onRated();
          }}
          onError={onError}
        />
        <div className="panel">
          <div className="panel-title">Avaliações ({detail.evaluations.length})</div>
          {detail.evaluations.length === 0 ? (
            <div className="hint">Ainda sem avaliações humanas.</div>
          ) : (
            <ul className="evals">
              {detail.evaluations.map((e) => (
                <li key={e.id}>
                  <b>★ {e.overall}</b> {DECISION_LABELS[e.decision] ?? e.decision}
                  <span className="m">
                    {" "}
                    {e.evaluator} · {e.created_at.slice(0, 16).replace("T", " ")}
                  </span>
                  {e.tags.length > 0 && <span className="m"> · {e.tags.join(", ")}</span>}
                  {e.comment && <div className="m">“{e.comment}”</div>}
                </li>
              ))}
            </ul>
          )}
        </div>
        <Metrics critic={detail.critic} />
      </div>
    </div>
  );
}

function RatingForm({
  id,
  criteria,
  onSaved,
  onError,
}: {
  id: string;
  criteria: string[];
  onSaved: (evs: CompositionDetail["evaluations"]) => void;
  onError: (e: string) => void;
}) {
  const [scores, setScores] = useState<Record<string, number>>({});
  const [decision, setDecision] = useState("neutral");
  const [comment, setComment] = useState("");
  const [saved, setSaved] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const r = await api.rate(id, {
        ...scores,
        decision,
        comment: comment || null,
        tags: ["studio"],
      });
      onSaved(r.evaluations);
      setSaved(true);
      setScores({});
      setComment("");
    } catch (err) {
      onError(String(err));
    }
  };

  return (
    <form className="panel rating" onSubmit={submit}>
      <div className="panel-title">Sua avaliação</div>
      {criteria.map((c) => (
        <div className="crit" key={c}>
          <span>
            {CRITERIA_LABELS[c] ?? c}
            {c === "overall" && " *"}
          </span>
          <div className="stars" role="radiogroup" aria-label={CRITERIA_LABELS[c] ?? c}>
            {[1, 2, 3, 4, 5].map((v) => (
              <button
                type="button"
                key={v}
                role="radio"
                aria-checked={scores[c] === v}
                className={(scores[c] ?? 0) >= v ? "star on" : "star"}
                onClick={() => {
                  setSaved(false);
                  setScores({ ...scores, [c]: v });
                }}
              >
                ★
              </button>
            ))}
          </div>
        </div>
      ))}
      <div className="seg">
        {Object.entries(DECISION_LABELS).map(([k, label]) => (
          <button type="button" key={k} className={decision === k ? "on" : ""} onClick={() => setDecision(k)}>
            {label}
          </button>
        ))}
      </div>
      <textarea
        placeholder="Comentário (opcional)"
        rows={2}
        value={comment}
        onChange={(e) => setComment(e.target.value)}
      />
      <button className="primary" disabled={!scores.overall}>
        Salvar avaliação
      </button>
      {saved && <div className="hint">Avaliação gravada na memória.</div>}
    </form>
  );
}

function Metrics({ critic }: { critic: CriticScore }) {
  return (
    <div className="panel metrics">
      <div className="panel-title">Crítico objetivo</div>
      <div className="score-row">
        <div>
          <div className="big">{critic.objective.toFixed(3)}</div>
          <div className="m">objetivo (0–1)</div>
        </div>
        <div>
          <div className="big">{Math.round(critic.constraint_satisfaction * 100)}%</div>
          <div className="m">restrições</div>
        </div>
      </div>
      {critic.failed_constraints.length > 0 && (
        <div className="hint warn">falhou: {critic.failed_constraints.join(", ")}</div>
      )}
      <table>
        <tbody>
          {Object.entries(critic.components).map(([k, v]) => (
            <tr key={k}>
              <td>{k.replaceAll("_", " ")}</td>
              <td className="bar-cell">
                <span className="bar" style={{ width: `${v * 100}%` }} />
              </td>
              <td className="num">{v.toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="hint">
        Heurística não validada contra notas humanas (n insuficiente); dissonância não é erro.
      </div>
    </div>
  );
}

function Dashboard({ resources, onError }: { resources: Resources | null; onError: (e: string) => void }) {
  const [exps, setExps] = useState<Experiment[]>([]);
  const [prefs, setPrefs] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    Promise.all([api.experiments(), api.preferences()]).then(([e, p]) => {
      setExps(e);
      setPrefs(p);
    }, (e) => onError(String(e)));
  }, [onError]);

  const critMean = (prefs?.criteria_mean ?? {}) as Record<string, number | null>;
  return (
    <div className="dashboard">
      <div className="cards">
        {resources &&
          Object.entries(resources.memory).map(([k, v]) => (
            <div className="card" key={k}>
              <div className="big">{v}</div>
              <div className="m">{k}</div>
            </div>
          ))}
      </div>
      <div className="dash-grid">
        <div className="panel">
          <div className="panel-title">Recursos disponíveis</div>
          <p>
            Harmonia: <b>{resources?.harmony_models.join(", ")}</b>
          </p>
          <p>
            Ritmo: <b>{resources?.rhythm_models.join(", ")}</b>
          </p>
          {resources?.notes.map((n) => (
            <p className="hint" key={n}>
              {n}
            </p>
          ))}
        </div>
        <div className="panel">
          <div className="panel-title">Médias das avaliações humanas</div>
          <p className="hint">
            {String(prefs?.evaluations ?? 0)} avaliações; estatística descritiva, sem significância.
          </p>
          <table>
            <tbody>
              {Object.entries(critMean).map(([k, v]) => (
                <tr key={k}>
                  <td>{CRITERIA_LABELS[k] ?? k}</td>
                  <td className="num">{v ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="panel">
        <div className="panel-title">Experimentos ({exps.length})</div>
        <table className="exps">
          <thead>
            <tr>
              <th>#</th>
              <th>Nome</th>
              <th>Data</th>
              <th>Conclusão</th>
            </tr>
          </thead>
          <tbody>
            {exps.map((e) => (
              <tr key={e.id}>
                <td>{e.id}</td>
                <td>{e.name}</td>
                <td className="m">{e.created_at.slice(0, 10)}</td>
                <td>{e.conclusion ?? <span className="m">{e.hypothesis}</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
