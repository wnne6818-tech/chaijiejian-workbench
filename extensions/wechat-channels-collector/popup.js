let currentUrl = "";

function parseCnNum(str) {
  if (!str) return 0;
  const s = String(str).replace(/[,+，\s]/g, "");
  const m = s.match(/([0-9]+(?:\.[0-9]+)?)\s*([万wWkK千]?)/);
  if (!m) return 0;
  const base = Number(m[1]);
  const unit = m[2];
  if (unit === "万" || unit === "w" || unit === "W") return Math.round(base * 10000);
  if (unit === "k" || unit === "K" || unit === "千") return Math.round(base * 1000);
  return Math.round(base);
}

function sniffFromText(raw) {
  const text = raw || "";
  const bookM = text.match(/《([^》]{2,26})》/);
  const findMetric = (labels) => {
    const re = new RegExp(`(?:${labels})[：:\\s]*([0-9]+(?:\\.[0-9]+)?\\s*[万wWkK千]?)`);
    const mm = text.match(re);
    return mm ? parseCnNum(mm[1]) : 0;
  };
  const authorM = text.match(/(?:达人|作者|账号|视频号|博主)[：:\s]*([^\n,，|｜]{2,24})/);
  return {
    book: bookM ? bookM[1].trim() : "",
    author: authorM ? authorM[1].trim() : "",
    likes: findMetric("点赞数|获赞|点赞量|点赞|推荐"),
    shares: findMetric("转发数|分享数|转发量|分享量|转发|分享"),
    favorites: findMetric("收藏数|收藏量|收藏"),
    estSales: findMetric("近30天销量|带货销量|预估销量|销量|出单"),
  };
}

async function fillFromActiveTab() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !tab.id) return;
    currentUrl = tab.url || "";
    document.getElementById("title").value = (tab.title || "").slice(0, 120);
    const results = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => ({
        selected: window.getSelection ? window.getSelection().toString() : "",
        snippet: (document.body && document.body.innerText ? document.body.innerText : "").slice(0, 4000),
      }),
    });
    const res = results && results[0] && results[0].result ? results[0].result : {};
    const selected = (res.selected || "").trim();
    if (selected) {
      document.getElementById("transcript").value = selected;
    }
    const sniffed = sniffFromText(`${tab.title || ""}\n${selected}\n${res.snippet || ""}`);
    if (sniffed.book && !document.getElementById("book").value) document.getElementById("book").value = sniffed.book;
    if (sniffed.author && !document.getElementById("author").value) document.getElementById("author").value = sniffed.author;
    if (sniffed.likes > 0) document.getElementById("likes").value = sniffed.likes;
    if (sniffed.shares > 0) document.getElementById("shares").value = sniffed.shares;
    if (sniffed.favorites > 0) document.getElementById("favorites").value = sniffed.favorites;
    if (sniffed.estSales > 0) document.getElementById("estSales").value = sniffed.estSales;
  } catch (err) {
    // Pages like chrome:// disallow scripting silently
  }
}

document.addEventListener("DOMContentLoaded", () => {
  fillFromActiveTab();
  document.getElementById("sendBtn").addEventListener("click", async () => {
    const status = document.getElementById("status");
    status.className = "";
    status.textContent = "推送中…";

    const apiUrl = document.getElementById("apiUrl").value.trim();
    const payload = {
      title: document.getElementById("title").value.trim(),
      author_name: document.getElementById("author").value.trim(),
      category: document.getElementById("category").value,
      likes: Number(document.getElementById("likes").value || 0),
      shares: Number(document.getElementById("shares").value || 0),
      favorites: Number(document.getElementById("favorites").value || 0),
      est_sales: Number(document.getElementById("estSales").value || 0),
      book_mentioned: document.getElementById("book").value.trim(),
      transcript: document.getElementById("transcript").value.trim(),
      video_url: currentUrl,
      has_cart: true,
      source: "chrome_extension",
    };

    if (!payload.title) {
      status.className = "err";
      status.textContent = "请至少填写视频标题";
      return;
    }

    try {
      const resp = await fetch(apiUrl, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      status.textContent = `入库成功！新增 ${data.saved || 0} 条，可回工作台勾选拆解。`;
    } catch (err) {
      status.className = "err";
      status.textContent = `推送失败：${err.message}（请确认后端 8000 端口已启动）`;
    }
  });
});
