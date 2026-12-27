import { useEffect, useState } from "react";
import { CheckCircle2, ClipboardPaste, Film, Sparkles, Upload } from "lucide-react";
import { api } from "../api";
import type { BenchmarkVideo } from "../types";
import { CATEGORIES } from "../types";

export default function MobileCapturePage() {
  const [tab, setTab] = useState<"video" | "text">("video");
  const [recent, setRecent] = useState<BenchmarkVideo[]>([]);
  const [statusMsg, setStatusMsg] = useState("");
  const [isErr, setIsErr] = useState(false);
  const [busy, setBusy] = useState(false);

  // Video upload state
  const [vidTitle, setVidTitle] = useState("");
  const [vidBook, setVidBook] = useState("");
  const [vidCat, setVidCat] = useState("中医养生");

  // Smart paste state
  const [rawPaste, setRawPaste] = useState("");
  const [form, setForm] = useState({
    title: "",
    author_name: "",
    category: "中医养生",
    book_mentioned: "",
    video_url: "",
    likes: 0,
    shares: 0,
    favorites: 0,
    est_sales: 0,
    transcript: "",
  });

  const loadRecent = async () => {
    try {
      const list = await api.get<BenchmarkVideo[]>("/collector/videos?sort_by=latest");
      setRecent(list.slice(0, 5));
    } catch {
      // ignore offline preview
    }
  };

  useEffect(() => {
    loadRecent();
  }, []);

  const flash = (msg: string, err = false) => {
    setStatusMsg(msg);
    setIsErr(err);
  };

  const handleVideoFile = async (file: File) => {
    setBusy(true);
    flash("正在上传到电脑工作台并抽音转写…");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("title", vidTitle.trim() || file.name.replace(/\.[^.]+$/, ""));
    fd.append("author_name", "手机视频号快采");
    fd.append("category", vidCat);
    fd.append("book_mentioned", vidBook.trim());
    try {
      const res = await api.post<any>("/collector/upload-media", fd);
      flash(`入库成功！${res.asr_note || "已保存视频与封面"}`);
      setVidTitle("");
      setVidBook("");
      loadRecent();
    } catch (e: any) {
      flash(`上传失败：${e.message}`, true);
    } finally {
      setBusy(false);
    }
  };

  const handleSmartParse = async () => {
    if (!rawPaste.trim()) return flash("请先粘贴从微信复制的文本或链接", true);
    setBusy(true);
    try {
      const res = await api.post<any>("/collector/smart-parse", { raw_text: rawPaste });
      setForm({
        title: res.title || "",
        author_name: res.author_name || "",
        category: res.category || "中医养生",
        book_mentioned: res.book_mentioned || "",
        video_url: res.video_url || "",
        likes: Number(res.likes || 0),
        shares: Number(res.shares || 0),
        favorites: Number(res.favorites || 0),
        est_sales: Number(res.est_sales || 0),
        transcript: res.transcript || "",
      });
      flash("已自动识别标题、书名与数据，请确认后点击「一键入库」");
    } catch (e: any) {
      flash(`识别失败：${e.message}`, true);
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitText = async () => {
    if (!form.title.trim() && !form.transcript.trim()) {
      return flash("请至少填写标题或文案内容", true);
    }
    setBusy(true);
    try {
      const res = await api.post<any>("/collector/ingest/webhook", {
        ...form,
        title: form.title.trim() || form.transcript.slice(0, 28),
        source: "mobile_capture",
        has_cart: true,
      });
      flash(`已入库电脑工作台（新增 ${res.saved || 0} 条），回电脑点「拆解」即可！`);
      setRawPaste("");
      setForm({
        title: "",
        author_name: "",
        category: "中医养生",
        book_mentioned: "",
        video_url: "",
        likes: 0,
        shares: 0,
        favorites: 0,
        est_sales: 0,
        transcript: "",
      });
      loadRecent();
    } catch (e: any) {
      flash(`入库失败：${e.message}`, true);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        background: "var(--bg-canvas)",
        padding: "16px 14px 36px",
        maxWidth: 520,
        margin: "0 auto",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 14 }}>
        <div className="brand-seal" style={{ width: 38, height: 38, fontSize: 18 }}>拆</div>
        <div>
          <h1 style={{ fontSize: 20 }}>手机快采 · 拆解剪</h1>
          <div className="muted" style={{ fontSize: 12 }}>刷视频号发现爆款，一键同步到电脑工作台</div>
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 8, marginBottom: 14 }}>
        <button
          id="mob-tab-video"
          className={`btn ${tab === "video" ? "btn-primary" : ""}`}
          style={{ padding: "12px 8px", fontSize: 14 }}
          onClick={() => setTab("video")}
        >
          <Film size={16} /> 发视频自动转文字
        </button>
        <button
          id="mob-tab-text"
          className={`btn ${tab === "text" ? "btn-primary" : ""}`}
          style={{ padding: "12px 8px", fontSize: 14 }}
          onClick={() => setTab("text")}
        >
          <ClipboardPaste size={16} /> 粘文案/链接快采
        </button>
      </div>

      {statusMsg && (
        <div
          className={isErr ? "redline-box" : "safe-box"}
          style={{ marginBottom: 14, display: "flex", alignItems: "flex-start", gap: 6 }}
        >
          {!isErr && <CheckCircle2 size={16} style={{ flexShrink: 0, marginTop: 2 }} />}
          <span>{statusMsg}</span>
        </div>
      )}

      {tab === "video" && (
        <div className="panel stack-md" style={{ padding: 16 }}>
          <div className="muted" style={{ fontSize: 13 }}>
            在手机视频号保存爆款视频/录屏到相册，直接从下方上传。电脑端会自动 FFmpeg 抽音抽封面并转文字（建议在设置页配好「硅基流动 SenseVoiceSmall」）。
          </div>
          <div className="field">
            <label>视频备注标题（可选）</label>
            <input className="input" style={{ padding: 10, fontSize: 14 }} placeholder="例如：冬藏睡眠黄帝内经" value={vidTitle} onChange={(e) => setVidTitle(e.target.value)} />
          </div>
          <div className="grid-2" style={{ gap: 10 }}>
            <div className="field">
              <label>垂类</label>
              <select className="select" style={{ padding: 10, fontSize: 14 }} value={vidCat} onChange={(e) => setVidCat(e.target.value)}>
                {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div className="field">
              <label>关联书名（可选）</label>
              <input className="input" style={{ padding: 10, fontSize: 14 }} placeholder="如：道德经" value={vidBook} onChange={(e) => setVidBook(e.target.value)} />
            </div>
          </div>
          <label
            className="btn btn-primary"
            style={{
              padding: "16px 12px",
              fontSize: 15,
              borderRadius: 12,
              cursor: busy ? "not-allowed" : "pointer",
              opacity: busy ? 0.6 : 1,
            }}
          >
            <Upload size={18} /> {busy ? "正在上传处理…" : "从手机相册选择视频 / 音频上传"}
            <input
              type="file"
              accept="video/*,audio/*"
              hidden
              disabled={busy}
              onChange={(e) => e.target.files?.[0] && handleVideoFile(e.target.files[0])}
            />
          </label>
        </div>
      )}

      {tab === "text" && (
        <div className="panel stack-sm" style={{ padding: 16 }}>
          <div className="field">
            <label>粘贴混合文本 / 微信转发内容 / 语音转文字</label>
            <textarea
              className="textarea"
              style={{ minHeight: 110, fontSize: 14 }}
              placeholder="直接粘贴整段内容（可含《书名》、点赞:5200、转发:3800、链接等）…"
              value={rawPaste}
              onChange={(e) => setRawPaste(e.target.value)}
            />
          </div>
          <button id="mob-smart-parse" className="btn btn-pine" style={{ padding: 11, fontSize: 14 }} disabled={busy} onClick={handleSmartParse}>
            <Sparkles size={15} /> 智能识别标题 / 书名 / 赞转藏
          </button>

          <div className="field" style={{ marginTop: 6 }}>
            <label>视频标题</label>
            <input className="input" style={{ padding: 10, fontSize: 14 }} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div className="grid-2" style={{ gap: 8 }}>
            <div className="field">
              <label>垂类</label>
              <select className="select" style={{ padding: 10 }} value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div className="field">
              <label>书名</label>
              <input className="input" style={{ padding: 10 }} value={form.book_mentioned} onChange={(e) => setForm({ ...form, book_mentioned: e.target.value })} />
            </div>
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 8 }}>
            <div className="field"><label>转发</label><input className="input" type="number" value={form.shares} onChange={(e) => setForm({ ...form, shares: Number(e.target.value) })} /></div>
            <div className="field"><label>收藏</label><input className="input" type="number" value={form.favorites} onChange={(e) => setForm({ ...form, favorites: Number(e.target.value) })} /></div>
            <div className="field"><label>点赞</label><input className="input" type="number" value={form.likes} onChange={(e) => setForm({ ...form, likes: Number(e.target.value) })} /></div>
          </div>
          <div className="field">
            <label>口播文案 / 备注</label>
            <textarea className="textarea" style={{ minHeight: 84, fontSize: 14 }} value={form.transcript} onChange={(e) => setForm({ ...form, transcript: e.target.value })} />
          </div>
          <button id="mob-submit-text" className="btn btn-primary" style={{ padding: 13, fontSize: 15 }} disabled={busy} onClick={handleSubmitText}>
            一键推送入库（回电脑拆解）
          </button>
        </div>
      )}

      <div className="panel stack-sm" style={{ marginTop: 14, padding: 14 }}>
        <strong style={{ fontSize: 13.5 }}>电脑素材池最新 5 条</strong>
        {recent.length === 0 ? (
          <div className="muted" style={{ fontSize: 12 }}>暂无数据</div>
        ) : (
          recent.map((v) => (
            <div key={v.id} className="panel-subtle" style={{ padding: "8px 10px" }}>
              <div style={{ fontSize: 13, fontWeight: 500 }}>{v.title}</div>
              <div className="muted" style={{ fontSize: 11.5, marginTop: 2 }}>
                {v.category} · 来源:{v.transcript_source} · {v.status === "new" ? "待拆解" : "已处理"}
              </div>
            </div>
          ))
        )}
      </div>

      <div style={{ textAlign: "center", marginTop: 18 }}>
        <a href="/" style={{ fontSize: 12.5, color: "var(--ink-muted)" }}>切换桌面完整工作台 →</a>
      </div>
    </div>
  );
}
