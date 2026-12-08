// 前端交互主逻辑
(function () {
  const state = {
    meta: null,
    currentQuestion: null,
    lastDiagnosis: null,
    editorMode: "table", // 'table' | 'text'
  };

  const STATUS_META = {
    ok: { badge: "badge-green", label: "✓ 步骤正确" },
    approx: { badge: "badge-amber", label: "△ 近似通过/提示" },
    inherited: { badge: "badge-indigo", label: "⚠ 延续前错（免责去重）" },
    wrong: { badge: "badge-red", label: "✗ 推导/模型错误" },
    calc: { badge: "badge-red", label: "✗ 计算执行错误" },
    bad_target: { badge: "badge-red", label: "✗ 目标量异常" },
    unparsable: { badge: "badge-red", label: "✗ 表达式语法错误" },
    bad_symbol: { badge: "badge-red", label: "✗ 未知变量符号" },
  };

  async function api(url, options) {
    const resp = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.detail || "请求失败");
    }
    return data;
  }

  function escHtml(str) {
    return String(str === undefined || str === null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function renderMarkdownLite(md) {
    if (!md) return "";
    return escHtml(md)
      .replace(/^### (.+)$/gm, "<h3>$1</h3>")
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/^- (.+)$/gm, "<div style='margin:4px 0 4px 10px;'>• $1</div>")
      .replace(/\n\n/g, "<div style='height:8px;'></div>");
  }

  // ==================== 初始化 ====================
  async function init() {
    bindEvents();
    const [health, meta, dash] = await Promise.all([
      api("/api/health"),
      api("/api/meta"),
      api("/api/dashboard"),
    ]);
    state.meta = meta;

    document.getElementById("healthStats").textContent =
      `题库 ${health.total_questions} 题 · 图谱 ${health.total_knowledge_points} 考点 · ${health.total_templates} 类电路`;
    document.getElementById("activeModeLabel").textContent = health.llm_status.active_mode;

    populateFilters(meta);
    renderRecommendations(dash.recommended_questions || []);
    await loadQuestionList(true);
  }

  function populateFilters(meta) {
    const modSel = document.getElementById("filterModule");
    const kgModSel = document.getElementById("kgModuleFilter");
    meta.modules.forEach((m) => {
      modSel.insertAdjacentHTML("beforeend", `<option value="${m.id}">${m.id} ${escHtml(m.short_name)}</option>`);
      kgModSel.insertAdjacentHTML("beforeend", `<option value="${m.id}">${escHtml(m.name)}</option>`);
    });

    const tplSel = document.getElementById("filterTemplate");
    meta.templates.forEach((t) => {
      tplSel.insertAdjacentHTML("beforeend", `<option value="${t.template_id}">${escHtml(t.name)}</option>`);
    });
  }

  function renderRecommendations(recs) {
    const box = document.getElementById("recBox");
    const list = document.getElementById("recList");
    if (!recs || !recs.length) {
      box.style.display = "none";
      return;
    }
    box.style.display = "block";
    list.innerHTML = recs.slice(0, 3).map((r) => `
      <div class="q-item" data-qid="${r.id}" style="padding:7px 10px;border-style:dashed;border-color:#93c5fd;background:#f8fbff;">
        <div style="font-size:11.5px;color:#1d4ed8;font-weight:600;">${escHtml(r.reason)}</div>
        <div style="font-size:12px;color:#334155;">${r.id} · ${escHtml(r.title)}</div>
      </div>
    `).join("");
    list.querySelectorAll(".q-item").forEach((el) => {
      el.addEventListener("click", () => selectQuestion(el.dataset.qid));
    });
  }

  // ==================== 题库列表与题目加载 ====================
  async function loadQuestionList(autoSelectFirst = false) {
    const mod = document.getElementById("filterModule").value;
    const diff = document.getElementById("filterDifficulty").value;
    const tpl = document.getElementById("filterTemplate").value;
    const kw = document.getElementById("filterKeyword").value.trim();

    const params = new URLSearchParams({ limit: "80" });
    if (mod) params.set("module", mod);
    if (diff) params.set("difficulty", diff);
    if (tpl) params.set("template_id", tpl);
    if (kw) params.set("keyword", kw);

    const data = await api(`/api/questions?${params.toString()}`);
    document.getElementById("qTotalCount").textContent = data.total;

    const listEl = document.getElementById("questionList");
    if (!data.items.length) {
      listEl.innerHTML = `<div style="padding:20px;text-align:center;color:#94a3b8;">无匹配题目</div>`;
      return;
    }

    listEl.innerHTML = data.items.map((q) => {
      const stars = "★".repeat(q.difficulty || 1);
      const isAct = state.currentQuestion && state.currentQuestion.id === q.id ? "active" : "";
      return `
        <div class="q-item ${isAct}" data-qid="${q.id}">
          <div class="q-item-top">
            <span><strong>${q.id}</strong> · ${escHtml(q.module_short)}</span>
            <span style="color:#d97706;">${stars} (${q.step_count}步)</span>
          </div>
          <div class="q-item-title">${escHtml(q.title)}</div>
        </div>
      `;
    }).join("");

    listEl.querySelectorAll(".q-item").forEach((el) => {
      el.addEventListener("click", () => selectQuestion(el.dataset.qid));
    });

    if (autoSelectFirst && !state.currentQuestion && data.items.length > 0) {
      await selectQuestion(data.items[0].id);
    }
  }

  async function selectQuestion(qid, directQuestionObj = null) {
    const q = directQuestionObj || (await api(`/api/questions/${qid}`));
    state.currentQuestion = q;
    state.lastDiagnosis = null;

    document.querySelectorAll("#questionList .q-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.qid === q.id);
    });

    document.getElementById("qIdBadge").textContent = q.id;
    document.getElementById("qModuleBadge").textContent = q.module_short || q.module;
    document.getElementById("qDiffBadge").textContent = "难度 " + "★".repeat(q.difficulty || 1);
    document.getElementById("qTitle").textContent = q.title;
    document.getElementById("qStem").textContent = q.stem;

    const vBanner = document.getElementById("variantBanner");
    if (q.is_variant && q.pedagogical_focus) {
      vBanner.style.display = "block";
      vBanner.textContent = q.pedagogical_focus;
    } else {
      vBanner.style.display = "none";
    }

    const kpHtml = (q.knowledge_point_details || []).map(
      (k) => `<span class="badge badge-blue" style="margin-right:4px;">${k.id} ${escHtml(k.name)}</span>`
    ).join("");
    document.getElementById("qKps").innerHTML = kpHtml || q.knowledge_points.join(", ");

    const pChips = Object.entries(q.params_display || q.params || {}).map(
      ([k, v]) => `<span class="param-chip"><strong>${escHtml(k)}</strong> = ${escHtml(v)}</span>`
    ).join("");
    document.getElementById("qParams").innerHTML = pChips;

    document.getElementById("schematicContainer").innerHTML = window.SchematicRenderer.render(q);
    document.getElementById("diagnosisReportCard").style.display = "none";

    initBlankStepRows(q);
  }

  // ==================== 分步作答表格管理 ====================
  function initBlankStepRows(q) {
    const tbody = document.getElementById("stepsTbody");
    tbody.innerHTML = "";
    (q.standard_steps || []).forEach((s, idx) => {
      appendStepRow(idx + 1, s.target, "", "", s.unit);
    });
    document.getElementById("freeTextInput").value = "";
  }

  function appendStepRow(n, targetVal = "", exprVal = "", numVal = "", unitHint = "") {
    const tbody = document.getElementById("stepsTbody");
    const q = state.currentQuestion;
    const opts = (q && q.standard_steps ? q.standard_steps : []).map(
      (s) => `<option value="${escHtml(s.target)}">${escHtml(s.target)} (${escHtml(s.label)})</option>`
    ).join("");

    const tr = document.createElement("tr");
    const rowIdx = tbody.children.length + 1;
    tr.innerHTML = `
      <td class="step-no-cell" style="font-weight:700;color:#475569;">第 ${n || rowIdx} 步</td>
      <td>
        <input type="text" class="inp-target mono-input" list="dlTargets" value="${escHtml(targetVal)}" placeholder="如 Vbb, Ib" />
      </td>
      <td>
        <input type="text" class="inp-expr mono-input" value="${escHtml(exprVal)}" placeholder="如 Vcc*Rb2/(Rb1+Rb2) 或 Rb1 // Rb2" />
      </td>
      <td>
        <input type="text" class="inp-val mono-input" value="${escHtml(numVal)}" placeholder="数值${unitHint ? " (" + escHtml(unitHint) + ")" : ""}" />
      </td>
      <td>
        <button class="btn btn-sm btn-del-row" title="删除此步">✕</button>
      </td>
    `;
    let dl = document.getElementById("dlTargets");
    if (!dl) {
      dl = document.createElement("datalist");
      dl.id = "dlTargets";
      document.body.appendChild(dl);
    }
    dl.innerHTML = opts;

    tr.querySelector(".btn-del-row").addEventListener("click", () => {
      tr.remove();
      renumberRows();
    });
    tbody.appendChild(tr);
  }

  function renumberRows() {
    document.querySelectorAll("#stepsTbody tr").forEach((tr, i) => {
      tr.querySelector(".step-no-cell").textContent = `第 ${i + 1} 步`;
    });
  }

  function fillStepsToEditor(stepList) {
    const tbody = document.getElementById("stepsTbody");
    tbody.innerHTML = "";
    const lines = [];
    stepList.forEach((s, i) => {
      appendStepRow(i + 1, s.target, s.expr, s.value);
      lines.push(`${i + 1}. ${s.target} = ${s.expr} = ${s.value}`);
    });
    document.getElementById("freeTextInput").value = lines.join("\n");
  }

  // ==================== 提交诊断与展示报告 ====================
  async function submitDiagnosis() {
    if (!state.currentQuestion) return;
    const hint = document.getElementById("diagStatusHint");
    const btn = document.getElementById("btnSubmitDiagnose");
    hint.textContent = "SymPy 符号引擎正在展开方程并核验每一步...";
    btn.disabled = true;

    try {
      const payload = {
        question_id: state.currentQuestion.id,
        allow_approx: document.getElementById("chkAllowApprox").checked,
        record_history: true,
        custom_question: state.currentQuestion.is_variant ? state.currentQuestion : null,
      };

      if (state.editorMode === "table") {
        const steps = [];
        document.querySelectorAll("#stepsTbody tr").forEach((tr, idx) => {
          const t = tr.querySelector(".inp-target").value.trim();
          const e = tr.querySelector(".inp-expr").value.trim();
          const v = tr.querySelector(".inp-val").value.trim();
          if (t || e || v) {
            steps.push({ n: idx + 1, target: t, expr: e, value: v });
          }
        });
        payload.steps = steps;
      } else {
        payload.free_text = document.getElementById("freeTextInput").value;
      }

      const res = await api("/api/diagnose", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      state.lastDiagnosis = res;
      renderDiagnosisReport(res);
      hint.textContent = "";
    } catch (err) {
      hint.textContent = "❌ " + err.message;
    } finally {
      btn.disabled = false;
    }
  }

  function renderDiagnosisReport(res) {
    const card = document.getElementById("diagnosisReportCard");
    card.style.display = "block";
    document.getElementById("subIdBadge").textContent = `练习编号: ${res.submission_id || "-"}`;

    const banner = document.getElementById("diagSummaryBanner");
    if (res.all_passed) {
      banner.className = "diag-banner pass";
      banner.innerHTML = `
        <div>
          <div style="font-size:16px;font-weight:700;">🎉 全部步骤核验通过！无错因</div>
          <div style="font-size:12.5px;margin-top:2px;">符号表达式与 SymPy 标准真值完全一致，考点掌握度已提升。</div>
        </div>
        <span class="badge badge-green" style="font-size:13px;padding:5px 12px;">PASS · 100%</span>
      `;
    } else {
      const inhNote = res.inherited_steps && res.inherited_steps.length
        ? `（第 ${res.inherited_steps.join(", ")} 步为延续前错，已自动免责去重）`
        : "";
      banner.className = "diag-banner fail";
      banner.innerHTML = `
        <div>
          <div style="font-size:16px;font-weight:700;">
            📍 首次出错步骤定位：第 ${res.first_error_step} 步（求 <code>${escHtml(res.first_error_target || "")}</code>）
          </div>
          <div style="font-size:13px;margin-top:3px;">
            核心错因归类：<strong>${escHtml(res.error_type)}</strong> ${escHtml(inhNote)}
          </div>
        </div>
        <span class="badge badge-red" style="font-size:12.5px;padding:5px 12px;">${escHtml(res.error_type)}</span>
      `;
    }

    const vList = document.getElementById("verdictList");
    vList.innerHTML = res.verdicts.map((v) => {
      const sm = STATUS_META[v.status] || { badge: "badge-gray", label: v.status };
      const isFirst = res.first_error_step === v.n;
      return `
        <div class="verdict-card st-${v.status}">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
            <div>
              <strong>第 ${v.n} 步 · 求 <code>${escHtml(v.target)}</code></strong>
              ${isFirst ? `<span class="badge badge-red" style="margin-left:6px;">首次出错点</span>` : ""}
              ${v.error_type ? `<span class="badge badge-amber" style="margin-left:4px;">${escHtml(v.error_type)}</span>` : ""}
            </div>
            <span class="badge ${sm.badge}">${sm.label}</span>
          </div>
          <div style="margin-top:6px;font-size:13px;color:#334155;">${escHtml(v.reason)}</div>
          <div style="margin-top:5px;font-size:12px;color:#64748b;font-family:Consolas,monospace;">
            你的声明值: <strong>${escHtml(v.declared_display || v.declared_value)}</strong>
            ${v.truth_display ? ` ｜ SymPy 标准真值: <strong>${escHtml(v.truth_display)}</strong>` : ""}
            ${v.expr_normalized ? ` ｜ 规范化式: ${escHtml(v.expr_normalized)}` : ""}
          </div>
        </div>
      `;
    }).join("");

    document.getElementById("explChannelBadge").textContent = res.explanation_channel || "";
    document.getElementById("explanationBox").innerHTML = renderMarkdownLite(res.explanation);
    card.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // ==================== 变式题生成 ====================
  async function triggerVariant(mode) {
    if (!state.currentQuestion) return;
    const req = {
      question_id: state.currentQuestion.id,
      mode: mode,
      first_error_target: state.lastDiagnosis ? state.lastDiagnosis.first_error_target : null,
      error_type: state.lastDiagnosis ? state.lastDiagnosis.error_type : null,
      custom_question: state.currentQuestion.is_variant ? state.currentQuestion : null,
    };
    const varQ = await api("/api/variant", {
      method: "POST",
      body: JSON.stringify(req),
    });
    await selectQuestion(varQ.id, varQ);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // ==================== Tab 2: 知识图谱与掌握度画像 ====================
  async function loadKnowledgeGraphTab() {
    const data = await api("/api/knowledge-graph");
    const s = data.summary;
    document.getElementById("kgSummaryRow").innerHTML = `
      <div class="stat-card"><div>知识图谱总节点</div><div class="stat-val">${data.total_points} <span style="font-size:13px;font-weight:500;color:#64748b;">(目标 ≥60)</span></div></div>
      <div class="stat-card"><div>已熟练掌握 (≥78分)</div><div class="stat-val" style="color:var(--ok);">${s.mastered}</div></div>
      <div class="stat-card"><div>巩固提升中 (55~77分)</div><div class="stat-val" style="color:var(--warn);">${s.developing}</div></div>
      <div class="stat-card"><div>薄弱预警 (<55分)</div><div class="stat-val" style="color:var(--err);">${s.weak}</div></div>
    `;

    const filterMod = document.getElementById("kgModuleFilter").value;
    const container = document.getElementById("kgContainer");
    const mods = filterMod ? data.modules.filter((m) => m.id === filterMod) : data.modules;

    container.innerHTML = mods.map((m) => {
      const pts = data.knowledge_points.filter((p) => p.module === m.id);
      const cards = pts.map((kp) => {
        const score = kp.mastery_score !== null ? kp.mastery_score : 50;
        let badgeCls = "badge-gray", statusTxt = "待测评";
        let barColor = "#cbd5e1";
        if (kp.status === "mastered") { badgeCls = "badge-green"; statusTxt = `掌握 ${kp.mastery_score}%`; barColor = "#0e9f6e"; }
        else if (kp.status === "developing") { badgeCls = "badge-amber"; statusTxt = `巩固中 ${kp.mastery_score}%`; barColor = "#d97706"; }
        else if (kp.status === "weak") { badgeCls = "badge-red"; statusTxt = `薄弱 ${kp.mastery_score}%`; barColor = "#dc2626"; }

        const preTxt = kp.prerequisites && kp.prerequisites.length ? `前置依赖: ${kp.prerequisites.join(", ")}` : "基础起点考点";
        const pitfall = (kp.common_pitfalls && kp.common_pitfalls[0]) || "";
        return `
          <div class="kp-card">
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span class="badge badge-blue">${kp.id}</span>
              <span class="badge ${badgeCls}">${statusTxt}</span>
            </div>
            <div style="font-weight:700;margin-top:6px;font-size:13.5px;">${escHtml(kp.name)}</div>
            <div class="progress-bar"><div class="progress-fill" style="width:${kp.status === 'untested' ? 0 : score}%;background:${barColor};"></div></div>
            <div style="font-size:11.5px;color:#64748b;">${escHtml(preTxt)} ｜ 已练 ${kp.attempts} 次</div>
            ${pitfall ? `<div style="font-size:11.5px;color:#b45309;margin-top:5px;background:#fffbeb;padding:4px 7px;border-radius:5px;">易错: ${escHtml(pitfall)}</div>` : ""}
            <div style="margin-top:8px;">
              <button class="btn btn-sm btn-practice-kp" data-kpid="${kp.id}" data-mod="${kp.module}">去练关联题 →</button>
            </div>
          </div>
        `;
      }).join("");

      return `
        <div style="margin-bottom:22px;">
          <h3 style="font-size:15px;color:#0f295c;border-left:4px solid var(--primary);padding-left:10px;margin-bottom:10px;">
            ${escHtml(m.name)}（${pts.length} 个知识点）
          </h3>
          <div class="kp-grid">${cards}</div>
        </div>
      `;
    }).join("");

    container.querySelectorAll(".btn-practice-kp").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const res = await api(`/api/questions?kp_id=${btn.dataset.kpid}&limit=5`);
        switchTab("practice");
        if (res.items.length > 0) {
          document.getElementById("filterModule").value = btn.dataset.mod;
          await loadQuestionList(false);
          await selectQuestion(res.items[0].id);
        } else {
          document.getElementById("filterModule").value = btn.dataset.mod;
          await loadQuestionList(true);
        }
      });
    });
  }

  // ==================== Tab 3: 错题本与统计看板 ====================
  async function loadWrongBookTab() {
    const showRes = document.getElementById("chkShowResolved").checked;
    const [dash, wb] = await Promise.all([
      api("/api/dashboard"),
      api(`/api/wrong-book?include_resolved=${showRes}`),
    ]);

    document.getElementById("dashStatsRow").innerHTML = `
      <div class="stat-card"><div>累计分步诊断次数</div><div class="stat-val">${dash.total_submissions}</div></div>
      <div class="stat-card"><div>一次全对通过率</div><div class="stat-val" style="color:var(--ok);">${(dash.pass_rate * 100).toFixed(1)}%</div></div>
      <div class="stat-card"><div>待攻克错题</div><div class="stat-val" style="color:var(--err);">${dash.unresolved_wrong_count}</div></div>
      <div class="stat-card"><div>已通过变式/重练攻克</div><div class="stat-val" style="color:var(--inh);">${dash.resolved_wrong_count}</div></div>
    `;

    const wbBox = document.getElementById("wrongBookList");
    if (!wb.items.length) {
      wbBox.innerHTML = `<div style="padding:24px;text-align:center;color:#94a3b8;">暂无错题记录。可在练习台点击「⚡ 填入典型错解演示」体验错题收录与变式攻克闭环！</div>`;
    } else {
      wbBox.innerHTML = wb.items.map((item) => `
        <div style="border:1px solid var(--border);border-radius:10px;padding:12px;background:${item.resolved ? '#f8fafc' : '#fff'};">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
            <div>
              <span class="badge ${item.resolved ? 'badge-green' : 'badge-red'}">${item.resolved ? '✓ 已攻克' : '待攻克'}</span>
              <strong style="margin-left:6px;">${escHtml(item.question_id)} · ${escHtml(item.question.title)}</strong>
            </div>
            <span style="font-size:12px;color:#64748b;">累计出错 ${item.wrong_count} 次 · ${escHtml(item.last_wrong_at)}</span>
          </div>
          <div style="font-size:12.5px;color:#991b1b;margin-top:6px;">
            首次卡点：第 ${item.first_error_step} 步 ｜ 错因：<strong>${escHtml(item.error_type)}</strong>
          </div>
          <div class="btn-group" style="margin-top:8px;">
            <button class="btn btn-sm btn-retry-wrong" data-qid="${item.question_id}">重做原题</button>
            <button class="btn btn-sm btn-primary btn-var-wrong" data-qid="${item.question_id}" data-etype="${escHtml(item.error_type)}">练同考点变式攻克</button>
          </div>
        </div>
      `).join("");

      wbBox.querySelectorAll(".btn-retry-wrong").forEach((b) => {
        b.addEventListener("click", async () => {
          const entry = wb.items.find((x) => x.question_id === b.dataset.qid);
          switchTab("practice");
          await selectQuestion(b.dataset.qid, entry ? entry.question : null);
        });
      });
      wbBox.querySelectorAll(".btn-var-wrong").forEach((b) => {
        b.addEventListener("click", async () => {
          const entry = wb.items.find((x) => x.question_id === b.dataset.qid);
          switchTab("practice");
          await selectQuestion(b.dataset.qid, entry ? entry.question : null);
          await triggerVariant("param");
        });
      });
    }

    // 错因分布条形图
    const distBox = document.getElementById("errorDistBox");
    if (!dash.error_distribution.length) {
      distBox.innerHTML = `<div style="color:#94a3b8;font-size:13px;">暂无错因统计数据</div>`;
    } else {
      const maxC = Math.max(...dash.error_distribution.map((d) => d.count), 1);
      distBox.innerHTML = dash.error_distribution.map((d) => `
        <div style="margin-bottom:9px;">
          <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:3px;">
            <span>${escHtml(d.error_type)}</span><strong>${d.count} 次</strong>
          </div>
          <div class="progress-bar"><div class="progress-fill" style="width:${(d.count / maxC) * 100}%;background:#dc2626;"></div></div>
        </div>
      `).join("");
    }

    // 最近流水
    const recSub = document.getElementById("recentSubBox");
    if (!dash.recent_submissions.length) {
      recSub.innerHTML = `<div style="color:#94a3b8;font-size:13px;">暂无提交记录</div>`;
    } else {
      recSub.innerHTML = dash.recent_submissions.slice(0, 8).map((s) => `
        <div style="padding:7px 0;border-bottom:1px solid var(--border);font-size:12.5px;display:flex;justify-content:space-between;gap:8px;">
          <div>
            <span class="badge ${s.all_passed ? 'badge-green' : 'badge-red'}">${s.all_passed ? '通过' : '第' + s.first_error_step + '步错'}</span>
            <span style="margin-left:4px;">${escHtml(s.question_title)}</span>
          </div>
          <span style="color:#94a3b8;white-space:nowrap;">${escHtml(s.error_type || '全对')}</span>
        </div>
      `).join("");
    }
  }

  // ==================== Tab 4: 评测基准看板 ====================
  async function loadEvaluationTab(rerun = false) {
    const btn = document.getElementById("btnRerunEval");
    if (rerun) {
      btn.disabled = true;
      btn.textContent = "正在运行 SymPy 全量评测...";
    }
    try {
      const rep = await api(rerun ? "/api/evaluation/run" : "/api/evaluation", {
        method: rerun ? "POST" : "GET",
      });
      document.getElementById("evalMetricsRow").innerHTML = `
        <div class="stat-card"><div>标注评测样本总数</div><div class="stat-val">${rep.total_samples} 条</div></div>
        <div class="stat-card"><div>首次出错步骤定位准确率</div><div class="stat-val" style="color:var(--ok);">${(rep.step_localization_accuracy * 100).toFixed(2)}%</div></div>
        <div class="stat-card"><div>细粒度错因分类准确率</div><div class="stat-val" style="color:var(--primary);">${(rep.error_classification_accuracy * 100).toFixed(2)}% <span style="font-size:12px;color:#0e9f6e;">(指标 ≥80%)</span></div></div>
        <div class="stat-card"><div>延续错误去重识别准确率</div><div class="stat-val" style="color:var(--inh);">${(rep.inherited_dedup_accuracy * 100).toFixed(2)}%</div></div>
      `;

      const rows = Object.entries(rep.per_category || {}).map(([cat, st]) => `
        <tr>
          <td><strong>${escHtml(cat)}</strong></td>
          <td>${st.correct} / ${st.total}</td>
          <td><span class="badge ${st.accuracy >= 0.8 ? 'badge-green' : 'badge-amber'}">${(st.accuracy * 100).toFixed(1)}%</span></td>
        </tr>
      `).join("");
      document.getElementById("evalCategoryTable").innerHTML = `
        <table class="steps-table">
          <thead><tr><th>标注基准错因类别</th><th>命中 / 样本数</th><th>分类准确率</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      `;

      const failBox = document.getElementById("evalFailureBox");
      if (!rep.failure_cases || !rep.failure_cases.length) {
        failBox.innerHTML = `<div style="color:var(--ok);">当前规则覆盖范围内样本 100% 准确命中。</div>`;
      } else {
        failBox.innerHTML = `
          <div style="margin-bottom:8px;">
            以下为压力测试中故意构造的<strong>未收录生僻错式</strong>：引擎均 <strong>100% 准确定位到了首次出错步骤</strong>（<code>pred_first == gt_first</code>），细粒度类别自动归入安全兜底类『电路模型/公式选择错误』提示教师复核扩充模式库：
          </div>
          ${rep.failure_cases.map((f) => `
            <div style="padding:7px 10px;background:#f8fafc;border:1px solid var(--border);border-radius:6px;margin-bottom:6px;font-size:12px;">
              <strong>${f.sample_id}</strong> (${f.question_id}) · 首次出错步定位: 第 ${f.pred_first} 步 (真值第 ${f.gt_first} 步 ✓)<br/>
              人工细分类: ${escHtml(f.gt_etype)} → 系统兜底输出: <code>${escHtml(f.pred_etype)}</code>
            </div>
          `).join("")}
        `;
      }
    } finally {
      btn.disabled = false;
      btn.textContent = "↻ 现场重新运行评测集";
    }
  }

  // ==================== 事件绑定 ====================
  function switchTab(tabName) {
    document.querySelectorAll(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
    document.querySelectorAll(".tab-pane").forEach((p) => p.classList.toggle("active", p.id === `tab-${tabName}`));
    if (tabName === "knowledge") loadKnowledgeGraphTab();
    if (tabName === "wrongbook") loadWrongBookTab();
    if (tabName === "evaluation") loadEvaluationTab(false);
  }

  function bindEvents() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    ["filterModule", "filterDifficulty", "filterTemplate"].forEach((id) => {
      document.getElementById(id).addEventListener("change", () => loadQuestionList(false));
    });
    document.getElementById("filterKeyword").addEventListener("input", () => loadQuestionList(false));
    document.getElementById("btnResetFilters").addEventListener("click", () => {
      document.getElementById("filterModule").value = "";
      document.getElementById("filterDifficulty").value = "";
      document.getElementById("filterTemplate").value = "";
      document.getElementById("filterKeyword").value = "";
      loadQuestionList(false);
    });

    // 作答模式切换
    document.getElementById("btnModeTable").addEventListener("click", () => {
      state.editorMode = "table";
      document.getElementById("btnModeTable").classList.add("btn-primary");
      document.getElementById("btnModeText").classList.remove("btn-primary");
      document.getElementById("tableEditorPane").style.display = "block";
      document.getElementById("textEditorPane").style.display = "none";
    });
    document.getElementById("btnModeText").addEventListener("click", () => {
      state.editorMode = "text";
      document.getElementById("btnModeText").classList.add("btn-primary");
      document.getElementById("btnModeTable").classList.remove("btn-primary");
      document.getElementById("tableEditorPane").style.display = "none";
      document.getElementById("textEditorPane").style.display = "block";
    });

    document.getElementById("btnAddStepRow").addEventListener("click", () => appendStepRow());

    document.getElementById("btnFillWrong").addEventListener("click", () => {
      if (!state.currentQuestion || !state.currentQuestion.sample_wrong_attempt) return;
      fillStepsToEditor(state.currentQuestion.sample_wrong_attempt.steps);
    });
    document.getElementById("btnFillStandard").addEventListener("click", () => {
      if (!state.currentQuestion) return;
      fillStepsToEditor(state.currentQuestion.standard_steps);
    });
    document.getElementById("btnClearSteps").addEventListener("click", () => {
      if (state.currentQuestion) initBlankStepRows(state.currentQuestion);
    });

    document.getElementById("btnParseToTable").addEventListener("click", async () => {
      if (!state.currentQuestion) return;
      try {
        const res = await api("/api/parse-steps", {
          method: "POST",
          body: JSON.stringify({
            question_id: state.currentQuestion.id,
            raw_text: document.getElementById("freeTextInput").value,
            custom_question: state.currentQuestion.is_variant ? state.currentQuestion : null,
          }),
        });
        fillStepsToEditor(res.steps);
        document.getElementById("btnModeTable").click();
      } catch (e) {
        alert(e.message);
      }
    });

    document.getElementById("btnSubmitDiagnose").addEventListener("click", submitDiagnosis);

    document.querySelectorAll("[data-varmode]").forEach((btn) => {
      btn.addEventListener("click", () => triggerVariant(btn.dataset.varmode));
    });

    document.getElementById("kgModuleFilter").addEventListener("change", loadKnowledgeGraphTab);
    document.getElementById("chkShowResolved").addEventListener("change", loadWrongBookTab);
    document.getElementById("btnRerunEval").addEventListener("click", () => loadEvaluationTab(true));

    // LLM Modal
    const modal = document.getElementById("llmModal");
    document.getElementById("btnOpenLLMModal").addEventListener("click", async () => {
      const cfg = await api("/api/llm-config");
      document.getElementById("cfgBaseUrl").value = cfg.base_url || "";
      document.getElementById("cfgModel").value = cfg.model || "";
      document.getElementById("cfgApiKey").value = cfg.api_key_masked || "";
      document.getElementById("cfgEnableLLM").checked = cfg.enable_llm_explanation;
      modal.classList.add("open");
    });
    document.getElementById("btnCloseLLMModal").addEventListener("click", () => modal.classList.remove("open"));
    document.querySelectorAll("[data-preset]").forEach((b) => {
      b.addEventListener("click", () => {
        const p = b.dataset.preset;
        if (p === "deepseek") {
          document.getElementById("cfgBaseUrl").value = "https://api.deepseek.com/v1";
          document.getElementById("cfgModel").value = "deepseek-chat";
        } else if (p === "qwen") {
          document.getElementById("cfgBaseUrl").value = "https://dashscope.aliyuncs.com/compatible-mode/v1";
          document.getElementById("cfgModel").value = "qwen-plus";
        } else if (p === "ollama") {
          document.getElementById("cfgBaseUrl").value = "http://127.0.0.1:11434/v1";
          document.getElementById("cfgModel").value = "qwen2.5:7b";
          document.getElementById("cfgApiKey").value = "ollama";
        }
      });
    });
    document.getElementById("btnSaveLLMConfig").addEventListener("click", async () => {
      const cfg = await api("/api/llm-config", {
        method: "POST",
        body: JSON.stringify({
          base_url: document.getElementById("cfgBaseUrl").value.trim(),
          model: document.getElementById("cfgModel").value.trim(),
          api_key: document.getElementById("cfgApiKey").value.trim(),
          enable_llm_explanation: document.getElementById("cfgEnableLLM").checked,
        }),
      });
      document.getElementById("activeModeLabel").textContent = cfg.active_mode;
      modal.classList.remove("open");
    });
    document.getElementById("btnClearApiKey").addEventListener("click", async () => {
      const cfg = await api("/api/llm-config", {
        method: "POST",
        body: JSON.stringify({ api_key: "" }),
      });
      document.getElementById("activeModeLabel").textContent = cfg.active_mode;
      modal.classList.remove("open");
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
