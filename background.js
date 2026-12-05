const HOST_NAME = "com.hackathon.link_saver";
const MENU_ID = "simpan-link-txt";

function registerContextMenu() {
  chrome.contextMenus.removeAll(() => {
    chrome.contextMenus.create({
      id: MENU_ID,
      title: "Simpan Link ke Database TXT",
      contexts: ["link"]
    });
  });
}

chrome.runtime.onInstalled.addListener(() => {
  registerContextMenu();
});

chrome.runtime.onStartup.addListener(() => {
  registerContextMenu();
});

function sendNative(payload) {
  return new Promise((resolve, reject) => {
    chrome.runtime.sendNativeMessage(HOST_NAME, payload, (response) => {
      if (chrome.runtime.lastError) {
        reject(new Error(chrome.runtime.lastError.message));
        return;
      }
      if (!response || !response.ok) {
        reject(new Error(response?.error || "Gagal berkomunikasi dengan Native Host."));
        return;
      }
      resolve(response);
    });
  });
}

function setBadge(text, color) {
  chrome.action.setBadgeText({ text });
  chrome.action.setBadgeBackgroundColor({ color });
  setTimeout(() => {
    chrome.action.setBadgeText({ text: "" });
  }, 2500);
}

function unwrapRedirectUrl(rawUrl) {
  let current = rawUrl;
  for (let i = 0; i < 3; i++) {
    let parsed;
    try {
      parsed = new URL(current);
    } catch {
      break;
    }

    const host = parsed.hostname.toLowerCase();
    const path = parsed.pathname;
    let next = null;

    if ((host === "facebook.com" || host.endsWith(".facebook.com")) && path === "/l.php") {
      next = parsed.searchParams.get("u");
      if (next) {
        try {
          const cleaned = new URL(next);
          cleaned.searchParams.delete("fbclid");
          next = cleaned.toString();
        } catch {
          // ignore
        }
      }
    } else if (host === "l.instagram.com") {
      next = parsed.searchParams.get("u");
      if (next) {
        try {
          const cleaned = new URL(next);
          cleaned.searchParams.delete("fbclid");
          next = cleaned.toString();
        } catch {
          // ignore
        }
      }
    } else if ((host === "youtube.com" || host.endsWith(".youtube.com")) && path === "/redirect") {
      next = parsed.searchParams.get("q");
    } else if (/^(?:www\.)?google\.[a-z.]+$/.test(host) && path === "/url") {
      next = parsed.searchParams.get("q") || parsed.searchParams.get("url");
    }

    if (!next || !/^https?:\/\//i.test(next) || next === current) {
      break;
    }
    current = next;
  }
  return current;
}

chrome.contextMenus.onClicked.addListener(async (info) => {
  if (info.menuItemId !== MENU_ID) return;

  const rawUrl = info.linkUrl || "";
  if (!rawUrl) {
    setBadge("!", "#dc2626");
    return;
  }

  const url = unwrapRedirectUrl(rawUrl);

  try {
    const res = await sendNative({
      action: "save",
      url
    });
    await chrome.storage.local.set({
      lastError: "",
      lastSaved: { url, at: Date.now(), duplicate: Boolean(res.duplicate) }
    });
    if (res.duplicate) {
      setBadge("DUP", "#d97706");
    } else {
      setBadge("OK", "#16a34a");
    }
  } catch (err) {
    await chrome.storage.local.set({ lastError: err.message });
    setBadge("ERR", "#dc2626");
  }
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || !msg.action) return false;

  sendNative(msg)
    .then((res) => {
      chrome.storage.local.set({ lastError: "" });
      sendResponse(res);
    })
    .catch((err) => {
      chrome.storage.local.set({ lastError: err.message });
      sendResponse({ ok: false, error: err.message });
    });

  return true;
});
