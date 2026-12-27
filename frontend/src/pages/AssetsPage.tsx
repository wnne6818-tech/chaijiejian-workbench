import { useEffect, useState } from "react";
import { Copy, Music, Plus, ShieldCheck, Trash2, Upload } from "lucide-react";
import { api } from "../api";
import type { BgmTrack, PhraseBrick } from "../types";
import { CATEGORIES } from "../types";

interface Props {
  ownerTag: string;
  notify: (msg: string) => void;
}

const BRICK_LABELS: Record<string, string> = {
  hook: "黄金钩子",
  transition: "承接过渡",
  proof: "卖点背书",
  cta: "小黄车CTA",
  disclaimer: "合规免责",
};

export default function AssetsPage({ ownerTag, notify }: Props) {
  const [tab, setTab] = useState<"bricks" | "bgm" | "covers">("bricks");
  const [bricks, setBricks] = useState<PhraseBrick[]>([]);
  const [bgm, setBgm] = useState<BgmTrack[]>([]);
  const [coversData, setCoversData] = useState<{ covers: any[]; disclaimers: any[] }>({ covers: [], disclaimers: [] });
  const [typeFilter, setTypeFilter] = useState("");
  const [newBrick, setNewBrick] = useState({ brick_type: "hook", category: "中医养生", title: "", content: "" });

  const loadAll = async () => {
    const q = typeFilter ? `?brick_type=${typeFilter}` : "";
    const [brs, tracks, cov] = await Promise.all([
      api.get<PhraseBrick[]>(`/assets/bricks${q}`),
      api.get<BgmTrack[]>("/assets/bgm"),
      api.get<any>("/assets/covers"),
    ]);
    setBricks(brs);
    setBgm(tracks);
    setCoversData(cov);
  };

  useEffect(() => {
    loadAll().catch((e) => notify(e.message));
  }, [typeFilter]);

  const handleCreateBrick = async () => {
    if (!newBrick.title.trim() || !newBrick.content.trim()) return notify("请填写组件标题与话术内容");
    try {
      await api.post("/assets/bricks", { ...newBrick, owner_tag: ownerTag });
      setNewBrick({ brick_type: "hook", category: "中医养生", title: "", content: "" });
      notify("话术乐高组件已入库");
      loadAll();
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleDeleteBrick = async (id: number) => {
    await api.del(`/assets/bricks/${id}`);
    notify("已删除组件");
    loadAll();
  };

  const handleUploadBgm = async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api.post<{ tracks: BgmTrack[] }>("/assets/bgm/upload", fd);
      setBgm(res.tracks);
      notify(`配乐 ${file.name} 上传成功，已在剪辑室可选！`);
    } catch (e: any) {
      notify(e.message);
    }
  };

  return (
    <div className="stack-md">
      <div className="tabs">
        <button className={`tab-btn ${tab === "bricks" ? "active" : ""}`} onClick={() => setTab("bricks")}>话术乐高组件库 ({bricks.length})</button>
        <button className={`tab-btn ${tab === "bgm" ? "active" : ""}`} onClick={() => setTab("bgm")}>国风 BGM 音乐库 ({bgm.length})</button>
        <button className={`tab-btn ${tab === "covers" ? "active" : ""}`} onClick={() => setTab("covers")}>书封与免责贴片库</button>
      </div>

      {tab === "bricks" && (
        <div className="stack-md">
          <div className="panel stack-sm">
            <h3>新增话术乐高组件</h3>
            <div className="grid-3">
              <select className="select" value={newBrick.brick_type} onChange={(e) => setNewBrick({ ...newBrick, brick_type: e.target.value })}>
                {Object.entries(BRICK_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
              <select className="select" value={newBrick.category} onChange={(e) => setNewBrick({ ...newBrick, category: e.target.value })}>
                {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
              <input className="input" placeholder="组件短标题（如：晚间睡前切入）" value={newBrick.title} onChange={(e) => setNewBrick({ ...newBrick, title: e.target.value })} />
            </div>
            <div className="row-between" style={{ gap: 10 }}>
              <input className="input" placeholder="可直接复用的高转化合规话术…" value={newBrick.content} onChange={(e) => setNewBrick({ ...newBrick, content: e.target.value })} />
              <button className="btn btn-primary" onClick={handleCreateBrick}><Plus size={14} /> 入库</button>
            </div>
          </div>

          <div className="row-wrap">
            <button className={`btn btn-sm ${typeFilter === "" ? "btn-primary" : ""}`} onClick={() => setTypeFilter("")}>全部</button>
            {Object.entries(BRICK_LABELS).map(([k, v]) => (
              <button key={k} className={`btn btn-sm ${typeFilter === k ? "btn-primary" : ""}`} onClick={() => setTypeFilter(k)}>{v}</button>
            ))}
          </div>

          <div className="grid-2">
            {bricks.map((b) => (
              <div key={b.id} className="panel stack-sm">
                <div className="row-between">
                  <div className="row-wrap">
                    <span className="tag tag-vermilion">{BRICK_LABELS[b.brick_type] || b.brick_type}</span>
                    <span className="tag">{b.category}</span>
                    {b.is_compliant ? (
                      <span className="tag tag-pine"><ShieldCheck size={11} /> 合规</span>
                    ) : (
                      <span className="tag tag-danger">需复核</span>
                    )}
                  </div>
                  <div className="row-wrap">
                    <button className="btn btn-ghost btn-sm" onClick={() => { navigator.clipboard.writeText(b.content); notify("已复制话术"); }}>
                      <Copy size={13} />
                    </button>
                    <button className="btn btn-ghost btn-sm" onClick={() => handleDeleteBrick(b.id)}>
                      <Trash2 size={13} />
                    </button>
                  </div>
                </div>
                <strong>{b.title}</strong>
                <div style={{ fontSize: 13, color: "var(--ink-secondary)", lineHeight: 1.6 }}>{b.content}</div>
                <div className="muted" style={{ fontSize: 11.5 }}>已复用 {b.usage_count} 次 · 评分 {b.score}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "bgm" && (
        <div className="stack-md">
          <div className="panel row-between">
            <div>
              <h3>内置东方无版权配乐 + 自定义上传</h3>
              <div className="muted">剪辑室合成 MP4 时会自动循环并压低至人声避让音量。</div>
            </div>
            <label className="btn btn-primary btn-sm" style={{ cursor: "pointer" }}>
              <Upload size={14} /> 上传自定义 BGM
              <input type="file" accept=".mp3,.wav,.m4a" hidden onChange={(e) => e.target.files?.[0] && handleUploadBgm(e.target.files[0])} />
            </label>
          </div>
          <div className="grid-3">
            {bgm.map((t) => (
              <div key={t.filename} className="panel stack-sm">
                <div className="row-between">
                  <strong><Music size={14} style={{ verticalAlign: -2 }} /> {t.label}</strong>
                  <span className="tag">{t.is_builtin ? "内置五声" : "自定义"}</span>
                </div>
                <div className="muted" style={{ fontSize: 12 }}>{t.mood}</div>
                <audio controls src={t.url} style={{ width: "100%", height: 32 }} />
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "covers" && (
        <div className="grid-2">
          <div className="panel stack-sm">
            <h3>图书真实封面归档</h3>
            {coversData.covers.map((c) => (
              <div key={c.book_id} className="panel-subtle row-between">
                <span><strong>《{c.title}》</strong> <span className="tag">{c.category}</span></span>
                <span className={`tag ${c.cover_url ? "tag-pine" : "tag-amber"}`}>{c.cover_url ? "已传实拍书封" : "内置线装模版"}</span>
              </div>
            ))}
          </div>
          <div className="panel stack-sm">
            <h3>合规免责声明贴片库</h3>
            {coversData.disclaimers.map((d, i) => (
              <div key={i} className="panel-subtle stack-sm">
                <div className="row-between">
                  <strong>{d.label}</strong>
                  <button className="btn btn-sm" onClick={() => { navigator.clipboard.writeText(d.text); notify("已复制免责文案"); }}>复制</button>
                </div>
                <div className="muted">{d.text}</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
