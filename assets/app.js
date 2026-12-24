/* ZMTTS — thư viện nghe thử giọng đọc AI. Dữ liệu giọng và tên ngôn ngữ trong data/ */
(() => {
  "use strict";

  let languages = {};
  const languageName = (code) => languages[code] || code;
  const USE_CASE_LABELS = {
    news_history: "Thời sự · Điều tra · Lịch sử",
    mindset_story: "Tâm lý · Chữa lành · Sách",
    tech_finance_edu: "Công nghệ · Tài chính · Khoa học",
    viral_entertainment: "Giải trí · Thể thao · Viral",
    character_acting: "Nhân vật · Phim",
    conversational: "Đời thường · Đối thoại",
    child_novelty: "Thiếu nhi · Đặc biệt",
  };
  const USE_CASE_SHORT = {
    news_history: "Thời sự · Điều tra",
    mindset_story: "Tâm lý · Sách",
    tech_finance_edu: "Công nghệ · Khoa học",
    viral_entertainment: "Giải trí · Viral",
    character_acting: "Nhân vật · Phim",
    conversational: "Đời thường · Đối thoại",
    child_novelty: "Thiếu nhi · Đặc biệt",
  };
  const GENDER_LABELS = { male: "Nam", female: "Nữ" };
  const useCaseLabel = (code) => USE_CASE_LABELS[code] || code;
  const useCaseShort = (code) => USE_CASE_SHORT[code] || USE_CASE_LABELS[code] || code;

  function enrichCloudVoice(voice) {
    if (voice.useCase && voice.tone) return voice;
    const h = `${voice.name || ""} ${voice.description || ""}`.toLowerCase();
    let useCase = voice.useCase;
    if (!useCase) {
      if (/documentar|news|journalis|investigat|crime|mystery|histor|military|anchor|serious/.test(h)) useCase = "news_history";
      else if (/audiobook|meditat|mindful|sleep|healing|soothing|gentle|philosoph|storytell|warm|calm/.test(h)) useCase = "mindset_story";
      else if (/e-learning|educat|tutor|explainer|corporate|finance|business|science|technic|clear/.test(h)) useCase = "tech_finance_edu";
      else if (/commercial|promo|ads\b|tiktok|reels|shorts|youtube|social media|upbeat|energetic|sport/.test(h)) useCase = "viral_entertainment";
      else if (/character|animat|anime|cartoon|gaming|villain|roleplay|dramatic/.test(h)) useCase = "character_acting";
      else useCase = "conversational";
    }
    let tone = voice.tone;
    if (!tone) {
      const hits = ["deep", "warm", "calm", "soothing", "gentle", "clear", "crisp", "authoritative", "natural", "friendly", "energetic", "upbeat", "playful", "expressive"]
        .filter((w) => h.includes(w)).slice(0, 3);
      tone = hits.length ? hits.join(", ") : "natural, clear";
    }
    return { ...voice, useCase, tone };
  }
  const DATA_URL = "data/voices.json";
  const details = new Map();
  const PAGE_SIZE = 48;
  const sources = document.querySelectorAll("[data-source]");
  const status = document.getElementById("catalog-status");
  const more = document.getElementById("more");
  let offline, cloud, requestId = 0;
  let source = "all";
  const includesCloud = () => source !== "offline";
  // A local MP3 does not change the original provider.
  const fromElevenLabs = voice => voice.source === "elevenlabs";


  const catalogCache = new Map();
  async function json(url) {
    // Revalidate via HTTP on reload. Keep only the latest language pages in memory.
    if (catalogCache.has(url)) return catalogCache.get(url);
    const request = fetchJson(url).catch(error => {
      catalogCache.delete(url);
      throw error;
    });
    if (catalogCache.size >= 6) catalogCache.delete(catalogCache.keys().next().value);
    catalogCache.set(url, request);
    return request;
  }

  async function fetchJson(url) {
    const response = await fetch(url, { cache: "no-cache" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    return response.json();
  }

  function loadDetails(code) {
    if (!details.has(code)) {
      const request = fetch(`data/voices/${code}.json`)
        .then((response) => {
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          return response.json();
        })
        .then(({ voices }) => new Map(voices.map((voice) => [voice.id, voice])))
        .catch((error) => {
          details.delete(code);
          throw error;
        });
      details.set(code, request);
    }
    return details.get(code);
  }

  const SPEEDS = [0.75, 1, 1.25, 1.5];
  const ICON_PLAY = "▶";
  const ICON_PAUSE = "❚❚";

  const el = {
    grid: document.getElementById("grid"),
    empty: document.getElementById("empty"),
    facets: document.getElementById("facets"),
    search: document.getElementById("search"),
    sort: document.getElementById("sort"),
    resultCount: document.getElementById("result-count"),
    resetFilters: document.getElementById("reset-filters"),
    sidebar: document.getElementById("sidebar"),
    menuToggle: document.getElementById("menu-toggle"),
    themeToggle: document.getElementById("theme-toggle"),
    themeIconSun: document.getElementById("theme-icon-sun"),
    themeIconMoon: document.getElementById("theme-icon-moon"),
    backToTop: document.getElementById("back-to-top"),
    player: document.getElementById("player"),
    playerName: document.getElementById("player-name"),
    playerMeta: document.getElementById("player-meta"),
    audio: document.getElementById("audio"),
    toggle: document.getElementById("toggle"),
    prev: document.getElementById("prev"),
    next: document.getElementById("next"),
    seek: document.getElementById("seek"),
    timeNow: document.getElementById("time-now"),
    timeTotal: document.getElementById("time-total"),
    speed: document.getElementById("speed"),
    volume: document.getElementById("volume"),
    closePlayer: document.getElementById("close-player"),
  };

  const state = {
    voices: [],
    visible: [],
    filters: { query: "", language: null, useCase: null },
    sort: "name",
    currentId: null,
    speedIndex: 1,
    isSeeking: false,
  };

  /* ---------- tiện ích ---------- */

  const normalize = (text) =>
    text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[đĐ]/g, "d").toLowerCase();

  const formatTime = (seconds) => {
    if (!Number.isFinite(seconds)) return "0:00";
    const total = Math.floor(seconds);
    return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
  };

  const findVoice = (id) => state.voices.find((voice) => voice.id === id) || null;

  /** Chặn HTML lạ trong tên giọng / kịch bản trước khi chèn vào DOM. */
  const escapeHtml = (text) =>
    String(text).replace(/[&<>"']/g, (char) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[char]));

  /* ---------- lọc & sắp xếp ---------- */

  function applyFilters() {
    const { query, language, useCase } = state.filters;
    const needle = normalize(query.trim());

    state.visible = state.voices.filter((voice) => {
      if (language && voice.language !== language) return false;
      if (useCase && voice.useCase !== useCase) return false;
      if (needle && !normalize(voice.name).includes(needle)
          && !voice.providerId?.toLowerCase().includes(needle)
          && !normalize(useCaseLabel(voice.useCase || "")).includes(needle)
          && !normalize(voice.tone || "").includes(needle)) return false;
      return true;
    });

    const sorters = {
      name: (a, b) => a.name.localeCompare(b.name, "vi"),
      "duration-desc": (a, b) => b.duration - a.duration,
      "duration-asc": (a, b) => a.duration - b.duration,
    };
    state.visible.sort(sorters[state.sort]);
  }

  /* ---------- menu bộ lọc ---------- */

  function countBy(key) {
    const counts = new Map();
    state.voices.forEach((voice) => {
      counts.set(voice[key], (counts.get(voice[key]) || 0) + 1);
    });
    return counts;
  }

  let facetTop = null;
  function rememberFacets() {
    if (el.facets.clientHeight && el.facets.childElementCount) facetTop = el.facets.scrollTop;
  }

  function restoreFacets() {
    if (!el.facets.clientHeight) return;
    if (facetTop !== null) el.facets.scrollTop = facetTop;
    else {
      const selected = el.facets.querySelector('[aria-pressed="true"]');
      if (selected) {
        const panel = el.facets.getBoundingClientRect();
        const item = selected.getBoundingClientRect();
        if (item.top < panel.top || item.bottom > panel.bottom)
          el.facets.scrollTop += item.top - panel.top - (panel.height - item.height) / 2;
      }
    }
    rememberFacets();
  }

  const closeSidebar = () => {
    rememberFacets();
    el.sidebar.classList.remove("is-open");
    el.menuToggle.setAttribute("aria-expanded", "false");
  };

  function buildFacet(title, key, entries) {
    const section = document.createElement("section");
    section.className = "facet";
    section.innerHTML = `<h2>${title}</h2>`;

    const makeButton = (value, label, count) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "facet-item";
      button.setAttribute("aria-pressed", String(state.filters[key] === value));
      button.innerHTML = `<span>${escapeHtml(label)}</span><span class="count">${count}</span>`;
      button.addEventListener("click", () => {
        rememberFacets();
        if (includesCloud()) {
          closeSidebar();
          if (value !== state.filters.language) selectCatalog(source, value);
          return;
        }
        state.filters[key] = state.filters[key] === value ? null : value;
        renderFacets();
        renderGrid();
        closeSidebar();
      });
      return button;
    };

    if (!includesCloud()) section.appendChild(makeButton(null, "Tất cả", state.voices.length));
    entries.forEach(([value, count]) => {
      section.appendChild(makeButton(value, languageName(value), count));
    });
    return section;
  }

  function renderFacets() {
    const totals = countBy("language");
    if (includesCloud()) {
      totals.clear();
      if (source === "all") {
        for (const voice of offline.voices) {
          if (!fromElevenLabs(voice)) totals.set(voice.language, (totals.get(voice.language) || 0) + 1);
        }
      }
      for (const { code, count } of cloud.labels)
        totals.set(code, (totals.get(code) || 0) + count);
    }
    const counts = [...totals].sort(([a], [b]) => languageName(a).localeCompare(languageName(b), "vi"));
    const sections = [];
    const topicCounts = [...countBy("useCase")].filter(([k]) => Boolean(k))
      .sort(([a], [b]) => Object.keys(USE_CASE_LABELS).indexOf(a) - Object.keys(USE_CASE_LABELS).indexOf(b));
    if (topicCounts.length) {
      const topicSection = document.createElement("section");
      topicSection.className = "facet";
      topicSection.innerHTML = `<h2>Chủ đề / Chất giọng</h2>`;
      const addTopicBtn = (val, label, cnt) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "facet-item";
        btn.title = label;
        btn.setAttribute("aria-pressed", String(state.filters.useCase === val));
        btn.innerHTML = `<span>${escapeHtml(val ? useCaseShort(val) : label)}</span><span class="count">${cnt}</span>`;
        btn.addEventListener("click", () => {
          rememberFacets();
          state.filters.useCase = state.filters.useCase === val ? null : val;
          renderFacets();
          renderGrid();
          closeSidebar();
        });
        topicSection.appendChild(btn);
      };
      addTopicBtn(null, "Mọi chủ đề", state.voices.length);
      topicCounts.forEach(([val, cnt]) => addTopicBtn(val, useCaseLabel(val), cnt));
      sections.push(topicSection);
    }
    sections.push(buildFacet("Ngôn ngữ", "language", counts));
    el.facets.replaceChildren(...sections);
    restoreFacets();
  }

  /* ---------- danh sách giọng ---------- */

  function createCard(voice) {
    const isActive = voice.id === state.currentId;
    const card = document.createElement("article");
    card.className = `card${isActive ? " is-active" : ""}`;
    card.dataset.id = voice.id;

    const genderLabel = GENDER_LABELS[voice.gender] || voice.gender;
    const meta = [languageName(voice.language), genderLabel, voice.accent,
      voice.duration ? formatTime(voice.duration) : null].filter(Boolean);
    const topicBadge = voice.useCase ? useCaseShort(voice.useCase) : (voice.category || "Đa dụng");
    const toneText = voice.tone || "";
    const copyTarget = voice.providerId || voice.id;
    const hasLocalDemo = (!voice.providerId || voice.audio?.startsWith("audio/"))
      && Boolean(voice.script || (voice.script == null && voice.hasScript !== false));
    const name = escapeHtml(voice.name);
    const scriptId = `script-${voice.id}`;

    card.innerHTML = `
      <div class="card-top">
        <button class="card-play" type="button" aria-label="Nghe thử ${name}">${isActive && !el.audio.paused ? ICON_PAUSE : ICON_PLAY}</button>
        <div class="card-title">
          <h3 title="${name}">${name}</h3>
          <div class="sub" title="${escapeHtml(meta.join(" · "))}">${escapeHtml(meta.join(" · "))}</div>
        </div>
      </div>
      <div class="card-traits">
        <span class="topic-pill" title="${escapeHtml(useCaseLabel(voice.useCase || topicBadge))}">${escapeHtml(topicBadge)}</span>
        <span class="tone-label" title="${escapeHtml(toneText)}">${escapeHtml(toneText)}</span>
      </div>
      <div class="card-foot">
        ${hasLocalDemo
          ? `<button class="script-toggle" type="button" aria-expanded="false" aria-controls="${scriptId}">Xem kịch bản demo</button>`
          : `<span class="script-placeholder">Bản nghe thử</span>`}
        <button type="button" class="copy-id-btn" title="ID: ${escapeHtml(copyTarget)}">Sao chép ID</button>
      </div>
      ${hasLocalDemo ? `<p class="script" id="${scriptId}" hidden>${escapeHtml(voice.script || "")}</p>` : ""}`;

    card.querySelector(".card-play")?.addEventListener("click", () => playVoice(voice.id));

    const copyBtn = card.querySelector(".copy-id-btn");
    if (copyBtn) {
      copyBtn.onclick = async () => {
        try {
          await navigator.clipboard.writeText(copyTarget);
          copyBtn.textContent = "Đã sao chép";
        } catch {
          copyBtn.textContent = copyTarget;
        }
        setTimeout(() => { copyBtn.textContent = "Sao chép ID"; }, 1800);
      };
    }

    const scriptToggle = card.querySelector("[aria-controls]");
    if (scriptToggle) {
      scriptToggle.addEventListener("click", async () => {
        const script = card.querySelector(".script");
        const willShow = script.hidden;
        if (willShow && !script.textContent) {
          scriptToggle.disabled = true;
          try {
            const rows = await loadDetails(voice.language);
            script.textContent = rows.get(voice.id)?.script || "";
          } catch {
            scriptToggle.textContent = "Thử tải lại kịch bản";
            return;
          } finally {
            scriptToggle.disabled = false;
          }
        }
        script.hidden = !willShow;
        scriptToggle.setAttribute("aria-expanded", String(willShow));
        scriptToggle.textContent = willShow ? "Ẩn kịch bản" : "Xem kịch bản demo";
      });
    }
    return card;
  }

  function renderGrid() {
    applyFilters();
    el.grid.replaceChildren();
    appendBatch();
    el.empty.hidden = state.visible.length > 0;
    el.resultCount.textContent = `${state.visible.length} giọng${
      state.visible.length !== state.voices.length ? ` / ${state.voices.length}` : ""
    }`;
  }

  function appendBatch() {
    const start = el.grid.childElementCount;
    const rows = state.visible.slice(start, start + PAGE_SIZE);
    el.grid.append(...rows.map(createCard));
    const shown = el.grid.childElementCount;
    more.hidden = shown >= state.visible.length;
    document.getElementById("shown").textContent = `Đã hiện ${shown} / ${state.visible.length} giọng`;
  }

  function refreshPlayButtons() {
    const isPlaying = !el.audio.paused;
    el.toggle.textContent = isPlaying ? ICON_PAUSE : ICON_PLAY;
    el.grid.querySelectorAll(".card").forEach((card) => {
      const isActive = card.dataset.id === state.currentId;
      card.classList.toggle("is-active", isActive);
      const button = card.querySelector(".card-play");
      if (button) button.textContent = isActive && isPlaying ? ICON_PAUSE : ICON_PLAY;
    });
  }

  /* ---------- trình phát ---------- */

  function startPlayback() {
    el.audio.play().catch(error => {
      if (error.name === "NotAllowedError" && state.currentId) {
        el.playerMeta.textContent = "Nhấn phát để nghe tiếp";
        refreshPlayButtons();
      }
    });
  }

  function playVoice(id, resume = null) {
    if (id === state.currentId) {
      if (el.audio.paused) startPlayback(); else el.audio.pause();
      return;
    }

    const voice = findVoice(id);
    if (!voice?.audio) return;

    state.currentId = id;
    el.audio.preload = "metadata";
    el.audio.src = voice.audio;
    el.audio.onloadedmetadata = () => {
      if (state.currentId !== id) return;
      if (resume?.time > 0 && resume.time < el.audio.duration) el.audio.currentTime = resume.time;
      el.audio.playbackRate = SPEEDS[state.speedIndex];
    };
    el.audio.playbackRate = SPEEDS[state.speedIndex];
    el.seek.value = "0";
    el.timeNow.textContent = "0:00";
    if (!resume || resume.playing) startPlayback();

    el.player.hidden = false;
    document.body.classList.add("has-player");
    el.playerName.textContent = voice.name;
    el.playerMeta.textContent = languageName(voice.language);
    el.timeTotal.textContent = formatTime(voice.duration);
    history.replaceState(null, "", voice.providerId ? location.pathname + location.search : `#${id}`);
    refreshPlayButtons();
  }

  function step(offset) {
    const playable = state.visible.filter(v => v.audio);
    if (!playable.length) return;
    const current = playable.findIndex(v => v.id === state.currentId);
    const next = playable[(current + offset + playable.length) % playable.length];
    const index = state.visible.indexOf(next);
    while (el.grid.childElementCount <= index) appendBatch();
    playVoice(next.id);
  }

  function bindPlayer() {
    el.toggle.addEventListener("click", () => {
      if (el.audio.paused) startPlayback(); else el.audio.pause();
    });
    el.prev.addEventListener("click", () => step(-1));
    el.next.addEventListener("click", () => step(1));
    el.audio.addEventListener("error", () => {
      if (state.currentId) el.playerMeta.textContent = "Không tải được bản nghe thử";
    });
    el.audio.addEventListener("play", () => {
      const voice = findVoice(state.currentId);
      if (voice) el.playerMeta.textContent = languageName(voice.language);
      refreshPlayButtons();
    });
    el.audio.addEventListener("pause", refreshPlayButtons);
    el.audio.addEventListener("ended", () => {
      if (state.visible.some(v => v.audio && v.id !== state.currentId)) step(1);
    });

    el.audio.addEventListener("loadedmetadata", () => {
      el.timeTotal.textContent = formatTime(el.audio.duration);
    });

    el.audio.addEventListener("timeupdate", () => {
      if (state.isSeeking || !Number.isFinite(el.audio.duration)) return;
      el.seek.value = String((el.audio.currentTime / el.audio.duration) * 100);
      el.timeNow.textContent = formatTime(el.audio.currentTime);
    });

    el.seek.addEventListener("input", () => {
      state.isSeeking = true;
      if (Number.isFinite(el.audio.duration)) {
        el.timeNow.textContent = formatTime((Number(el.seek.value) / 100) * el.audio.duration);
      }
    });

    el.seek.addEventListener("change", () => {
      if (Number.isFinite(el.audio.duration)) {
        el.audio.currentTime = (Number(el.seek.value) / 100) * el.audio.duration;
      }
      state.isSeeking = false;
    });

    el.volume.addEventListener("input", () => {
      el.audio.volume = Number(el.volume.value);
    });

    el.speed.addEventListener("click", () => {
      state.speedIndex = (state.speedIndex + 1) % SPEEDS.length;
      el.audio.playbackRate = SPEEDS[state.speedIndex];
      el.speed.textContent = `${SPEEDS[state.speedIndex]}×`;
    });

    el.closePlayer.addEventListener("click", () => {
      el.audio.pause();
      el.player.hidden = true;
      document.body.classList.remove("has-player");
      state.currentId = null;
      el.audio.onloadedmetadata = null;
      el.audio.removeAttribute("src");
      el.audio.load();
      history.replaceState(null, "", location.pathname);
      refreshPlayButtons();
    });
  }

  /* ---------- điều khiển chung ---------- */

  function bindControls() {
    for (const button of sources) {
      button.onclick = () => {
        const next = button.dataset.source;
        if (next === source) return;
        const code = state.filters.language;
        selectCatalog(next, next === "offline" ? code :
          (next === "all" || cloud?.labels.some(item => item.code === code)) && code ? code : "vi");
      };
    }
    document.getElementById("load-more").onclick = appendBatch;
    if ("IntersectionObserver" in window) {
      const observer = new IntersectionObserver(([entry]) => {
        if (entry.isIntersecting && !more.hidden) appendBatch();
      }, { rootMargin: "600px 0px" });
      observer.observe(more);
    }
    let searchTimer;
    el.search.addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => {
        if (el.search.disabled) return;
        state.filters.query = el.search.value;
        renderGrid();
      }, 120);
    });

    el.sort.addEventListener("change", () => {
      state.sort = el.sort.value;
      renderGrid();
    });

    el.resetFilters.addEventListener("click", () => {
      if (includesCloud()) {
        closeSidebar();
        selectCatalog(source, "vi");
        return;
      }
      state.filters = { query: "", language: null, useCase: null };
      el.search.value = "";
      renderFacets();
      renderGrid();
      closeSidebar();
    });

    el.menuToggle.addEventListener("click", () => {
      rememberFacets();
      const isOpen = el.sidebar.classList.toggle("is-open");
      if (isOpen) restoreFacets();
      el.menuToggle.setAttribute("aria-expanded", String(isOpen));
    });

    const syncThemeIcon = () => {
      const isLight = document.documentElement.dataset.theme === "light";
      el.themeIconSun.toggleAttribute("hidden", isLight);
      el.themeIconMoon.toggleAttribute("hidden", !isLight);
      el.themeToggle.setAttribute("aria-pressed", String(isLight));
      el.themeToggle.title = isLight ? "Chuyển sang giao diện tối" : "Chuyển sang giao diện sáng";
    };
    syncThemeIcon();

    el.themeToggle.addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
      if (next === "light") document.documentElement.dataset.theme = "light";
      else delete document.documentElement.dataset.theme;
      try { localStorage.setItem("zmtts-theme", next); } catch (_) {}
      syncThemeIcon();
    });

    const syncBackToTop = () => {
      el.backToTop.classList.toggle("is-visible", window.scrollY > 300);
    };
    window.addEventListener("scroll", syncBackToTop, { passive: true });
    syncBackToTop();

    el.backToTop.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: "smooth" });
    });

    document.addEventListener("keydown", (event) => {
      const inField = /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName);
      if (event.key === "/" && !inField) {
        event.preventDefault();
        el.search.focus();
      } else if (event.key === " " && !inField && state.currentId) {
        event.preventDefault();
        el.toggle.click();
      } else if (event.key === "Escape" && inField) {
        el.search.blur();
      }
    });
  }

  /* ---------- khởi động ---------- */

  async function selectCatalog(next, code, saved = null) {
    const seq = ++requestId;
    rememberFacets();
    if (saved || next !== source) facetTop = Number.isFinite(saved?.facetTop) ? saved.facetTop : null;
    if (state.currentId) el.closePlayer.click();
    window.scrollTo(0, 0);
    source = next;
    sources.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.source === next)));
    state.filters = { query: "", language: code, useCase: null };
    state.voices = [];
    state.visible = [];
    state.sort = el.sort.value = "name";
    el.search.value = "";
    el.search.placeholder = includesCloud() ? "Tìm tên, ID…" : "Tìm giọng theo tên… (nhấn /)";
    el.search.disabled = true;
    document.getElementById("sorting").hidden = includesCloud();
    const info = document.getElementById("catalog-info");
    info.textContent = "";
    el.grid.replaceChildren();
    el.facets.replaceChildren();
    if (!saved) storeView({source, language: code, facetTop, volume: el.audio.volume, speed: state.speedIndex});
    el.resultCount.textContent = "";
    more.hidden = el.empty.hidden = true;
    status.hidden = false;
    status.textContent = "Đang tải danh sách giọng…";
    try {
      offline ??= await json(DATA_URL);
      if (seq !== requestId) return;
      languages = offline.languageNames || {};
      if (next === "offline" && !Object.hasOwn(languages, code)) code = null;
      state.filters.language = code;
      const local = offline.voices
        .filter(v => next === "offline" ? !fromElevenLabs(v) : v.language === code)
        .map(v => ({ ...v, engine: "zmai" }));
      state.voices = next === "elevenlabs" ? [] : local;
      if (includesCloud()) {
        cloud ??= { labels: await json("data/elevenlabs/languages.json") };
        if (seq !== requestId) return;
        const labels = Object.fromEntries(cloud.labels.map(item => [item.code, item.name]));
        languages = next === "all" ? { ...labels, ...languages } : labels;
        if (!Object.hasOwn(languages, code) && code !== "vi") return selectCatalog(next, "vi");
        if (labels[code]) {
          const data = await json("data/elevenlabs/voices/" + encodeURIComponent(code) + ".json");
          if (seq !== requestId) return;
          const imported = new Map(local.filter(v => v.providerId).map(v => [v.providerId, v]));
          const ids = new Set();
          const urls = new Set();
          for (const voice of data.voices) {
            if (!voice.audio || ids.has(voice.providerId) || urls.has(voice.audio)) continue;
            ids.add(voice.providerId);
            urls.add(voice.audio);
            const native = imported.get(voice.providerId);
            if (native && next === "all") continue;
            state.voices.push(enrichCloudVoice({ ...voice, ...native, source: "elevenlabs", engine: "zmai" }));
          }
        }
        renderFacets();
        info.textContent = languageName(code);
      } else {
        renderFacets();
      }
      const scope = { all: "Tất cả nguồn", offline: "ZMTTS", elevenlabs: "ElevenLabs" };
      document.getElementById("subtitle").textContent =
        scope[next] + " · " + Object.keys(languages).length + " ngôn ngữ";
      el.search.disabled = false;
      status.hidden = true;
      if (saved) {
        state.filters.query = el.search.value = typeof saved.query === "string" ? saved.query : "";
        if (next === "offline" && [...el.sort.options].some(o => o.value === saved.sort))
          state.sort = el.sort.value = saved.sort;
      }
      renderGrid();
      if (saved) restoreView(saved);
      scheduleSave();
    } catch (error) {
      if (seq !== requestId) return;
      if (next === "all" && state.voices.length) {
        el.search.disabled = false;
        renderGrid();
      }
      status.textContent = state.voices.length ? "Chỉ tải được giọng offline. " : "Không tải được danh sách giọng. ";
      const retry = document.createElement("button");
      retry.type = "button";
      retry.className = "chip-btn";
      retry.textContent = "Thử lại";
      retry.onclick = () => selectCatalog(next, code);
      status.append(retry);
    }
  }

  const VIEW_KEY = "zmtts-view-v1";
  let saveTimer;
  function readView() {
    try {
      const saved = JSON.parse(sessionStorage.getItem(VIEW_KEY) || localStorage.getItem(VIEW_KEY));
      if (saved && [...sources].some(b => b.dataset.source === saved.source)) return saved;
    } catch {}
    return null;
  }

  function saveView() {
    clearTimeout(saveTimer);
    saveTimer = null;
    if (el.search.disabled || !state.voices.length) return;
    const rect = el.grid.getBoundingClientRect();
    const anchor = document.elementFromPoint(rect.left + 30, Math.round(innerHeight / 2))?.closest(".card");
    rememberFacets();
    storeView({
      anchor: anchor?.dataset.id, top: anchor?.getBoundingClientRect().top,
      source, language: state.filters.language, query: el.search.value, sort: state.sort,
      shown: el.grid.childElementCount, y: window.scrollY, facetTop,
      menuOpen: el.sidebar.classList.contains("is-open"),
      id: state.currentId, time: el.audio.currentTime, playing: !el.audio.paused && !el.audio.ended,
      volume: el.audio.volume, speed: state.speedIndex,
    });
  }

  function storeView(snapshot) {
    const view = JSON.stringify(snapshot);
    try { sessionStorage.setItem(VIEW_KEY, view); } catch {}
    try { localStorage.setItem(VIEW_KEY, view); } catch {}
  }

  function scheduleSave() {
    if (!saveTimer) saveTimer = setTimeout(() => { saveTimer = null; saveView(); }, 300);
  }

  function restoreView(saved) {
    const target = Math.min(Number(saved.shown) || PAGE_SIZE, state.visible.length);
    while (el.grid.childElementCount < target) appendBatch();
    if (Number.isInteger(saved.speed) && SPEEDS[saved.speed]) state.speedIndex = saved.speed;
    el.speed.textContent = SPEEDS[state.speedIndex] + "×";
    if (Number.isFinite(saved.volume)) {
      el.audio.volume = Math.max(0, Math.min(1, saved.volume));
      el.volume.value = String(el.audio.volume);
    }
    if (saved.id && findVoice(saved.id)) playVoice(saved.id, saved);
    if (saved.menuOpen && matchMedia("(max-width: 900px)").matches) {
      el.sidebar.classList.add("is-open");
      el.menuToggle.setAttribute("aria-expanded", "true");
    }
    facetTop = Number.isFinite(saved.facetTop) ? saved.facetTop : null;
    restoreFacets();
    const anchor = saved.anchor && [...el.grid.children].find(card => card.dataset.id === saved.anchor);
    const restoreScroll = () => {
      const y = anchor && Number.isFinite(saved.top)
        ? window.scrollY + anchor.getBoundingClientRect().top - saved.top : Number(saved.y) || 0;
      window.scrollTo(0, y);
    };
    restoreScroll();
    const seq = requestId;
    requestAnimationFrame(() => {
      if (seq === requestId) restoreScroll();
    });
  }

  async function init() {
    history.scrollRestoration = "manual";
    bindPlayer();
    bindControls();
    const shared = location.hash.slice(1);
    const saved = readView();
    const reload = performance.getEntriesByType("navigation")[0]?.type === "reload";
    window.addEventListener("pagehide", saveView);
    window.addEventListener("scroll", scheduleSave, { passive: true });
    el.facets.addEventListener("scroll", () => {
      rememberFacets();
      scheduleSave();
    }, { passive: true });
    for (const event of ["timeupdate", "play", "pause", "volumechange", "ratechange", "seeked"])
      el.audio.addEventListener(event, scheduleSave);
    document.addEventListener("click", scheduleSave);
    el.search.addEventListener("input", scheduleSave);
    if (saved && (!shared || shared === saved.id)) {
      const code = typeof saved.language === "string" && /^[a-z]{2,3}$/.test(saved.language)
        ? saved.language : saved.source === "offline" ? null : "vi";
      await selectCatalog(saved.source, code, { ...saved, playing: reload && saved.playing });
    } else if (shared) {
      await selectCatalog("offline", null);
      if (findVoice(shared)) {
        const index = state.visible.indexOf(findVoice(shared));
        while (el.grid.childElementCount <= index) appendBatch();
        playVoice(shared);
      }
    } else await selectCatalog("all", "vi");
  }

  init();
})();
