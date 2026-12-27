import { useEffect, useRef, useState } from "react";
import { Download, Eye, Film, Image as ImageIcon, Mic, Package, RefreshCw, Upload } from "lucide-react";
import { api } from "../api";
import type { BgmTrack, RenderJob, RewriteProject } from "../types";

interface Props {
  initialProjectId?: number;
  notify: (msg: string) => void;
}

export default function StudioPage({ initialProjectId, notify }: Props) {
  const [projects, setProjects] = useState<RewriteProject[]>([]);
  const [current, setCurrent] = useState<RewriteProject | null>(null);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [presets, setPresets] = useState<{
    visual_styles: { id: string; label: string; desc: string }[];
    voice_presets: { id: string; label: string; desc: string }[];
    bgm_tracks: BgmTrack[];
  }>({ visual_styles: [], voice_presets: [], bgm_tracks: [] });
  const [jobs, setJobs] = useState<RenderJob[]>([]);

  // Monitor state
  const [monitorMode, setMonitorMode] = useState<"scene" | "video">("scene");
  const [showSafeZone, setShowSafeZone] = useState(true);
  const [activeVideoUrl, setActiveVideoUrl] = useState("");

  // Render params
  const [resolution, setResolution] = useState("720p");
  const [bgmFilename, setBgmFilename] = useState("guqin_zen.wav");
  const [bgmVolume, setBgmVolume] = useState(0.12);
  const [highlightColor, setHighlightColor] = useState("#FFD46F");
  const [dedupPerturb, setDedupPerturb] = useState(true);
  const [busy, setBusy] = useState(false);
  const [activeJob, setActiveJob] = useState<RenderJob | null>(null);
  const pollRef = useRef<number | null>(null);

  const loadJobs = async (pid: number) => {
    const list = await api.get<RenderJob[]>(`/studio/jobs?project_id=${pid}`);
    setJobs(list);
    const latestDone = list.find((j) => j.output_type === "mp4" && j.status === "completed" && j.output_url);
    if (latestDone && !activeVideoUrl) setActiveVideoUrl(latestDone.output_url);
  };

  useEffect(() => {
    (async () => {
      try {
        const [ps, pr] = await Promise.all([
          api.get<RewriteProject[]>("/rewrite/projects"),
          api.get<any>("/studio/presets"),
        ]);
        setProjects(ps);
        setPresets(pr);
        const picked = ps.find((p) => p.id === initialProjectId) || ps[0] || null;
        setCurrent(picked);
        if (picked) loadJobs(picked.id);
      } catch (e: any) {
        notify(e.message);
      }
    })();
    return () => {
      if (pollRef.current) window.clearInterval(pollRef.current);
    };
  }, [initialProjectId]);

  const activeScene = current?.storyboard_scenes?.[selectedIdx] || null;

  const updateProjectMeta = async (patch: Partial<RewriteProject>) => {
    if (!current) return;
    const saved = await api.put<RewriteProject>(`/rewrite/projects/${current.id}`, patch);
    setCurrent(saved);
    setProjects((prev) => prev.map((p) => (p.id === saved.id ? saved : p)));
  };

  const genSceneAsset = async (kind: "image" | "audio", sceneNo: number) => {
    if (!current) return;
    setBusy(true);
    try {
      const res = await api.post<{ project: RewriteProject }>(
        `/rewrite/projects/${current.id}/scenes/${sceneNo}/generate-${kind}`
      );
      setCurrent(res.project);
      notify(kind === "image" ? `第 ${sceneNo} 镜国风配图已刷新` : `第 ${sceneNo} 镜慢语速配音已生成`);
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const uploadSceneAsset = async (kind: "image" | "audio", sceneNo: number, file: File) => {
    if (!current) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api.post<{ project: RewriteProject }>(
        `/rewrite/projects/${current.id}/scenes/${sceneNo}/upload-${kind}`,
        fd
      );
      setCurrent(res.project);
      notify(kind === "image" ? `已替换第 ${sceneNo} 镜本地图片` : `已替换第 ${sceneNo} 镜外部真人/剪映配音`);
    } catch (e: any) {
      notify(e.message);
    }
  };

  const genAll = async (kind: "image" | "audio" | "both") => {
    if (!current) return;
    setBusy(true);
    try {
      const updated = await api.post<RewriteProject>(`/rewrite/projects/${current.id}/generate-all-assets?kind=${kind}`);
      setCurrent(updated);
      notify(kind === "image" ? "全部分镜东方国风配图已生成" : kind === "audio" ? "全部分镜适老慢速配音已生成" : "全部分镜图文音素材已备齐");
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const startRender = async () => {
    if (!current) return;
    setBusy(true);
    try {
      const job = await api.post<RenderJob>(`/studio/render/${current.id}`, {
        resolution,
        bgm_filename: bgmFilename,
        bgm_volume: bgmVolume,
        highlight_color: highlightColor,
        dedup_perturb: dedupPerturb,
        show_disclaimer: current.show_disclaimer,
        disclaimer_text: current.disclaimer_text,
      });
      setActiveJob(job);
      notify("已启动 FFmpeg 9:16 成片渲染任务");

      if (pollRef.current) window.clearInterval(pollRef.current);
      pollRef.current = window.setInterval(async () => {
        try {
          const st = await api.get<RenderJob>(`/studio/jobs/${job.id}`);
          setActiveJob(st);
          if (st.status === "completed") {
            if (pollRef.current) window.clearInterval(pollRef.current);
            setBusy(false);
            setActiveVideoUrl(st.output_url);
            setMonitorMode("video");
            loadJobs(current.id);
            notify(`成片渲染完成！时长 ${st.duration_sec}s`);
          } else if (st.status === "failed") {
            if (pollRef.current) window.clearInterval(pollRef.current);
            setBusy(false);
            loadJobs(current.id);
            notify(`渲染失败：${st.error_message}`);
          }
        } catch {
          // ignore transient poll error
        }
      }, 1500);
    } catch (e: any) {
      setBusy(false);
      notify(e.message);
    }
  };

  const exportJianying = async () => {
    if (!current) return;
    setBusy(true);
    try {
      const job = await api.post<RenderJob>(`/studio/export-jianying/${current.id}`, {
        bgm_filename: bgmFilename,
      });
      loadJobs(current.id);
      notify("剪映草稿包 (.zip) 已生成，可直接下载精修！");
      if (job.jianying_zip_url) {
        const a = document.createElement("a");
        a.href = job.jianying_zip_url;
        a.download = "";
        a.click();
      }
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const currentBgm = presets.bgm_tracks.find((b) => b.filename === bgmFilename);

  return (
    <div className="studio-grid">
      {/* Left: Project Picker + Storyboard Scenes */}
      <div className="panel stack-sm">
        <div className="field">
          <label>当前剪辑工程</label>
          <select
            className="select"
            value={current?.id || ""}
            onChange={(e) => {
              const found = projects.find((p) => p.id === Number(e.target.value)) || null;
              setCurrent(found);
              setSelectedIdx(0);
              setActiveVideoUrl("");
              setMonitorMode("scene");
              if (found) loadJobs(found.id);
            }}
          >
            {projects.map((p) => <option key={p.id} value={p.id}>{p.title.slice(0, 24)}</option>)}
          </select>
        </div>

        <div className="row-wrap">
          <button id="studio-gen-all-img" className="btn btn-sm" disabled={busy || !current} onClick={() => genAll("image")}>
            <ImageIcon size={13} /> 全镜生图
          </button>
          <button id="studio-gen-all-aud" className="btn btn-sm" disabled={busy || !current} onClick={() => genAll("audio")}>
            <Mic size={13} /> 全镜配音
          </button>
        </div>

        <div className="stack-sm" style={{ maxHeight: "calc(100vh - 250px)", overflowY: "auto", paddingRight: 2 }}>
          {current?.storyboard_scenes.map((sc, idx) => (
            <div
              key={sc.scene_no}
              className={`scene-card ${selectedIdx === idx ? "active" : ""}`}
              onClick={() => { setSelectedIdx(idx); setMonitorMode("scene"); }}
            >
              <div className="scene-thumb">
                {sc.image_url ? <img src={sc.image_url} alt={`镜${sc.scene_no}`} /> : `${sc.scene_no}镜`}
              </div>
              <div style={{ flex: 1, minWidth: 0 }} className="stack-sm">
                <div className="row-between">
                  <strong style={{ fontSize: 12.5 }}>0{sc.scene_no} · {sc.stage}</strong>
                  <span className="muted tabular" style={{ fontSize: 11 }}>{sc.audio_duration_sec || sc.duration_sec}s</span>
                </div>
                <div className="muted" style={{ fontSize: 11.5, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>
                  {sc.narration}
                </div>
                <div className="row-wrap" onClick={(e) => e.stopPropagation()}>
                  <button className="btn btn-sm" style={{ padding: "2px 6px", fontSize: 11 }} disabled={busy} onClick={() => genSceneAsset("image", sc.scene_no)}>
                    <RefreshCw size={11} /> 图
                  </button>
                  <label className="btn btn-sm" style={{ padding: "2px 6px", fontSize: 11, cursor: "pointer" }} title="上传本地图替换">
                    <Upload size={11} /> 传图
                    <input type="file" accept="image/*" hidden onChange={(e) => e.target.files?.[0] && uploadSceneAsset("image", sc.scene_no, e.target.files[0])} />
                  </label>
                  <button className="btn btn-sm" style={{ padding: "2px 6px", fontSize: 11 }} disabled={busy} onClick={() => genSceneAsset("audio", sc.scene_no)}>
                    <Mic size={11} /> 音
                  </button>
                  <label className="btn btn-sm" style={{ padding: "2px 6px", fontSize: 11, cursor: "pointer" }} title="上传外部真人/剪映配音替换">
                    <Upload size={11} /> 传音
                    <input type="file" accept="audio/*" hidden onChange={(e) => e.target.files?.[0] && uploadSceneAsset("audio", sc.scene_no, e.target.files[0])} />
                  </label>
                </div>
                {sc.audio_url && (
                  <audio controls src={sc.audio_url} style={{ width: "100%", height: 24 }} />
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Center: Dark 9:16 Cinema Monitor with WeChat Channels Safe Zone */}
      <div className="monitor-shell">
        <div className="monitor-toolbar">
          <div className="row-wrap">
            <button
              className={`btn btn-sm ${monitorMode === "scene" ? "btn-primary" : ""}`}
              style={{ fontSize: 12 }}
              onClick={() => setMonitorMode("scene")}
            >
              分镜预览
            </button>
            <button
              className={`btn btn-sm ${monitorMode === "video" ? "btn-primary" : ""}`}
              style={{ fontSize: 12 }}
              disabled={!activeVideoUrl}
              onClick={() => setMonitorMode("video")}
            >
              MP4 成片
            </button>
          </div>
          <label style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 12, cursor: "pointer", color: "#E7DFD3" }}>
            <input type="checkbox" checked={showSafeZone} onChange={(e) => setShowSafeZone(e.target.checked)} />
            <Eye size={13} /> 视频号安全区
          </label>
        </div>

        <div className="monitor-frame">
          {monitorMode === "video" && activeVideoUrl ? (
            <video src={activeVideoUrl} controls playsInline />
          ) : activeScene?.image_url ? (
            <>
              <img src={activeScene.image_url} alt={activeScene.stage} />
              <div className="monitor-caption-preview">
                {activeScene.narration.split(/[，。！？；]/)[0]?.slice(0, 14) || activeScene.narration.slice(0, 14)}
              </div>
              {current?.show_disclaimer && (
                <div className="monitor-disclaimer-preview">
                  {current.disclaimer_text}
                </div>
              )}
            </>
          ) : (
            <div style={{
              height: "100%",
              display: "grid",
              placeItems: "center",
              color: "#A8A095",
              padding: showSafeZone ? "24px 18% 24% 24px" : 24,
              textAlign: "center",
            }}>
              点击左侧「全镜生图」或单镜「图」按钮，立即渲染 1080×1920 东方国风竖屏分镜画面。
            </div>
          )}

          {showSafeZone && (
            <div className="safe-zone-overlay">
              <div className="safe-zone-right">点赞 · 转发 · 收藏栏</div>
              <div className="safe-zone-bottom">
                <strong>视频号底部遮挡区（小黄车 / 账号标题）</strong>
                <span style={{ opacity: 0.85, fontSize: 9.5 }}>大字幕与免责声明已自动抬高至上方安全区</span>
              </div>
            </div>
          )}
        </div>
        <div className="row-between" style={{ marginTop: 10, fontSize: 12, color: "#C8BFB3" }}>
          <span>9:16 竖屏监看 · {activeScene ? `第 ${activeScene.scene_no} 镜 (${activeScene.stage})` : "未选分镜"}</span>
          <span>{current?.senior_mode ? "适老大字慢速" : "标准节奏"}</span>
        </div>
      </div>

      {/* Right: Eastern Visual Style, Voice, BGM, Dual Output */}
      <div className="stack-md">
        <div className="panel stack-sm">
          <h3>东方画风与适老制片参数</h3>
          {current?.has_high_risk && (
            <div className="redline-box">
              该项目仍含高危红线词，渲染按钮将被服务端硬拦截。请先返回二创工坊「一键合规安全改写」。
            </div>
          )}

          <div className="field">
            <label>画风模板（影响新生成/重绘配图）</label>
            <select
              className="select"
              value={current?.visual_style || "seasonal_herbs"}
              onChange={(e) => updateProjectMeta({ visual_style: e.target.value })}
            >
              {presets.visual_styles.map((s) => (
                <option key={s.id} value={s.id}>{s.label} — {s.desc.slice(0, 14)}</option>
              ))}
            </select>
          </div>

          <div className="field">
            <label>全片角色/色调锚定词（防画面跳脱）</label>
            <input
              className="input"
              value={current?.style_anchor || ""}
              onChange={(e) => current && setCurrent({ ...current, style_anchor: e.target.value })}
              onBlur={() => current && updateProjectMeta({ style_anchor: current.style_anchor })}
            />
          </div>

          <div className="field">
            <label>配音音色（适老模式自动 -12% 慢速）</label>
            <select
              className="select"
              value={current?.voice_style || "zh-CN-YunjianNeural"}
              onChange={(e) => updateProjectMeta({ voice_style: e.target.value })}
            >
              {presets.voice_presets.map((v) => (
                <option key={v.id} value={v.id}>{v.label}</option>
              ))}
            </select>
          </div>

          <div className="grid-2" style={{ gap: 8 }}>
            <div className="field">
              <label>输出清晰度</label>
              <select className="select" value={resolution} onChange={(e) => setResolution(e.target.value)}>
                <option value="720p">720×1280（极速预览）</option>
                <option value="1080p">1080×1920（高清发布）</option>
              </select>
            </div>
            <div className="field">
              <label>关键词高亮色</label>
              <input className="input" type="color" style={{ height: 34, padding: 2 }} value={highlightColor} onChange={(e) => setHighlightColor(e.target.value)} />
            </div>
          </div>

          <div className="field">
            <label>国风背景音乐（人声避让音量 {Math.round(bgmVolume * 100)}%）</label>
            <select className="select" value={bgmFilename} onChange={(e) => setBgmFilename(e.target.value)}>
              <option value="">无背景音乐</option>
              {presets.bgm_tracks.map((b) => (
                <option key={b.filename} value={b.filename}>{b.label}（{b.mood}）</option>
              ))}
            </select>
            <input type="range" min={0} max={0.35} step={0.01} value={bgmVolume} onChange={(e) => setBgmVolume(Number(e.target.value))} />
            {currentBgm && <audio controls src={currentBgm.url} style={{ width: "100%", height: 26 }} />}
          </div>

          <label style={{ display: "flex", gap: 6, fontSize: 12.5 }}>
            <input type="checkbox" checked={dedupPerturb} onChange={(e) => setDedupPerturb(e.target.checked)} />
            开启轻微防搬运去重扰动（色温微调 + 清除元数据）
          </label>

          <button id="btn-render-mp4" className="btn btn-primary" disabled={busy || !current} onClick={startRender}>
            <Film size={15} /> {busy && activeJob?.status === "running" ? `渲染中 ${activeJob.progress}%` : "渲染 9:16 成片 (MP4)"}
          </button>
          <button id="btn-export-jianying" className="btn btn-pine" disabled={busy || !current} onClick={exportJianying}>
            <Package size={15} /> 一键导出剪映草稿 (.zip)
          </button>

          {activeJob && (
            <div className="panel-subtle stack-sm">
              <div className="row-between">
                <strong style={{ fontSize: 12.5 }}>当前任务 #{activeJob.id}</strong>
                <span className={`tag ${activeJob.status === "completed" ? "tag-pine" : activeJob.status === "failed" ? "tag-danger" : "tag-amber"}`}>
                  {activeJob.status} · {activeJob.progress}%
                </span>
              </div>
              <div className="progress-bar"><div style={{ width: `${activeJob.progress}%` }} /></div>
              <div className="muted" style={{ fontSize: 11.5, whiteSpace: "pre-line" }}>{activeJob.error_message || activeJob.logs.split("\n").slice(-2).join("\n")}</div>
            </div>
          )}
        </div>

        <div className="panel stack-sm">
          <h3>历史交付记录 ({jobs.length})</h3>
          {jobs.length === 0 ? (
            <div className="muted">尚无渲染记录。</div>
          ) : (
            <div className="stack-sm" style={{ maxHeight: 210, overflowY: "auto" }}>
              {jobs.map((j) => (
                <div key={j.id} className="panel-subtle row-between" style={{ padding: "8px 10px" }}>
                  <div>
                    <div style={{ fontSize: 12.5, fontWeight: 600 }}>
                      {j.output_type === "mp4" ? "MP4 成片" : "剪映草稿包"} #{j.id}
                    </div>
                    <div className="muted tabular" style={{ fontSize: 11 }}>
                      {j.duration_sec}s · {(j.file_size_bytes / 1024).toFixed(0)} KB · {j.status}
                    </div>
                  </div>
                  <div className="row-wrap">
                    {j.output_url && (
                      <>
                        <button className="btn btn-sm" onClick={() => { setActiveVideoUrl(j.output_url); setMonitorMode("video"); }}>播放</button>
                        <a className="btn btn-sm" href={j.output_url} download><Download size={12} /></a>
                      </>
                    )}
                    {j.jianying_zip_url && (
                      <a className="btn btn-pine btn-sm" href={j.jianying_zip_url} download><Download size={12} /> ZIP</a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
