let currentUrl = "";

async function fillFromActiveTab() {
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab || !tab.id) return;
    currentUrl = tab.url || "";
    document.getElementById("title").value = (tab.title || "").slice(0, 120);
    const results = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => (window.getSelection ? window.getSelection().toString() : ""),
    });
    const selected = results && results[0] && results[0].result ? results[0].result.trim() : "";
    if (selected) {
      document.getElementById("transcript").value = selected;
    }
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
