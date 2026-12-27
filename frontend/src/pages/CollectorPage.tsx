import { Fragment, useEffect, useState } from "react";
import {
  BookPlus,
  Download,
  ExternalLink,
  Filter,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Search,
  Smartphone,
  Sparkles,
  Trash2,
  Upload,
  Webhook,
  X,
} from "lucide-react";
import { api, fmtNum } from "../api";
import type { BenchmarkAccount, BenchmarkVideo, CollectionRule, PageKey } from "../types";
import { CATEGORIES } from "../types";

interface Props {
  onNavigate: (page: PageKey, params?: Record<string, any>) => void;
  notify: (msg: string) => void;
}

const EMPTY_RULE = {
  id: 0,
  name: "",
  rule_mode: "low_follower_gem",
  enabled: true,
  source_type: "demo_radar",
  endpoint_url: "",
  categories: [] as string[],
  min_followers: 0,
  max_followers: 50000,
  min_likes: 1000,
  min_shares: 500,
  min_favorites: 300,
  min_gmv_30d: 0,
  min_price: 0,
  max_price: 200,
  min_virality_score: 60,
  keywords_text: "",
  has_product_cart: true,
  schedule_cron: "0 8 * * *",
};

interface ImportPreview {
  filename: string;
  headers: string[];
  auto_mapping: Record<string, string>;
  target_fields: { key: string; label: string }[];
  sample_rows: Record<string, string>[];
  total_rows: number;
}

export default function CollectorPage({ onNavigate, notify }: Props) {
  const [tab, setTab] = useState<"videos" | "rules" | "accounts" | "import">("videos");
  const [videos, setVideos] = useState<BenchmarkVideo[]>([]);
  const [rules, setRules] = useState<CollectionRule[]>([]);
  const [accounts, setAccounts] = useState<BenchmarkAccount[]>([]);
  const [runs, setRuns] = useState<any[]>([]);
  const [expandedId, setExpandedId] = useState<number | null>(null);

  // Local rule filter banner state
  const [activeRuleFilter, setActiveRuleFilter] = useState<{ ruleName: string; matchedIds: number[] } | null>(null);

  // Pool filters
  const [cat, setCat] = useState("");
  const [q, setQ] = useState("");
  const [sortBy, setSortBy] = useState("virality_score");
  const [minShares, setMinShares] = useState(0);

  // Manual entry + smart parse
  const [showManual, setShowManual] = useState(false);
  const [rawPaste, setRawPaste] = useState("");
  const [manual, setManual] = useState({
    title: "",
    author_name: "",
    category: "中医养生",
    likes: 0,
    shares: 0,
    favorites: 0,
    est_sales: 0,
    book_mentioned: "",
    video_url: "",
    transcript: "",
  });

  // Rule editor modal
  const [showRuleModal, setShowRuleModal] = useState(false);
  const [ruleForm, setRuleForm] = useState(EMPTY_RULE);
  const [runningRuleId, setRunningRuleId] = useState<number | null>(null);

  // Excel/CSV import preview & mapping
  const [platformHint, setPlatformHint] = useState("蝉妈妈导出");
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [importPreview, setImportPreview] = useState<ImportPreview | null>(null);
  const [colMapping, setColMapping] = useState<Record<string, string>>({});
  const [importRuleId, setImportRuleId] = useState<number>(0);
  const [importing, setImporting] = useState(false);

  // Mobile QR capture info
  const [mobileInfo, setMobileInfo] = useState<{ lan_ip: string; mobile_url: string; qr_data_url: string } | null>(null);
  const [customIp, setCustomIp] = useState("");

  // Local media upload
  const [uploadMeta, setUploadMeta] = useState({ title: "", category: "中医养生", book_mentioned: "" });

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

  const loadMobileInfo = async (hostOverride = "") => {
    const qstr = hostOverride.trim() ? `?custom_host=${encodeURIComponent(hostOverride.trim())}` : "";
    try {
      const info = await api.get<any>(`/collector/mobile-info${qstr}`);
      setMobileInfo(info);
      if (!hostOverride) setCustomIp(info.lan_ip);
    } catch {
      // ignore if offline
    }
  };

  useEffect(() => {
    loadVideos().catch((e) => notify(e.message));
  }, [cat, sortBy, minShares]);
  useEffect(() => {
    loadMeta().catch((e) => notify(e.message));
  }, []);
  useEffect(() => {
    if (tab === "import" && !mobileInfo) {
      loadMobileInfo();
    }
  }, [tab]);

  const displayedVideos = activeRuleFilter
    ? videos.filter((v) => activeRuleFilter.matchedIds.includes(v.id))
    : videos;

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

  const handleFilterLocal = async (rule: CollectionRule) => {
    setRunningRuleId(rule.id);
    try {
      const res = await api.post<{ matched_count: number; total_checked: number; matched_ids: number[] }>(
        `/collector/rules/${rule.id}/filter-local`
      );
      setActiveRuleFilter({ ruleName: rule.name, matchedIds: res.matched_ids });
      setTab("videos");
      notify(`规则筛查完成：从 ${res.total_checked} 条本地素材中命中 ${res.matched_count} 条`);
      await Promise.all([loadVideos(), loadMeta()]);
    } catch (e: any) {
      notify(`筛查失败：${e.message}`);
    } finally {
      setRunningRuleId(null);
    }
  };

  const openNewRule = () => {
    setRuleForm({ ...EMPTY_RULE });
    setShowRuleModal(true);
  };

  const openEditRule = (r: CollectionRule) => {
    setRuleForm({
      id: r.id,
      name: r.name,
      rule_mode: r.rule_mode,
      enabled: r.enabled,
      source_type: r.source_type,
      endpoint_url: r.endpoint_url || "",
      categories: r.categories || [],
      min_followers: r.min_followers,
      max_followers: r.max_followers,
      min_likes: r.min_likes,
      min_shares: r.min_shares,
      min_favorites: r.min_favorites,
      min_gmv_30d: r.min_gmv_30d,
      min_price: r.min_price,
      max_price: r.max_price,
      min_virality_score: r.min_virality_score,
      keywords_text: (r.keywords || []).join(" "),
      has_product_cart: r.has_product_cart,
      schedule_cron: r.schedule_cron,
    });
    setShowRuleModal(true);
  };

  const toggleRuleCat = (c: string) => {
    setRuleForm((prev) => ({
      ...prev,
      categories: prev.categories.includes(c) ? prev.categories.filter((x) => x !== c) : [...prev.categories, c],
    }));
  };

  const handleSaveRule = async () => {
    if (!ruleForm.name.trim()) return notify("请填写规则名称");
    const payload = {
      name: ruleForm.name.trim(),
      rule_mode: ruleForm.rule_mode,
      enabled: ruleForm.enabled,
      source_type: ruleForm.source_type,
      endpoint_url: ruleForm.endpoint_url,
      categories: ruleForm.categories,
      min_followers: Number(ruleForm.min_followers),
      max_followers: Number(ruleForm.max_followers),
      min_likes: Number(ruleForm.min_likes),
      min_shares: Number(ruleForm.min_shares),
      min_favorites: Number(ruleForm.min_favorites),
      min_gmv_30d: Number(ruleForm.min_gmv_30d),
      min_price: Number(ruleForm.min_price),
      max_price: Number(ruleForm.max_price),
      min_virality_score: Number(ruleForm.min_virality_score),
      keywords: ruleForm.keywords_text.split(/[\s,，]+/).map((k) => k.trim()).filter(Boolean),
      has_product_cart: ruleForm.has_product_cart,
      schedule_cron: ruleForm.schedule_cron,
    };
    try {
      if (ruleForm.id > 0) {
        await api.put(`/collector/rules/${ruleForm.id}`, payload);
        notify("筛选规则已更新");
      } else {
        await api.post("/collector/rules", payload);
        notify("已新建自定义筛选规则");
      }
      setShowRuleModal(false);
      loadMeta();
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleDeleteRule = async (r: CollectionRule) => {
    try {
      await api.del(`/collector/rules/${r.id}`);
      notify(`已删除规则「${r.name}」`);
      loadMeta();
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleSmartParse = async () => {
    if (!rawPaste.trim()) return notify("请先粘贴文本");
    try {
      const res = await api.post<any>("/collector/smart-parse", { raw_text: rawPaste });
      setManual({
        title: res.title || "",
        author_name: res.author_name || "",
        category: res.category || "中医养生",
        likes: Number(res.likes || 0),
        shares: Number(res.shares || 0),
        favorites: Number(res.favorites || 0),
        est_sales: Number(res.est_sales || 0),
        book_mentioned: res.book_mentioned || "",
        video_url: res.video_url || "",
        transcript: res.transcript || "",
      });
      notify("已自动提取标题、书名与数据，确认后即可录入");
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleManualAdd = async () => {
    if (!manual.title.trim() || !manual.transcript.trim()) return notify("请填写标题和口播文案");
    try {
      await api.post("/collector/videos", manual);
      notify("手动录入成功（待人工勾选拆解）");
      setShowManual(false);
      setRawPaste("");
      setManual({
        title: "",
        author_name: "",
        category: "中医养生",
        likes: 0,
        shares: 0,
        favorites: 0,
        est_sales: 0,
        book_mentioned: "",
        video_url: "",
        transcript: "",
      });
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

  const handleSelectTableFile = async (file: File) => {
    setPendingFile(file);
    const fd = new FormData();
    fd.append("file", file);
    try {
      const prev = await api.post<ImportPreview>("/collector/import/preview", fd);
      setImportPreview(prev);
      setColMapping(prev.auto_mapping || {});
      notify(`已识别「${file.name}」共 ${prev.total_rows} 行，请核对列映射后点击确认导入`);
    } catch (e: any) {
      setPendingFile(null);
      notify(`预览失败：${e.message}`);
    }
  };

  const handleConfirmImport = async () => {
    if (!pendingFile) return;
    setImporting(true);
    const fd = new FormData();
    fd.append("file", pendingFile);
    fd.append("platform_hint", platformHint);
    fd.append("column_mapping", JSON.stringify(colMapping));
    if (importRuleId > 0) fd.append("apply_rule_id", String(importRuleId));
    try {
      const res = await api.post<any>("/collector/import/file", fd);
      notify(res.summary);
      setImportPreview(null);
      setPendingFile(null);
      await Promise.all([loadVideos(), loadMeta()]);
    } catch (e: any) {
      notify(`导入失败：${e.message}`);
    } finally {
      setImporting(false);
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
          手机扫码 / Excel导入 / 转写 / 插件
        </button>
      </div>

      {tab === "videos" && (
        <div className="panel stack-md">
          {activeRuleFilter && (
            <div className="safe-box row-between">
              <span>
                <Filter size={14} style={{ verticalAlign: -2 }} /> 当前按规则 <strong>「{activeRuleFilter.ruleName}」</strong> 筛查，共命中 <strong>{displayedVideos.length}</strong> 条素材
              </span>
              <button className="btn btn-sm" onClick={() => setActiveRuleFilter(null)}>
                <X size={13} /> 清除规则筛选
              </button>
            </div>
          )}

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
            <div className="row-wrap">
              <button className="btn btn-sm" onClick={() => setTab("import")}><Smartphone size={14} /> 手机扫码/导表</button>
              <button className="btn btn-primary btn-sm" onClick={() => setShowManual(true)}><Plus size={14} /> 手动录入爆款</button>
            </div>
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
                {displayedVideos.map((v) => (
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
            {displayedVideos.length === 0 && (
              <div className="muted" style={{ padding: 28, textAlign: "center" }}>
                当前筛选条件下没有命中素材，可以调整条件或点击「清除规则筛选」。
              </div>
            )}
          </div>
        </div>
      )}

      {tab === "rules" && (
        <div className="stack-md">
          <div className="row-between">
            <div className="muted">点击「筛本地导入池」可直接用你的蝉妈妈/考古加/手机导入数据筛出黑马爆款；「扫示范雷达」用于体验预设池。</div>
            <button id="btn-new-rule" className="btn btn-primary btn-sm" onClick={openNewRule}>
              <Plus size={14} /> 新建筛选规则
            </button>
          </div>

          <div className="grid-2">
            {rules.map((r) => (
              <div key={r.id} className="panel stack-sm">
                <div className="row-between">
                  <span className={`tag ${r.rule_mode === "low_follower_gem" ? "tag-pine" : r.rule_mode === "top_seller_tracker" ? "tag-vermilion" : "tag-indigo"}`}>
                    {r.rule_mode === "low_follower_gem" ? "低粉黑马轨道" : r.rule_mode === "top_seller_tracker" ? "头部爆单轨道" : "自定义关键词"}
                  </span>
                  <div className="row-wrap">
                    <span className="muted tabular" style={{ fontSize: 11.5 }}>最近命中：{r.last_matched_count} 条</span>
                    <button className="btn btn-ghost btn-sm" title="编辑规则" onClick={() => openEditRule(r)}><Pencil size={13} /></button>
                    <button className="btn btn-ghost btn-sm" title="删除规则" onClick={() => handleDeleteRule(r)}><Trash2 size={13} /></button>
                  </div>
                </div>
                <h3>{r.name}</h3>
                <div className="muted" style={{ fontSize: 12.5 }}>
                  粉丝：{fmtNum(r.min_followers)} ~ {fmtNum(r.max_followers)} · 转发≥{r.min_shares} · 收藏≥{r.min_favorites} · GMV≥¥{fmtNum(r.min_gmv_30d)} · 爆款指数≥{r.min_virality_score}
                </div>
                <div className="row-wrap">
                  {(r.categories.length ? r.categories : ["全垂类"]).map((c) => <span key={c} className="tag">{c}</span>)}
                  {r.keywords.map((k) => <span key={k} className="tag tag-amber">词：{k}</span>)}
                </div>
                <div className="row-between" style={{ paddingTop: 6, borderTop: "1px solid var(--border-light)", flexWrap: "wrap" }}>
                  <button
                    id={`filter-local-${r.id}`}
                    className="btn btn-primary btn-sm"
                    disabled={runningRuleId === r.id}
                    onClick={() => handleFilterLocal(r)}
                  >
                    <Filter size={13} /> 筛本地导入池
                  </button>
                  <button
                    id={`run-rule-${r.id}`}
                    className="btn btn-sm"
                    disabled={runningRuleId === r.id}
                    onClick={() => handleRunRule(r.id)}
                  >
                    <Play size={13} /> {runningRuleId === r.id ? "扫描中…" : "扫示范雷达"}
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="panel">
            <h3 style={{ marginBottom: 10 }}>采集与筛查日志</h3>
            {runs.length === 0 ? (
              <div className="muted">点击任意规则的「筛本地导入池」或导入 Excel/CSV 后，此处会记录明细。</div>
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
        <div className="stack-md">
          {/* Featured Mobile LAN QR Capture Card */}
          <div className="panel" style={{ background: "linear-gradient(95deg, #FBF7F0 0%, #FFFFFF 100%)" }}>
            <div style={{ display: "grid", gridTemplateColumns: "156px 1fr", gap: 20, alignItems: "center" }}>
              <div
                style={{
                  width: 156,
                  height: 156,
                  borderRadius: 12,
                  border: "1px solid var(--border-medium)",
                  background: "#FFFFFF",
                  display: "grid",
                  placeItems: "center",
                  overflow: "hidden",
                }}
              >
                {mobileInfo?.qr_data_url ? (
                  <img src={mobileInfo.qr_data_url} alt="手机扫码快采二维码" style={{ width: "100%", height: "100%", objectFit: "contain" }} />
                ) : (
                  <span className="muted" style={{ fontSize: 11.5 }}>生成二维码中…</span>
                )}
              </div>
              <div className="stack-sm">
                <div className="row-wrap">
                  <h2 style={{ display: "flex", alignItems: "center", gap: 7 }}>
                    <Smartphone size={18} color="var(--accent-vermilion)" /> 手机刷视频号 · 扫码快采
                  </h2>
                  <span className="tag tag-pine">同一 Wi-Fi 直连 · 免登录免装 App</span>
                </div>
                <div className="muted" style={{ fontSize: 13 }}>
                  1. 确保手机和这台电脑连在<strong>同一个 Wi-Fi</strong>；2. 手机微信或相机扫左侧二维码打开极速快采页；3. 刷到爆款直接<strong>传视频自动转文字</strong>，或<strong>粘贴文案智能提取《书名》和赞转藏</strong>，秒进电脑素材池！
                </div>
                <div className="row-wrap">
                  <input
                    className="input"
                    style={{ width: 170, fontSize: 12.5 }}
                    placeholder="电脑局域网 IP"
                    value={customIp}
                    onChange={(e) => setCustomIp(e.target.value)}
                  />
                  <button className="btn btn-sm" onClick={() => loadMobileInfo(customIp)}>
                    <RefreshCw size={13} /> 刷新二维码
                  </button>
                  <a className="btn btn-primary btn-sm" href="/?mobile=1" target="_blank" rel="noreferrer">
                    <ExternalLink size={13} /> 预览手机快采页
                  </a>
                </div>
                {mobileInfo?.mobile_url && (
                  <div className="muted" style={{ fontSize: 11.5 }}>手机访问地址：<code>{mobileInfo.mobile_url}</code>（如扫不开请查看 Windows 防火墙是否放行 5173 端口，或改用你的真实 192.168.x.x IP）</div>
                )}
              </div>
            </div>
          </div>

          <div className="grid-3">
            <div className="panel stack-sm">
              <h3><Upload size={15} style={{ verticalAlign: -2 }} /> 蝉妈妈 / 考古加 / 达多多 Excel·CSV 导入</h3>
              <div className="muted">原生支持 <strong>.xlsx</strong>、.csv、.json。上传后先预览前 5 行并自动匹配列映射，还可直接套用筛选规则入库。</div>
              <div className="field">
                <label>来源平台</label>
                <select className="select" value={platformHint} onChange={(e) => setPlatformHint(e.target.value)}>
                  <option value="蝉妈妈导出">蝉妈妈导出</option>
                  <option value="考古加导出">考古加导出</option>
                  <option value="达多多导出">达多多导出</option>
                  <option value="通用模板">通用模板</option>
                </select>
              </div>
              <div className="row-wrap">
                <a className="btn btn-sm" href="/api/v1/collector/import/template-xlsx" download>
                  <Download size={13} /> 下载 Excel 模板
                </a>
                <a className="btn btn-sm" href="/api/v1/collector/import/template" download>
                  <Download size={13} /> CSV 模板
                </a>
              </div>
              <label className="btn btn-primary btn-sm" style={{ cursor: "pointer" }}>
                <Upload size={13} /> 选择 Excel / CSV / JSON 预览导入
                <input
                  type="file"
                  accept=".xlsx,.xlsm,.csv,.json"
                  hidden
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleSelectTableFile(f);
                    e.target.value = "";
                  }}
                />
              </label>
            </div>

            <div className="panel stack-sm">
              <h3>本地视频 / 音频抽音转写 (ASR)</h3>
              <div className="muted">
                FFmpeg 自动抽取封面帧与 16kHz 音轨。<strong>国内用户推荐</strong>在「模型网关与备份」一键选择<strong>硅基流动 SenseVoiceSmall</strong> 填入 Key，即可自动转写中文口播！
              </div>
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
              <h3><Webhook size={15} style={{ verticalAlign: -2 }} /> Chrome 智能嗅探采集插件</h3>
              <div className="muted">
                浏览蝉妈妈/考古加/达多多或视频号助手网页时，插件会自动嗅探页面中的 <strong>《书名》</strong> 和点赞/转发/收藏/销量数字，一键推入工作台。
              </div>
              <code className="panel-subtle" style={{ fontSize: 11.5, wordBreak: "break-all" }}>
                extensions/wechat-channels-collector
              </code>
              <div className="muted" style={{ fontSize: 12 }}>接收地址：</div>
              <code className="panel-subtle" style={{ fontSize: 11.5, wordBreak: "break-all" }}>
                http://127.0.0.1:8000/api/v1/collector/ingest/webhook
              </code>
            </div>
          </div>

          {/* Excel/CSV Pre-import Preview & Column Mapping Panel */}
          {importPreview && (
            <div className="panel stack-md">
              <div className="row-between" style={{ flexWrap: "wrap" }}>
                <div>
                  <h3>导入预览与列映射：「{importPreview.filename}」（共 {importPreview.total_rows} 行）</h3>
                  <div className="muted">已按 {platformHint} 智能匹配表头，如有偏差可手动下拉调整。</div>
                </div>
                <div className="row-wrap">
                  <select className="select" style={{ width: 220 }} value={importRuleId} onChange={(e) => setImportRuleId(Number(e.target.value))}>
                    <option value={0}>全部入库（不套用筛选规则）</option>
                    {rules.map((r) => <option key={r.id} value={r.id}>仅入库命中：{r.name.slice(0, 14)}</option>)}
                  </select>
                  <button className="btn btn-sm" onClick={() => { setImportPreview(null); setPendingFile(null); }}>取消</button>
                  <button id="btn-confirm-import" className="btn btn-primary btn-sm" disabled={importing} onClick={handleConfirmImport}>
                    {importing ? "导入中…" : "确认导入素材池"}
                  </button>
                </div>
              </div>

              <div className="grid-4">
                {importPreview.target_fields.slice(0, 12).map((tf) => (
                  <div key={tf.key} className="field">
                    <label>{tf.label}</label>
                    <select
                      className="select"
                      value={colMapping[tf.key] || ""}
                      onChange={(e) => setColMapping((prev) => ({ ...prev, [tf.key]: e.target.value }))}
                    >
                      <option value="">（不导入此列）</option>
                      {importPreview.headers.map((h) => <option key={h} value={h}>{h}</option>)}
                    </select>
                  </div>
                ))}
              </div>

              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      {importPreview.headers.slice(0, 8).map((h) => <th key={h}>{h}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {importPreview.sample_rows.map((row, idx) => (
                      <tr key={idx}>
                        {importPreview.headers.slice(0, 8).map((h) => (
                          <td key={h} style={{ maxWidth: 160, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                            {row[h]}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Manual Entry Modal with Smart Paste */}
      {showManual && (
        <div className="modal-backdrop" onClick={() => setShowManual(false)}>
          <div className="modal-card stack-md" onClick={(e) => e.stopPropagation()}>
            <div className="row-between">
              <h2>手动录入对标爆款文案</h2>
              <button className="btn btn-sm" onClick={() => setShowManual(false)}>关闭</button>
            </div>
            <div className="panel-subtle stack-sm">
              <strong style={{ fontSize: 12.5 }}>一键粘贴混合文本自动识别（适合从微信文件传输助手直接粘进来）</strong>
              <div className="row-between" style={{ gap: 8, alignItems: "flex-start" }}>
                <textarea
                  className="textarea"
                  style={{ minHeight: 62, fontSize: 12.5 }}
                  placeholder="粘贴包含《书名》、作者:xxx、点赞:5000、转发:3200 及口播文段的混合文本…"
                  value={rawPaste}
                  onChange={(e) => setRawPaste(e.target.value)}
                />
                <button className="btn btn-pine btn-sm" onClick={handleSmartParse}>
                  <Sparkles size={13} /> 智能识别
                </button>
              </div>
            </div>
            <div className="grid-2">
              <div className="field"><label>视频标题 *</label><input className="input" value={manual.title} onChange={(e) => setManual({ ...manual, title: e.target.value })} /></div>
              <div className="field"><label>作者账号</label><input className="input" value={manual.author_name} onChange={(e) => setManual({ ...manual, author_name: e.target.value })} /></div>
              <div className="field"><label>垂类</label><select className="select" value={manual.category} onChange={(e) => setManual({ ...manual, category: e.target.value })}>{CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}</select></div>
              <div className="field"><label>关联图书</label><input className="input" value={manual.book_mentioned} onChange={(e) => setManual({ ...manual, book_mentioned: e.target.value })} /></div>
              <div className="field"><label>转发数</label><input className="input" type="number" value={manual.shares} onChange={(e) => setManual({ ...manual, shares: Number(e.target.value) })} /></div>
              <div className="field"><label>收藏数</label><input className="input" type="number" value={manual.favorites} onChange={(e) => setManual({ ...manual, favorites: Number(e.target.value) })} /></div>
            </div>
            <div className="field"><label>完整逐字稿 *</label><textarea className="textarea" style={{ minHeight: 130 }} value={manual.transcript} onChange={(e) => setManual({ ...manual, transcript: e.target.value })} /></div>
            <div className="row-between">
              <span className="muted">入库后默认保持「待人工拆解」，避免浪费 LLM Token</span>
              <button className="btn btn-primary" onClick={handleManualAdd}>录入素材池</button>
            </div>
          </div>
        </div>
      )}

      {/* Create / Edit Rule Modal */}
      {showRuleModal && (
        <div className="modal-backdrop" onClick={() => setShowRuleModal(false)}>
          <div className="modal-card stack-md" onClick={(e) => e.stopPropagation()}>
            <div className="row-between">
              <h2>{ruleForm.id ? "编辑筛选规则" : "新建双轨筛选规则"}</h2>
              <button className="btn btn-sm" onClick={() => setShowRuleModal(false)}>取消</button>
            </div>
            <div className="grid-2">
              <div className="field">
                <label>规则名称 *</label>
                <input className="input" value={ruleForm.name} onChange={(e) => setRuleForm({ ...ruleForm, name: e.target.value })} placeholder="如：冬藏养生＜3万粉高转发黑马" />
              </div>
              <div className="field">
                <label>筛选轨道</label>
                <select className="select" value={ruleForm.rule_mode} onChange={(e) => setRuleForm({ ...ruleForm, rule_mode: e.target.value })}>
                  <option value="low_follower_gem">低粉黑马轨道</option>
                  <option value="top_seller_tracker">头部爆单轨道</option>
                  <option value="custom">自定义关键词</option>
                </select>
              </div>
            </div>
            <div className="field">
              <label>限定垂类（不勾选代表全垂类）</label>
              <div className="row-wrap">
                {CATEGORIES.map((c) => (
                  <label key={c} style={{ display: "flex", gap: 5, fontSize: 12.5, cursor: "pointer" }}>
                    <input type="checkbox" checked={ruleForm.categories.includes(c)} onChange={() => toggleRuleCat(c)} />
                    {c}
                  </label>
                ))}
              </div>
            </div>
            <div className="grid-4">
              <div className="field"><label>最小粉丝</label><input className="input" type="number" value={ruleForm.min_followers} onChange={(e) => setRuleForm({ ...ruleForm, min_followers: Number(e.target.value) })} /></div>
              <div className="field"><label>最大粉丝</label><input className="input" type="number" value={ruleForm.max_followers} onChange={(e) => setRuleForm({ ...ruleForm, max_followers: Number(e.target.value) })} /></div>
              <div className="field"><label>最低转发</label><input className="input" type="number" value={ruleForm.min_shares} onChange={(e) => setRuleForm({ ...ruleForm, min_shares: Number(e.target.value) })} /></div>
              <div className="field"><label>最低收藏</label><input className="input" type="number" value={ruleForm.min_favorites} onChange={(e) => setRuleForm({ ...ruleForm, min_favorites: Number(e.target.value) })} /></div>
              <div className="field"><label>最低点赞</label><input className="input" type="number" value={ruleForm.min_likes} onChange={(e) => setRuleForm({ ...ruleForm, min_likes: Number(e.target.value) })} /></div>
              <div className="field"><label>最低GMV</label><input className="input" type="number" value={ruleForm.min_gmv_30d} onChange={(e) => setRuleForm({ ...ruleForm, min_gmv_30d: Number(e.target.value) })} /></div>
              <div className="field"><label>最低爆款指数</label><input className="input" type="number" value={ruleForm.min_virality_score} onChange={(e) => setRuleForm({ ...ruleForm, min_virality_score: Number(e.target.value) })} /></div>
              <div className="field"><label>关键词(空格分隔)</label><input className="input" value={ruleForm.keywords_text} onChange={(e) => setRuleForm({ ...ruleForm, keywords_text: e.target.value })} placeholder="黄帝内经 睡眠" /></div>
            </div>
            <label style={{ display: "flex", gap: 6, fontSize: 12.5 }}>
              <input type="checkbox" checked={ruleForm.has_product_cart} onChange={(e) => setRuleForm({ ...ruleForm, has_product_cart: e.target.checked })} />
              仅保留已挂小黄车带货视频
            </label>
            <div className="row-between">
              <span className="muted">保存后可直接点「筛本地导入池」过滤真实数据</span>
              <button className="btn btn-primary" onClick={handleSaveRule}>保存规则</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
