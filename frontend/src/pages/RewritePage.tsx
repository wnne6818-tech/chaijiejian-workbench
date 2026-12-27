import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Plus, Save, ShieldCheck, Sparkles, Trash2, Video } from "lucide-react";
import { api } from "../api";
import type { Book, CopyAnalysis, PageKey, PhraseBrick, RewriteProject, StoryboardScene } from "../types";

interface Props {
  ownerTag: string;
  initialBookId?: number;
  initialAnalysisId?: number;
  initialSourceVideoId?: number;
  initialProjectId?: number;
  onNavigate: (page: PageKey, params?: Record<string, any>) => void;
  notify: (msg: string) => void;
}

export default function RewritePage({
  ownerTag,
  initialBookId,
  initialAnalysisId,
  initialSourceVideoId,
  initialProjectId,
  onNavigate,
  notify,
}: Props) {
  const [projects, setProjects] = useState<RewriteProject[]>([]);
  const [books, setBooks] = useState<Book[]>([]);
  const [analyses, setAnalyses] = useState<CopyAnalysis[]>([]);
  const [bricks, setBricks] = useState<PhraseBrick[]>([]);
  const [current, setCurrent] = useState<RewriteProject | null>(null);

  // Generation controls
  const [bookId, setBookId] = useState<number>(initialBookId || 0);
  const [analysisId, setAnalysisId] = useState<number>(initialAnalysisId || 0);
  const [selectedExcerpts, setSelectedExcerpts] = useState<string[]>([]);
  const [selectedBricks, setSelectedBricks] = useState<number[]>([]);
  const [rewriteMode, setRewriteMode] = useState("cross_book_clone");
  const [angleStyle, setAngleStyle] = useState("节气时令切入");
  const [seniorMode, setSeniorMode] = useState(true);
  const [busy, setBusy] = useState(false);

  const loadAll = async (pickProjectId?: number) => {
    const [ps, bs, anas, brs] = await Promise.all([
      api.get<RewriteProject[]>("/rewrite/projects"),
      api.get<Book[]>("/books"),
      api.get<CopyAnalysis[]>("/analysis"),
      api.get<PhraseBrick[]>("/assets/bricks"),
    ]);
    setProjects(ps);
    setBooks(bs);
    setAnalyses(anas);
    setBricks(brs);

    const bId = bookId || initialBookId || bs[0]?.id || 0;
    setBookId(bId);
    if (!analysisId && (initialAnalysisId || anas[0]?.id)) {
      setAnalysisId(initialAnalysisId || anas[0]?.id || 0);
    }

    const targetId = pickProjectId || initialProjectId || current?.id || ps[0]?.id;
    const found = ps.find((p) => p.id === targetId) || ps[0] || null;
    setCurrent(found);
  };

  useEffect(() => {
    loadAll().catch((e) => notify(e.message));
  }, [initialBookId, initialAnalysisId, initialProjectId]);

  const activeBook = books.find((b) => b.id === bookId) || null;

  useEffect(() => {
    if (activeBook?.source_excerpts?.length) {
      setSelectedExcerpts(activeBook.source_excerpts.slice(0, 2).map((e) => e.id));
    } else {
      setSelectedExcerpts([]);
    }
  }, [bookId, books.length]);

  const toggleExcerpt = (id: string) => {
    setSelectedExcerpts((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const toggleBrick = (id: number) => {
    setSelectedBricks((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const handleGenerate = async () => {
    if (!bookId) return notify("请先选择一本目标图书");
    setBusy(true);
    try {
      const created = await api.post<RewriteProject>("/rewrite/generate", {
        book_id: bookId,
        analysis_id: analysisId || null,
        source_video_id: initialSourceVideoId || null,
        selected_excerpt_ids: selectedExcerpts,
        brick_ids: selectedBricks,
        rewrite_mode: rewriteMode,
        angle_style: angleStyle,
        senior_mode: seniorMode,
        owner_tag: ownerTag,
      });
      notify("已基于原书真实书摘生成二创分镜与 5 条 A/B 钩子");
      await loadAll(created.id);
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleBatchFission = async () => {
    if (!bookId) return notify("请先选择图书");
    setBusy(true);
    try {
      const res = await api.post<{ created_count: number; projects: RewriteProject[] }>("/rewrite/batch-fission", {
        book_id: bookId,
        analysis_id: analysisId || null,
        senior_mode: seniorMode,
        owner_tag: ownerTag,
      });
      notify(`一书裂变完成：新增 ${res.created_count} 个切入视角工程`);
      await loadAll(res.projects[0]?.id);
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSceneChange = (idx: number, patch: Partial<StoryboardScene>) => {
    if (!current) return;
    const next = current.storyboard_scenes.map((s, i) => (i === idx ? { ...s, ...patch } : s));
    setCurrent({ ...current, storyboard_scenes: next });
  };

  const handleAddScene = () => {
    if (!current) return;
    const nextNo = current.storyboard_scenes.length + 1;
    const next: StoryboardScene[] = [
      ...current.storyboard_scenes,
      {
        scene_no: nextNo,
        stage: `补充镜 ${nextNo}`,
        narration: "",
        duration_sec: 6,
        visual_prompt: "warm Chinese scholar study desk",
        subtitle_highlight: "",
        motion: "zoom_in_slow",
        transition: "fade",
        image_url: "",
        audio_url: "",
        audio_duration_sec: 0,
        image_status: "pending",
        audio_status: "pending",
      },
    ];
    setCurrent({ ...current, storyboard_scenes: next });
  };

  const handleDeleteScene = (idx: number) => {
    if (!current || current.storyboard_scenes.length <= 1) return;
    const next = current.storyboard_scenes
      .filter((_, i) => i !== idx)
      .map((s, i) => ({ ...s, scene_no: i + 1 }));
    setCurrent({ ...current, storyboard_scenes: next });
  };

  const handleSave = async () => {
    if (!current) return;
    setBusy(true);
    try {
      const updated = await api.put<RewriteProject>(`/rewrite/projects/${current.id}`, {
        title: current.title,
        storyboard_scenes: current.storyboard_scenes,
        senior_mode: current.senior_mode,
        show_disclaimer: current.show_disclaimer,
        disclaimer_text: current.disclaimer_text,
      });
      setCurrent(updated);
      setProjects((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      notify(updated.has_high_risk ? "已保存，注意仍含红线高危词！" : "已保存并完成合规查重复检");
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSanitize = async () => {
    if (!current) return;
    setBusy(true);
    try {
      const updatedScenes = await Promise.all(
        current.storyboard_scenes.map(async (sc) => {
          const res = await api.post<{ sanitized_text: string }>("/analysis/sanitize", { text: sc.narration });
          return { ...sc, narration: res.sanitized_text };
        })
      );
      const saved = await api.put<RewriteProject>(`/rewrite/projects/${current.id}`, {
        storyboard_scenes: updatedScenes,
      });
      setCurrent(saved);
      setProjects((prev) => prev.map((p) => (p.id === saved.id ? saved : p)));
      notify("已完成一键合规安全改写并重新体检！");
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const applyHookToScene1 = (hook: string) => {
    if (!current) return;
    handleSceneChange(0, { narration: hook });
    notify("已替换第 1 镜黄金钩子，记得点击「保存并复检」");
  };

  return (
    <div className="split-rewrite">
      {/* Left: Project Selector + Anti-Hallucination Generator */}
      <div className="stack-md">
        <div className="panel stack-sm">
          <h3>生成新二创工程（绑定原书防幻觉）</h3>
          <div className="field">
            <label>目标图书</label>
            <select className="select" value={bookId} onChange={(e) => setBookId(Number(e.target.value))}>
              {books.map((b) => <option key={b.id} value={b.id}>《{b.title}》({b.category})</option>)}
            </select>
          </div>
          <div className="field">
            <label>参考爆款拆解结构（可选）</label>
            <select className="select" value={analysisId} onChange={(e) => setAnalysisId(Number(e.target.value))}>
              <option value={0}>自由原书原创</option>
              {analyses.map((a) => <option key={a.id} value={a.id}>{a.hook_type} · {a.video_title.slice(0, 18)}</option>)}
            </select>
          </div>
          <div className="grid-2" style={{ gap: 8 }}>
            <div className="field">
              <label>二创模式</label>
              <select className="select" value={rewriteMode} onChange={(e) => setRewriteMode(e.target.value)}>
                <option value="cross_book_clone">跨书复刻</option>
                <option value="multi_angle">多视角洗稿</option>
                <option value="story_drama">典故叙事</option>
                <option value="dry_goods">书摘干货</option>
                <option value="hook_ab">钩子裂变</option>
              </select>
            </div>
            <div className="field">
              <label>切入视角</label>
              <select className="select" value={angleStyle} onChange={(e) => setAngleStyle(e.target.value)}>
                <option value="节气时令切入">节气时令切入</option>
                <option value="常见误区反转">常见误区反转</option>
                <option value="古人真实典故切入">古人真实典故切入</option>
                <option value="家人温情关怀">家人温情关怀</option>
              </select>
            </div>
          </div>

          {activeBook && activeBook.source_excerpts.length > 0 && (
            <div className="field">
              <label>必引原书真实片段（防编造假原文）</label>
              <div className="stack-sm" style={{ maxHeight: 140, overflowY: "auto" }}>
                {activeBook.source_excerpts.map((ex) => (
                  <label key={ex.id} className="panel-subtle" style={{ padding: "6px 8px", display: "flex", gap: 6, cursor: "pointer", fontSize: 12 }}>
                    <input
                      type="checkbox"
                      checked={selectedExcerpts.includes(ex.id)}
                      onChange={() => toggleExcerpt(ex.id)}
                    />
                    <span><strong>{ex.chapter}：</strong>{ex.title}</span>
                  </label>
                ))}
              </div>
            </div>
          )}

          {bricks.length > 0 && (
            <div className="field">
              <label>融入话术乐高组件（可选）</label>
              <div style={{ maxHeight: 110, overflowY: "auto" }} className="stack-sm">
                {bricks.slice(0, 6).map((b) => (
                  <label key={b.id} style={{ display: "flex", gap: 6, fontSize: 11.5, cursor: "pointer" }}>
                    <input type="checkbox" checked={selectedBricks.includes(b.id)} onChange={() => toggleBrick(b.id)} />
                    <span>[{b.brick_type}] {b.title}</span>
                  </label>
                ))}
              </div>
            </div>
          )}

          <label style={{ display: "flex", gap: 6, alignItems: "center", fontSize: 12.5 }}>
            <input type="checkbox" checked={seniorMode} onChange={(e) => setSeniorMode(e.target.checked)} />
            开启中老年适老慢语速（3.5 字/秒）
          </label>

          <button id="btn-generate-rewrite" className="btn btn-primary" disabled={busy} onClick={handleGenerate}>
            <Sparkles size={14} /> {busy ? "生成中…" : "生成二创分镜稿"}
          </button>
          <button className="btn btn-sm" disabled={busy} onClick={handleBatchFission}>
            一书一键裂变 3 视角
          </button>
        </div>

        <div className="panel stack-sm">
          <h3>工程列表 ({projects.length})</h3>
          <div className="stack-sm" style={{ maxHeight: 260, overflowY: "auto" }}>
            {projects.map((p) => (
              <button
                key={p.id}
                className="btn btn-ghost btn-sm"
                style={{
                  justifyContent: "space-between",
                  textAlign: "left",
                  background: current?.id === p.id ? "var(--bg-subtle)" : undefined,
                  whiteSpace: "normal",
                }}
                onClick={() => setCurrent(p)}
              >
                <span style={{ fontSize: 12.5 }}>{p.title.slice(0, 22)}</span>
                <span className={`tag ${p.has_high_risk ? "tag-danger" : p.status === "rendered" ? "tag-pine" : "tag-amber"}`}>
                  {p.has_high_risk ? "红线" : p.status === "rendered" ? "已出片" : "草稿"}
                </span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Center: Script & Storyboard Editor */}
      <div className="stack-md">
        {!current ? (
          <div className="panel" style={{ padding: 48, textAlign: "center" }}>
            <h2>请选择或生成一个二创工程</h2>
          </div>
        ) : (
          <div className="panel stack-md">
            <div className="row-between" style={{ flexWrap: "wrap" }}>
              <input
                className="input"
                style={{ fontWeight: 600, fontFamily: "var(--font-serif)", fontSize: 16, maxWidth: 420 }}
                value={current.title}
                onChange={(e) => setCurrent({ ...current, title: e.target.value })}
              />
              <div className="row-wrap">
                <button id="btn-save-rewrite" className="btn btn-sm" disabled={busy} onClick={handleSave}>
                  <Save size={14} /> 保存并复检
                </button>
                <button
                  id="btn-go-studio"
                  className="btn btn-primary btn-sm"
                  onClick={() => onNavigate("studio", { projectId: current.id })}
                >
                  <Video size={14} /> 进入国风剪辑室
                </button>
              </div>
            </div>

            {current.cited_excerpts.length > 0 && (
              <div className="panel-subtle" style={{ padding: "8px 12px", fontSize: 12 }}>
                <strong style={{ color: "var(--accent-indigo)" }}>原书溯源已绑定：</strong>
                {current.cited_excerpts.map((e) => (
                  <span key={e.id} className="tag tag-indigo" style={{ marginLeft: 6 }}>
                    {e.chapter} · {e.title}
                  </span>
                ))}
              </div>
            )}

            <div className="stack-sm">
              <div className="row-between">
                <h3>分镜脚本表（{current.storyboard_scenes.length} 镜 · 预估 {current.target_duration_sec}s）</h3>
                <button className="btn btn-sm" onClick={handleAddScene}><Plus size={13} /> 添加分镜</button>
              </div>
              {current.storyboard_scenes.map((sc, idx) => (
                <div key={idx} className="panel-subtle stack-sm">
                  <div className="row-between">
                    <div className="row-wrap">
                      <span className="tag tag-vermilion">第 {sc.scene_no} 镜</span>
                      <input
                        className="input"
                        style={{ width: 110, padding: "3px 8px", fontSize: 12 }}
                        value={sc.stage}
                        onChange={(e) => handleSceneChange(idx, { stage: e.target.value })}
                      />
                      <select
                        className="select"
                        style={{ width: 120, padding: "3px 6px", fontSize: 12 }}
                        value={sc.motion}
                        onChange={(e) => handleSceneChange(idx, { motion: e.target.value })}
                      >
                        <option value="zoom_in_slow">缓推放大</option>
                        <option value="zoom_out_slow">缓拉全景</option>
                        <option value="pan_right_slow">柔和右移</option>
                        <option value="pan_left_slow">柔和左移</option>
                      </select>
                      <input
                        className="input"
                        style={{ width: 120, padding: "3px 8px", fontSize: 12 }}
                        placeholder="高亮关键词"
                        value={sc.subtitle_highlight}
                        onChange={(e) => handleSceneChange(idx, { subtitle_highlight: e.target.value })}
                      />
                    </div>
                    <button className="btn btn-ghost btn-sm" onClick={() => handleDeleteScene(idx)}>
                      <Trash2 size={13} />
                    </button>
                  </div>
                  <textarea
                    className="textarea"
                    style={{ minHeight: 62 }}
                    value={sc.narration}
                    onChange={(e) => handleSceneChange(idx, { narration: e.target.value })}
                    placeholder="这一镜口播文案…"
                  />
                  <input
                    className="input"
                    style={{ fontSize: 12, color: "var(--ink-muted)" }}
                    value={sc.visual_prompt}
                    onChange={(e) => handleSceneChange(idx, { visual_prompt: e.target.value })}
                    placeholder="英文生图画面描述（不含文字）"
                  />
                </div>
              ))}
            </div>

            {current.hook_variants.length > 0 && (
              <div className="stack-sm">
                <h3>5 条 A/B 测爆黄金钩子（点击即可替换第 1 镜）</h3>
                {current.hook_variants.map((hk, i) => (
                  <button
                    key={i}
                    className="btn btn-sm"
                    style={{ justifyContent: "flex-start", textAlign: "left", whiteSpace: "normal", height: "auto", padding: "7px 10px" }}
                    onClick={() => applyHookToScene1(hk)}
                  >
                    <span className="tag tag-amber">H{i + 1}</span> {hk}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Right: Real-Time Compliance Redline Firewall & Originality */}
      <div className="stack-md">
        {current && (
          <>
            <div className="panel stack-sm">
              <div className="row-between">
                <h3><ShieldCheck size={15} style={{ verticalAlign: -2 }} /> 生死合规红线体检</h3>
                <span className={`tag tabular ${current.has_high_risk ? "tag-danger" : current.compliance_score >= 90 ? "tag-pine" : "tag-amber"}`}>
                  {current.compliance_score} 分
                </span>
              </div>

              {current.has_high_risk ? (
                <div className="redline-box stack-sm">
                  <strong><AlertTriangle size={14} style={{ verticalAlign: -2 }} /> 红灯硬拦截：含高危词，禁止渲染出片</strong>
                  <div style={{ fontSize: 12 }}>请立即点击下方「一键合规安全改写」，或手动删除医疗功效/封建迷信词。</div>
                </div>
              ) : current.compliance_issues.length > 0 ? (
                <div className="warn-box">存在 {current.compliance_issues.length} 处中危/极限词，建议优化避免限流。</div>
              ) : (
                <div className="safe-box">
                  <CheckCircle2 size={14} style={{ verticalAlign: -2 }} /> 合规通过！未检测到医疗/迷信/诱导互动违规词。
                </div>
              )}

              {current.compliance_issues.length > 0 && (
                <>
                  <button id="btn-sanitize" className="btn btn-pine btn-sm" disabled={busy} onClick={handleSanitize}>
                    一键合规安全改写
                  </button>
                  <div className="stack-sm">
                    {current.compliance_issues.map((iss, i) => (
                      <div key={i} className="panel-subtle" style={{ padding: "8px 10px", fontSize: 12 }}>
                        <div className="row-between">
                          <strong style={{ color: iss.severity === "high" ? "var(--danger-text)" : "var(--accent-amber)" }}>
                            “{iss.word}” ×{iss.count}
                          </strong>
                          <span className={`tag ${iss.severity === "high" ? "tag-danger" : "tag-amber"}`}>
                            {iss.category_label}
                          </span>
                        </div>
                        <div className="muted" style={{ marginTop: 3 }}>建议改用：{iss.suggestion}</div>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>

            <div className="panel stack-sm">
              <h3>原创查重率（对比参考爆款）</h3>
              <div className="row-between">
                <span style={{ fontSize: 22, fontFamily: "var(--font-serif)", fontWeight: 700 }} className="tabular">
                  {current.similarity_score}%
                </span>
                <span className={`tag ${current.similarity_score < 25 ? "tag-pine" : current.similarity_score <= 45 ? "tag-amber" : "tag-danger"}`}>
                  {current.similarity_score < 25 ? "安全原创" : current.similarity_score <= 45 ? "建议降重" : "高风险搬运"}
                </span>
              </div>
              <div className="bar-track">
                <div
                  className={`bar-fill ${current.similarity_score < 25 ? "pine" : current.similarity_score <= 45 ? "amber" : ""}`}
                  style={{ width: `${Math.min(100, current.similarity_score)}%` }}
                />
              </div>
              {current.overlap_phrases.length > 0 && (
                <div className="muted" style={{ fontSize: 12 }}>
                  重合短语：{current.overlap_phrases.slice(0, 5).map((ph) => `「${ph}」`).join(" ")}
                </div>
              )}
            </div>

            <div className="panel stack-sm">
              <h3>适老与免责开关</h3>
              <label style={{ display: "flex", gap: 6, fontSize: 12.5 }}>
                <input
                  type="checkbox"
                  checked={current.senior_mode}
                  onChange={(e) => setCurrent({ ...current, senior_mode: e.target.checked })}
                />
                中老年适老（慢语速 + 超大高对比字幕）
              </label>
              <label style={{ display: "flex", gap: 6, fontSize: 12.5 }}>
                <input
                  type="checkbox"
                  checked={current.show_disclaimer}
                  onChange={(e) => setCurrent({ ...current, show_disclaimer: e.target.checked })}
                />
                叠加底部养生免责声明小字
              </label>
              <input
                className="input"
                style={{ fontSize: 12 }}
                value={current.disclaimer_text}
                onChange={(e) => setCurrent({ ...current, disclaimer_text: e.target.value })}
              />
            </div>
          </>
        )}
      </div>
    </div>
  );
}
