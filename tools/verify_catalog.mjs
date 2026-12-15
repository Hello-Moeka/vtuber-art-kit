import { spawn } from "node:child_process";
import { mkdir, readdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const catalog = path.join(root, "samples", "筛选页.html");
const reviewDir = path.join(root, "samples", "review");
const chrome = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const profileDir = path.join(root, "samples", `.catalog-verify-${Date.now()}`);
const downloadDir = path.join(root, "samples", `.catalog-downloads-${Date.now()}`);

await mkdir(reviewDir, { recursive: true });
await mkdir(downloadDir, { recursive: true });

class CdpClient {
  constructor(url) {
    this.socket = new WebSocket(url);
    this.nextId = 1;
    this.pending = new Map();
    this.waiters = new Map();
  }

  async ready() {
    await new Promise((resolve, reject) => {
      this.socket.addEventListener("open", resolve, { once: true });
      this.socket.addEventListener("error", reject, { once: true });
    });
    this.socket.addEventListener("message", (event) => {
      const message = JSON.parse(event.data);
      if (message.id) {
        const pending = this.pending.get(message.id);
        if (!pending) return;
        this.pending.delete(message.id);
        if (message.error) pending.reject(new Error(message.error.message));
        else pending.resolve(message.result);
        return;
      }
      const queue = this.waiters.get(message.method);
      if (!queue?.length) return;
      const waiter = queue.shift();
      waiter.resolve(message.params);
    });
  }

  send(method, params = {}) {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.socket.send(JSON.stringify({ id, method, params }));
    });
  }

  waitFor(method, timeoutMs = 15000) {
    return new Promise((resolve, reject) => {
      const queue = this.waiters.get(method) || [];
      const waiter = { resolve, reject };
      queue.push(waiter);
      this.waiters.set(method, queue);
      const timer = setTimeout(() => {
        const active = this.waiters.get(method) || [];
        this.waiters.set(method, active.filter((entry) => entry !== waiter));
        reject(new Error(`Timed out waiting for ${method}`));
      }, timeoutMs);
      const originalResolve = waiter.resolve;
      waiter.resolve = (value) => {
        clearTimeout(timer);
        originalResolve(value);
      };
    });
  }

  close() {
    this.socket.close();
  }
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const browser = spawn(
  chrome,
  [
    "--headless=new",
    "--disable-gpu",
    "--hide-scrollbars",
    "--allow-file-access-from-files",
    "--no-first-run",
    "--no-default-browser-check",
    "--remote-debugging-port=0",
    `--user-data-dir=${profileDir}`,
    "about:blank",
  ],
  { stdio: ["ignore", "ignore", "pipe"], windowsHide: true },
);

let stderr = "";
browser.stderr.setEncoding("utf8");
browser.stderr.on("data", (chunk) => {
  stderr += chunk;
});

async function browserEndpoint() {
  for (let attempt = 0; attempt < 200; attempt += 1) {
    const match = stderr.match(/DevTools listening on (ws:\/\/[^\s]+)/);
    if (match) return match[1];
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  throw new Error(`Chrome DevTools endpoint did not start.\n${stderr}`);
}

async function pageEndpoint() {
  const endpoint = await browserEndpoint();
  const port = new URL(endpoint).port;
  for (let attempt = 0; attempt < 200; attempt += 1) {
    try {
      const targets = await fetch(`http://127.0.0.1:${port}/json/list`).then((response) => response.json());
      const page = targets.find((target) => target.type === "page");
      if (page?.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
    } catch {
      // Chrome may expose the endpoint a few milliseconds before the page target.
    }
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  throw new Error("Chrome page target did not start.");
}

const client = new CdpClient(await pageEndpoint());
await client.ready();
await client.send("Page.enable");
await client.send("Runtime.enable");

async function evaluate(expression) {
  const result = await client.send("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  if (result.exceptionDetails) {
    throw new Error(result.exceptionDetails.exception?.description || "Page evaluation failed");
  }
  return result.result.value;
}

async function setViewport(width, height, mobile) {
  await client.send("Emulation.setDeviceMetricsOverride", {
    width,
    height,
    deviceScaleFactor: 1,
    mobile,
    screenWidth: width,
    screenHeight: height,
  });
}

async function loadCatalog() {
  const loaded = client.waitFor("Page.loadEventFired");
  await client.send("Page.navigate", { url: pathToFileURL(catalog).href });
  await loaded;
  await new Promise((resolve) => setTimeout(resolve, 300));
}

async function screenshot(name) {
  const result = await client.send("Page.captureScreenshot", {
    format: "png",
    captureBeyondViewport: false,
  });
  const target = path.join(reviewDir, name);
  await writeFile(target, Buffer.from(result.data, "base64"));
  return target;
}

const layoutExpression = `(() => {
  const rect = (selector) => {
    const element = document.querySelector(selector);
    if (!element) return null;
    const value = element.getBoundingClientRect();
    return { left: value.left, right: value.right, width: value.width };
  };
  const root = document.documentElement;
  return {
    viewportWidth: root.clientWidth,
    documentScrollWidth: root.scrollWidth,
    overflowX: Math.max(0, root.scrollWidth - root.clientWidth),
    tabs: document.querySelectorAll(".tab").length,
    cards: document.querySelectorAll(".card").length,
    gridColumns: getComputedStyle(document.getElementById("grid")).gridTemplateColumns,
    toolbar: rect(".toolbar"),
    grid: rect("#grid"),
    firstCard: rect(".card"),
  };
})()`;

async function waitForDownload(filename) {
  for (let attempt = 0; attempt < 100; attempt += 1) {
    const files = await readdir(downloadDir);
    if (files.includes(filename)) return path.join(downloadDir, filename);
    await new Promise((resolve) => setTimeout(resolve, 50));
  }
  throw new Error(`Download did not appear: ${filename}`);
}

try {
  await setViewport(1440, 1000, false);
  await loadCatalog();
  const desktopLayout = await evaluate(layoutExpression);
  const desktopShot = await screenshot("筛选页-desktop.png");

  assert(desktopLayout.viewportWidth === 1440, `Unexpected desktop viewport: ${desktopLayout.viewportWidth}`);
  assert(desktopLayout.overflowX === 0, `Desktop overflows horizontally by ${desktopLayout.overflowX}px`);
  assert(desktopLayout.tabs === 5, "Expected five category tabs");
  assert(desktopLayout.cards === 100, `Expected 100 live-cover cards, got ${desktopLayout.cards}`);

  await setViewport(390, 844, true);
  await loadCatalog();
  const mobileLayout = await evaluate(layoutExpression);
  const mobileShot = await screenshot("筛选页-mobile.png");

  assert(mobileLayout.viewportWidth === 390, `Unexpected mobile viewport: ${mobileLayout.viewportWidth}`);
  assert(mobileLayout.overflowX === 0, `Mobile overflows horizontally by ${mobileLayout.overflowX}px`);
  assert(mobileLayout.tabs === 5, "Expected five category tabs on mobile");
  assert(mobileLayout.cards === 100, `Expected 100 live-cover cards on mobile, got ${mobileLayout.cards}`);
  assert(
    mobileLayout.toolbar.left >= 0 && mobileLayout.toolbar.right <= 390,
    "Mobile toolbar is outside the viewport",
  );
  assert(
    mobileLayout.firstCard.left >= 0 && mobileLayout.firstCard.right <= 390,
    "Mobile cards are outside the viewport",
  );

  const tabCounts = {};
  for (const category of ["clip-cover", "song-cover", "weekly-schedule", "name-logo"]) {
    tabCounts[category] = await evaluate(`(() => {
      document.querySelector('[data-category="${category}"]').click();
      return {
        cards: document.querySelectorAll(".card").length,
        selected: document.querySelector('[data-category="${category}"]').getAttribute("aria-selected"),
      };
    })()`);
    assert(tabCounts[category].selected === "true", `${category} tab did not become active`);
  }
  assert(tabCounts["clip-cover"].cards === 107, "Clip-cover count mismatch");
  assert(tabCounts["song-cover"].cards === 116, "Song-cover count mismatch");
  assert(tabCounts["weekly-schedule"].cards === 111, "Weekly-schedule count mismatch");
  assert(tabCounts["name-logo"].cards === 101, "Name-logo count mismatch");

  const weeklyState = await evaluate(`(() => {
    document.querySelector('[data-category="weekly-schedule"]').click();
    const ratio = document.getElementById("ratioFilter");
    ratio.value = "16x9";
    ratio.dispatchEvent(new Event("change", { bubbles: true }));
    return {
      hidden: ratio.hidden,
      sixteenNineCards: document.querySelectorAll(".media.sixteen-nine").length,
    };
  })()`);
  assert(weeklyState.hidden === false, "Weekly ratio selector is hidden");
  assert(weeklyState.sixteenNineCards === 111, "Weekly 16:9 preview mode did not render");
  await new Promise((resolve) => setTimeout(resolve, 250));
  const weeklyImage = await evaluate(`(() => {
    const image = document.querySelector(".card img");
    return { complete: image.complete, naturalWidth: image.naturalWidth };
  })()`);
  const weeklyShot = await screenshot("筛选页-weekly-16x9.png");
  assert(weeklyImage.complete && weeklyImage.naturalWidth > 0, "Weekly preview image did not load");

  await evaluate(`document.querySelector('[data-category="name-logo"]').click()`);
  await new Promise((resolve) => setTimeout(resolve, 250));
  const logoImage = await evaluate(`(() => {
    const image = document.querySelector(".card img");
    return {
      complete: image.complete,
      naturalWidth: image.naturalWidth,
      source: image.getAttribute("src"),
    };
  })()`);
  const logoShot = await screenshot("筛选页-logo.png");
  assert(logoImage.complete && logoImage.naturalWidth > 0, "Logo preview image did not load");
  assert(logoImage.source?.includes("_transparent.jpg"), "Logo preview is not using the transparent checkerboard asset");

  const selectionState = await evaluate(`(() => {
    document.querySelector('[data-category="name-logo"]').click();
    const button = document.querySelector("[data-keep]");
    button.click();
    const id = button.dataset.keep;
    return {
      id,
      pressed: document.querySelector('[data-keep="' + id + '"]').getAttribute("aria-pressed"),
      stored: JSON.parse(localStorage.getItem("vtuber-sample-selection-v1") || "[]"),
      logoCards: document.querySelectorAll(".media.logo").length,
    };
  })()`);
  assert(selectionState.pressed === "true", "Keep button did not enter the selected state");
  assert(selectionState.stored.includes(selectionState.id), "Selection was not persisted to localStorage");
  assert(selectionState.logoCards === 101, "Logo cards did not retain checkerboard preview styling");

  await client.send("Browser.setDownloadBehavior", {
    behavior: "allow",
    downloadPath: downloadDir,
  });
  await evaluate(`document.getElementById("exportJson").click()`);
  const jsonPath = await waitForDownload("selected-samples.json");
  const selectedJson = JSON.parse(await readFile(jsonPath, "utf8"));
  assert(selectedJson.length === 1 && selectedJson[0].id === selectionState.id, "JSON export contents mismatch");

  await evaluate(`document.getElementById("exportCsv").click()`);
  const csvPath = await waitForDownload("selected-samples.csv");
  const csv = await readFile(csvPath, "utf8");
  assert(csv.includes(selectionState.id), "CSV export does not contain the selected sample");

  console.log(JSON.stringify({
    validation: "ok",
    screenshots: [desktopShot, mobileShot, weeklyShot, logoShot],
    desktopLayout,
    mobileLayout,
    tabCounts,
    weeklyState,
    weeklyImage,
    logoImage,
    selectionState: {
      id: selectionState.id,
      pressed: selectionState.pressed,
      logoCards: selectionState.logoCards,
    },
    exports: {
      json: jsonPath,
      csv: csvPath,
    },
  }, null, 2));
} finally {
  try {
    await client.send("Browser.close");
  } catch {
    browser.kill();
  }
  client.close();
}
