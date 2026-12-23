import "./style.css";
import {
  HappyOysterEngine,
  isSdkError,
  type AdventureCommand,
  type Travel,
  type TravelStatus,
} from "@happy-oyster/js-sdk";

// ---------------- 常量与预设 ----------------

const MODEL_ID = "happyoyster-1.5-adventure";

interface Preset {
  id: string;
  label: string;
  url: string;
  prompt: string;
  perspective: "first_person" | "third_person";
  resolution?: string;
}

const PRESETS: Preset[] = [
  {
    id: "mermaid",
    label: "美人鱼（首帧锚定）",
    url: "/mermaid-first-frame.jpg",
    prompt:
      "第三人称跟随视角：一位长发飘逸、身穿贝壳上衣、拖着红橙色修长鱼尾的美人鱼在热带珊瑚礁海域中优雅摆尾游动，周围热带鱼群穿梭，金色阳光透过海水洒下光斑，电影级超写实奇幻质感。",
    perspective: "third_person",
    resolution: "720p",
  },
  {
    id: "car-undersea",
    label: "海底越野汽车",
    url: "/car-undersea-first-frame.jpg",
    prompt:
      "第三人称跟拍：一辆鲜红色的复古敞篷越野车在奇幻海底世界的沙地上行驶，车头灯穿透幽蓝海水，轮胎扬起沙尘，周围环绕着发光气泡和珊瑚礁，电影级超写实奇幻风格。",
    perspective: "third_person",
    resolution: "720p",
  },
  {
    id: "snowmobile",
    label: "雪地摩托",
    url: "https://g-adoc.alcasset.com/media/maas_docs/sfm-cn/common/images/6a4b3c2d1e0f9fc6.png",
    prompt:
      "第三人称跟拍：一名身穿黑色防寒服、头戴黑色头盔的骑手骑着黑色雪地摩托驶向远方，履带扬起细雪。前方是积雪覆盖的针叶林，更远处是日照岩壁的陡峭雪山与蓝天白云。冬日晴空，雪地高光强烈，开阔冷冽。",
    perspective: "third_person",
  },
  {
    id: "field-house",
    label: "田野小屋",
    url: "https://img.alicdn.com/imgextra/i2/O1CN01TQcWgY1GS0hBVDwkW_!!6000000000620-2-tps-2560-1440.png",
    prompt:
      "第三人称跟随角色沿乡间小路走向田野中的温馨小屋，微风吹过麦田与草地，金色阳光洒在田园上，宁静写实，光影自然流动。",
    perspective: "third_person",
  },
  {
    id: "ruins",
    label: "古代遗迹",
    url: "https://img.alicdn.com/imgextra/i1/O1CN01WJrgX71qyMqQmRiyW_!!6000000005564-2-tps-2560-1440.png",
    prompt:
      "探索被藤蔓与青苔覆盖的古代石质遗迹，阳光从残破的石柱之间洒落，古老浮雕与石阶细节丰富，神秘恢弘的写实奇幻氛围。",
    perspective: "first_person",
  },
  {
    id: "shipwreck",
    label: "沉船海岸",
    url: "https://img.alicdn.com/imgextra/i1/O1CN01nS8fKa24zCBJMOfwG_!!6000000007461-2-tps-2560-1440.png",
    prompt:
      "漫步在退潮后的礁石海岸，远处是搁浅的古老木质沉船，海浪轻拍沙滩，海风吹拂，云层渐散露出暖色天光，电影感写实画质。",
    perspective: "third_person",
  },
  {
    id: "sakura-city",
    label: "樱花街道",
    url: "https://img.alicdn.com/imgextra/i1/O1CN01J9UGIf1qq7iQfJtrl_!!6000000005546-0-tps-1920-1032.jpg",
    prompt:
      "漫步在落满樱花的坡道街道上，粉白色花瓣随风飘落，两旁是干净的街景与暖色灯笼，午后柔和阳光，清新日系电影质感。",
    perspective: "third_person",
  },
  {
    id: "ink-mountain",
    label: "水墨山景",
    url: "https://img.alicdn.com/imgextra/i2/O1CN01D5mfEO1GQdVWbytSA_!!6000000000617-2-tps-2048-1143.png",
    prompt:
      "中国传统水墨画风格的山水世界，云雾缭绕的群山与江面轻舟，墨色浓淡自然晕染流动，意境悠远，镜头在云雾间穿行。",
    perspective: "third_person",
  },
];

// ---------------- DOM 工具 ----------------

function $<T extends HTMLElement>(id: string): T {
  const el = document.getElementById(id);
  if (!el) throw new Error(`Missing element #${id}`);
  return el as T;
}

const video = $<HTMLVideoElement>("player");
const statusPill = $("connection-status");
const elapsedLabel = $("elapsed-label");
const soundBtn = $<HTMLButtonElement>("sound-btn");
const endBtn = $<HTMLButtonElement>("end-btn");
const createBtn = $<HTMLButtonElement>("create-btn");
const promptInput = $<HTMLTextAreaElement>("prompt-input");
const imageUrlInput = $<HTMLInputElement>("image-url-input");
const imageFileInput = $<HTMLInputElement>("image-file-input");
const firstFramePreview = $<HTMLImageElement>("first-frame-preview");
const perspectiveSelect = $<HTMLSelectElement>("perspective-select");
const resolutionSelect = $<HTMLSelectElement>("resolution-select");
const durationSelect = $<HTMLSelectElement>("duration-select");
const buildProgress = $("build-progress");
const presetList = $("preset-list");
const worldList = $("world-list");
const refreshWorldsBtn = $<HTMLButtonElement>("refresh-worlds-btn");
const stageOverlay = $("stage-overlay");
const sessionMeta = $("session-meta");
const instructQueue = $("instruct-queue");
const cmdStateLabel = $("cmd-state-label");
const instructForm = $<HTMLFormElement>("instruct-form");
const instructInput = $<HTMLInputElement>("instruct-input");
const instructSendBtn = $<HTMLButtonElement>("instruct-send-btn");
const instructStateLabel = $("instruct-state-label");
const logBox = $("log-box");

// ---------------- 全局会话状态 ----------------

let engine: HappyOysterEngine | null = null;
let engineKey = "";
let travel: Travel | null = null;
let unsubscribers: Array<() => void> = [];
let currentWorldId = "";
let currentTravelId: string | null = null;
let instructPollTimer: number | null = null;
let instructPollInFlight = false;
const instrStatusCache = new Map<string, string>();
let startingOrBuilding = false;
let elapsedTimer: number | null = null;
let runStartedAt = 0;

function log(message: string, level: "info" | "success" | "warn" | "error" = "info") {
  const line = document.createElement("div");
  line.className = `log-line ${level}`;
  const time = new Date().toLocaleTimeString("zh-CN", { hour12: false });
  const timeSpan = document.createElement("span");
  timeSpan.className = "time";
  timeSpan.textContent = time;
  line.append(timeSpan, document.createTextNode(message));
  logBox.appendChild(line);
  logBox.scrollTop = logBox.scrollHeight;
}

function formatErr(err: unknown): string {
  if (isSdkError(err)) return `SDK [${err.code}] ${err.message}`;
  if (err instanceof Error) return err.message;
  return String(err);
}

function setStatusPill(status: string) {
  statusPill.textContent = status;
  statusPill.className = `status-pill ${status}`;
}

function setOverlay(title: string, sub = "", posterUrl?: string | null, posterMode = false) {
  stageOverlay.classList.toggle("hidden", !title && !posterMode);
  stageOverlay.classList.toggle("poster-mode", posterMode && Boolean(posterUrl));
  if (posterUrl) {
    video.poster = posterUrl;
  } else if (!posterMode) {
    video.removeAttribute("poster");
  }
  const titleEl = stageOverlay.querySelector(".overlay-title");
  const subEl = stageOverlay.querySelector(".overlay-sub");
  if (titleEl) titleEl.textContent = title;
  if (subEl) subEl.textContent = sub;
}

function refreshControlStates() {
  const running = travel?.can("sendCommand") ?? false;
  const canInstruct = travel?.can("sendInstruct") ?? false;
  cmdStateLabel.textContent = running ? "可发送指令" : "未在运行态";
  instructStateLabel.textContent = canInstruct ? "可发送文本指令" : "当前不可用";
  instructSendBtn.disabled = !canInstruct;
  document.querySelectorAll<HTMLButtonElement>(".quick-instructs .chip").forEach((el) => {
    el.disabled = !canInstruct;
  });
  endBtn.disabled = !travel;
  soundBtn.disabled = !travel;
  createBtn.disabled = startingOrBuilding;
  refreshWorldsBtn.disabled = startingOrBuilding;
  document.querySelectorAll<HTMLButtonElement>(".enter-world-btn").forEach((btn) => {
    btn.disabled = startingOrBuilding;
  });
}

// ---------------- 本地 BFF 请求 ----------------

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(path, {
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...(init?.headers || {}),
    },
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const detail =
      (data as { detail?: unknown }).detail ??
      (data as { message?: string }).message ??
      `HTTP ${resp.status}`;
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data as T;
}

// ---------------- 预设与首帧图 ----------------

let customImageBase64: string | null = null;

function renderPresets() {
  presetList.innerHTML = "";
  PRESETS.forEach((p, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `chip${idx === 0 ? " active" : ""}`;
    btn.textContent = p.label;
    btn.addEventListener("click", () => {
      promptInput.value = p.prompt;
      imageUrlInput.value = p.url;
      perspectiveSelect.value = p.perspective;
      if (p.resolution) resolutionSelect.value = p.resolution;
      customImageBase64 = null;
      firstFramePreview.src = p.url;
      presetList.querySelectorAll(".chip").forEach((el) => el.classList.remove("active"));
      btn.classList.add("active");
    });
    presetList.appendChild(btn);
  });
}

imageUrlInput.addEventListener("input", () => {
  customImageBase64 = null;
  firstFramePreview.src = imageUrlInput.value.trim();
  presetList.querySelectorAll(".chip").forEach((el) => el.classList.remove("active"));
});

imageFileInput.addEventListener("change", async () => {
  const file = imageFileInput.files?.[0];
  if (!file) return;
  try {
    const dataUri = await normalizeImageToBase64(file);
    customImageBase64 = dataUri;
    firstFramePreview.src = dataUri;
    presetList.querySelectorAll(".chip").forEach((el) => el.classList.remove("active"));
    log(`本地首帧图已加载并居中裁剪为 16:9（原始大小 ${(file.size / 1024).toFixed(0)} KB）`, "success");
  } catch (err) {
    log(`读取本地图片失败：${formatErr(err)}`, "error");
  } finally {
    imageFileInput.value = "";
  }
});

function normalizeImageToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("文件读取失败"));
    reader.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error("图片解码失败"));
      img.onload = () => {
        const targetW = 1280;
        const targetH = 720;
        const targetRatio = targetW / targetH;
        const srcRatio = img.width / img.height;
        let sw = img.width;
        let sh = img.height;
        let sx = 0;
        let sy = 0;
        if (srcRatio > targetRatio) {
          sw = img.height * targetRatio;
          sx = (img.width - sw) / 2;
        } else {
          sh = img.width / targetRatio;
          sy = (img.height - sh) / 2;
        }
        const canvas = document.createElement("canvas");
        canvas.width = targetW;
        canvas.height = targetH;
        const ctx = canvas.getContext("2d");
        if (!ctx) return reject(new Error("Canvas 不可用"));
        ctx.drawImage(img, sx, sy, sw, sh, 0, 0, targetW, targetH);
        resolve(canvas.toDataURL("image/jpeg", 0.92));
      };
      img.src = String(reader.result);
    };
    reader.readAsDataURL(file);
  });
}

async function localAssetToBase64(url: string): Promise<string> {
  const resp = await fetch(url);
  if (!resp.ok) throw new Error(`加载本地图片失败（HTTP ${resp.status}）`);
  const blob = await resp.blob();
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("本地图片转 base64 失败"));
    reader.onload = () => resolve(String(reader.result));
    reader.readAsDataURL(blob);
  });
}

// ---------------- 世界列表 ----------------

interface WorldItem {
  encryptedWorldId: string;
  name?: string | null;
  status: string;
  mode?: number;
  previewUrl?: string | null;
  firstFrame?: string | null;
  resolution?: string | null;
  createdAt?: string;
}

async function refreshWorlds() {
  try {
    const data = await apiFetch<{ items?: WorldItem[] }>("/api/worlds?page=1&pageSize=20");
    const items = (data.items || []).filter((w) => (w.mode ?? 1) === 1);
    worldList.innerHTML = "";
    if (items.length === 0) {
      const empty = document.createElement("div");
      empty.className = "empty-tip";
      empty.textContent = "暂无 1.5 Adventure 世界";
      worldList.appendChild(empty);
      return;
    }
    for (const item of items) {
      const row = document.createElement("div");
      row.className = `world-item${item.encryptedWorldId === currentWorldId ? " current" : ""}`;

      const img = document.createElement("img");
      img.alt = "";
      const preview = item.previewUrl || item.firstFrame || "";
      if (preview) img.src = preview;

      const main = document.createElement("div");
      main.className = "world-item-main";
      const title = document.createElement("div");
      title.className = "world-item-title";
      title.textContent = item.name || `世界 …${item.encryptedWorldId.slice(-6)}`;
      const meta = document.createElement("div");
      meta.className = "world-item-meta";
      const dot = document.createElement("span");
      dot.className = `dot-${item.status === "ready" ? "ready" : item.status === "failed" ? "failed" : "generating"}`;
      const metaText = document.createElement("span");
      metaText.textContent = `${item.status}${item.resolution ? " · " + item.resolution : ""}`;
      meta.append(dot, metaText);
      main.append(title, meta);

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-ghost btn-xs enter-world-btn";
      btn.textContent = "进入";
      btn.disabled = item.status !== "ready" || startingOrBuilding;
      btn.addEventListener("click", () => {
        void enterWorldFlow(item.encryptedWorldId, preview || null);
      });

      row.append(img, main, btn);
      worldList.appendChild(row);
    }
  } catch (err) {
    log(`拉取世界列表失败：${formatErr(err)}`, "error");
  }
}

refreshWorldsBtn.addEventListener("click", () => void refreshWorlds());

// ---------------- 世界构建轮询 ----------------

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

async function waitWorldReady(worldId: string): Promise<string | null> {
  const deadline = Date.now() + 5 * 60 * 1000;
  let attempt = 0;
  while (Date.now() < deadline) {
    const st = await apiFetch<{
      status: string;
      firstFrame?: string | null;
      errorMessage?: string;
      errorCode?: string;
    }>(`/api/worlds/${encodeURIComponent(worldId)}/status`);

    if (st.status === "ready") {
      buildProgress.classList.add("hidden");
      log("世界构建完成（ready）", "success");
      return st.firstFrame || null;
    }
    if (st.status === "failed") {
      buildProgress.classList.add("hidden");
      throw new Error(`世界构建失败：${st.errorCode || ""} ${st.errorMessage || ""}`.trim());
    }
    attempt += 1;
    buildProgress.classList.remove("hidden");
    buildProgress.textContent = `世界构建中… 状态 ${st.status}（已等待约 ${attempt * 4}s，通常 20~40 秒）`;
    await sleep(4000);
  }
  buildProgress.classList.add("hidden");
  throw new Error("等待世界 ready 超时（5 分钟），可稍后在已有世界列表手动进入");
}

// ---------------- Web SDK 会话生命周期 ----------------

async function cleanupTravel(callEnd = true) {
  stopRepeatTimer();
  pressedKeys.clear();
  updateKeyCapHighlight();
  stopElapsedTimer();
  stopInstructPolling();
  currentTravelId = null;
  instrStatusCache.clear();
  instructQueue.replaceChildren();
  unsubscribers.splice(0).forEach((off) => off());

  const current = travel;
  travel = null;
  if (current && callEnd) {
    try {
      await current.end();
    } catch (err) {
      log(`end() 清理告警：${formatErr(err)}`, "warn");
    }
  }
  refreshControlStates();
}

async function enterWorldFlow(encryptedWorldId: string, previewPoster: string | null) {
  if (startingOrBuilding) return;
  if (travel && currentWorldId === encryptedWorldId && (travel.can("sendCommand") || travel.can("sendInstruct"))) {
    log("当前已处于该世界的会话中，无需重复进入（如需重开请先点「结束体验」）", "warn");
    return;
  }
  startingOrBuilding = true;
  refreshControlStates();
  buildProgress.classList.add("hidden");

  try {
    await cleanupTravel(true);
    setStatusPill("prepare");
    setOverlay("正在获取体验凭证并连接实时流…", "申请 ticket 与临时 token → enter-travel → RTC 建流", previewPoster);

    // 1. 业务服务端签发 ticket + 临时 token（主 API Key 不出服务端）
    const session = await apiFetch<{
      ticket: string;
      token: string;
      apiHost: string;
      model: string;
      firstFrame?: string | null;
    }>("/api/travel-session", {
      method: "POST",
      body: JSON.stringify({ encryptedWorldId }),
    });
    log("已获取一次性 ticket 与百炼临时 token（有效期 1800s）");

    // 2. 创建 / 复用 HappyOysterEngine（APIHost 只传裸 host）
    const nextEngineKey = `${session.apiHost}|${session.model}`;
    if (!engine || engineKey !== nextEngineKey) {
      engine = new HappyOysterEngine({
        APIHost: session.apiHost,
        model: session.model,
        token: session.token,
        logLevel: "warn",
        streamReadyTimeout: 45_000,
      });
      engineKey = nextEngineKey;
    } else {
      engine.updateToken(session.token);
    }

    // 3. createTravel：ticket 一次性，videoElement 必须已挂载 DOM
    const maxSec = Number(durationSelect.value);
    const t = engine.createTravel({
      ticket: session.ticket,
      videoElement: video,
      maxExperienceTimeSec: maxSec,
    });
    travel = t;
    currentWorldId = encryptedWorldId;

    unsubscribers.push(
      t.on("statusChanged", (status: TravelStatus) => {
        log(`statusChanged -> ${status}`, status === "running" ? "success" : "info");
        setStatusPill(status);
        refreshControlStates();
        if (status === "running") {
          setOverlay("", "", null, false);
          stageOverlay.classList.add("hidden");
          startElapsedTimer();
        } else if (status === "completed") {
          stopElapsedTimer();
          void cleanupTravel(false).then(() => {
            setStatusPill("idle");
            setOverlay("会话已结束", "可重新进入该世界，或创建新世界");
            log("会话已自然结束并释放", "info");
          });
        }
      }),
      t.on("firstFrameGenerated", (firstFrame) => {
        log("收到首帧 URL 通知");
        if (firstFrame) video.poster = firstFrame;
      }),
      t.on("travelInfoReady", (info) => {
        sessionMeta.textContent = `模型：${info.model || session.model} · 上限 ${info.maxExperienceTimeSec ?? maxSec}s · creationModel=${info.creationModel}`;
        currentTravelId = info.encryptedTravelId;
      }),
      t.onError((err) => {
        log(`运行时错误：${formatErr(err)}`, "error");
      }),
    );

    const result = await t.start();
    currentTravelId = result.encryptedTravelId;
    startInstructPolling();
    log(`进入世界成功（实际体验上限 ${result.maxExperienceTimeSec ?? maxSec}s）`, "success");
    refreshControlStates();
    void refreshWorlds();
  } catch (err) {
    log(`进入世界失败：${formatErr(err)}`, "error");
    await cleanupTravel(true);
    setStatusPill("idle");
    setOverlay("进入失败", formatErr(err), previewPoster);
  } finally {
    startingOrBuilding = false;
    refreshControlStates();
  }
}

createBtn.addEventListener("click", async () => {
  if (startingOrBuilding) return;
  const prompt = promptInput.value.trim();
  if (!prompt) {
    log("请先填写世界 Prompt", "warn");
    return;
  }
  const imageUrl = imageUrlInput.value.trim();
  if (!customImageBase64 && !imageUrl) {
    log("请提供首帧图 URL 或上传一张本地图片", "warn");
    return;
  }

  startingOrBuilding = true;
  refreshControlStates();
  createBtn.textContent = "创建与构建中…";
  try {
    // 本地内置首帧图（/xxx.jpg）上游服务端无法通过公网 URL 拉取，统一转 base64 上传
    let resolvedBase64 = customImageBase64;
    if (!resolvedBase64 && (imageUrl.startsWith("/") || imageUrl.startsWith(window.location.origin))) {
      buildProgress.classList.remove("hidden");
      buildProgress.textContent = "正在读取本地首帧图…";
      resolvedBase64 = await localAssetToBase64(imageUrl);
    }
  
    log("正在提交创建 Adventure 1.5 世界…");
    const created = await apiFetch<{ encryptedWorldId: string; status: string; firstFrame?: string | null }>(
      "/api/worlds",
      {
        method: "POST",
        body: JSON.stringify({
          prompt,
          perspective: perspectiveSelect.value,
          resolution: resolutionSelect.value,
          image_url: resolvedBase64 ? null : imageUrl,
          image_base64: resolvedBase64,
        }),
      },
    );
    currentWorldId = created.encryptedWorldId;
    log(`世界已受理创建（…${created.encryptedWorldId.slice(-8)}，初始状态 ${created.status}）`, "success");
    const poster = created.firstFrame || (!customImageBase64 ? imageUrl : customImageBase64);
    firstFramePreview.src = poster;
    void refreshWorlds();

    const firstFrame = created.status === "ready" ? poster : await waitWorldReady(created.encryptedWorldId);
    startingOrBuilding = false;
    createBtn.textContent = "创建世界并进入体验";
    refreshControlStates();
    await enterWorldFlow(created.encryptedWorldId, firstFrame);
  } catch (err) {
    log(`创建/进入失败：${formatErr(err)}`, "error");
    buildProgress.classList.add("hidden");
    startingOrBuilding = false;
    createBtn.textContent = "创建世界并进入体验";
    refreshControlStates();
  }
});

endBtn.addEventListener("click", async () => {
  endBtn.disabled = true;
  await cleanupTravel(true);
  setStatusPill("idle");
  elapsedLabel.textContent = "未开始";
  sessionMeta.textContent = `模型：${MODEL_ID}`;
  setOverlay("已退出世界", "可再次进入该世界或创建新世界", video.poster || null);
  log("已结束当前 Travel 会话", "info");
});

// Adventure 模式官方不支持 pause / resume，相关入口已移除

soundBtn.addEventListener("click", () => {
  video.muted = !video.muted;
  soundBtn.textContent = video.muted ? "开启声音" : "静音";
  if (!video.muted) void video.play().catch(() => undefined);
});

window.addEventListener("beforeunload", () => {
  if (travel) void travel.end();
});

// ---------------- 实时操控：sendCommand ----------------

type KeyId = "w" | "a" | "s" | "d" | "arrowup" | "arrowdown" | "arrowleft" | "arrowright" | " " | "j" | "k" | "shift";

const CODE_TO_KEY: Record<string, KeyId> = {
  KeyW: "w",
  KeyA: "a",
  KeyS: "s",
  KeyD: "d",
  ArrowUp: "arrowup",
  ArrowDown: "arrowdown",
  ArrowLeft: "arrowleft",
  ArrowRight: "arrowright",
  Space: " ",
  KeyJ: "j",
  KeyK: "k",
  ShiftLeft: "shift",
  ShiftRight: "shift",
};

const pressedKeys = new Set<KeyId>();
let repeatTimer: number | null = null;

function composeCommand(): Required<AdventureCommand> {
  let vertical: "Front" | "Back" | "" = "";
  let horizontal: "Left" | "Right" | "" = "";
  if (pressedKeys.has("w")) vertical = "Front";
  if (pressedKeys.has("s")) vertical = "Back";
  if (pressedKeys.has("a")) horizontal = "Left";
  if (pressedKeys.has("d")) horizontal = "Right";

  const translationMap: Record<string, string> = {
    FrontLeft: "Front_Left",
    FrontRight: "Front_Right",
    BackLeft: "Back_Left",
    BackRight: "Back_Right",
  };
  const rawTrans = `${vertical}${horizontal}`;
  const translation = translationMap[rawTrans] || vertical || horizontal || "None";

  let rVert: "Mouse_Up" | "Mouse_Down" | "" = "";
  let rHoriz: "Left" | "Right" | "" = "";
  if (pressedKeys.has("arrowup")) rVert = "Mouse_Up";
  if (pressedKeys.has("arrowdown")) rVert = "Mouse_Down";
  if (pressedKeys.has("arrowleft")) rHoriz = "Left";
  if (pressedKeys.has("arrowright")) rHoriz = "Right";
  const rawRot = `${rVert}${rHoriz}`;
  const rotMap: Record<string, string> = {
    Mouse_UpLeft: "Mouse_Up_Left",
    Mouse_UpRight: "Mouse_Up_Right",
    Mouse_DownLeft: "Mouse_Down_Left",
    Mouse_DownRight: "Mouse_Down_Right",
  };
  const rotation = rotMap[rawRot] || rVert || rHoriz || "None";

  // Adventure 1.5 官方交互动作枚举：全大写、区分大小写，非法值会被模型静默忽略
  let interaction = "None";
  for (const k of pressedKeys) {
    if (k === " ") interaction = "JUMP";
    if (k === "j") interaction = "ATTACK";
    if (k === "k") interaction = "WAVE";
    if (k === "shift") interaction = "SPRINT";
  }

  return { translation, rotation, interaction };
}

let lastCmdErrorAt = 0;
function sendActiveCommand() {
  if (!travel || !travel.can("sendCommand")) return;
  void travel.sendCommand(composeCommand()).catch((err) => {
    const now = Date.now();
    if (now - lastCmdErrorAt > 3000) {
      lastCmdErrorAt = now;
      log(`sendCommand 失败：${formatErr(err)}`, "warn");
    }
  });
}

function startRepeatTimer() {
  if (repeatTimer !== null) return;
  // SDK 内部约每 42ms 合并节流一次；按住期间每 50ms 重发当前完整指令
  repeatTimer = window.setInterval(() => {
    if (pressedKeys.size === 0) {
      stopRepeatTimer();
      return;
    }
    sendActiveCommand();
  }, 50);
}

function stopRepeatTimer() {
  if (repeatTimer !== null) {
    window.clearInterval(repeatTimer);
    repeatTimer = null;
  }
}

function updateKeyCapHighlight() {
  document.querySelectorAll<HTMLButtonElement>(".key-cap[data-key]").forEach((el) => {
    el.classList.toggle("active", pressedKeys.has(el.dataset.key as KeyId));
  });
}

function pressKey(key: KeyId) {
  if (!travel?.can("sendCommand") || pressedKeys.has(key)) return;
  pressedKeys.add(key);
  updateKeyCapHighlight();
  sendActiveCommand();
  startRepeatTimer();
}

function releaseKey(key: KeyId) {
  if (!pressedKeys.has(key)) return;
  pressedKeys.delete(key);
  updateKeyCapHighlight();
  if (pressedKeys.size === 0) {
    stopRepeatTimer();
  }
  // 松开后（包括全部松开时）显式发送最新指令 / None 复位，避免角色停不下来
  sendActiveCommand();
}

function isFormTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  return Boolean(target.closest("input, textarea, select, [contenteditable='true']"));
}

window.addEventListener("keydown", (e) => {
  if (isFormTarget(e.target)) return;
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const key = CODE_TO_KEY[e.code];
  if (!key) return;
  e.preventDefault();
  if (!e.repeat) pressKey(key);
});

window.addEventListener("keyup", (e) => {
  const key = CODE_TO_KEY[e.code];
  if (!key) return;
  e.preventDefault();
  releaseKey(key);
});

window.addEventListener("blur", () => {
  if (pressedKeys.size === 0) return;
  pressedKeys.clear();
  stopRepeatTimer();
  updateKeyCapHighlight();
  sendActiveCommand();
});

document.querySelectorAll<HTMLButtonElement>(".key-cap[data-key]").forEach((btn) => {
  const key = btn.dataset.key as KeyId;
  btn.addEventListener("pointerdown", (e) => {
    e.preventDefault();
    btn.setPointerCapture(e.pointerId);
    pressKey(key);
  });
  const release = () => releaseKey(key);
  btn.addEventListener("pointerup", release);
  btn.addEventListener("pointercancel", release);
});

// ---------------- 自由文本指令：sendInstruct ----------------

async function sendInstructText(content: string) {
  const text = content.trim();
  if (!text) return;
  if (!travel?.can("sendInstruct")) {
    log("当前会话不支持或未就绪 sendInstruct（需 running 或 paused 状态）", "warn");
    return;
  }
  instructSendBtn.disabled = true;
  try {
    await travel.sendInstruct({ content: text });
    log(`已发送文本指令：「${text}」`, "success");
    instructInput.value = "";
  } catch (err) {
    log(`sendInstruct 失败：${formatErr(err)}`, "error");
  } finally {
    refreshControlStates();
  }
}

document.querySelectorAll<HTMLButtonElement>(".extra-action-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const action = btn.dataset.action || "";
    if (!travel?.can("sendCommand") || !action) {
      log("当前不在 running 状态，无法发送动作", "warn");
      return;
    }
    // 单次交互动作：先携带当前方向发送动作值，约 400ms 后复位 interaction 为 None
    const base = composeCommand();
    void travel.sendCommand({ ...base, interaction: action }).catch((err) => {
      log(`发送动作 ${action} 失败：${formatErr(err)}`, "warn");
    });
    window.setTimeout(() => {
      if (travel?.can("sendCommand")) {
        void travel.sendCommand(composeCommand()).catch(() => undefined);
      }
    }, 400);
    log(`已发送单次动作：${action}`);
  });
});

// ---------------- sendInstruct 队列与生效区间轮询 ----------------

interface UserInstruction {
  instruction: string;
  status: string;
  relativeStartTimeMs?: number | null;
  relativeEndTimeMs?: number | null;
}

const INSTR_STATUS_TEXT: Record<string, string> = {
  UNEXECUTED: "排队/解析中",
  EXECUTED: "已发布",
  DEPRECATED: "已跳过/作废",
  DELETED: "已删除",
  FAILED: "执行失败",
  UNKNOWN: "确认中",
};

function formatInstrBadge(u: UserInstruction): string {
  if (u.status === "EXECUTED" && u.relativeStartTimeMs != null && u.relativeEndTimeMs != null) {
    return `已发布 · ${(u.relativeStartTimeMs / 1000).toFixed(1)}~${(u.relativeEndTimeMs / 1000).toFixed(1)}s 生效`;
  }
  return INSTR_STATUS_TEXT[u.status] || u.status;
}

async function pollInstructQueue() {
  if (!currentTravelId || instructPollInFlight) return;
  instructPollInFlight = true;
  try {
    const data = await apiFetch<{ userInstructions?: UserInstruction[] | null }>(
      `/api/travels/${encodeURIComponent(currentTravelId)}/status`,
    );
    const list = (data.userInstructions || []).filter((u) => u.status !== "DELETED").slice(-4);
    instructQueue.replaceChildren();
    for (const u of list) {
      const row = document.createElement("div");
      row.className = "instr-item";
      const text = document.createElement("span");
      text.className = "instr-text";
      text.textContent = u.instruction;
      text.title = u.instruction;
      const badge = document.createElement("span");
      badge.className = `instr-badge ${u.status}`;
      badge.textContent = formatInstrBadge(u);
      row.append(text, badge);
      instructQueue.appendChild(row);
    }

    // 状态变化时打日志（以列表下标+文本定位记录）
    (data.userInstructions || []).forEach((u, idx) => {
      const key = `${idx}:${u.instruction}`;
      const prev = instrStatusCache.get(key);
      if (prev !== u.status) {
        instrStatusCache.set(key, u.status);
        if (u.status === "EXECUTED") {
          const range =
            u.relativeStartTimeMs != null && u.relativeEndTimeMs != null
              ? `${(u.relativeStartTimeMs / 1000).toFixed(1)}s ~ ${(u.relativeEndTimeMs / 1000).toFixed(1)}s`
              : "待确认区间";
          log(`指令「${u.instruction}」已发布到推理，预计在本局 ${range} 生效（画面还需叠加 RTC 传输延迟）`, "success");
        } else if (u.status === "DEPRECATED") {
          log(`指令「${u.instruction}」被跳过/作废（DEPRECATED：模型判定当前场景无需改动或会话状态已变）`, "warn");
        } else if (u.status === "FAILED") {
          log(`指令「${u.instruction}」执行失败（FAILED）`, "error");
        }
      }
    });
  } catch {
    // 轮询失败不刷屏，静默等下一轮
  } finally {
    instructPollInFlight = false;
  }
}

function startInstructPolling() {
  stopInstructPolling();
  void pollInstructQueue();
  instructPollTimer = window.setInterval(() => void pollInstructQueue(), 3000);
}

function stopInstructPolling() {
  if (instructPollTimer !== null) {
    window.clearInterval(instructPollTimer);
    instructPollTimer = null;
  }
}

instructForm.addEventListener("submit", (e) => {
  e.preventDefault();
  void sendInstructText(instructInput.value);
});

document.querySelectorAll<HTMLButtonElement>(".quick-instructs .chip").forEach((btn) => {
  btn.addEventListener("click", () => {
    const text = btn.dataset.instruct || "";
    instructInput.value = text;
    void sendInstructText(text);
  });
});

// ---------------- 计时器与初始化 ----------------

function startElapsedTimer() {
  stopElapsedTimer();
  runStartedAt = Date.now();
  const update = () => {
    const sec = Math.floor((Date.now() - runStartedAt) / 1000);
    elapsedLabel.textContent = `已体验 ${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, "0")}`;
  };
  update();
  elapsedTimer = window.setInterval(update, 1000);
}

function stopElapsedTimer() {
  if (elapsedTimer !== null) {
    window.clearInterval(elapsedTimer);
    elapsedTimer = null;
  }
}

$("clear-log-btn").addEventListener("click", () => {
  logBox.innerHTML = "";
});

renderPresets();
promptInput.value = PRESETS[0].prompt;
imageUrlInput.value = PRESETS[0].url;
if (PRESETS[0].resolution) resolutionSelect.value = PRESETS[0].resolution;
firstFramePreview.src = PRESETS[0].url;
refreshControlStates();
log("Demo 已就绪，正在加载已有世界列表…");
void refreshWorlds();
