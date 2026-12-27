import { useEffect, useState } from "react";
import { BookOpen, FileText, Layers, Plus, Sparkles, Upload } from "lucide-react";
import { api } from "../api";
import type { Book, PageKey } from "../types";
import { CATEGORIES } from "../types";

interface Props {
  ownerTag: string;
  onNavigate: (page: PageKey, params?: Record<string, any>) => void;
  notify: (msg: string) => void;
}

const EMPTY_BOOK = {
  title: "",
  author: "",
  category: "中医养生",
  price: 39.8,
  commission_rate: 0.4,
  target_audience: "45-70岁注重健康与家庭修养的中老年群体",
  selling_points_text: "大字护眼排版\n白话精解不费眼\n实用图文对照",
  pain_points_text: "",
  golden_quotes_text: "",
  toc_outline: "",
  notes: "",
};

export default function BooksPage({ ownerTag, onNavigate, notify }: Props) {
  const [books, setBooks] = useState<Book[]>([]);
  const [catFilter, setCatFilter] = useState("");
  const [selected, setSelected] = useState<Book | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState(EMPTY_BOOK);
  const [excerptChapter, setExcerptChapter] = useState("第一章 精选");
  const [excerptRaw, setExcerptRaw] = useState("");
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const q = catFilter ? `?category=${encodeURIComponent(catFilter)}` : "";
    const rows = await api.get<Book[]>(`/books${q}`);
    setBooks(rows);
    if (selected) {
      const updated = rows.find((b) => b.id === selected.id);
      setSelected(updated || null);
    }
  };

  useEffect(() => {
    load().catch((e) => notify(`加载图书库失败：${e.message}`));
  }, [catFilter]);

  const handleCreate = async () => {
    if (!form.title.trim()) return notify("请填写书名");
    setBusy(true);
    try {
      const created = await api.post<Book>("/books", {
        title: form.title.trim(),
        author: form.author.trim(),
        category: form.category,
        price: Number(form.price),
        commission_rate: Number(form.commission_rate),
        target_audience: form.target_audience,
        selling_points: form.selling_points_text.split("\n").map((s) => s.trim()).filter(Boolean),
        pain_points: form.pain_points_text.split("\n").map((s) => s.trim()).filter(Boolean),
        golden_quotes: form.golden_quotes_text.split("\n").map((s) => s.trim()).filter(Boolean),
        toc_outline: form.toc_outline,
        owner_tag: ownerTag,
        notes: form.notes,
      });
      notify(`已新增图书《${created.title}》`);
      setShowCreate(false);
      setForm(EMPTY_BOOK);
      await load();
      setSelected(created);
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleParseExcerpts = async () => {
    if (!selected || !excerptRaw.trim()) return notify("请先粘贴原书书摘段落");
    setBusy(true);
    try {
      const res = await api.post<{ added: number; book: Book }>(`/books/${selected.id}/excerpts/parse`, {
        chapter: excerptChapter,
        raw_text: excerptRaw,
      });
      setSelected(res.book);
      setExcerptRaw("");
      notify(`已自动切块存入 ${res.added} 条真实书摘（二创时强制引用防幻觉）`);
      load();
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleUploadTxt = async (file: File) => {
    if (!selected) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api.post<{ added: number; book: Book }>(
        `/books/${selected.id}/excerpts/upload?chapter=${encodeURIComponent(excerptChapter || file.name)}`,
        fd
      );
      setSelected(res.book);
      notify(`已从 ${file.name} 导入 ${res.added} 条原书书摘片段`);
      load();
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleUploadCover = async (file: File) => {
    if (!selected) return;
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api.post<{ cover_url: string; book: Book }>(`/books/${selected.id}/upload-cover`, fd);
      setSelected(res.book);
      notify("真实书封已上传，剪辑室 3D 精装书展示卡将自动采用此封面");
      load();
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleFission = async (bookId: number) => {
    setBusy(true);
    try {
      const res = await api.post<{ created_count: number; projects: any[] }>("/rewrite/batch-fission", {
        book_id: bookId,
        owner_tag: ownerTag,
      });
      notify(`一书多裂变完成！已生成 ${res.created_count} 个不同切入视角的二创工程`);
      onNavigate("rewrite", { projectId: res.projects[0]?.id });
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack-md">
      <div className="row-between">
        <div className="row-wrap">
          <button
            className={`btn btn-sm ${catFilter === "" ? "btn-primary" : ""}`}
            onClick={() => setCatFilter("")}
          >
            全部垂类 ({books.length})
          </button>
          {CATEGORIES.map((c) => (
            <button
              key={c}
              className={`btn btn-sm ${catFilter === c ? "btn-primary" : ""}`}
              onClick={() => setCatFilter(c)}
            >
              {c}
            </button>
          ))}
        </div>
        <button id="btn-new-book" className="btn btn-primary" onClick={() => setShowCreate(true)}>
          <Plus size={15} /> 新增图书档案
        </button>
      </div>

      <div className="grid-books">
        {books.map((b) => (
          <div key={b.id} className="panel stack-sm" style={{ cursor: "pointer" }} onClick={() => setSelected(b)}>
            <div className="row-between" style={{ alignItems: "flex-start" }}>
              <div style={{ display: "flex", gap: 12, minWidth: 0 }}>
                <div
                  style={{
                    width: 54,
                    height: 76,
                    borderRadius: 6,
                    overflow: "hidden",
                    background: "linear-gradient(155deg, #EAE1CE 0%, #D4C3A5 100%)",
                    border: "1px solid var(--border-medium)",
                    flexShrink: 0,
                    display: "grid",
                    placeItems: "center",
                    fontSize: 10,
                    padding: 4,
                    textAlign: "center",
                    fontFamily: "var(--font-serif)",
                    color: "#33261C",
                  }}
                >
                  {b.cover_url ? (
                    <img src={b.cover_url} alt={b.title} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
                  ) : (
                    b.title.slice(0, 8)
                  )}
                </div>
                <div style={{ minWidth: 0 }}>
                  <div style={{ fontFamily: "var(--font-serif)", fontWeight: 700, fontSize: 16 }}>{b.title}</div>
                  <div className="muted" style={{ fontSize: 12 }}>{b.author || "经典整理本"}</div>
                  <div className="row-wrap" style={{ marginTop: 6 }}>
                    <span className="tag tag-vermilion">{b.category}</span>
                    <span className="tag tag-pine">书摘 {b.source_excerpts.length} 条</span>
                  </div>
                </div>
              </div>
              <div style={{ textAlign: "right", flexShrink: 0 }}>
                <div className="tabular" style={{ fontWeight: 700 }}>¥{b.price.toFixed(1)}</div>
                <div className="muted tabular" style={{ fontSize: 11.5 }}>佣 {(b.commission_rate * 100).toFixed(0)}% (¥{b.est_commission})</div>
              </div>
            </div>

            <div className="muted" style={{ fontSize: 12 }}>
              核心卖点：{b.selling_points.slice(0, 3).join(" · ") || "待补充"}
            </div>

            <div className="row-between" style={{ paddingTop: 6, borderTop: "1px solid var(--border-light)" }} onClick={(e) => e.stopPropagation()}>
              <button className="btn btn-sm" onClick={() => setSelected(b)}>
                <FileText size={13} /> 书摘投喂
              </button>
              <div className="row-wrap">
                <button className="btn btn-sm" disabled={busy} onClick={() => handleFission(b.id)}>
                  <Sparkles size={13} /> 一书3裂变
                </button>
                <button className="btn btn-primary btn-sm" onClick={() => onNavigate("rewrite", { bookId: b.id })}>
                  <Layers size={13} /> 二创
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Book knowledge base & real cover drawer modal */}
      {selected && (
        <div className="modal-backdrop" onClick={() => setSelected(null)}>
          <div className="modal-card stack-md" onClick={(e) => e.stopPropagation()}>
            <div className="row-between">
              <div>
                <h2 style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <BookOpen size={18} color="var(--accent-vermilion)" />《{selected.title}》原书知识库
                </h2>
                <div className="muted">二创强制引用此处的真实目录与书摘片段，杜绝 AI 编造假典故/假原文</div>
              </div>
              <button className="btn btn-sm" onClick={() => setSelected(null)}>关闭</button>
            </div>

            <div className="grid-2">
              <div className="panel-subtle stack-sm">
                <div className="row-between">
                  <strong>真实书封（用于 3D 挂车展示卡）</strong>
                  <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                    <Upload size={13} /> 上传书封
                    <input type="file" accept="image/*" hidden onChange={(e) => e.target.files?.[0] && handleUploadCover(e.target.files[0])} />
                  </label>
                </div>
                <div className="muted" style={{ fontSize: 12 }}>
                  {selected.cover_url ? `已上传：${selected.cover_url}` : "未上传时剪辑室会自动绘制典雅线装古籍封面。"}
                </div>
                <div style={{ marginTop: 6 }}>
                  <strong style={{ fontSize: 12.5 }}>原书目录大纲</strong>
                  <pre style={{ margin: "6px 0 0", whiteSpace: "pre-wrap", fontFamily: "inherit", fontSize: 12.5, color: "var(--ink-secondary)" }}>
                    {selected.toc_outline || "尚未填写目录大纲"}
                  </pre>
                </div>
              </div>

              <div className="panel-subtle stack-sm">
                <strong>新增原书书摘（防幻觉投喂）</strong>
                <div className="field">
                  <label>章节名</label>
                  <input className="input" value={excerptChapter} onChange={(e) => setExcerptChapter(e.target.value)} />
                </div>
                <div className="field">
                  <label>粘贴原书真实段落（空行自动切块）</label>
                  <textarea className="textarea" value={excerptRaw} onChange={(e) => setExcerptRaw(e.target.value)} placeholder="粘贴原书真实书摘、典故或核心段落…" />
                </div>
                <div className="row-between">
                  <label className="btn btn-sm" style={{ cursor: "pointer" }}>
                    <Upload size={13} /> 导入 TXT/MD
                    <input type="file" accept=".txt,.md" hidden onChange={(e) => e.target.files?.[0] && handleUploadTxt(e.target.files[0])} />
                  </label>
                  <button className="btn btn-primary btn-sm" disabled={busy} onClick={handleParseExcerpts}>切块入库</button>
                </div>
              </div>
            </div>

            <div className="stack-sm">
              <h3>已存真实书摘片段 ({selected.source_excerpts.length})</h3>
              {selected.source_excerpts.map((ex) => (
                <div key={ex.id} className="panel" style={{ padding: "10px 14px" }}>
                  <div className="row-between" style={{ marginBottom: 4 }}>
                    <span className="tag tag-indigo">{ex.chapter}</span>
                    <span className="muted" style={{ fontSize: 11.5 }}>{ex.id}</span>
                  </div>
                  <div style={{ fontWeight: 600, marginBottom: 3 }}>{ex.title}</div>
                  <div style={{ fontSize: 13, color: "var(--ink-secondary)" }}>{ex.content}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Create Book Modal */}
      {showCreate && (
        <div className="modal-backdrop" onClick={() => setShowCreate(false)}>
          <div className="modal-card stack-md" onClick={(e) => e.stopPropagation()}>
            <div className="row-between">
              <h2>新增精选联盟图书档案</h2>
              <button className="btn btn-sm" onClick={() => setShowCreate(false)}>取消</button>
            </div>
            <div className="grid-2">
              <div className="field">
                <label>书名 *</label>
                <input className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="如：菜根谭白话精解" />
              </div>
              <div className="field">
                <label>作者 / 编著</label>
                <input className="input" value={form.author} onChange={(e) => setForm({ ...form, author: e.target.value })} />
              </div>
              <div className="field">
                <label>垂类</label>
                <select className="select" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                  {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="grid-2" style={{ gap: 8 }}>
                <div className="field">
                  <label>价格 (元)</label>
                  <input className="input" type="number" step="0.1" value={form.price} onChange={(e) => setForm({ ...form, price: Number(e.target.value) })} />
                </div>
                <div className="field">
                  <label>佣金率 (0.4=40%)</label>
                  <input className="input" type="number" step="0.01" value={form.commission_rate} onChange={(e) => setForm({ ...form, commission_rate: Number(e.target.value) })} />
                </div>
              </div>
            </div>
            <div className="grid-2">
              <div className="field">
                <label>核心卖点（每行一条）</label>
                <textarea className="textarea" value={form.selling_points_text} onChange={(e) => setForm({ ...form, selling_points_text: e.target.value })} />
              </div>
              <div className="field">
                <label>目标受众痛点（每行一条）</label>
                <textarea className="textarea" value={form.pain_points_text} onChange={(e) => setForm({ ...form, pain_points_text: e.target.value })} />
              </div>
            </div>
            <div className="field">
              <label>目录大纲</label>
              <textarea className="textarea" value={form.toc_outline} onChange={(e) => setForm({ ...form, toc_outline: e.target.value })} placeholder="第一章 ……" />
            </div>
            <div className="row-between">
              <span className="muted">保存后可在图书详情页上传真实书封与 TXT 书摘</span>
              <button className="btn btn-primary" disabled={busy} onClick={handleCreate}>保存图书</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
