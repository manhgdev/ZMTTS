/* ZMTTS — thư viện nghe thử giọng đọc AI. Dữ liệu giọng và tên ngôn ngữ trong data/ */
(() => {
  "use strict";

  let languages = {};
  const languageName = (code) => languages[code] || code;
  const DATA_URL = "data/voices.json";
  const details = new Map();
  const PAGE_SIZE = 48;
  const sources = document.querySelectorAll("[data-source]");
  const status = document.getElementById("catalog-status");
  const pages = document.getElementById("pages");
  let offline, cloud, requestId = 0;
  let source = "all";
  const paged = () => source !== "offline";
  let page = 1;

  async function json(url) {
    const response = await fetch(url);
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
    filters: { query: "", language: null },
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
    const { query, language } = state.filters;
    const needle = normalize(query.trim());

    state.visible = state.voices.filter((voice) => {
      if (language && voice.language !== language) return false;
      if (needle && !normalize(voice.name).includes(needle)
          && !voice.providerId?.toLowerCase().includes(needle)) return false;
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

  const closeSidebar = () => {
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
        if (paged()) {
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

    if (!paged()) section.appendChild(makeButton(null, "Tất cả", state.voices.length));
    entries.forEach(([value, count]) => {
      section.appendChild(makeButton(value, languageName(value), count));
    });
    return section;
  }

  function renderFacets() {
    const totals = countBy("language");
    if (paged()) {
      totals.clear();
      if (source === "all") {
        for (const { language } of offline.voices)
          totals.set(language, (totals.get(language) || 0) + 1);
      }
      for (const { code, count } of cloud.labels)
        totals.set(code, (totals.get(code) || 0) + count);
    }
    const counts = [...totals].sort(([a], [b]) => languageName(a).localeCompare(languageName(b), "vi"));
    el.facets.replaceChildren(buildFacet("Ngôn ngữ", "language", counts));
  }

  /* ---------- danh sách giọng ---------- */

  function createCard(voice) {
    const isActive = voice.id === state.currentId;
    const card = document.createElement("article");
    card.className = `card${isActive ? " is-active" : ""}`;
    card.dataset.id = voice.id;

    if (voice.source === "elevenlabs") {
      const info = [languageName(voice.language), voice.gender, voice.accent, voice.category,
        voice.audio ? "Có bản nghe thử" : "Chưa có bản nghe thử"].filter(Boolean);
      card.innerHTML = `
        <div class="card-top">
          ${voice.audio ? '<button class="card-play" type="button"></button>' : ""}
          <div class="card-title">
            <h3>${escapeHtml(voice.name)}</h3>
            <div class="sub">${escapeHtml(info.join(" · "))}</div>
          </div>
        </div>
        <div class="provider-id"><code>${escapeHtml(voice.providerId)}</code>
          <button type="button" class="script-toggle">Sao chép ID</button>
        </div>`;
      const play = card.querySelector(".card-play");
      if (play) {
        play.textContent = isActive && !el.audio.paused ? ICON_PAUSE : ICON_PLAY;
        play.setAttribute("aria-label", "Nghe thử " + voice.name);
        play.onclick = () => playVoice(voice.id);
      }
      const copy = card.querySelector(".script-toggle");
      copy.onclick = async () => {
        try {
          await navigator.clipboard.writeText(voice.providerId);
          copy.textContent = "Đã sao chép";
        } catch {
          const range = document.createRange();
          range.selectNodeContents(card.querySelector("code"));
          const selection = window.getSelection();
          selection.removeAllRanges();
          selection.addRange(range);
          copy.textContent = "Đã chọn ID";
        }
        setTimeout(() => { copy.textContent = "Sao chép ID"; }, 1800);
      };
      return card;
    }

    const scriptId = `script-${voice.id}`;
    const isPlaying = isActive && !el.audio.paused;
    const name = escapeHtml(voice.name);

    card.innerHTML = `
      <div class="card-top">
        <button class="card-play" type="button" aria-label="Nghe thử ${name}">${isPlaying ? ICON_PAUSE : ICON_PLAY}</button>
        <div class="card-title">
          <h3>${name}</h3>
          <div class="sub">${escapeHtml(languageName(voice.language))} · ${formatTime(voice.duration)}</div>
        </div>
      </div>
      ${(voice.script || (voice.script == null && voice.hasScript !== false)) ? `<button class="script-toggle" type="button" aria-expanded="false" aria-controls="${scriptId}">Xem kịch bản demo</button>
      <p class="script" id="${scriptId}" hidden>${escapeHtml(voice.script || "")}</p>` : ""}
    `;

    card.querySelector(".card-play").addEventListener("click", () => playVoice(voice.id));

    const scriptToggle = card.querySelector(".script-toggle");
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
    page = 1;
    renderPage();
    el.empty.hidden = state.visible.length > 0;
    el.resultCount.textContent = `${state.visible.length} giọng${
      state.visible.length !== state.voices.length ? ` / ${state.voices.length}` : ""
    }`;
  }

  function renderPage() {
    const start = (page - 1) * PAGE_SIZE;
    const rows = paged() ? state.visible.slice(start, start + PAGE_SIZE) : state.visible;
    el.grid.replaceChildren(...rows.map(createCard));
    const total = Math.ceil(state.visible.length / PAGE_SIZE);
    pages.hidden = !paged() || total <= 1;
    document.getElementById("page-number").textContent = `Trang ${page} / ${total}`;
    document.getElementById("page-prev").disabled = page <= 1;
    document.getElementById("page-next").disabled = page >= total;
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

  function playVoice(id) {
    if (id === state.currentId) {
      if (el.audio.paused) el.audio.play(); else el.audio.pause();
      return;
    }

    const voice = findVoice(id);
    if (!voice?.audio) return;

    state.currentId = id;
    el.audio.src = voice.audio;
    el.audio.playbackRate = SPEEDS[state.speedIndex];
    el.seek.value = "0";
    el.timeNow.textContent = "0:00";
    el.audio.play().catch(() => {});

    el.player.hidden = false;
    document.body.classList.add("has-player");
    el.playerName.textContent = voice.name;
    el.playerMeta.textContent = languageName(voice.language);
    el.timeTotal.textContent = formatTime(voice.duration);
    if (!voice.providerId) history.replaceState(null, "", `#${id}`);
    refreshPlayButtons();
  }

  function step(offset) {
    if (paged()) {
      const playable = state.visible.filter(v => v.audio);
      if (!playable.length) return;
      const current = playable.findIndex(v => v.id === state.currentId);
      const next = playable[(current + offset + playable.length) % playable.length];
      page = Math.floor(state.visible.indexOf(next) / PAGE_SIZE) + 1;
      renderPage();
      playVoice(next.id);
      return;
    }
    if (!state.visible.length) return;
    const index = state.visible.findIndex((voice) => voice.id === state.currentId);
    const nextIndex = (index + offset + state.visible.length) % state.visible.length;
    playVoice(state.visible[nextIndex].id);
  }

  function bindPlayer() {
    el.toggle.addEventListener("click", () => {
      if (el.audio.paused) el.audio.play(); else el.audio.pause();
    });
    el.prev.addEventListener("click", () => step(-1));
    el.next.addEventListener("click", () => step(1));
    el.audio.addEventListener("error", () => {
      if (state.currentId) el.playerMeta.textContent = "Không tải được bản nghe thử";
    });
    el.audio.addEventListener("play", refreshPlayButtons);
    el.audio.addEventListener("pause", refreshPlayButtons);
    el.audio.addEventListener("ended", () => step(1));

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
        selectCatalog(next, next === "offline" ? null :
          (next === "all" || cloud?.labels.some(item => item.code === code)) && code ? code : "vi");
      };
    }
    for (const [id, offset] of [["page-prev", -1], ["page-next", 1]]) {
      document.getElementById(id).onclick = () => {
        page += offset;
        renderPage();
        window.scrollTo(0, 0);
      };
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
      if (paged()) {
        closeSidebar();
        selectCatalog(source, "vi");
        return;
      }
      state.filters = { query: "", language: null };
      el.search.value = "";
      renderFacets();
      renderGrid();
      closeSidebar();
    });

    el.menuToggle.addEventListener("click", () => {
      const isOpen = el.sidebar.classList.toggle("is-open");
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

  async function selectCatalog(next, code) {
    const seq = ++requestId;
    if (state.currentId) el.closePlayer.click();
    if (next !== source) window.scrollTo(0, 0);
    source = next;
    sources.forEach(b => b.setAttribute("aria-pressed", String(b.dataset.source === next)));
    state.filters = { query: "", language: code };
    state.voices = [];
    state.visible = [];
    state.sort = el.sort.value = "name";
    el.search.value = "";
    el.search.placeholder = paged() ? "Tìm tên, ID…" : "Tìm giọng theo tên… (nhấn /)";
    el.search.disabled = true;
    document.getElementById("sorting").hidden = paged();
    const info = document.getElementById("catalog-info");
    info.textContent = "";
    el.grid.replaceChildren();
    el.facets.replaceChildren();
    el.resultCount.textContent = "";
    pages.hidden = el.empty.hidden = true;
    status.hidden = false;
    status.textContent = "Đang tải danh sách giọng…";
    try {
      offline ??= await json(DATA_URL);
      if (seq !== requestId) return;
      languages = offline.languageNames || {};
      const local = offline.voices.filter(v => !code || v.language === code)
        .map(v => ({ ...v, engine: "zmai", source: "offline" }));
      state.voices = next === "elevenlabs" ? [] : local;
      if (paged()) {
        cloud ??= { labels: await json("data/elevenlabs/languages.json") };
        if (seq !== requestId) return;
        const labels = Object.fromEntries(cloud.labels.map(item => [item.code, item.name]));
        languages = next === "all" ? { ...labels, ...languages } : labels;
        renderFacets();
        if (labels[code]) {
          const data = await json("data/elevenlabs/voices/" + encodeURIComponent(code) + ".json");
          if (seq !== requestId) return;
          state.voices.push(...data.voices.map(v => ({ ...v, engine: "zmai" })));
        }
        info.textContent = languageName(code);
      } else {
        renderFacets();
      }
      document.getElementById("subtitle").textContent =
        "Thư viện giọng đọc AI · " + Object.keys(languages).length + " ngôn ngữ";
      el.search.disabled = false;
      status.hidden = true;
      renderGrid();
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

  async function init() {
    bindPlayer();
    bindControls();
    const shared = location.hash.slice(1);
    if (shared) await selectCatalog("offline", null);
    else await selectCatalog("all", "vi");
    if (!paged() && shared && findVoice(shared)) playVoice(shared);
  }

  init();
})();
