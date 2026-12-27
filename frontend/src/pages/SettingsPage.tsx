import { useEffect, useState } from "react";
import { CheckCircle2, Download, Save, Wifi } from "lucide-react";
import { api } from "../api";
import type { ProviderSetting } from "../types";

interface Props {
  notify: (msg: string) => void;
  onModeChange?: (mode: "live" | "demo") => void;
}

const CAT_LABELS: Record<string, string> = {
  llm: "LLM 文案拆解与二创网关",
  image: "东方国风生图引擎",
  tts: "配音合成引擎 (TTS)",
  asr: "视频/音频转写引擎 (ASR)",
  collector: "采集网关",
};

export default function SettingsPage({ notify, onModeChange }: Props) {
  const [providers, setProviders] = useState<ProviderSetting[]>([]);
  const [draftKeys, setDraftKeys] = useState<Record<string, string>>({});
  const [sysInfo, setSysInfo] = useState<any>(null);
  const [testMsgs, setTestMsgs] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  const load = async () => {
    const [ps, info] = await Promise.all([
      api.get<ProviderSetting[]>("/settings/providers"),
      api.get<any>("/settings/system-info"),
    ]);
    setProviders(ps);
    setSysInfo(info);
    onModeChange?.(info.mode);
  };

  useEffect(() => {
    load().catch((e) => notify(e.message));
  }, []);

  const updateRow = (cat: string, patch: Partial<ProviderSetting>) => {
    setProviders((prev) => prev.map((p) => (p.category === cat ? { ...p, ...patch } : p)));
  };

  const handleSave = async () => {
    setBusy(true);
    try {
      const payload = providers.map((p) => ({
        category: p.category,
        provider_name: p.provider_name,
        base_url: p.base_url,
        api_key: draftKeys[p.category] || "",
        model_name: p.model_name,
        extra_config: p.extra_config || {},
        is_active: p.is_active,
      }));
      await api.put("/settings/providers", payload);
      setDraftKeys({});
      await load();
      notify("模型网关配置已保存至本地 SQLite");
    } catch (e: any) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  };

  const handleTest = async (cat: string) => {
    try {
      const res = await api.post<{ ok: boolean; message: string }>(`/settings/providers/${cat}/test`);
      setTestMsgs((m) => ({ ...m, [cat]: `${res.ok ? "✓" : "⚠"} ${res.message}` }));
      notify(res.message);
    } catch (e: any) {
      notify(e.message);
    }
  };

  return (
    <div className="stack-md">
      <div className="panel row-between" style={{ flexWrap: "wrap" }}>
        <div>
          <h2>统一模型网关 & 本地环境体检</h2>
          <div className="muted">所有原书书摘、文案与 API Key 均严格保留在本地 SQLite，不上传第三方。未填 Key 时内置国风与启发式引擎可完整跑通。</div>
        </div>
        <div className="row-wrap">
          <a id="btn-backup-zip" className="btn btn-pine btn-sm" href="/api/v1/settings/backup" download>
            <Download size={14} /> 一键备份本地数据 (.zip)
          </a>
          <button id="btn-save-settings" className="btn btn-primary btn-sm" disabled={busy} onClick={handleSave}>
            <Save size={14} /> 保存全部配置
          </button>
        </div>
      </div>

      {sysInfo && (
        <div className="grid-4">
          <div className="panel">
            <div className="muted">FFmpeg 视频引擎</div>
            <div style={{ fontWeight: 700, marginTop: 4 }} className="row-wrap">
              <CheckCircle2 size={15} color={sysInfo.capabilities.ffmpeg ? "var(--accent-pine)" : "var(--danger-text)"} />
              {sysInfo.capabilities.ffmpeg ? "已就绪 (含 libass/x264)" : "未安装"}
            </div>
          </div>
          <div className="panel">
            <div className="muted">简体中文字体 (CJK)</div>
            <div style={{ fontWeight: 700, marginTop: 4, fontSize: 13 }}>
              {sysInfo.capabilities.serif_font ? "Noto Serif / Sans SC 就绪" : "缺失字体"}
            </div>
          </div>
          <div className="panel">
            <div className="muted">Edge-TTS 神经语音</div>
            <div style={{ fontWeight: 700, marginTop: 4 }}>
              {sysInfo.capabilities.edge_tts ? "已安装 (支持慢语速)" : "未安装"}
            </div>
          </div>
          <div className="panel">
            <div className="muted">当前运行模式</div>
            <div style={{ fontWeight: 700, marginTop: 4 }}>
              {sysInfo.mode === "live" ? "Live 在线大模型" : "Demo 本地演示/直出"}
            </div>
          </div>
        </div>
      )}

      <div className="stack-md">
        {providers.map((p) => (
          <div key={p.category} className="panel stack-sm">
            <div className="row-between" style={{ flexWrap: "wrap" }}>
              <h3>{CAT_LABELS[p.category] || p.category}</h3>
              <div className="row-wrap">
                {p.category === "llm" && sysInfo?.llm_presets?.map((pr: any) => (
                  <button
                    key={pr.id}
                    className="btn btn-sm"
                    style={{ fontSize: 11.5, padding: "3px 8px" }}
                    onClick={() => updateRow("llm", { provider_name: pr.id, base_url: pr.base_url, model_name: pr.model })}
                  >
                    {pr.label}
                  </button>
                ))}
                {p.category === "image" && sysInfo?.image_presets?.map((pr: any) => (
                  <button
                    key={pr.id}
                    className="btn btn-sm"
                    style={{ fontSize: 11.5, padding: "3px 8px" }}
                    onClick={() => updateRow("image", { provider_name: pr.id, base_url: pr.base_url, model_name: pr.model })}
                  >
                    {pr.label}
                  </button>
                ))}
                {p.category === "asr" && sysInfo?.asr_presets?.map((pr: any) => (
                  <button
                    key={pr.id}
                    className="btn btn-sm"
                    style={{ fontSize: 11.5, padding: "3px 8px" }}
                    onClick={() => updateRow("asr", { provider_name: pr.id, base_url: pr.base_url, model_name: pr.model })}
                  >
                    {pr.label}
                  </button>
                ))}
                <button className="btn btn-sm" onClick={() => handleTest(p.category)}>
                  <Wifi size={13} /> 测试连接
                </button>
              </div>
            </div>

            <div className="grid-4">
              <div className="field">
                <label>供应商标识</label>
                <input className="input" value={p.provider_name} onChange={(e) => updateRow(p.category, { provider_name: e.target.value })} />
              </div>
              <div className="field">
                <label>Base URL</label>
                <input className="input" value={p.base_url} onChange={(e) => updateRow(p.category, { base_url: e.target.value })} placeholder="本地引擎可留空" />
              </div>
              <div className="field">
                <label>模型名称</label>
                <input className="input" value={p.model_name} onChange={(e) => updateRow(p.category, { model_name: e.target.value })} />
              </div>
              <div className="field">
                <label>API Key（留空保持原值）</label>
                <input
                  className="input"
                  type="password"
                  placeholder={p.has_api_key ? `已保存 ${p.api_key_masked}` : "未填写则走本地演示/直出"}
                  value={draftKeys[p.category] || ""}
                  onChange={(e) => setDraftKeys({ ...draftKeys, [p.category]: e.target.value })}
                />
              </div>
            </div>
            {testMsgs[p.category] && <div className="muted" style={{ fontSize: 12 }}>{testMsgs[p.category]}</div>}
          </div>
        ))}
      </div>
    </div>
  );
}
