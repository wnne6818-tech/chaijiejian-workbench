import { useEffect, useState } from "react";
import { ArrowRight, BookOpen, Compass, Flame, Layers, ShieldCheck, Sparkles, Video } from "lucide-react";
import { api, fmtNum } from "../api";
import type { PageKey } from "../types";

interface Props {
  onNavigate: (page: PageKey, params?: Record<string, any>) => void;
}

export default function OverviewPage({ onNavigate }: Props) {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    api.get("/dashboard/overview").then(setData).catch((e) => setErr(e.message));
  }, []);

  if (err) return <div className="redline-box">总览加载失败：{err}</div>;
  if (!data) return <div className="muted">正在载入工作台总览…</div>;

  const pageMap: Record<string, PageKey> = {
    books: "books",
    videos: "collector",
    analyses: "deconstruct",
    projects: "rewrite",
    renders: "studio",
  };

  return (
    <div className="stack-md">
      <div className="formula-strip">
        <div className="formula-eq">
          <span style={{ fontFamily: "var(--font-serif)", fontWeight: 700, color: "var(--accent-vermilion)" }}>
            第一性原理 GMV 公式
          </span>
          <span className="muted">=</span>
          <span className="formula-term">真实书摘选品</span>
          <span className="muted">×</span>
          <span className="formula-term">高转发爆款结构</span>
          <span className="muted">×</span>
          <span className="formula-term">合规低重二创</span>
          <span className="muted">×</span>
          <span className="formula-term">适老国风成片</span>
          <span className="muted">×</span>
          <span className="formula-term">一书多裂变</span>
          <span className="muted">×</span>
          <span className="formula-term">复盘反哺</span>
        </div>
        <div className="row-wrap">
          <button id="ov-go-collector" className="btn btn-sm" onClick={() => onNavigate("collector")}>
            <Compass size={14} /> 采集对标
          </button>
          <button id="ov-go-studio" className="btn btn-primary btn-sm" onClick={() => onNavigate("studio")}>
            <Video size={14} /> 进入剪辑室
          </button>
        </div>
      </div>

      <div className="funnel-row">
        {data.funnel.map((step: any, idx: number) => (
          <button
            key={step.key}
            id={`funnel-${step.key}`}
            className="funnel-step"
            onClick={() => onNavigate(pageMap[step.key] || "overview")}
          >
            <div className="row-between">
              <span className="muted">0{idx + 1} · {step.label}</span>
              <ArrowRight size={14} color="var(--ink-muted)" />
            </div>
            <div className="funnel-num">{step.count}</div>
            <div className="muted" style={{ fontSize: 11.5 }}>{step.hint}</div>
          </button>
        ))}
      </div>

      <div className="grid-4">
        <div className="panel">
          <div className="muted">累计复盘播放量</div>
          <div className="funnel-num" style={{ fontSize: 24 }}>{fmtNum(data.kpis.total_views)}</div>
          <div className="tag tag-indigo">平均转发率 {data.kpis.avg_share_rate}%</div>
        </div>
        <div className="panel">
          <div className="muted">累计成交订单</div>
          <div className="funnel-num" style={{ fontSize: 24 }}>{fmtNum(data.kpis.total_orders)} 单</div>
          <div className="tag tag-pine">监控对标号 {data.kpis.accounts_count} 个</div>
        </div>
        <div className="panel">
          <div className="muted">累计带货 GMV</div>
          <div className="funnel-num" style={{ fontSize: 24 }}>¥{fmtNum(data.kpis.total_gmv)}</div>
          <div className="tag tag-vermilion">话术乐高 {data.kpis.bricks_count} 条</div>
        </div>
        <div className="panel">
          <div className="muted">预估佣金收益</div>
          <div className="funnel-num" style={{ fontSize: 24 }}>¥{fmtNum(data.kpis.total_commission)}</div>
          <div className="tag tag-amber">{data.mode === "live" ? "Live 大模型已接入" : "本地演示/国风直出模式"}</div>
        </div>
      </div>

      <div className="grid-2">
        <div className="panel">
          <div className="panel-header">
            <h2 className="row-wrap" style={{ gap: 7 }}><Flame size={17} color="var(--accent-vermilion)" /> 高转发对标爆款榜</h2>
            <button className="btn btn-ghost btn-sm" onClick={() => onNavigate("collector")}>查看全部 →</button>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>标题 / 书目</th>
                  <th>转发 / 收藏</th>
                  <th>指数</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                {data.top_videos.map((v: any) => (
                  <tr key={v.id}>
                    <td>
                      <div style={{ fontWeight: 500, marginBottom: 3 }}>{v.title}</div>
                      <div className="muted" style={{ fontSize: 11.5 }}>
                        <span className="tag">{v.category}</span> {v.author_name} · {v.book_mentioned || "未标书目"}
                      </div>
                    </td>
                    <td className="tabular muted">
                      <div>转 {fmtNum(v.shares)}</div>
                      <div>藏 {fmtNum(v.favorites)}</div>
                    </td>
                    <td><span className="tag tag-vermilion tabular">{v.virality_score}</span></td>
                    <td>
                      <button
                        className="btn btn-sm"
                        onClick={() => onNavigate("deconstruct", { videoId: v.id })}
                      >
                        拆解
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="stack-md">
          <div className="panel">
            <div className="panel-header">
              <h2 className="row-wrap" style={{ gap: 7 }}><Sparkles size={17} color="var(--accent-amber)" /> 高转化钩子 ROI 反哺</h2>
              <button className="btn btn-ghost btn-sm" onClick={() => onNavigate("analytics")}>复盘明细 →</button>
            </div>
            <div className="stack-sm">
              {data.top_hooks.map((h: any) => {
                const maxGmv = Math.max(1, ...data.top_hooks.map((x: any) => x.gmv));
                return (
                  <div key={h.hook_type}>
                    <div className="row-between" style={{ marginBottom: 4 }}>
                      <span style={{ fontWeight: 500 }}>{h.hook_type} <span className="muted">({h.count}条 · 转发{h.share_rate}%)</span></span>
                      <span className="tabular" style={{ fontWeight: 600 }}>¥{fmtNum(h.gmv)}</span>
                    </div>
                    <div className="bar-track">
                      <div className="bar-fill" style={{ width: `${Math.max(8, (h.gmv / maxGmv) * 100)}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <h2 className="row-wrap" style={{ gap: 7 }}><ShieldCheck size={17} color="var(--accent-pine)" /> 工作台快捷入口</h2>
            </div>
            <div className="row-wrap">
              <button className="btn btn-sm" onClick={() => onNavigate("books")}><BookOpen size={14} /> 投喂原书书摘</button>
              <button className="btn btn-sm" onClick={() => onNavigate("rewrite")}><Layers size={14} /> 防幻觉二创工坊</button>
              <button className="btn btn-sm" onClick={() => onNavigate("assets")}>话术乐高组件库</button>
              <button className="btn btn-sm" onClick={() => onNavigate("settings")}>模型网关与备份</button>
            </div>
            {data.recent_runs.length > 0 && (
              <div className="panel-subtle" style={{ marginTop: 12 }}>
                <div className="muted" style={{ fontWeight: 600, marginBottom: 4 }}>最近采集记录</div>
                {data.recent_runs.map((lg: any) => (
                  <div key={lg.id} className="muted" style={{ fontSize: 12, marginTop: 3 }}>
                    • [{lg.source}] {lg.summary}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
