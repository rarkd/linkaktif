const statusBadge = document.getElementById("statusBadge");
const setupAlert = document.getElementById("setupAlert");
const errorDetail = document.getElementById("errorDetail");
const dbPathEl = document.getElementById("dbPath");
const urlInput = document.getElementById("urlInput");
const saveBtn = document.getElementById("saveBtn");
const feedbackMsg = document.getElementById("feedbackMsg");
const linkCount = document.getElementById("linkCount");
const searchInput = document.getElementById("searchInput");
const linkList = document.getElementById("linkList");

let allLinks = [];

function sendToBackground(payload) {
  return new Promise((resolve) => {
    chrome.runtime.sendMessage(payload, (response) => {
      if (chrome.runtime.lastError) {
        resolve({ ok: false, error: chrome.runtime.lastError.message });
        return;
      }
      resolve(response || { ok: false, error: "Tidak ada respons." });
    });
  });
}

function showFeedback(text, isError = false) {
  feedbackMsg.textContent = text;
  feedbackMsg.className = `feedback ${isError ? "err" : "ok"}`;
  setTimeout(() => {
    feedbackMsg.className = "feedback hidden";
  }, 2500);
}

function setConnected(ok, errMsg = "") {
  if (ok) {
    statusBadge.textContent = "Terhubung";
    statusBadge.className = "badge badge-ok";
    setupAlert.classList.add("hidden");
    saveBtn.disabled = false;
  } else {
    statusBadge.textContent = "Belum Terpasang";
    statusBadge.className = "badge badge-err";
    setupAlert.classList.remove("hidden");
    errorDetail.textContent = errMsg ? `Detail: ${errMsg}` : "";
    saveBtn.disabled = true;
  }
}

function renderLinks(filterText = "") {
  const q = filterText.trim().toLowerCase();
  const filtered = q
    ? allLinks.filter(
        (item) =>
          item.url.toLowerCase().includes(q) ||
          item.title.toLowerCase().includes(q) ||
          item.timestamp.toLowerCase().includes(q)
      )
    : allLinks;

  linkCount.textContent = String(allLinks.length);
  linkList.innerHTML = "";

  if (filtered.length === 0) {
    const empty = document.createElement("li");
    empty.className = "empty-state";
    empty.textContent = allLinks.length === 0
      ? "Belum ada link tersimpan. Klik kanan pada sebuah link lalu pilih Simpan Link ke Database TXT."
      : "Tidak ada link yang cocok dengan pencarian.";
    linkList.appendChild(empty);
    return;
  }

  for (const item of filtered) {
    const li = document.createElement("li");
    li.className = "link-item";

    const top = document.createElement("div");
    top.className = "link-top";

    const urlEl = document.createElement("a");
    urlEl.className = "link-url";
    urlEl.href = item.url;
    urlEl.target = "_blank";
    urlEl.rel = "noopener noreferrer";
    urlEl.textContent = item.url;

    const actions = document.createElement("div");
    actions.className = "link-actions";

    const copyBtn = document.createElement("button");
    copyBtn.className = "btn-mini";
    copyBtn.textContent = "Salin";
    copyBtn.addEventListener("click", async () => {
      await navigator.clipboard.writeText(item.url);
      copyBtn.textContent = "Disalin";
      setTimeout(() => {
        copyBtn.textContent = "Salin";
      }, 1200);
    });

    const delBtn = document.createElement("button");
    delBtn.className = "btn-mini btn-del";
    delBtn.textContent = "Hapus";
    delBtn.addEventListener("click", async () => {
      const res = await sendToBackground({
        action: "delete",
        lineNumber: item.lineNumber,
        raw: item.raw
      });
      if (res.ok) {
        await refreshLinks();
      } else {
        showFeedback(res.error || "Gagal menghapus.", true);
      }
    });

    actions.appendChild(copyBtn);
    actions.appendChild(delBtn);
    top.appendChild(urlEl);
    top.appendChild(actions);

    li.appendChild(top);
    linkList.appendChild(li);
  }
}

async function refreshLinks() {
  const res = await sendToBackground({ action: "list" });
  if (!res.ok) {
    setConnected(false, res.error);
    allLinks = [];
    renderLinks();
    return;
  }
  setConnected(true);
  if (res.dbPath) {
    dbPathEl.textContent = res.dbPath;
  }
  allLinks = res.links || [];
  renderLinks(searchInput.value);
}

saveBtn.addEventListener("click", async () => {
  const url = urlInput.value.trim();

  if (!url) {
    showFeedback("URL tidak boleh kosong.", true);
    return;
  }

  saveBtn.disabled = true;
  const res = await sendToBackground({ action: "save", url });
  saveBtn.disabled = false;

  if (res.ok) {
    urlInput.value = "";
    showFeedback(res.duplicate ? "Link sudah ada (duplikat dilewati)." : "Link berhasil disimpan ke links.txt");
    await refreshLinks();
  } else {
    showFeedback(res.error || "Gagal menyimpan link.", true);
  }
});

searchInput.addEventListener("input", () => {
  renderLinks(searchInput.value);
});

document.addEventListener("DOMContentLoaded", async () => {
  await refreshLinks();
});
