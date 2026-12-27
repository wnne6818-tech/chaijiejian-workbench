import { Fragment, useEffect, useState } from "react";
import { BookPlus, Download, Play, Plus, Search, Upload, Webhook } from "lucide-react";
import { api, fmtNum } from "../api";
import type { BenchmarkAccount, BenchmarkVideo, CollectionRule, PageKey } from "../types";
import { CATEGORIES } from "../types";

interface Props {
  onNavigate: (page: PageKey, params?: Record<string, any>) => void;
  notify: (msg: string) => void;
}

export default function CollectorPage({ onNavigate, notify }: Props) {
  const [tab, setTab] = useState<"videos" | "rules" | "accounts" | "import">("videos");
  const [videos, setVideos] = useState<BenchmarkVideo[]>([]);
  const [rules, setRules] = useState<CollectionRule[]>([]);
  const [accounts, setAccounts] = useState<BenchmarkAccount[]>([]);
  const [runs, setRuns] = useState<any[]>([]);
  const [expandedId, setExpandedId] = useState<number | null>(null);

  // Filters
  const [cat, setCat] = useState("");
  const [q, setQ] = useState("");
  const [sortBy, setSortBy] = useState("virality_score");
  const [minShares, setMinShares] = useState(0);

  // Forms
  const [showManual, setShowManual] = useState(false);
  const [manual, setManual] = useState({ title: "", author_name: "", category: "中医养生", likes: 0, shares: 0, favorites: 0, book_mentioned: "", transcript: "" });
  const [platformHint, setPlatformHint] = useState("蝉妈妈导出");
  const [uploadMeta, setUploadMeta] = useState({ title: "", category: "中医养生", book_mentioned: "" });
  const [runningRuleId, setRunningRuleId] = useState<number | null>(null);

  const loadVideos = async () => {
    const params = new URLSearchParams();
    if (cat) params.set("category", cat);
    if (q) params.set("q", q);
    if (sortBy) params.set("sort_by", sortBy);
    if (minShares > 0) params.set("min_shares", String(minShares));
    setVideos(await api.get<BenchmarkVideo[]>(`/collector/videos?${params.toString()}`));
  };

  const loadMeta = async () => {
    const [r, a, lg] = await Promise.all([
      api.get<CollectionRule[]>("/collector/rules"),
      api.get<BenchmarkAccount[]>("/collector/accounts"),
      api.get<any[]>("/collector/runs"),
    ]);
    setRules(r);
    setAccounts(a);
    setRuns(lg);
  };

  useEffect(() => { loadVideos().catch((e) => notify(e.message)); }, [cat, sortBy, minShares]);
  useEffect(() => { loadMeta().catch((e) => notify(e.message)); }, []);

  const handleRunRule = async (ruleId: number) => {
    setRunningRuleId(ruleId);
    try {
      const res = await api.post<any>(`/collector/rules/${ruleId}/run`);
      notify(res.summary);
      await Promise.all([loadVideos(), loadMeta()]);
    } catch (e: any) {
      notify(`运行失败：${e.message}`);
    } finally {
      setRunningRuleId(null);
    }
  };

  const handleManualAdd = async () => {
    if (!manual.title.trim() || !manual.transcript.trim()) return notify("请填写标题和口播文案");
    try {
      await api.post("/collector/videos", manual);
      notify("手动录入成功（待人工勾选拆解）");
      setShowManual(false);
      setManual({ title: "", author_name: "", category: "中医养生", likes: 0, shares: 0, favorites: 0, book_mentioned: "", transcript: "" });
      loadVideos();
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleBookFromVideo = async (videoId: number) => {
    try {
      const res = await api.post<{ created: boolean; book: any }>(`/books/from-video/${videoId}`);
      notify(res.created ? `已反建图书《${res.book.title}》，请前往补充真实书摘` : `图书《${res.book.title}》已存在`);
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleImportFile = async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("platform_hint", platformHint);
    try {
      const res = await api.post<any>("/collector/import/file", fd);
      notify(res.summary);
      await Promise.all([loadVideos(), loadMeta()]);
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleMediaUpload = async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("title", uploadMeta.title || file.name);
    fd.append("category", uploadMeta.category);
    fd.append("book_mentioned", uploadMeta.book_mentioned);
    try {
      const res = await api.post<any>("/collector/upload-media", fd);
      notify(res.asr_note || "视频已处理并入库");
      loadVideos();
    } catch (e: any) {
      notify(e.message);
    }
  };

  return (
    <div className="stack-md">
      <div className="tabs">
        <button id="col-tab-videos" className={`tab-btn ${tab === "videos" ? "active" : ""}`} onClick={() => setTab("videos")}>
          爆款素材池 ({videos.length})
        </button>
        <button id="col-tab-rules" className={`tab-btn ${tab === "rules" ? "active" : ""}`} onClick={() => setTab("rules")}>
          双轨筛选规则 ({rules.length})
        </button>
        <button id="col-tab-accounts" className={`tab-btn ${tab === "accounts" ? "active" : ""}`} onClick={() => setTab("accounts")}>
          对标账号库 ({accounts.length})
        </button>
        <button id="col-tab-import" className={`tab-btn ${tab === "import" ? "active" : ""}`} onClick={() => setTab("import")}>
          多源导入 / 转写 / 插件
        </button>
      </div>

      {tab === "videos" && (
        <div className="panel stack-md">
          <div className="row-between" style={{ flexWrap: "wrap" }}>
            <div className="row-wrap">
              <div style={{ position: "relative", width: 210 }}>
                <input
                  className="input"
                  placeholder="搜标题 / 逐字稿 / 书名"
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && loadVideos()}
                />
              </div>
              <select className="select" style={{ width: 130 }} value={cat} onChange={(e) => setCat(e.target.value)}>
                <option value="">全部垂类</option>
                {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
              <select className="select" style={{ width: 136 }} value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
                <option value="virality_score">按爆款指数</option>
                <option value="shares">按转发权重</option>
                <option value="favorites">按收藏权重</option>
                <option value="est_gmv">按预估GMV</option>
                <option value="latest">按最新入库</option>
              </select>
              <select className="select" style={{ width: 130 }} value={minShares} onChange={(e) => setMinShares(Number(e.target.value))}>
                <option value={0}>转发不限</option>
                <option value={3000}>转发 ≥ 3000</option>
                <option value={5000}>转发 ≥ 5000</option>
                <option value={8000}>转发 ≥ 8000</option>
              </select>
              <button className="btn btn-sm" onClick={loadVideos}><Search size={14} /> 筛选</button>
            </div>
            <button className="btn btn-primary btn-sm" onClick={() => setShowManual(true)}><Plus size={14} /> 手动录入爆款</button>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>标题 / 来源</th>
                  <th>数据（转/藏/赞）</th>
                  <th>预估GMV</th>
                  <th>爆款指数</th>
                  <th>状态（省费闸口）</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                {videos.map((v) => (
                  <Fragment key={v.id}>
                    <tr>
                      <td style={{ maxWidth: 360 }}>
                        <div style={{ fontWeight: 500, cursor: "pointer" }} onClick={() => setExpandedId(expandedId === v.id ? null : v.id)}>
                          {v.title}
                        </div>
                        <div className="row-wrap muted" style={{ marginTop: 4, fontSize: 11.5 }}>
                          <span className="tag">{v.category}</span>
                          <span>{v.author_name}</span>
                          <span>· {v.book_mentioned || "未标注书目"}</span>
                          <span>· 来源:{v.transcript_source}</span>
                        </div>
                      </td>
                      <td className="tabular" style={{ fontSize: 12.5 }}>
                        <div><strong>转 {fmtNum(v.shares)}</strong> · 藏 {fmtNum(v.favorites)}</div>
                        <div className="muted">赞 {fmtNum(v.likes)} · 播 {fmtNum(v.views)}</div>
                      </td>
                      <td className="tabular">¥{fmtNum(v.est_gmv)}</td>
                      <td><span className="tag tag-vermilion tabular">{v.virality_score}</span></td>
                      <td>
                        <span className={`tag ${v.status === "analyzed" ? "tag-indigo" : v.status === "rewritten" ? "tag-pine" : "tag-amber"}`}>
                          {v.status === "new" ? "待人工拆解" : v.status === "analyzed" ? "已拆解" : v.status === "rewritten" ? "已二创" : v.status}
                        </span>
                      </td>
                      <td>
                        <div className="row-wrap">
                          <button className="btn btn-primary btn-sm" onClick={() => onNavigate("deconstruct", { videoId: v.id })}>
                            拆解
                          </button>
                          <button className="btn btn-sm" title="一键反建图书档案" onClick={() => handleBookFromVideo(v.id)}>
                            <BookPlus size={13} />
                          </button>
                        </div>
                      </td>
                    </tr>
                    {expandedId === v.id && (
                      <tr>
                        <td colSpan={6} style={{ background: "#FAF7F2" }}>
                          <div style={{ fontSize: 13, lineHeight: 1.7, color: "var(--ink-secondary)" }}>
                            <strong>完整逐字稿：</strong>{v.transcript}
                          </div>
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "rules" && (
        <div className="stack-md">
          <div className="grid-2">
            {rules.map((r) => (
              <div key={r.id} className="panel stack-sm">
                <div className="row-between">
                  <span className={`tag ${r.rule_mode === "low_follower_gem" ? "tag-pine" : r.rule_mode === "top_seller_tracker" ? "tag-vermilion" : "tag-indigo"}`}>
                    {r.rule_mode === "low_follower_gem" ? "低粉黑马轨道" : r.rule_mode === "top_seller_tracker" ? "头部爆单轨道" : "自定义关键词"}
                  </span>
                  <span className="muted tabular" style={{ fontSize: 11.5 }}>最近命中：{r.last_matched_count} 条</span>
                </div>
                <h3>{r.name}</h3>
                <div className="muted" style={{ fontSize: 12.5 }}>
                  粉丝：{fmtNum(r.min_followers)} ~ {fmtNum(r.max_followers)} · 转发≥{r.min_shares} · 收藏≥{r.min_favorites} · GMV≥¥{fmtNum(r.min_gmv_30d)} · 爆款指数≥{r.min_virality_score}
                </div>
                <div className="row-wrap">
                  {(r.categories.length ? r.categories : ["全垂类"]).map((c) => <span key={c} className="tag">{c}</span>)}
                  {r.keywords.map((k) => <span key={k} className="tag tag-amber">词：{k}</span>)}
                </div>
                <div className="row-between" style={{ paddingTop: 6, borderTop: "1px solid var(--border-light)" }}>
                  <span className="muted" style={{ fontSize: 11.5 }}>数据源：{r.source_type === "demo_radar" ? "内置垂类候选雷达" : r.endpoint_url}</span>
                  <button
                    id={`run-rule-${r.id}`}
                    className="btn btn-primary btn-sm"
                    disabled={runningRuleId === r.id}
                    onClick={() => handleRunRule(r.id)}
                  >
                    <Play size={13} /> {runningRuleId === r.id ? "扫描中…" : "立即运行采集"}
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="panel">
            <h3 style={{ marginBottom: 10 }}>采集执行日志</h3>
            {runs.length === 0 ? (
              <div className="muted">点击任意规则的「立即运行采集」，此处将实时记录扫描、命中与去重入库结果。</div>
            ) : (
              <div className="stack-sm">
                {runs.map((lg) => (
                  <div key={lg.id} className="panel-subtle row-between" style={{ padding: "8px 12px" }}>
                    <span style={{ fontSize: 12.5 }}><strong>[{lg.source}]</strong> {lg.summary}</span>
                    <span className={`tag ${lg.status === "completed" ? "tag-pine" : "tag-danger"}`}>{lg.status}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "accounts" && (
        <div className="panel table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>账号昵称</th>
                <th>垂类</th>
                <th>粉丝量</th>
                <th>均播 / 均转 / 均赞</th>
                <th>30日预估GMV</th>
                <th>标签</th>
              </tr>
            </thead>
            <tbody>
              {accounts.map((a) => (
                <tr key={a.id}>
                  <td><strong>{a.name}</strong><div className="muted" style={{ fontSize: 11 }}>{a.wechat_id}</div></td>
                  <td><span className="tag">{a.category}</span></td>
                  <td className="tabular">{fmtNum(a.followers)}</td>
                  <td className="tabular muted">{fmtNum(a.avg_views)} / <strong>{fmtNum(a.avg_shares)}</strong> / {fmtNum(a.avg_likes)}</td>
                  <td className="tabular" style={{ fontWeight: 600 }}>¥{fmtNum(a.est_gmv_30d)}</td>
                  <td><div className="row-wrap">{a.tags.map((t) => <span key={t} className="tag tag-pine">{t}</span>)}</div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "import" && (
        <div className="grid-3">
          <div className="panel stack-sm">
            <h3><Upload size={15} style={{ verticalAlign: -2 }} /> 第三方导出 CSV / JSON 导入</h3>
            <div className="muted">兼容蝉妈妈、考古加、达多多、视频号导出表头自动映射（GBK/UTF-8）。</div>
            <div className="field">
              <label>来源平台</label>
              <select className="select" value={platformHint} onChange={(e) => setPlatformHint(e.target.value)}>
                <option value="蝉妈妈导出">蝉妈妈导出</option>
                <option value="考古加导出">考古加导出</option>
                <option value="达多多导出">达多多导出</option>
                <option value="通用模板">通用模板</option>
              </select>
            </div>
            <a className="btn btn-sm" href="/api/v1/collector/import/template" download>
              <Download size={13} /> 下载标准 CSV 模板
            </a>
            <label className="btn btn-primary btn-sm" style={{ cursor: "pointer" }}>
              <Upload size={13} /> 选择 CSV / JSON 导入
              <input type="file" accept=".csv,.json" hidden onChange={(e) => e.target.files?.[0] && handleImportFile(e.target.files[0])} />
            </label>
          </div>

          <div className="panel stack-sm">
            <h3>本地视频 / 音频抽音转写 (ASR)</h3>
            <div className="muted">FFmpeg 自动提取 16kHz 音轨与封面帧；在设置页填入 Whisper Key 后自动转写逐字稿。</div>
            <input className="input" placeholder="视频标题（可选）" value={uploadMeta.title} onChange={(e) => setUploadMeta({ ...uploadMeta, title: e.target.value })} />
            <input className="input" placeholder="关联书名（可选）" value={uploadMeta.book_mentioned} onChange={(e) => setUploadMeta({ ...uploadMeta, book_mentioned: e.target.value })} />
            <select className="select" value={uploadMeta.category} onChange={(e) => setUploadMeta({ ...uploadMeta, category: e.target.value })}>
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
            <label className="btn btn-pine btn-sm" style={{ cursor: "pointer" }}>
              <Upload size={13} /> 上传 MP4 / MP3 入库
              <input type="file" accept="video/*,audio/*" hidden onChange={(e) => e.target.files?.[0] && handleMediaUpload(e.target.files[0])} />
            </label>
          </div>

          <div className="panel stack-sm">
            <h3><Webhook size={15} style={{ verticalAlign: -2 }} /> Chrome 采集插件 / RPA 接收口</h3>
            <div className="muted">打开 Chrome `chrome://extensions/` → 开发者模式 → 加载已解压的扩展程序：</div>
            <code className="panel-subtle" style={{ fontSize: 11.5, wordBreak: "break-all" }}>
              extensions/wechat-channels-collector
            </code>
            <div className="muted" style={{ fontSize: 12 }}>Webhook POST 地址：</div>
            <code className="panel-subtle" style={{ fontSize: 11.5, wordBreak: "break-all" }}>
              http://127.0.0.1:8000/api/v1/collector/ingest/webhook
            </code>
          </div>
        </div>
      )}

      {showManual && (
        <div className="modal-backdrop" onClick={() => setShowManual(false)}>
          <div className="modal-card stack-md" onClick={(e) => e.stopPropagation()}>
            <div className="row-between">
              <h2>手动录入对标爆款文案</h2>
              <button className="btn btn-sm" onClick={() => setShowManual(false)}>关闭</button>
            </div>
            <div className="grid-2">
              <div className="field"><label>视频标题 *</label><input className="input" value={manual.title} onChange={(e) => setManual({ ...manual, title: e.target.value })} /></div>
              <div className="field"><label>作者账号</label><input className="input" value={manual.author_name} onChange={(e) => setManual({ ...manual, author_name: e.target.value })} /></div>
              <div className="field"><label>垂类</label><select className="select" value={manual.category} onChange={(e) => setManual({ ...manual, category: e.target.value })}>{CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}</select></div>
              <div className="field"><label>关联图书</label><input className="input" value={manual.book_mentioned} onChange={(e) => setManual({ ...manual, book_mentioned: e.target.value })} /></div>
              <div className="field"><label>转发数</label><input className="input" type="number" value={manual.shares} onChange={(e) => setManual({ ...manual, shares: Number(e.target.value) })} /></div>
              <div className="field"><label>收藏数</label><input className="input" type="number" value={manual.favorites} onChange={(e) => setManual({ ...manual, favorites: Number(e.target.value) })} /></div>
            </div>
            <div className="field"><label>完整逐字稿 *</label><textarea className="textarea" style={{ minHeight: 140 }} value={manual.transcript} onChange={(e) => setManual({ ...manual, transcript: e.target.value })} /></div>
            <div className="row-between">
              <span className="muted">入库后默认保持「待人工拆解」，避免浪费 LLM Token</span>
              <button className="btn btn-primary" onClick={handleManualAdd}>录入素材池</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
