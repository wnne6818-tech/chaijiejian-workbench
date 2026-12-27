import { useEffect, useState } from "react";
import { Blocks, Layers, ShieldAlert, Sparkles } from "lucide-react";
import { api, fmtNum } from "../api";
import type { BenchmarkVideo, CopyAnalysis, PageKey } from "../types";

interface Props {
  initialVideoId?: number;
  onNavigate: (page: PageKey, params?: Record<string, any>) => void;
  notify: (msg: string) => void;
}

const STAGE_COLORS: Record<string, string> = {
  hook: "#B83A28",
  pain: "#A96E18",
  story: "#2C5675",
  book_intro: "#2B6B59",
  proof: "#6B5B45",
  cta: "#8F392A",
};

function EmotionSvgChart({ curve }: { curve: CopyAnalysis["emotion_curve"] }) {
  if (!curve || curve.length === 0) return null;
  const w = 540, h = 150, px = 38, py = 24;
  const pts = curve.map((p, i) => {
    const x = px + (i / Math.max(1, curve.length - 1)) * (w - px * 2);
    const y = h - py - ((Math.min(100, Math.max(0, p.intensity)) / 100) * (h - py * 2));
    return { x, y, ...p };
  });
  const lineD = pts.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const areaD = `${lineD} L${pts[pts.length - 1].x},${h - py} L${pts[0].x},${h - py} Z`;

  return (
    <svg viewBox={`0 0 ${w} ${h}`} style={{ width: "100%", height: "auto", display: "block" }}>
      <defs>
        <linearGradient id="emoGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#B83A28" stopOpacity="0.24" />
          <stop offset="100%" stopColor="#B83A28" stopOpacity="0.02" />
        </linearGradient>
      </defs>
      <line x1={px} y1={h - py} x2={w - px} y2={h - py} stroke="#E6DFD3" />
      <path d={areaD} fill="url(#emoGrad)" />
      <path d={lineD} fill="none" stroke="#B83A28" strokeWidth="2.5" strokeLinejoin="round" />
      {pts.map((p, i) => (
        <g key={i}>
          <circle cx={p.x} cy={p.y} r="4.5" fill="#FFFFFF" stroke="#B83A28" strokeWidth="2" />
          <text x={p.x} y={p.y - 10} textAnchor="middle" fontSize="11" fill="#1B1917" fontWeight="600">
            {p.intensity}
          </text>
          <text x={p.x} y={h - 6} textAnchor="middle" fontSize="11" fill="#787169">
            {p.phase}
          </text>
        </g>
      ))}
    </svg>
  );
}

export default function DeconstructPage({ initialVideoId, onNavigate, notify }: Props) {
  const [videos, setVideos] = useState<BenchmarkVideo[]>([]);
  const [analyses, setAnalyses] = useState<CopyAnalysis[]>([]);
  const [selectedVideoId, setSelectedVideoId] = useState<number | null>(initialVideoId || null);
  const [current, setCurrent] = useState<CopyAnalysis | null>(null);
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const [vs, anas] = await Promise.all([
      api.get<BenchmarkVideo[]>("/collector/videos"),
      api.get<CopyAnalysis[]>("/analysis"),
    ]);
    setVideos(vs);
    setAnalyses(anas);
    const vidId = selectedVideoId || initialVideoId || anas[0]?.video_id || vs[0]?.id || null;
    setSelectedVideoId(vidId);
    const matched = anas.find((a) => a.video_id === vidId) || anas[0] || null;
    setCurrent(matched && matched.video_id === vidId ? matched : null);
  };

  useEffect(() => {
    load().catch((e) => notify(e.message));
  }, [initialVideoId]);

  const selectedVideo = videos.find((v) => v.id === selectedVideoId) || null;

  const handleAnalyze = async (vidId: number) => {
    setBusy(true);
    try {
      const res = await api.post<{ analysis: CopyAnalysis; bricks_added: number; mode: string }>(`/analysis/video/${vidId}`);
      setCurrent(res.analysis);
      setSelectedVideoId(vidId);
      notify(`拆解完成（${res.mode === "live" ? "Live LLM" : "本地启发式"}），自动沉淀 ${res.bricks_added} 条乐高话术组件！`);
      load();
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const totalSec = current?.structure_segments.reduce((s, x) => s + Number(x.est_sec || 0), 0) || 1;

  return (
    <div className="split-deconstruct">
      <div className="panel stack-md">
        <div>
          <label className="muted" style={{ fontWeight: 600 }}>选择对标爆款素材（人工省费闸口）</label>
          <select
            className="select"
            style={{ marginTop: 6 }}
            value={selectedVideoId || ""}
            onChange={(e) => {
              const id = Number(e.target.value);
              setSelectedVideoId(id);
              const existing = analyses.find((a) => a.video_id === id) || null;
              setCurrent(existing);
            }}
          >
            {videos.map((v) => (
              <option key={v.id} value={v.id}>
                [{v.status === "new" ? "未拆" : "已拆"}] {v.title.slice(0, 26)}
              </option>
            ))}
          </select>
        </div>

        {selectedVideo && (
          <>
            <div className="panel-subtle stack-sm">
              <div style={{ fontWeight: 600 }}>{selectedVideo.title}</div>
              <div className="row-wrap">
                <span className="tag">{selectedVideo.category}</span>
                <span className="tag tag-vermilion tabular">指数 {selectedVideo.virality_score}</span>
                <span className="muted tabular" style={{ fontSize: 12 }}>转 {fmtNum(selectedVideo.shares)} · 藏 {fmtNum(selectedVideo.favorites)}</span>
              </div>
              <div style={{ fontSize: 13.5, lineHeight: 1.75, color: "var(--ink-secondary)", whiteSpace: "pre-wrap" }}>
                {selectedVideo.transcript}
              </div>
            </div>

            <button
              id="btn-run-deconstruct"
              className="btn btn-primary"
              disabled={busy}
              onClick={() => handleAnalyze(selectedVideo.id)}
            >
              <Sparkles size={15} /> {busy ? "深度拆解中…" : current ? "重新拆解并补充话术库" : "触发文案深度拆解"}
            </button>
          </>
        )}

        <div className="stack-sm">
          <div className="muted" style={{ fontWeight: 600 }}>已拆解历史 ({analyses.length})</div>
          {analyses.slice(0, 6).map((a) => (
            <button
              key={a.id}
              className="btn btn-ghost btn-sm"
              style={{
                justifyContent: "space-between",
                background: current?.id === a.id ? "var(--bg-subtle)" : undefined,
              }}
              onClick={() => {
                setSelectedVideoId(a.video_id);
                setCurrent(a);
              }}
            >
              <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>{a.video_title.slice(0, 20)}</span>
              <span className="tag tag-indigo tabular">{a.overall_score}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="stack-md">
        {!current ? (
          <div className="panel" style={{ padding: 48, textAlign: "center" }}>
            <h2>该素材尚未拆解</h2>
            <p className="muted">点击左侧「触发文案深度拆解」，提取黄金前3秒评分、6段式结构、情绪曲线、转发社交货币，并自动沉淀至话术乐高库。</p>
          </div>
        ) : (
          <>
            <div className="panel row-between" style={{ flexWrap: "wrap" }}>
              <div>
                <div className="row-wrap" style={{ marginBottom: 4 }}>
                  <span className="tag tag-vermilion">{current.hook_type}</span>
                  <span className="tag tag-pine tabular">钩子评分 {current.hook_score}</span>
                  <span className="tag tag-indigo tabular">综合分 {current.overall_score}</span>
                  <span className="muted" style={{ fontSize: 11.5 }}>{current.model_used}</span>
                </div>
                <h2>{current.video_title}</h2>
              </div>
              <div className="row-wrap">
                <button className="btn btn-sm" onClick={() => onNavigate("assets")}>
                  <Blocks size={14} /> 查看已沉淀乐高组件
                </button>
                <button
                  id="btn-use-for-rewrite"
                  className="btn btn-primary"
                  onClick={() => onNavigate("rewrite", { analysisId: current.id, sourceVideoId: current.video_id })}
                >
                  <Layers size={15} /> 用此爆款结构二创
                </button>
              </div>
            </div>

            <div className="grid-2">
              <div className="panel stack-sm">
                <h3>黄金前 3 秒钩子诊断</h3>
                <div className="panel-subtle" style={{ fontFamily: "var(--font-serif)", fontSize: 15, lineHeight: 1.6 }}>
                  “{current.hook_text}”
                </div>
                <div className="muted" style={{ fontSize: 12.5 }}><strong>受众画像：</strong>{current.target_persona}</div>
                <div className="muted" style={{ fontSize: 12.5 }}><strong>转发社交货币：</strong>{current.social_currency}</div>
              </div>

              <div className="panel stack-sm">
                <h3>情绪波动曲线</h3>
                <EmotionSvgChart curve={current.emotion_curve} />
                <div className="muted" style={{ fontSize: 12 }}>
                  按中老年适老慢语速（3.5 字/秒）预估全篇时长：<strong className="tabular">{totalSec.toFixed(1)} 秒</strong>
                </div>
              </div>
            </div>

            <div className="panel stack-sm">
              <h3>6 段式结构与口播时长占比</h3>
              <div style={{ display: "flex", height: 14, borderRadius: 8, overflow: "hidden", gap: 2 }}>
                {current.structure_segments.map((seg, i) => (
                  <div
                    key={i}
                    title={`${seg.label} (${seg.est_sec}s)`}
                    style={{
                      width: `${(Number(seg.est_sec || 1) / totalSec) * 100}%`,
                      background: STAGE_COLORS[seg.stage] || "#787169",
                    }}
                  />
                ))}
              </div>
              <div className="stack-sm" style={{ marginTop: 8 }}>
                {current.structure_segments.map((seg, i) => (
                  <div key={i} className="panel-subtle" style={{ padding: "10px 12px" }}>
                    <div className="row-between" style={{ marginBottom: 4 }}>
                      <span style={{ fontWeight: 600, color: STAGE_COLORS[seg.stage] || "var(--ink-primary)" }}>
                        {seg.label}
                      </span>
                      <span className="muted tabular" style={{ fontSize: 11.5 }}>{seg.word_count} 字 · ≈{seg.est_sec}s</span>
                    </div>
                    <div style={{ fontSize: 13 }}>{seg.text}</div>
                    <div className="muted" style={{ fontSize: 11.5, marginTop: 4 }}>作用：{seg.purpose}</div>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid-2">
              <div className="panel stack-sm">
                <h3>可复用爆款公式模板</h3>
                <div style={{ fontWeight: 600, color: "var(--accent-vermilion)" }}>{current.reusable_formula}</div>
                <pre className="panel-subtle" style={{ whiteSpace: "pre-wrap", fontFamily: "inherit", fontSize: 12.5, margin: 0 }}>
                  {current.formula_template}
                </pre>
              </div>
              <div className="panel stack-sm">
                <h3><ShieldAlert size={15} style={{ verticalAlign: -2 }} /> 原稿合规体检</h3>
                {current.compliance_risks?.issues?.length ? (
                  current.compliance_risks.issues.map((iss, idx) => (
                    <div key={idx} className={iss.severity === "high" ? "redline-box" : "warn-box"}>
                      <strong>{iss.word}</strong>（{iss.category_label}）— 建议改用：{iss.suggestion}
                    </div>
                  ))
                ) : (
                  <div className="safe-box">未检测到医疗/迷信高危词与极限词，结构安全健康，可直接借鉴！</div>
                )}
                <ul style={{ margin: "6px 0 0", paddingLeft: 18, fontSize: 12.5, color: "var(--ink-secondary)" }}>
                  {current.winning_factors.map((f, i) => <li key={i}>{f}</li>)}
                </ul>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
