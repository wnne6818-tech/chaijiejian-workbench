import { useEffect, useState } from "react";
import { Plus, Trash2, Upload } from "lucide-react";
import { api, fmtNum } from "../api";
import type { Book, PublishRecord } from "../types";

interface Props {
  ownerTag: string;
  notify: (msg: string) => void;
}

export default function AnalyticsPage({ ownerTag, notify }: Props) {
  const [records, setRecords] = useState<PublishRecord[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [books, setBooks] = useState<Book[]>([]);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    book_id: 0,
    account_name: "主理人国学书房",
    hook_type: "身份点名",
    visual_style: "seasonal_herbs",
    published_at: new Date().toISOString().slice(0, 10),
    views: 18000,
    completion_rate: 28.5,
    likes: 620,
    shares: 480,
    favorites: 390,
    product_clicks: 310,
    orders: 38,
    gmv: 1512.4,
    notes: "",
  });

  const load = async () => {
    const [recs, sum, bs] = await Promise.all([
      api.get<PublishRecord[]>("/analytics/records"),
      api.get<any>("/analytics/summary"),
      api.get<Book[]>("/books"),
    ]);
    setRecords(recs);
    setSummary(sum);
    setBooks(bs);
    if (!form.book_id && bs[0]) setForm((f) => ({ ...f, book_id: bs[0].id }));
  };

  useEffect(() => {
    load().catch((e) => notify(e.message));
  }, []);

  const handleAdd = async () => {
    try {
      await api.post("/analytics/records", { ...form, owner_tag: ownerTag });
      setShowAdd(false);
      notify("复盘数据已录入，ROI 榜已刷新");
      load();
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleImportCsv = async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await api.post<{ added: number }>("/analytics/import-csv", fd);
      notify(`已导入 ${res.added} 条视频号发布复盘记录`);
      load();
    } catch (e: any) {
      notify(e.message);
    }
  };

  const handleDelete = async (id: number) => {
    await api.del(`/analytics/records/${id}`);
    load();
  };

  const renderBars = (title: string, items: any[], cls: string) => {
    const maxGmv = Math.max(1, ...items.map((x) => x.gmv || 0));
    return (
      <div className="panel stack-sm">
        <h3>{title}</h3>
        {items.map((it) => (
          <div key={it.key}>
            <div className="row-between" style={{ marginBottom: 4, fontSize: 12.5 }}>
              <span><strong>{it.key}</strong> <span className="muted">({it.count}条 · 转发{it.share_rate}% · 千播产值¥{it.epv})</span></span>
              <span className="tabular" style={{ fontWeight: 600 }}>¥{fmtNum(it.gmv)}</span>
            </div>
            <div className="bar-track">
              <div className={`bar-fill ${cls}`} style={{ width: `${Math.max(6, (it.gmv / maxGmv) * 100)}%` }} />
            </div>
          </div>
        ))}
      </div>
    );
  };

  return (
    <div className="stack-md">
      <div className="row-between">
        <div className="row-wrap">
          <span className="tag tag-vermilion tabular">总 GMV：¥{fmtNum(summary?.totals?.gmv)}</span>
          <span className="tag tag-pine tabular">预估佣金：¥{fmtNum(summary?.totals?.commission)}</span>
          <span className="tag tag-indigo tabular">总成交：{fmtNum(summary?.totals?.orders)} 单</span>
        </div>
        <div className="row-wrap">
          <label className="btn btn-sm" style={{ cursor: "pointer" }}>
            <Upload size={13} /> 导入后台 CSV
            <input type="file" accept=".csv" hidden onChange={(e) => e.target.files?.[0] && handleImportCsv(e.target.files[0])} />
          </label>
          <button className="btn btn-primary btn-sm" onClick={() => setShowAdd(true)}>
            <Plus size={14} /> 录入发布数据
          </button>
        </div>
      </div>

      {summary?.insights?.length > 0 && (
        <div className="panel-subtle stack-sm">
          <strong style={{ color: "var(--accent-vermilion)" }}>第一性原理复盘反哺建议</strong>
          {summary.insights.map((ins: string, i: number) => (
            <div key={i} style={{ fontSize: 13 }}>• {ins}</div>
          ))}
        </div>
      )}

      {summary && (
        <div className="grid-3">
          {renderBars("钩子类型 GMV 排行", summary.by_hook || [], "")}
          {renderBars("图书 GMV 贡献排行", summary.by_book || [], "pine")}
          {renderBars("东方画风 ROI 排行", summary.by_style || [], "indigo")}
        </div>
      )}

      <div className="panel table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              <th>发布日期 / 账号</th>
              <th>图书 / 钩子 / 画风</th>
              <th>播放 / 完播 / 转发率</th>
              <th>点击 / 成交</th>
              <th>GMV / 佣金</th>
              <th>备注</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {records.map((r) => (
              <tr key={r.id}>
                <td><strong>{r.published_at}</strong><div className="muted" style={{ fontSize: 11.5 }}>{r.account_name}</div></td>
                <td>
                  <div style={{ fontWeight: 500 }}>《{r.book_title}》</div>
                  <div className="row-wrap" style={{ marginTop: 3 }}>
                    <span className="tag tag-amber">{r.hook_type}</span>
                    <span className="tag">{r.visual_style_label}</span>
                  </div>
                </td>
                <td className="tabular">{fmtNum(r.views)} / {r.completion_rate}% / <strong>{r.share_rate}%</strong></td>
                <td className="tabular">{fmtNum(r.product_clicks)} / {r.orders}单 ({r.cvr}%)</td>
                <td className="tabular"><strong>¥{fmtNum(r.gmv)}</strong><div className="muted" style={{ fontSize: 11.5 }}>佣 ¥{fmtNum(r.commission_income)}</div></td>
                <td className="muted" style={{ fontSize: 12, maxWidth: 180 }}>{r.notes}</td>
                <td><button className="btn btn-ghost btn-sm" onClick={() => handleDelete(r.id)}><Trash2 size={13} /></button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {showAdd && (
        <div className="modal-backdrop" onClick={() => setShowAdd(false)}>
          <div className="modal-card stack-md" onClick={(e) => e.stopPropagation()}>
            <div className="row-between">
              <h2>录入视频号发布复盘数据</h2>
              <button className="btn btn-sm" onClick={() => setShowAdd(false)}>关闭</button>
            </div>
            <div className="grid-2">
              <div className="field">
                <label>关联图书</label>
                <select className="select" value={form.book_id} onChange={(e) => setForm({ ...form, book_id: Number(e.target.value) })}>
                  {books.map((b) => <option key={b.id} value={b.id}>《{b.title}》</option>)}
                </select>
              </div>
              <div className="field">
                <label>发布账号</label>
                <input className="input" value={form.account_name} onChange={(e) => setForm({ ...form, account_name: e.target.value })} />
              </div>
              <div className="field">
                <label>钩子类型</label>
                <select className="select" value={form.hook_type} onChange={(e) => setForm({ ...form, hook_type: e.target.value })}>
                  {["身份点名", "反常识认知", "痛点直击", "权威典籍", "故事悬念"].map((h) => <option key={h} value={h}>{h}</option>)}
                </select>
              </div>
              <div className="field">
                <label>视觉画风</label>
                <select className="select" value={form.visual_style} onChange={(e) => setForm({ ...form, visual_style: e.target.value })}>
                  <option value="seasonal_herbs">节气草本</option>
                  <option value="ink_gongbi">工笔水墨</option>
                  <option value="ancient_parchment">古籍宣纸</option>
                  <option value="epic_history">史诗山河</option>
                  <option value="zen_tearoom">雅致茶室</option>
                </select>
              </div>
              <div className="field"><label>播放量</label><input className="input" type="number" value={form.views} onChange={(e) => setForm({ ...form, views: Number(e.target.value) })} /></div>
              <div className="field"><label>完播率 (%)</label><input className="input" type="number" step="0.1" value={form.completion_rate} onChange={(e) => setForm({ ...form, completion_rate: Number(e.target.value) })} /></div>
              <div className="field"><label>转发数</label><input className="input" type="number" value={form.shares} onChange={(e) => setForm({ ...form, shares: Number(e.target.value) })} /></div>
              <div className="field"><label>收藏数</label><input className="input" type="number" value={form.favorites} onChange={(e) => setForm({ ...form, favorites: Number(e.target.value) })} /></div>
              <div className="field"><label>成交单数</label><input className="input" type="number" value={form.orders} onChange={(e) => setForm({ ...form, orders: Number(e.target.value) })} /></div>
              <div className="field"><label>GMV (元)</label><input className="input" type="number" step="0.1" value={form.gmv} onChange={(e) => setForm({ ...form, gmv: Number(e.target.value) })} /></div>
            </div>
            <div className="field"><label>复盘备注</label><input className="input" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></div>
            <div className="row-between">
              <span className="muted">佣金将自动按图书佣金率核算</span>
              <button className="btn btn-primary" onClick={handleAdd}>保存复盘</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
