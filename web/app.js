// Diorama Studio v3 - Unified Interactive Web Controller
document.addEventListener("DOMContentLoaded", () => {
  // Core Form & Sidebar Elements
  const topicChips = document.getElementById("topicChips");
  const createForm = document.getElementById("createForm");
  const topicTitleInput = document.getElementById("topicTitle");
  const topicDetailsInput = document.getElementById("topicDetails");
  const detailsCollapse = document.getElementById("detailsCollapse");
  const voiceSelect = document.getElementById("voiceSelect");
  const durationSelect = document.getElementById("durationSelect");
  const resSelect = document.getElementById("resSelect");
  const outroCtaCheck = document.getElementById("outroCtaCheck");
  const btnGenerate = document.getElementById("btnGenerate");
  const projectList = document.getElementById("projectList");

  // Workspace Navigation & Gallery
  const navTabs = document.querySelectorAll(".nav-tab");
  const viewPanes = document.querySelectorAll(".view-pane");
  const galleryGrid = document.getElementById("galleryGrid");
  const gallerySearch = document.getElementById("gallerySearch");
  const galleryCount = document.getElementById("galleryCount");
  const btnSeeAllVideos = document.getElementById("btnSeeAllVideos");

  // Modal & Lightbox Elements
  const topicModal = document.getElementById("topicModal");
  const openTopicModal = document.getElementById("openTopicModal");
  const closeTopicModal = document.getElementById("closeTopicModal");
  const topicSearchInput = document.getElementById("topicSearchInput");
  const lightboxModal = document.getElementById("lightboxModal");
  const lightboxImg = document.getElementById("lightboxImg");
  const closeLightbox = document.getElementById("closeLightbox");

  // Live Progress Elements
  const progressCard = document.getElementById("progressCard");
  const progressTitle = document.getElementById("progressTitle");
  const progressMessage = document.getElementById("progressMessage");
  const stepBadge = document.getElementById("stepBadge");
  const substepBadge = document.getElementById("substepBadge");
  const progressPct = document.getElementById("progressPct");
  const overallProgressFill = document.getElementById("overallProgressFill");
  const progressTimer = document.getElementById("progressTimer");
  const terminalWrap = document.getElementById("terminalWrap");
  const terminalLogs = document.getElementById("terminalLogs");
  const toggleLogsBtn = document.getElementById("toggleLogsBtn");
  const toggleWrapLogBtn = document.getElementById("toggleWrapLogBtn");
  const copyLogsBtn = document.getElementById("copyLogsBtn");
  const downloadLogsBtn = document.getElementById("downloadLogsBtn");
  const closeProgressBtn = document.getElementById("closeProgressBtn");

  // Theater Elements
  const theaterTitle = document.getElementById("theaterTitle");
  const theaterMeta = document.getElementById("theaterMeta");
  const copyFilenameBtn = document.getElementById("copyFilenameBtn");
  const mainVideo = document.getElementById("mainVideo");
  const downloadBtn = document.getElementById("downloadBtn");
  const sheetImg = document.getElementById("sheetImg");
  const live3dFrame = document.getElementById("live3dFrame");
  const live3dEmpty = document.getElementById("live3dEmpty");
  const scriptContent = document.getElementById("scriptContent");
  const sourcesContent = document.getElementById("sourcesContent");
  const storyboardContent = document.getElementById("storyboardContent");
  const publishContent = document.getElementById("publishContent");
  const voContent = document.getElementById("voContent");
  const qaContent = document.getElementById("qaContent");
  const qaScorecards = document.getElementById("qaScorecards");

  function syncDetailsTextarea() {
    if (!topicDetailsInput) return;
    topicDetailsInput.scrollTop = 0;
    topicDetailsInput.style.height = "auto";
    topicDetailsInput.style.height = Math.min(240, Math.max(88, topicDetailsInput.scrollHeight)) + "px";
    topicDetailsInput.scrollTop = 0;
  }
  if (topicDetailsInput) {
    syncDetailsTextarea();
    topicDetailsInput.addEventListener("input", syncDetailsTextarea);
  }
  if (detailsCollapse) {
    detailsCollapse.addEventListener("toggle", () => {
      if (detailsCollapse.open) syncDetailsTextarea();
    });
  }

  let allTopics = [];
  let allVideos = [];
  let currentCategory = "all";
  let topicQuery = "";
  let activeEventSource = null;
  let timerInterval = null;
  let jobStartMs = 0;

  // --------------------------------------------------------------------------
  // 0. WORKSPACE SWITCHING & SYSTEM HEALTH
  // --------------------------------------------------------------------------
  function switchWorkspace(viewId) {
    navTabs.forEach(t => t.classList.toggle("active", t.dataset.view === viewId));
    viewPanes.forEach(p => p.classList.toggle("active", p.id === viewId));
  }
  navTabs.forEach(tab => tab.addEventListener("click", () => switchWorkspace(tab.dataset.view)));
  if (btnSeeAllVideos) btnSeeAllVideos.addEventListener("click", () => switchWorkspace("galleryView"));

  async function refreshStatus() {
    try {
      const res = await fetch("/api/status");
      const st = await res.json();
      const pb = document.getElementById("pillBlender");
      const pg = document.getElementById("pillGemini");
      if (pb) pb.classList.add(st.blender && st.ffmpeg ? "ok" : "warn");
      if (pg) pg.classList.add(st.gemini_ready ? "ok" : "warn");
    } catch (_) {}
  }

  // --------------------------------------------------------------------------
  // 1. TOPIC BANK MODAL
  // --------------------------------------------------------------------------
  function setModalOpen(el, open) {
    if (!el) return;
    el.classList.toggle("hidden", !open);
  }
  if (openTopicModal) openTopicModal.addEventListener("click", () => {
    setModalOpen(topicModal, true);
    if (topicSearchInput) topicSearchInput.focus();
  });
  if (closeTopicModal) closeTopicModal.addEventListener("click", () => setModalOpen(topicModal, false));
  if (topicModal) topicModal.addEventListener("click", (e) => { if (e.target === topicModal) setModalOpen(topicModal, false); });

  if (sheetImg) sheetImg.addEventListener("click", () => {
    if (!sheetImg.getAttribute("src")) return;
    lightboxImg.src = sheetImg.src;
    setModalOpen(lightboxModal, true);
  });
  if (closeLightbox) closeLightbox.addEventListener("click", () => setModalOpen(lightboxModal, false));
  if (lightboxModal) lightboxModal.addEventListener("click", (e) => { if (e.target === lightboxModal) setModalOpen(lightboxModal, false); });

  async function loadTopics() {
    try {
      const res = await fetch("/api/topics");
      const data = await res.json();
      allTopics = data.topics || [];
      renderTopicChips();
    } catch (_) {
      topicChips.innerHTML = `<span class="muted-sm">Gagal memuat bank topik.</span>`;
    }
  }

  function renderTopicChips() {
    const q = topicQuery.toLowerCase();
    const filtered = allTopics.filter(t => {
      const catOk =
        currentCategory === "aviasi" ? t.category.toLowerCase().includes("aviasi")
        : currentCategory === "space" ? (t.category.toLowerCase().includes("angkasa") || t.category.toLowerCase().includes("kosmos"))
        : true;
      const qOk = !q || t.title.toLowerCase().includes(q) || (t.hook || "").toLowerCase().includes(q);
      return catOk && qOk;
    });

    if (!filtered.length) {
      topicChips.innerHTML = `<span class="muted-sm">Tidak ada rekomendasi yang cocok.</span>`;
      return;
    }

    topicChips.innerHTML = filtered.map(t => `
      <div class="topic-chip" data-title="${escapeHtml(t.title)}" data-hook="${escapeHtml(t.hook)}" data-anatomy="${escapeHtml(t.anatomy)}">
        <div>
          <div class="chip-title"><strong>${escapeHtml(t.title)}</strong></div>
          <div class="chip-hook">${escapeHtml(t.hook || "")}</div>
        </div>
        <span class="chip-tag">${t.category.includes("Aviasi") ? "Aviasi" : "Antariksa"}</span>
      </div>
    `).join("");

    topicChips.querySelectorAll(".topic-chip").forEach(chip => {
      chip.addEventListener("click", () => {
        topicTitleInput.value = chip.dataset.title;
        topicDetailsInput.value = `Hook: "${chip.dataset.hook}"\nBedah Anatomi: ${chip.dataset.anatomy}`;
        if (detailsCollapse) detailsCollapse.open = true;
        syncDetailsTextarea();
        setModalOpen(topicModal, false);
        topicTitleInput.focus();
      });
    });
  }

  document.querySelectorAll(".pill-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".pill-btn").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      currentCategory = btn.dataset.cat;
      renderTopicChips();
    });
  });
  if (topicSearchInput) topicSearchInput.addEventListener("input", () => {
    topicQuery = topicSearchInput.value.trim();
    renderTopicChips();
  });

  // --------------------------------------------------------------------------
  // 2. VIDEO LIBRARY (SIDEBAR COMPACT + FULL GALLERY)
  // --------------------------------------------------------------------------
  async function loadProjects(autoSelectFirst = false) {
    try {
      const res = await fetch("/api/videos");
      const data = await res.json();
      allVideos = data.videos || [];
      if (galleryCount) galleryCount.textContent = String(allVideos.length);
      renderRecentSidebar();
      renderGallery();
      if (autoSelectFirst && allVideos.length) {
        loadProjectDetail(allVideos[0].id);
      }
    } catch (_) {
      projectList.innerHTML = `<span class="muted-sm">Gagal memuat daftar video.</span>`;
      if (galleryGrid) galleryGrid.innerHTML = `<span class="muted-sm">Gagal memuat galeri.</span>`;
    }
  }

  function renderRecentSidebar() {
    if (!allVideos.length) {
      projectList.innerHTML = `<span class="muted-sm">Belum ada video di out/Hasil_Video/.</span>`;
      return;
    }
    projectList.innerHTML = allVideos.slice(0, 4).map(p => `
      <div class="project-card" data-id="${escapeHtml(p.id)}">
        <div class="project-info">
          <div class="project-title" title="${escapeHtml(p.title)}">${escapeHtml(p.title)}</div>
          <div class="project-date">${escapeHtml(p.created_at)} • ${p.size_mb} MB${p.duration_s ? ` • ${p.duration_s}s` : ""}</div>
        </div>
        <button type="button" class="btn-delete-vid" data-del="${escapeHtml(p.id)}" title="Hapus video permanen">✕</button>
      </div>
    `).join("");
    bindVideoActions(projectList);
  }

  function renderGallery() {
    if (!galleryGrid) return;
    const q = (gallerySearch ? gallerySearch.value : "").trim().toLowerCase();
    const list = allVideos.filter(v => !q || v.title.toLowerCase().includes(q) || v.filename.toLowerCase().includes(q));
    if (!list.length) {
      galleryGrid.innerHTML = `<span class="muted-sm">Tidak ada video tersimpan yang cocok.</span>`;
      return;
    }
    galleryGrid.innerHTML = list.map(p => `
      <article class="gallery-card" data-id="${escapeHtml(p.id)}">
        <div class="gallery-thumb" data-open="${escapeHtml(p.id)}">
          ${p.preview_url ? `<img src="${escapeHtml(p.preview_url)}" alt="${escapeHtml(p.title)}">` : `<span class="muted-sm">Tanpa Preview</span>`}
        </div>
        <div class="gallery-body">
          <div class="gallery-title">${escapeHtml(p.title)}</div>
          <div class="gallery-meta">${escapeHtml(p.created_at)} • ${p.size_mb} MB${p.duration_s ? ` • ${p.duration_s}s` : ""}</div>
          <div class="gallery-actions">
            <button type="button" class="btn-secondary" data-open="${escapeHtml(p.id)}">Putar di Theater</button>
            <a href="${escapeHtml(p.video_url)}" download="${escapeHtml(p.filename)}" class="btn-secondary" style="flex:0;">Unduh</a>
            <button type="button" class="btn-delete-vid" data-del="${escapeHtml(p.id)}" title="Hapus permanen">✕ Hapus</button>
          </div>
        </div>
      </article>
    `).join("");

    galleryGrid.querySelectorAll("[data-open]").forEach(el => {
      el.addEventListener("click", () => {
        switchWorkspace("studioView");
        loadProjectDetail(el.dataset.open);
      });
    });
    bindVideoActions(galleryGrid);
  }

  if (gallerySearch) gallerySearch.addEventListener("input", renderGallery);

  function bindVideoActions(rootEl) {
    rootEl.querySelectorAll(".project-card").forEach(card => {
      card.addEventListener("click", (ev) => {
        if (ev.target.closest(".btn-delete-vid")) return;
        loadProjectDetail(card.dataset.id);
      });
    });
    rootEl.querySelectorAll(".btn-delete-vid").forEach(btn => {
      btn.addEventListener("click", async (ev) => {
        ev.stopPropagation();
        const vidId = btn.dataset.del;
        if (!confirm(`Hapus permanen "${vidId}.mp4" dari out/Hasil_Video/?`)) return;
        const delRes = await fetch(`/api/videos/${encodeURIComponent(vidId)}`, { method: "DELETE" });
        if (delRes.ok) loadProjects(true);
        else alert("Gagal menghapus video.");
      });
    });
  }

  async function loadProjectDetail(videoId) {
    try {
      const res = await fetch(`/api/videos/${encodeURIComponent(videoId)}`);
      const data = await res.json();
      if (data.error) return;

      theaterTitle.textContent = data.title;
      const fname = data.filename || "video.mp4";
      const shortName = fname.length > 36 ? `${fname.slice(0, 18)}…${fname.slice(-14)}` : fname;
      theaterMeta.textContent = `out/Hasil_Video/${shortName} • ${data.size_mb} MB • 1080×1920 30 FPS`;
      theaterMeta.title = `out/Hasil_Video/${fname}`;
      if (copyFilenameBtn) {
        copyFilenameBtn.dataset.copy = fname;
        copyFilenameBtn.classList.remove("hidden");
      }

      if (data.video_url) {
        mainVideo.src = data.video_url;
        downloadBtn.href = data.video_url;
        downloadBtn.download = data.filename || "video.mp4";
        downloadBtn.style.display = "inline-flex";
      } else {
        downloadBtn.style.display = "none";
      }

      if (data.preview_url) {
        mainVideo.poster = data.preview_url;
        sheetImg.src = data.preview_url;
      } else {
        sheetImg.removeAttribute("src");
      }

      if (live3dFrame && live3dEmpty) {
        if (data.live_3d_url) {
          live3dFrame.src = data.live_3d_url;
          live3dFrame.style.display = "block";
          live3dEmpty.style.display = "none";
        } else {
          live3dFrame.src = "about:blank";
          live3dFrame.style.display = "none";
          live3dEmpty.style.display = "block";
        }
      }

      scriptContent.textContent = data.script || "(Naskah belum tersedia)";
      sourcesContent.innerHTML = formatMarkdown(data.sources || "(Sumber belum tersedia)");
      storyboardContent.textContent = data.storyboard ? JSON.stringify(data.storyboard, null, 2) : "(Storyboard belum tersedia)";
      renderSuggestions(data.suggestions);
      if (voContent) voContent.innerHTML = formatMarkdown(data.vo_report || "(Laporan VO belum tersedia)");
      qaContent.innerHTML = formatMarkdown(data.qa_report || "(Laporan QA belum tersedia)");
      if (qaScorecards) {
        const q = data.qa_json;
        if (q) {
          const aud = q.audio || {};
          const lufsOk = aud.integrated_lufs !== undefined && Math.abs(aud.integrated_lufs - (-14.0)) <= 1.2;
          const syncPct = q.caption_sync_within_025_ratio != null ? Math.round(q.caption_sync_within_025_ratio * 100) : null;
          const syncOk = syncPct != null && syncPct >= 85;
          const silOk = (aud.digital_silence_60db_count || 0) === 0;
          const capOk = (q.stray_asterisks || 0) === 0 && (q.stray_parens || 0) === 0;
          qaScorecards.innerHTML = `
            <div class="qa-card ${lufsOk ? "pass" : "warn"}"><span>Audio Broadcast</span><strong>${aud.integrated_lufs ?? "-"} LUFS</strong><small>${lufsOk ? "LULUS (-14 ± 1)" : "Perlu cek"}</small></div>
            <div class="qa-card ${syncOk ? "pass" : "warn"}"><span>Whisper Sync</span><strong>${syncPct != null ? syncPct + "%" : "N/A"}</strong><small>${syncOk ? "LULUS (±0.25s)" : "Sinkronisasi"}</small></div>
            <div class="qa-card ${silOk ? "pass" : "warn"}"><span>Digital Silence</span><strong>${aud.digital_silence_60db_count ?? 0}</strong><small>${silOk ? "LULUS (0 jeda mati)" : "Terdeteksi"}</small></div>
            <div class="qa-card ${capOk ? "pass" : "warn"}"><span>Kebersihan Teks</span><strong>${q.cut_count ?? "-"} Shot</strong><small>${capOk ? "LULUS (0 simbol bocor)" : "Cek caption"}</small></div>
          `;
        } else {
          qaScorecards.innerHTML = "";
        }
      }

      document.querySelectorAll(".project-card").forEach(c => c.classList.toggle("active", c.dataset.id === videoId));
    } catch (err) {
      console.error("Error loading video detail:", err);
    }
  }

  // --------------------------------------------------------------------------
  // 3. GENERATE WORKFLOW (SSE REAL-TIME)
  // --------------------------------------------------------------------------
  if (copyFilenameBtn) {
    copyFilenameBtn.addEventListener("click", () => {
      const fn = copyFilenameBtn.dataset.copy || "";
      if (!fn) return;
      navigator.clipboard.writeText(fn);
      const prev = copyFilenameBtn.textContent;
      copyFilenameBtn.textContent = "Nama File Tersalin";
      setTimeout(() => { copyFilenameBtn.textContent = prev; }, 1400);
    });
  }

  function appendLogLine(rawLine) {
    const div = document.createElement("div");
    div.className = "terminal-line";
    const m = String(rawLine || "").match(/^\[([^\]]+)\]\s*(.*)$/);
    const ts = document.createElement("span");
    ts.className = "log-ts";
    ts.textContent = m ? m[1] : "INFO";
    const msg = document.createElement("span");
    msg.className = "log-msg";
    msg.textContent = m ? m[2] : String(rawLine || "");
    div.appendChild(ts);
    div.appendChild(msg);
    terminalLogs.appendChild(div);
  }

  function getPlainLogsText() {
    return Array.from(terminalLogs.querySelectorAll(".terminal-line")).map(line => {
      const ts = line.querySelector(".log-ts")?.textContent || "";
      const msg = line.querySelector(".log-msg")?.textContent || line.textContent;
      return ts ? `[${ts}] ${msg}` : msg;
    }).join("\n");
  }

  if (toggleLogsBtn) toggleLogsBtn.addEventListener("click", () => {
    if (terminalWrap) terminalWrap.classList.toggle("hidden");
  });
  if (toggleWrapLogBtn) toggleWrapLogBtn.addEventListener("click", () => {
    const wrapped = terminalLogs.classList.toggle("wrap-on");
    toggleWrapLogBtn.textContent = wrapped ? "Wrap: ON" : "Wrap: OFF";
  });
  if (copyLogsBtn) copyLogsBtn.addEventListener("click", () => {
    navigator.clipboard.writeText(getPlainLogsText());
    const prev = copyLogsBtn.textContent;
    copyLogsBtn.textContent = "Tersalin";
    setTimeout(() => { copyLogsBtn.textContent = prev; }, 1400);
  });
  if (downloadLogsBtn) downloadLogsBtn.addEventListener("click", () => {
    const blob = new Blob([getPlainLogsText()], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `diorama_log_${Date.now()}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  });
  if (closeProgressBtn) closeProgressBtn.addEventListener("click", () => {
    progressCard.classList.add("hidden");
  });

  createForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const title = topicTitleInput.value.trim();
    if (!title) return;

    const details = topicDetailsInput.value.trim();
    const voice = voiceSelect.value;
    const targetDuration = durationSelect.value;
    const resolution = resSelect.value;
    const outroCta = outroCtaCheck ? outroCtaCheck.checked : true;

    progressCard.classList.remove("hidden");
    if (terminalWrap) terminalWrap.classList.remove("hidden");
    if (closeProgressBtn) closeProgressBtn.classList.add("hidden");
    progressTitle.textContent = `Produksi: "${title}"`;
    progressMessage.textContent = "Menginisialisasi pipeline otomatis...";
    terminalLogs.innerHTML = "";
    resetSteps();
    updateStep(1, 2, "Inisialisasi Pipeline");
    startTimer();
    switchWorkspace("studioView");

    btnGenerate.disabled = true;
    btnGenerate.innerHTML = `<span>SEDANG MEMPRODUKSI...</span>`;

    try {
      const res = await fetch("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title, details, voice,
          target_duration: targetDuration,
          resolution,
          outro_cta: outroCta
        })
      });
      const data = await res.json();
      if (!res.ok || data.error) {
        alert(data.error || "Gagal memulai produksi.");
        finishGeneration(true);
        return;
      }
      connectStream(data.job_id);
    } catch (_) {
      alert("Terjadi kesalahan jaringan.");
      finishGeneration(true);
    }
  });

  function connectStream(jobId) {
    if (activeEventSource) activeEventSource.close();
    activeEventSource = new EventSource(`/api/jobs/${jobId}/stream`);

    activeEventSource.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      progressMessage.textContent = msg.message;
      updateStep(msg.step, msg.progress, msg.substep);

      if (msg.logs && msg.logs.length) {
        msg.logs.forEach(l => appendLogLine(l));
        terminalLogs.scrollTop = terminalLogs.scrollHeight;
      }

      if (msg.preview_url) sheetImg.src = msg.preview_url + "?t=" + Date.now();

      if (msg.status === "completed") {
        activeEventSource.close();
        finishGeneration(true);
        markAllStepsDone();
        loadProjects();
        loadProjectDetail(jobId);
        const pubTabBtn = document.querySelector('.tab-btn[data-tab="publishTab"]');
        if (pubTabBtn) pubTabBtn.click();
      } else if (msg.status === "failed") {
        activeEventSource.close();
        finishGeneration(true);
        alert("Produksi video gagal. Periksa log terminal.");
      }
    };

    activeEventSource.onerror = () => {
      activeEventSource.close();
      finishGeneration(true);
    };
  }

  function finishGeneration(allowClose = false) {
    stopTimer();
    btnGenerate.disabled = false;
    btnGenerate.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><polygon points="5 3 19 12 5 21 5 3"/></svg><span>MULAI PRODUKSI VIDEO</span>`;
    if (allowClose && closeProgressBtn) closeProgressBtn.classList.remove("hidden");
  }

  function startTimer() {
    stopTimer();
    jobStartMs = Date.now();
    if (progressTimer) progressTimer.textContent = "00:00";
    timerInterval = setInterval(() => {
      const s = Math.floor((Date.now() - jobStartMs) / 1000);
      const mm = String(Math.floor(s / 60)).padStart(2, "0");
      const ss = String(s % 60).padStart(2, "0");
      if (progressTimer) progressTimer.textContent = `${mm}:${ss}`;
    }, 1000);
  }
  function stopTimer() {
    if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
  }

  function resetSteps() {
    for (let i = 1; i <= 5; i++) {
      const item = document.getElementById(`step${i}`);
      const line = document.getElementById(`line${i}`);
      if (item) item.className = "step-item";
      if (line) line.className = "step-line";
    }
    if (overallProgressFill) { overallProgressFill.style.width = "0%"; overallProgressFill.classList.remove("done"); }
    if (progressPct) { progressPct.textContent = "0%"; progressPct.classList.remove("done"); }
    if (stepBadge) stepBadge.classList.remove("done");
    if (substepBadge) substepBadge.textContent = "Menunggu...";
  }

  function updateStep(stepNum, pct = null, substep = "") {
    const pVal = typeof pct === "number" ? Math.max(0, Math.min(100, pct)) : Math.round((stepNum - 1) * 20);
    stepBadge.textContent = `Fase ${stepNum}/5 • ${pVal}%`;
    if (progressPct) progressPct.textContent = `${pVal}%`;
    if (overallProgressFill) overallProgressFill.style.width = `${pVal}%`;
    if (substep && substepBadge) substepBadge.textContent = substep;
    for (let i = 1; i <= 5; i++) {
      const item = document.getElementById(`step${i}`);
      const line = document.getElementById(`line${i}`);
      if (i < stepNum) {
        if (item) item.className = "step-item done";
        if (line) line.className = "step-line done";
      } else if (i === stepNum) {
        if (item) item.className = "step-item active";
        if (line) line.className = "step-line";
      } else {
        if (item) item.className = "step-item";
        if (line) line.className = "step-line";
      }
    }
  }

  function markAllStepsDone() {
    for (let i = 1; i <= 5; i++) {
      const item = document.getElementById(`step${i}`);
      const line = document.getElementById(`line${i}`);
      if (item) item.className = "step-item done";
      if (line) line.className = "step-line done";
    }
    stepBadge.textContent = "Selesai";
    stepBadge.classList.add("done");
    if (progressPct) { progressPct.textContent = "100%"; progressPct.classList.add("done"); }
    if (overallProgressFill) { overallProgressFill.style.width = "100%"; overallProgressFill.classList.add("done"); }
    if (substepBadge) substepBadge.textContent = "Tersimpan di out/Hasil_Video/";
  }

  // --------------------------------------------------------------------------
  // 4. INSPECTOR TABS & PUBLISH SUGGESTIONS
  // --------------------------------------------------------------------------
  document.querySelectorAll(".tab-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".tab-content").forEach(c => c.classList.remove("active"));
      btn.classList.add("active");
      const target = document.getElementById(btn.dataset.tab);
      if (target) target.classList.add("active");
    });
  });

  function renderSuggestions(sug) {
    if (!publishContent) return;
    if (!sug || (!sug.titles && !sug.description)) {
      publishContent.innerHTML = `<span class="muted-sm">Saran judul &amp; deskripsi belum tersedia untuk video ini.</span>`;
      return;
    }
    const titlesHtml = (sug.titles || []).map((t, idx) => `
      <div class="sug-row">
        <span><strong>#${idx + 1}</strong> ${escapeHtml(t)}</span>
        <button type="button" class="btn-copy" data-copy="${escapeHtml(t)}">Salin</button>
      </div>
    `).join("");
    const desc = sug.description || "";
    const isLongDesc = desc.length > 220 || desc.split("\n").length > 4;
    publishContent.innerHTML = `
      <div class="sug-section">
        <h4>Saran Judul (Siap Pakai)</h4>
        ${titlesHtml}
      </div>
      <div class="sug-section">
        <div class="sug-desc-head">
          <h4>Saran Deskripsi &amp; Hashtag</h4>
          <button type="button" class="btn-copy" data-copy="${escapeHtml(desc)}">Salin Deskripsi</button>
        </div>
        <pre class="sug-desc-text${isLongDesc ? " collapsed" : ""}">${escapeHtml(desc)}</pre>
        ${isLongDesc ? `<button type="button" class="btn-expand-desc">Lihat selengkapnya</button>` : ""}
      </div>
    `;
    const expandBtn = publishContent.querySelector(".btn-expand-desc");
    const descPre = publishContent.querySelector(".sug-desc-text");
    if (expandBtn && descPre) {
      expandBtn.addEventListener("click", () => {
        const collapsed = descPre.classList.toggle("collapsed");
        expandBtn.textContent = collapsed ? "Lihat selengkapnya" : "Ringkas";
      });
    }
    publishContent.querySelectorAll(".btn-copy").forEach(btn => {
      btn.addEventListener("click", () => {
        navigator.clipboard.writeText(btn.dataset.copy || "");
        const prev = btn.textContent;
        btn.textContent = "Tersalin";
        setTimeout(() => { btn.textContent = prev; }, 1400);
      });
    });
  }

  function escapeHtml(str) {
    if (!str) return "";
    return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function formatMarkdown(text) {
    if (!text) return "";
    let html = escapeHtml(text);
    html = html.replace(/^### (.*$)/gim, '<h3>$1</h3>');
    html = html.replace(/^## (.*$)/gim, '<h2>$1</h2>');
    html = html.replace(/^# (.*$)/gim, '<h1>$1</h1>');
    html = html.replace(/\*\*(.*?)\*\*/gim, '<strong>$1</strong>');
    html = html.replace(/\*(.*?)\*/gim, '<em>$1</em>');
    html = html.replace(/^\- (.*$)/gim, '<li>$1</li>');
    html = html.replace(/\n\n/gim, '<br/><br/>');
    return html;
  }

  refreshStatus();
  loadTopics();
  loadProjects(true);
});
