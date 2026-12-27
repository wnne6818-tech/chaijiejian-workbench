import { useEffect, useState } from "react";
import {
  BarChart3,
  Blocks,
  BookOpen,
  Compass,
  FileSearch,
  LayoutDashboard,
  Layers,
  Settings,
  Video,
} from "lucide-react";
import { api } from "./api";
import type { PageKey } from "./types";
import OverviewPage from "./pages/OverviewPage";
import BooksPage from "./pages/BooksPage";
import CollectorPage from "./pages/CollectorPage";
import DeconstructPage from "./pages/DeconstructPage";
import RewritePage from "./pages/RewritePage";
import StudioPage from "./pages/StudioPage";
import AssetsPage from "./pages/AssetsPage";
import AnalyticsPage from "./pages/AnalyticsPage";
import SettingsPage from "./pages/SettingsPage";
import MobileCapturePage from "./pages/MobileCapturePage";

const NAV_ITEMS: { key: PageKey; label: string; subtitle: string; section: string; icon: any }[] = [
  { key: "overview", label: "总览工作台", subtitle: "第一性原理闭环 · GMV 公式与产能漏斗", section: "主流程", icon: LayoutDashboard },
  { key: "books", label: "选品与原书库", subtitle: "精选联盟档案 · 目录与真实书摘防幻觉投喂", section: "主流程", icon: BookOpen },
  { key: "collector", label: "对标采集中心", subtitle: "双轨筛选（低粉黑马 / 头部爆单）· 多源导入与插件", section: "主流程", icon: Compass },
  { key: "deconstruct", label: "文案拆解实验室", subtitle: "黄金3秒评分 · 6段结构 · 社交转发货币 · 自动沉淀乐高库", section: "主流程", icon: FileSearch },
  { key: "rewrite", label: "二创与风控工坊", subtitle: "绑定原书片段 · 一书3裂变 · 医疗/迷信红线硬拦截", section: "主流程", icon: Layers },
  { key: "studio", label: "国风生图剪辑室", subtitle: "5套东方画风 · 3D书封卡 · 适老慢速大字幕 · MP4/剪映双轨", section: "主流程", icon: Video },
  { key: "assets", label: "话术乐高与资产", subtitle: "钩子/过渡/CTA 复用 · 国风 BGM · 免责贴片", section: "沉淀闭环", icon: Blocks },
  { key: "analytics", label: "发布复盘与 ROI", subtitle: "钩子 / 书目 / 画风转化排行反哺选题", section: "沉淀闭环", icon: BarChart3 },
  { key: "settings", label: "模型网关与备份", subtitle: "DeepSeek / Flux / 即梦 / Edge-TTS / 本地备份", section: "系统", icon: Settings },
];

const OWNERS = ["主理人", "文案", "剪辑"];

export default function App() {
  const isMobileCapture = new URLSearchParams(window.location.search).get("mobile") === "1";
  const [page, setPage] = useState<PageKey>("overview");
  const [navParams, setNavParams] = useState<Record<string, any>>({});
  const [ownerTag, setOwnerTag] = useState(() => localStorage.getItem("cjj_owner") || "主理人");
  const [mode, setMode] = useState<"live" | "demo">("demo");
  const [toast, setToast] = useState("");

  useEffect(() => {
    if (!isMobileCapture) {
      api.get<any>("/settings/system-info").then((info) => setMode(info.mode)).catch(() => {});
    }
  }, [isMobileCapture]);

  if (isMobileCapture) {
    return <MobileCapturePage />;
  }

  const notify = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast((cur) => (cur === msg ? "" : cur)), 3800);
  };

  const navigate = (nextPage: PageKey, params?: Record<string, any>) => {
    setNavParams(params || {});
    setPage(nextPage);
  };

  const handleOwnerChange = (next: string) => {
    setOwnerTag(next);
    localStorage.setItem("cjj_owner", next);
  };

  const meta = NAV_ITEMS.find((i) => i.key === page) || NAV_ITEMS[0];
  const sections = ["主流程", "沉淀闭环", "系统"];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-mark">
          <div className="brand-seal">拆</div>
          <div className="brand-text">
            <strong>拆解剪</strong>
            <span>国学养生图书工作台</span>
          </div>
        </div>

        <nav className="nav-group" aria-label="主导航">
          {sections.map((sec) => (
            <div key={sec}>
              <div className="nav-section-label">{sec}</div>
              {NAV_ITEMS.filter((i) => i.section === sec).map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.key}
                    id={`nav-${item.key}`}
                    className={`nav-item ${page === item.key ? "active" : ""}`}
                    onClick={() => navigate(item.key)}
                  >
                    <Icon size={16} />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          <div className={`mode-pill ${mode}`}>
            {mode === "live" ? "Live 在线大模型" : "Demo 本地国风直出"}
          </div>
          <div style={{ marginTop: 6 }}>数据严格留存本地 SQLite</div>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <h1>{meta.label}</h1>
            <span className="topbar-subtitle">{meta.subtitle}</span>
          </div>
          <div className="topbar-right">
            <div className="owner-switch" title="轻量协作者标签（无登录墙）">
              {OWNERS.map((o) => (
                <button
                  key={o}
                  className={`owner-btn ${ownerTag === o ? "active" : ""}`}
                  onClick={() => handleOwnerChange(o)}
                >
                  {o}
                </button>
              ))}
            </div>
          </div>
        </header>

        <main className="page-scroll">
          {page === "overview" && <OverviewPage onNavigate={navigate} />}
          {page === "books" && <BooksPage ownerTag={ownerTag} onNavigate={navigate} notify={notify} />}
          {page === "collector" && <CollectorPage onNavigate={navigate} notify={notify} />}
          {page === "deconstruct" && (
            <DeconstructPage initialVideoId={navParams.videoId} onNavigate={navigate} notify={notify} />
          )}
          {page === "rewrite" && (
            <RewritePage
              ownerTag={ownerTag}
              initialBookId={navParams.bookId}
              initialAnalysisId={navParams.analysisId}
              initialSourceVideoId={navParams.sourceVideoId}
              initialProjectId={navParams.projectId}
              onNavigate={navigate}
              notify={notify}
            />
          )}
          {page === "studio" && <StudioPage initialProjectId={navParams.projectId} notify={notify} />}
          {page === "assets" && <AssetsPage ownerTag={ownerTag} notify={notify} />}
          {page === "analytics" && <AnalyticsPage ownerTag={ownerTag} notify={notify} />}
          {page === "settings" && <SettingsPage notify={notify} onModeChange={setMode} />}
        </main>
      </div>

      {toast && <div className="toast" role="status">{toast}</div>}
    </div>
  );
}
