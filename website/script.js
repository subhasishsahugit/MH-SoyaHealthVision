/* ==========================================================================
   MH-SoyaHealthVision — Static Showcase Interactive Logic
   All values sourced verbatim from verified repository CSV/JSON artifacts.
   Zero backend required; optional zero-key live Open-Meteo & GBIF preview.
   ========================================================================== */

(() => {
  'use strict';

  // ---- Theme Persistence ----
  const root = document.documentElement;
  const savedTheme = localStorage.getItem('mhsoy-theme');
  const systemDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  const applyTheme = (t) => {
    root.setAttribute('data-theme', t);
    localStorage.setItem('mhsoy-theme', t);
    const icon = document.getElementById('themeIcon');
    if (!icon) return;
    icon.innerHTML = t === 'dark'
      ? '<path d="M21 12.79A9 9 0 1 1 11.21 3a7 7 0 0 0 9.79 9.79z"/>'
      : '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>';
  };
  applyTheme(savedTheme || (systemDark ? 'dark' : 'light'));
  document.getElementById('themeToggle')?.addEventListener('click', () => {
    applyTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
  });

  // ---- Active Nav Scroll Spy ----
  const navLinks = Array.from(document.querySelectorAll('.nav-links a'));
  const sections = navLinks.map((a) => document.querySelector(a.getAttribute('href'))).filter(Boolean);
  if ('IntersectionObserver' in window) {
    const spy = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          navLinks.forEach((a) => a.classList.toggle('active', a.getAttribute('href') === `#${entry.target.id}`));
        }
      }
    }, { rootMargin: '-25% 0px -65% 0px' });
    sections.forEach((s) => spy.observe(s));
  }

  // ---- Curated Leaf Class Distribution (N = 2,769) ----
  const CLASS_DATA = [
    { name: 'Rust', note: 'Phakopsora pachyrhizi · Galaxy F34 5G', count: 845, cls: '' },
    { name: 'Mosaic / Yellow Mosaic', note: 'SMV / YMV · Galaxy F34 5G', count: 706, cls: '' },
    { name: 'Pest Attack (Defoliators)', note: 'S. litura et al. · Galaxy F34 5G', count: 577, cls: '' },
    { name: 'Septoria Brown Spot', note: 'Septoria glycines · Galaxy F34 5G', count: 268, cls: 'amber' },
    { name: 'Healthy Foliage', note: 'Samsung SM-A135F (2023 hardware!)', count: 204, cls: 'red' },
    { name: 'Frog-Eye Leaf Spot', note: 'Cercospora sojina · Galaxy F34 5G', count: 169, cls: 'amber' },
  ];
  const distEl = document.getElementById('classDistBars');
  if (distEl) {
    const maxCount = 845;
    distEl.innerHTML = CLASS_DATA.map((d) => {
      const pct = ((d.count / 2769) * 100).toFixed(1);
      const w = ((d.count / maxCount) * 100).toFixed(1);
      return `
        <div class="bar-row">
          <div class="bar-meta">
            <span><strong>${d.name}</strong> <span style="color:var(--label-secondary);font-size:12px;">· ${d.note}</span></span>
            <span><strong>${d.count}</strong> (${pct}%)</span>
          </div>
          <div class="bar-track"><div class="bar-fill ${d.cls}" style="width:${w}%"></div></div>
        </div>
      `;
    }).join('');
  }

  // ---- 5-Fold × 3-Seed CV Comparison ----
  const CV_DATA = {
    f1_5dis: [
      { model: 'ConvNeXt-Tiny', group: 70.07, groupSd: 1.12, date: 67.66, dateSd: 3.27, delta: '−2.41 pp' },
      { model: 'Swin-Tiny', group: 69.58, groupSd: 1.84, date: 67.75, dateSd: 2.97, delta: '−1.82 pp' },
      { model: 'MobileViT-v2', group: 68.07, groupSd: 1.29, date: 66.54, dateSd: 2.59, delta: '−1.53 pp' },
    ],
    f1_6: [
      { model: 'ConvNeXt-Tiny', group: 74.99, groupSd: 0.99, date: 72.92, dateSd: 2.68, delta: '−2.07 pp' },
      { model: 'Swin-Tiny', group: 74.62, groupSd: 1.54, date: 73.01, dateSd: 2.45, delta: '−1.60 pp' },
      { model: 'MobileViT-v2', group: 73.33, groupSd: 1.06, date: 72.07, dateSd: 2.07, delta: '−1.27 pp' },
    ],
    acc: [
      { model: 'ConvNeXt-Tiny', group: 76.97, groupSd: 0.69, date: 75.43, dateSd: 2.73, delta: '−1.54 pp' },
      { model: 'Swin-Tiny', group: 75.95, groupSd: 1.67, date: 74.70, dateSd: 2.94, delta: '−1.25 pp' },
      { model: 'MobileViT-v2', group: 74.83, groupSd: 1.11, date: 73.76, dateSd: 2.40, delta: '−1.07 pp' },
    ],
  };

  const renderCv = (metric) => {
    const el = document.getElementById('cvBarsContainer');
    if (!el) return;
    el.innerHTML = CV_DATA[metric].map((r) => `
      <div class="cv-group-card">
        <div class="cv-model-head">
          <span class="cv-model-name">${r.model}</span>
          <span class="cv-delta">${r.delta}</span>
        </div>
        <div class="dual-bar">
          <span class="lbl">Group Split</span>
          <div class="bar-track"><div class="bar-fill muted" style="width:${r.group}%"></div></div>
          <span class="num">${r.group.toFixed(2)} ± ${r.groupSd.toFixed(2)}</span>
        </div>
        <div class="dual-bar">
          <span class="lbl">Date-Blocked</span>
          <div class="bar-track"><div class="bar-fill" style="width:${r.date}%"></div></div>
          <span class="num accent-num">${r.date.toFixed(2)} ± ${r.dateSd.toFixed(2)}</span>
        </div>
      </div>
    `).join('');
  };
  renderCv('f1_5dis');

  document.querySelectorAll('#cvMetricToggle .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#cvMetricToggle .seg-btn').forEach((b) => {
        b.classList.toggle('active', b === btn);
        b.setAttribute('aria-selected', b === btn ? 'true' : 'false');
      });
      renderCv(btn.dataset.metric);
    });
  });

  // ---- 9-Architecture Fold-0 Leaderboard (Sortable) ----
  const LEADERBOARD = [
    { name: 'ConvNeXt-Tiny', res: 320, params: 27.82, acc: 77.62, f1_6: 75.85, f1_5d: 71.02, fp16: 6.72, pNote: 'Ref.' },
    { name: 'ViT-Small', res: 224, params: 21.67, acc: 76.71, f1_6: 75.67, f1_5d: 71.05, fp16: 5.67, pNote: '0.696 (1.000)' },
    { name: 'ResNet-50', res: 320, params: 23.52, acc: 74.01, f1_6: 74.62, f1_5d: 69.54, fp16: 8.59, pNote: '0.067 (0.335)' },
    { name: 'MobileViT-v2', res: 320, params: 4.39, acc: 75.81, f1_6: 74.15, f1_5d: 68.98, fp16: 12.21, pNote: '0.295 (0.886)' },
    { name: 'MaxViT-Tiny', res: 224, params: 30.41, acc: 76.53, f1_6: 73.97, f1_5d: 68.77, fp16: 27.81, pNote: '0.581 (1.000)' },
    { name: 'DeiT-Small', res: 224, params: 21.67, acc: 74.19, f1_6: 72.76, f1_5d: 67.56, fp16: 6.48, pNote: '0.067 (0.335)' },
    { name: 'Swin-Tiny', res: 320, params: 27.52, acc: 71.84, f1_6: 71.13, f1_5d: 65.60, fp16: 18.51, pNote: '0.001 (0.007)' },
    { name: 'EfficientNet-B0', res: 320, params: 4.02, acc: 73.10, f1_6: 71.09, f1_5d: 65.31, fp16: 11.32, pNote: '0.020 (0.119)' },
    { name: 'ConvNeXt-V2 (lr=3e-4)', res: 320, params: 27.87, acc: 59.75, f1_6: 61.14, f1_5d: 53.37, fp16: 8.57, pNote: '3.2e-15 (2.5e-14)' },
  ];
  const POSTHOC_ROW = { name: 'ConvNeXt-V2 (lr=1e-4)', res: 320, params: 27.87, acc: 77.08, f1_6: 74.56, f1_5d: 69.47, fp16: 8.57, pNote: 'Post-hoc diag.' };

  let sortCol = 'f1_6';
  let sortAsc = false;

  const renderLeaderboard = () => {
    const tbody = document.getElementById('leaderboardBody');
    if (!tbody) return;
    const rows = [...LEADERBOARD].sort((a, b) => sortAsc ? a[sortCol] - b[sortCol] : b[sortCol] - a[sortCol]);
    const tr = (r, isTop = false) => `
      <tr class="${isTop ? 'highlight-row' : ''}">
        <td>${r.name}</td>
        <td class="num">${r.res}</td>
        <td class="num">${r.params.toFixed(2)}</td>
        <td class="num">${r.acc.toFixed(2)}</td>
        <td class="num ${r.f1_6 >= 75 ? 'accent-num' : r.f1_6 < 65 ? 'bad-num' : ''}">${r.f1_6.toFixed(2)}</td>
        <td class="num">${r.f1_5d.toFixed(2)}</td>
        <td class="num">${r.fp16.toFixed(2)}</td>
        <td class="num" style="color:var(--label-secondary);font-size:12.5px;">${r.pNote}</td>
      </tr>`;
    tbody.innerHTML = rows.map((r) => tr(r, r.name === 'ConvNeXt-Tiny')).join('')
      + `<tr class="divider-row"><td colspan="8">Post-hoc Learning-Rate Diagnostic Check (Excluded from Pre-specified Holm Family)</td></tr>`
      + tr(POSTHOC_ROW);
  };
  renderLeaderboard();

  document.querySelectorAll('#leaderboardTable th.sortable').forEach((th) => {
    th.addEventListener('click', () => {
      const col = th.dataset.col;
      if (sortCol === col) sortAsc = !sortAsc;
      else { sortCol = col; sortAsc = col === 'fp16' || col === 'params'; }
      renderLeaderboard();
    });
  });

  // ---- Zero-Shot External Validation ----
  const EXT_DATA = [
    {
      name: 'PlantDoc (Soybean)',
      n: 56,
      cameras: 'Canon / Nikon / Apple / No EXIF · Healthy only',
      stats: {
        convnext_tiny: { hRec: 76.79, note: '43/56 Healthy; 10 → Mosaic, 3 → Septoria.' },
        swin_t: { hRec: 76.79, note: '43/56 Healthy; remaining split across diseased.' },
        mobilevitv2_100: { hRec: 48.21, note: 'Only 27/56 recognized as Healthy zero-shot.' },
        convnext_tiny_acqinv: { hRec: 67.86, note: 'Acquisition-invariant aug still shifted −8.9 pp.' },
        '3model_cal_ensemble': { hRec: 75.00, note: 'Calibrated 3-model ensemble: 42/56 Healthy.' },
      },
    },
    {
      name: 'Mendeley 6fhphxg297.2',
      n: 188,
      cameras: 'Motorola moto z4 & Canon EOS 7D · 96 H + 92 Rust',
      stats: {
        convnext_tiny: { hRec: 19.79, note: 'Mapped 2-class F1: 88.26% (Rust 95.65%).' },
        swin_t: { hRec: 32.29, note: 'Mapped 2-class F1: 96.28% (Rust 98.91%).' },
        mobilevitv2_100: { hRec: 23.96, note: 'Mapped 2-class F1: 89.89% (Rust 92.39%).' },
        convnext_tiny_acqinv: { hRec: 14.58, note: 'Mapped 2-class F1: 89.32% (Rust 97.83%).' },
        '3model_cal_ensemble': { hRec: 27.08, note: 'Mapped 2-class F1: 92.55% (Rust 96.74%).' },
      },
    },
    {
      name: 'Mendeley bycbh73438.1',
      n: 783,
      cameras: 'Studio / Field (No EXIF) · 383 H + 400 Pest',
      stats: {
        convnext_tiny: { hRec: 97.13, note: 'Pest recall collapsed to 0.0% (mapped F1: 32.67%).' },
        swin_t: { hRec: 95.04, note: 'Pest recall collapsed to 0.25% (mapped F1: 32.89%).' },
        mobilevitv2_100: { hRec: 92.43, note: 'Pest recall collapsed to 4.0% (mapped F1: 36.20%).' },
        convnext_tiny_acqinv: { hRec: 96.87, note: 'Pest recall collapsed to 2.5% (mapped F1: 35.57%).' },
        '3model_cal_ensemble': { hRec: 97.13, note: 'Pest recall collapsed to 0.0% (mapped F1: 32.85%).' },
      },
    },
  ];

  const renderExt = (modelKey) => {
    const el = document.getElementById('extCardsContainer');
    if (!el) return;
    el.innerHTML = EXT_DATA.map((d) => {
      const s = d.stats[modelKey];
      const barCls = s.hRec < 40 ? 'red' : s.hRec < 80 ? 'amber' : '';
      const pillCls = s.hRec < 40 ? 'red' : s.hRec < 80 ? 'amber' : 'green';
      return `
        <article class="conf-card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
            <span class="pill ${pillCls}">n = ${d.n}</span>
            <span style="font-size:11.5px;color:var(--label-secondary);">CC BY 4.0</span>
          </div>
          <h3>${d.name}</h3>
          <div class="conf-stat" style="color:${s.hRec < 40 ? 'var(--red-fg)' : s.hRec < 80 ? 'var(--amber-fg)' : 'var(--accent-text)'};">${s.hRec.toFixed(2)}%</div>
          <div style="font-size:12px;color:var(--label-secondary);margin-top:-4px;">Unconstrained Healthy Recall</div>
          <div class="bar-track" style="margin:6px 0;"><div class="bar-fill ${barCls}" style="width:${s.hRec}%"></div></div>
          <p style="font-size:13px;">${d.cameras}<br><strong>${s.note}</strong></p>
        </article>
      `;
    }).join('');
  };
  renderExt('convnext_tiny');

  document.querySelectorAll('#extModelToggle .seg-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('#extModelToggle .seg-btn').forEach((b) => {
        b.classList.toggle('active', b === btn);
        b.setAttribute('aria-selected', b === btn ? 'true' : 'false');
      });
      renderExt(btn.dataset.model);
    });
  });

  // ---- Publication Figures Gallery (12 verified figures) ----
  const FIGURES = [
    { src: 'assets/final_figures/fig_study_area_maharashtra.jpg', num: 'Study Area', title: 'Maharashtra Source Villages (Sangli & Satara)' },
    { src: 'assets/final_figures/fig01_class_examples.jpg', num: 'Figure 1', title: 'Representative 320×320 Samples Across Six Classes' },
    { src: 'assets/final_figures/fig02_dataset_exif_splits.png', num: 'Figure 2', title: 'Curated Counts, 100% EXIF Separation & Overlap' },
    { src: 'assets/final_figures/fig05_training_curves_verified.png', num: 'Figure 3', title: 'Verified Per-Epoch Validation Macro-F1 Curves' },
    { src: 'assets/final_figures/fig03_cv_group_vs_session.png', num: 'Figure 4', title: '5-Fold × 3-Seed Group vs. Date-Blocked Macro-F1' },
    { src: 'assets/final_figures/fig04_confusion_and_perclass.png', num: 'Figure 5', title: 'Pooled OOF (N = 2,769) Per-Class F1 & Confusion Matrix' },
    { src: 'assets/final_figures/fig06_controlled_6to4_and_baselines.png', num: 'Figure 6', title: '6-to-4 Decomposition & 9-Architecture Leaderboard' },
    { src: 'assets/final_figures/fig07_shortcut_and_external_proof.png', num: 'Figure 7', title: 'Stress Probes, Background-Only & External Recall' },
    { src: 'assets/final_figures/fig08_hnsr_5fold_comparison.png', num: 'Figure 8', title: '5-Fold Baseline vs. Hard-HNSR vs. Residual-HNSR' },
    { src: 'assets/final_figures/fig09_gradcam_faithfulness.png', num: 'Figure 9', title: '10-Step Grad-CAM Deletion AUC Faithfulness (n = 120)' },
    { src: 'assets/final_figures/fig10_efficiency_deployment.png', num: 'Figure 10', title: 'GMACs vs. GFLOPs, GPU-Busy & ONNX FP32 vs. INT8' },
    { src: 'assets/final_figures/fig12_odisha_ganjam_map.jpg', num: 'Figure 11', title: 'Odisha & Ganjam District Validation Sites Map' },
  ];

  const figGrid = document.getElementById('figuresGrid');
  if (figGrid) {
    figGrid.innerHTML = FIGURES.map((f, i) => `
      <figure class="fig-card" data-fig-idx="${i}">
        <div class="fig-thumb"><img src="${f.src}" alt="${f.num}: ${f.title}" loading="lazy"></div>
        <figcaption class="fig-meta">
          <div class="fig-num">${f.num}</div>
          <div class="fig-title">${f.title}</div>
        </figcaption>
      </figure>
    `).join('');
  }

  // ---- Lightbox ----
  const lb = document.getElementById('lightbox');
  const lbImg = document.getElementById('lbImg');
  const lbCap = document.getElementById('lbCaption');
  const lbPrev = document.getElementById('lbPrev');
  const lbNext = document.getElementById('lbNext');
  let activeGallery = [];
  let activeIdx = 0;

  const showLbItem = (idx) => {
    if (!activeGallery.length) return;
    activeIdx = (idx + activeGallery.length) % activeGallery.length;
    const item = activeGallery[activeIdx];
    lbImg.src = item.src;
    lbImg.alt = item.caption;
    lbCap.textContent = item.caption;
    lb.classList.toggle('app-mode', Boolean(item.isApp));
    const multi = activeGallery.length > 1;
    lbPrev.style.display = multi ? '' : 'none';
    lbNext.style.display = multi ? '' : 'none';
  };

  const openLb = (items, startIdx = 0) => {
    activeGallery = items;
    showLbItem(startIdx);
    lb.classList.add('open');
  };

  const closeLb = () => lb.classList.remove('open');

  figGrid?.addEventListener('click', (e) => {
    const card = e.target.closest('[data-fig-idx]');
    if (!card) return;
    openLb(FIGURES.map((f) => ({ src: f.src, caption: `${f.num}: ${f.title}`, isApp: false })), Number(card.dataset.figIdx));
  });

  document.querySelectorAll('[data-lightbox]').forEach((el) => {
    el.addEventListener('click', () => {
      openLb([{ src: el.dataset.lightbox, caption: el.dataset.caption || '', isApp: el.dataset.app === 'true' }], 0);
    });
  });

  document.getElementById('lbClose')?.addEventListener('click', closeLb);
  lbPrev?.addEventListener('click', () => showLbItem(activeIdx - 1));
  lbNext?.addEventListener('click', () => showLbItem(activeIdx + 1));
  lb?.addEventListener('click', (e) => { if (e.target === lb) closeLb(); });
  document.addEventListener('keydown', (e) => {
    if (!lb.classList.contains('open')) return;
    if (e.key === 'Escape') closeLb();
    if (e.key === 'ArrowLeft') showLbItem(activeIdx - 1);
    if (e.key === 'ArrowRight') showLbItem(activeIdx + 1);
  });

  // ---- Copy BibTeX ----
  document.getElementById('copyBibBtn')?.addEventListener('click', async (e) => {
    const text = document.getElementById('bibtexBlock')?.textContent || '';
    try {
      await navigator.clipboard.writeText(text);
      const btn = e.currentTarget;
      const orig = btn.textContent;
      btn.textContent = 'Copied!';
      setTimeout(() => { btn.textContent = orig; }, 1600);
    } catch {
      alert('Copy failed — select and copy the BibTeX block manually.');
    }
  });

  // ---- Optional Zero-Key Live Browser Preview (Open-Meteo + GBIF) ----
  const fetchLivePreview = async () => {
    const sprayEl = document.getElementById('liveSpray');
    const tempEl = document.getElementById('liveTemp');
    const gbifEl = document.getElementById('liveGbif');
    const btn = document.getElementById('refreshLiveBtn');
    if (btn) btn.textContent = 'Loading…';

    try {
      const omUrl = 'https://api.open-meteo.com/v1/forecast?latitude=19.3150&longitude=84.7941&current=temperature_2m,relative_humidity_2m,wind_speed_10m&hourly=precipitation_probability,wind_speed_10m&forecast_days=1&timezone=auto';
      const [omRes, gbRes] = await Promise.allSettled([
        fetch(omUrl).then((r) => r.ok ? r.json() : Promise.reject(r.status)),
        fetch('https://api.gbif.org/v1/occurrence/search?taxonKey=2514154&country=IN&limit=0').then((r) => r.ok ? r.json() : Promise.reject(r.status)),
      ]);

      if (omRes.status === 'fulfilled') {
        const d = omRes.value;
        const curT = Number(d.current.temperature_2m).toFixed(1);
        const curH = Math.round(d.current.relative_humidity_2m);
        const curW = Number(d.current.wind_speed_10m).toFixed(0);
        const probs = (d.hourly?.precipitation_probability || []).slice(0, 6);
        const maxRain = probs.length ? Math.max(...probs) : 0;
        const risk = maxRain >= 50 || Number(curW) >= 18 ? 'UNSAFE' : maxRain >= 25 || Number(curW) >= 12 || Number(curT) > 34 ? 'CAUTION' : 'SAFE';
        const pillCls = risk === 'SAFE' ? 'green' : risk === 'CAUTION' ? 'amber' : 'red';
        sprayEl.innerHTML = `<span class="pill ${pillCls}">${risk}</span> <span style="font-size:12.5px;color:var(--label-secondary);">max ${maxRain}% rain</span>`;
        tempEl.textContent = `${curT} °C · ${curH}% RH · ${curW} km/h`;
      } else {
        sprayEl.textContent = 'Unavailable offline';
        tempEl.textContent = '—';
      }

      if (gbRes.status === 'fulfilled') {
        const cnt = Number(gbRes.value.count || 0).toLocaleString('en-US');
        gbifEl.textContent = `${cnt} India records (taxonKey 2514154)`;
      } else {
        gbifEl.textContent = 'Unavailable offline';
      }
    } finally {
      if (btn) btn.textContent = 'Fetch Live';
    }
  };

  document.getElementById('refreshLiveBtn')?.addEventListener('click', fetchLivePreview);
  fetchLivePreview();
})();
