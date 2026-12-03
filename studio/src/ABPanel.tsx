import { useCallback, useEffect, useRef, useState } from "react";
import { api, type ABFactors, type ABSession } from "./api";

const FACTOR_LABELS: Record<string, string> = {
  rhythm_model: "Ritmo dos motivos",
  harmony_model: "Modelo de harmonia",
};
const AB_CRITERIA: [string, string][] = [
  ["overall", "Geral *"],
  ["melody", "Melodia"],
  ["harmony", "Harmonia"],
  ["rhythm", "Ritmo"],
];
type Side = "A" | "B";

export function ABPanel({ onError, onChanged }: { onError: (e: string) => void; onChanged: () => void }) {
  const [factors, setFactors] = useState<ABFactors>({});
  const [sessions, setSessions] = useState<ABSession[]>([]);
  const [current, setCurrent] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [f, s] = await Promise.all([api.abFactors(), api.abSessions()]);
      setFactors(f);
      setSessions(s);
      setCurrent((c) => c ?? s.find((x) => x.status === "open")?.id ?? null);
    } catch (e) {
      onError(String(e));
    }
  }, [onError]);

  useEffect(() => {
    load();
  }, [load]);

  const session = sessions.find((s) => s.id === current) ?? null;
  const update = (s: ABSession) => {
    setSessions((all) => [s, ...all.filter((x) => x.id !== s.id)]);
    if (s.status === "closed") onChanged();
  };

  return (
    <div className="studio">
      <aside className="sidebar">
        <NewSession
          factors={factors}
          onCreated={(s) => {
            update(s);
            setCurrent(s.id);
          }}
          onError={onError}
        />
        <div className="panel library">
          <div className="panel-title">Sessões</div>
          <ul>
            {sessions.map((s) => (
              <li key={s.id}>
                <button className={s.id === current ? "item on" : "item"} onClick={() => setCurrent(s.id)}>
                  <span className="t">{FACTOR_LABELS[s.factor] ?? s.factor}</span>
                  <span className="m">
                    {s.status === "open" ? "em andamento" : "encerrada"} · {s.n_rated}/{s.n_pairs} pares
                  </span>
                  <span className="m">{s.created_at.slice(0, 16).replace("T", " ")}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      </aside>
      <main className="main">
        {session ? (
          session.status === "open" ? (
            <PairRater key={session.id} session={session} onUpdate={update} onError={onError} />
          ) : (
            <Results session={session} />
          )
        ) : (
          <div className="empty">
            Crie uma sessão para comparar duas versões às cegas. A ordem A/B de cada par é sorteada e
            a chave só aparece depois que todos os pares forem avaliados.
          </div>
        )}
      </main>
    </div>
  );
}

function NewSession({
  factors,
  onCreated,
  onError,
}: {
  factors: ABFactors;
  onCreated: (s: ABSession) => void;
  onError: (e: string) => void;
}) {
  const [factor, setFactor] = useState("rhythm_model");
  const [n, setN] = useState(10);
  const [seed, setSeed] = useState(() => Math.floor(Date.now() / 1000) % 1_000_000);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      onCreated(await api.abCreate({ factor, n_pairs: n, seed }));
    } catch (err) {
      onError(String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="panel compose" onSubmit={submit}>
      <div className="panel-title">Nova sessão A/B cega</div>
      <label className="field">
        Fator comparado
        <select value={factor} onChange={(e) => setFactor(e.target.value)}>
          {Object.entries(factors).map(([f, info]) => (
            <option key={f} value={f} disabled={!info.available}>
              {FACTOR_LABELS[f] ?? f}: {info.levels.join(" × ")}
              {info.available ? "" : " (indisponível)"}
            </option>
          ))}
        </select>
      </label>
      <div className="grid3">
        <label>
          Pares
          <input type="number" min={1} max={30} value={n} onChange={(e) => setN(+e.target.value)} />
        </label>
        <label>
          Seed
          <input type="number" min={0} value={seed} onChange={(e) => setSeed(+e.target.value)} />
        </label>
      </div>
      <button className="primary" disabled={busy || !factors[factor]?.available}>
        {busy ? "Gerando pares…" : "Criar sessão"}
      </button>
      <div className="hint">
        As peças da sessão ficam ocultas da biblioteca até o fim. A seed define tonalidades e a ordem
        A/B; não a consulte antes de avaliar.
      </div>
    </form>
  );
}

function PairRater({
  session,
  onUpdate,
  onError,
}: {
  session: ABSession;
  onUpdate: (s: ABSession) => void;
  onError: (e: string) => void;
}) {
  const pair = session.pairs.find((p) => !p.rated)!;
  const [scores, setScores] = useState<Record<Side, Record<string, number>>>({ A: {}, B: {} });
  const [pref, setPref] = useState<Side | "none" | null>(null);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [heard, setHeard] = useState<Record<Side, number>>({ A: 0, B: 0 });

  useEffect(() => {
    setScores({ A: {}, B: {} });
    setPref(null);
    setComment("");
    setHeard({ A: 0, B: 0 });
  }, [pair.index]);

  const ready = scores.A.overall && scores.B.overall && pref;
  const submit = async () => {
    setBusy(true);
    try {
      onUpdate(
        await api.abRate(session.id, pair.index, {
          A: scores.A,
          B: scores.B,
          preference: pref,
          comment: comment || null,
        }),
      );
    } catch (e) {
      onError(String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="comp ab">
      <div className="comp-head">
        <div>
          <h1>
            Par {pair.index + 1} de {session.n_pairs}
          </h1>
          <div className="meta">
            {FACTOR_LABELS[session.factor] ?? session.factor} · {pair.key} {pair.scale} · {pair.bpm} bpm ·
            mesma tonalidade, andamento e seed nos dois lados
          </div>
        </div>
        <div className="progress" aria-label={`${session.n_rated} de ${session.n_pairs} avaliados`}>
          {session.pairs.map((p) => (
            <i key={p.index} className={p.rated ? "done" : p.index === pair.index ? "now" : ""} />
          ))}
        </div>
      </div>
      <div className="ab-grid">
        {(["A", "B"] as Side[]).map((side) => (
          <SideCard
            key={`${pair.index}-${side}`}
            side={side}
            src={api.abAudioUrl(session.id, pair.index, side)}
            scores={scores[side]}
            heard={heard[side]}
            onHeard={(f) => setHeard((h) => ({ ...h, [side]: Math.max(h[side], f) }))}
            onScore={(c, v) => setScores((s) => ({ ...s, [side]: { ...s[side], [c]: v } }))}
          />
        ))}
      </div>
      <div className="panel ab-pref">
        <div className="panel-title">Qual você prefere?</div>
        <div className="seg big-seg">
          {(["A", "B", "none"] as const).map((p) => (
            <button type="button" key={p} className={pref === p ? "on" : ""} onClick={() => setPref(p)}>
              {p === "none" ? "Sem preferência" : p}
            </button>
          ))}
        </div>
        <textarea
          placeholder="Comentário (opcional)"
          rows={2}
          value={comment}
          onChange={(e) => setComment(e.target.value)}
        />
        <button className="primary" disabled={!ready || busy} onClick={submit}>
          {busy ? "Gravando…" : pair.index + 1 === session.n_pairs ? "Avaliar e revelar resultado" : "Avaliar e ir ao próximo par"}
        </button>
        {(heard.A < 0.5 || heard.B < 0.5) && (
          <div className="hint">Ouça pelo menos metade de cada versão antes de avaliar.</div>
        )}
      </div>
    </div>
  );
}

function SideCard({
  side,
  src,
  scores,
  heard,
  onHeard,
  onScore,
}: {
  side: Side;
  src: string;
  scores: Record<string, number>;
  heard: number;
  onHeard: (fraction: number) => void;
  onScore: (criterion: string, value: number) => void;
}) {
  const audio = useRef<HTMLAudioElement>(null);
  return (
    <div className="panel side">
      <div className="side-label">{side}</div>
      <audio
        ref={audio}
        controls
        preload="none"
        src={src}
        onPlay={() => {
          // pausa o outro lado para não ouvir os dois juntos
          document.querySelectorAll<HTMLAudioElement>(".side audio").forEach((a) => {
            if (a !== audio.current) a.pause();
          });
        }}
        onTimeUpdate={(e) => {
          const a = e.currentTarget;
          if (a.duration) onHeard(a.currentTime / a.duration);
        }}
      />
      <div className="m">ouvido: {Math.round(heard * 100)}%</div>
      {AB_CRITERIA.map(([c, label]) => (
        <div className="crit" key={c}>
          <span>{label}</span>
          <div className="stars" role="radiogroup" aria-label={`${label} ${side}`}>
            {[1, 2, 3, 4, 5].map((v) => (
              <button
                type="button"
                key={v}
                role="radio"
                aria-checked={scores[c] === v}
                className={(scores[c] ?? 0) >= v ? "star on" : "star"}
                onClick={() => onScore(c, v)}
              >
                ★
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function Results({ session }: { session: ABSession }) {
  const r = session.results;
  if (!r) return <div className="empty">Sessão encerrada sem resultados.</div>;
  const [lo, hi] = r.levels;
  const fmtP = (p: number | null) => (p === null ? "—" : p.toFixed(3));
  return (
    <div className="comp">
      <div className="comp-head">
        <div>
          <h1>Resultado: {FACTOR_LABELS[session.factor] ?? session.factor}</h1>
          <div className="meta">
            {r.n_pairs} pares · sessão {session.id}
          </div>
        </div>
      </div>
      <div className="panel">
        <div className="conclusion">{r.conclusion}</div>
        <table>
          <thead>
            <tr>
              <th />
              <th className="num">{lo}</th>
              <th className="num">{hi}</th>
              <th className="num">sem preferência</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Preferido (pares)</td>
              <td className="num">{r.preference[lo]}</td>
              <td className="num">{r.preference[hi]}</td>
              <td className="num">{r.preference.none}</td>
            </tr>
            <tr>
              <td>Nota geral média</td>
              <td className="num">{r.mean_overall[lo] ?? "—"}</td>
              <td className="num">{r.mean_overall[hi] ?? "—"}</td>
              <td />
            </tr>
          </tbody>
        </table>
        <p className="hint">
          Teste do sinal (preferência): p = {fmtP(r.preference_sign_test_p)}. Diferença média de nota ({hi} − {lo}
          ): {r.overall_diff.mean ?? "—"} ({r.overall_diff.positive}+ / {r.overall_diff.negative}− /{" "}
          {r.overall_diff.zero}=), p = {fmtP(r.overall_diff.sign_test_p)}. Uma pessoa avaliadora; o resultado
          vale para o gosto dela, não em geral.
        </p>
      </div>
      <div className="panel">
        <div className="panel-title">Chave</div>
        <table>
          <thead>
            <tr>
              <th>Par</th>
              <th>Tonalidade</th>
              <th>A</th>
              <th>B</th>
              <th>Preferido</th>
              <th className="num">Notas A/B</th>
            </tr>
          </thead>
          <tbody>
            {session.pairs.map((p) => (
              <tr key={p.index}>
                <td>{p.index + 1}</td>
                <td>
                  {p.key} {p.scale}
                </td>
                <td>{p.A_level}</td>
                <td>{p.B_level}</td>
                <td>
                  {p.preference === "none" ? "—" : p.preference === "A" ? p.A_level : p.B_level}
                </td>
                <td className="num">
                  {p.overall?.A}/{p.overall?.B}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
