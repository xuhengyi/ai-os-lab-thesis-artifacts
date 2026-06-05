from __future__ import annotations


def render_student_app() -> str:
    return r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OS-Assistant Student UI</title>
  <style>
    :root {
      --paper: #f4eedf;
      --paper-strong: #efe4cf;
      --ink: #10222c;
      --ink-soft: #35515d;
      --panel: rgba(255, 252, 244, 0.72);
      --panel-strong: rgba(255, 252, 244, 0.9);
      --line: rgba(16, 34, 44, 0.14);
      --accent: #c4522d;
      --accent-soft: #f0b98f;
      --support: #0f6b68;
      --warning: #8d3b2e;
      --shadow: 0 24px 60px rgba(24, 39, 48, 0.16);
      --radius: 26px;
    }

    * { box-sizing: border-box; }
    html, body { margin: 0; min-height: 100%; }
    body {
      font-family: "Georgia", "Songti SC", "STSong", serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(196, 82, 45, 0.20), transparent 28%),
        radial-gradient(circle at 90% 15%, rgba(15, 107, 104, 0.18), transparent 24%),
        linear-gradient(145deg, #f6efdf 0%, #eadfc8 52%, #f3ecdc 100%);
      overflow-x: hidden;
    }

    body::before {
      content: "";
      position: fixed;
      inset: 0;
      pointer-events: none;
      background-image:
        linear-gradient(rgba(16, 34, 44, 0.035) 1px, transparent 1px),
        linear-gradient(90deg, rgba(16, 34, 44, 0.035) 1px, transparent 1px);
      background-size: 28px 28px;
      mask-image: radial-gradient(circle at center, black 55%, transparent 100%);
    }

    .shell {
      width: min(1560px, calc(100vw - 28px));
      margin: 18px auto;
      padding: 18px;
      border: 1px solid rgba(16, 34, 44, 0.1);
      border-radius: 34px;
      background: rgba(255, 250, 240, 0.58);
      backdrop-filter: blur(16px);
      box-shadow: var(--shadow);
    }

    .masthead {
      display: grid;
      grid-template-columns: 1.2fr 1fr auto;
      gap: 16px;
      align-items: end;
      padding: 6px 6px 18px;
      border-bottom: 1px solid rgba(16, 34, 44, 0.12);
    }

    .title-block h1 {
      margin: 0;
      font-size: clamp(2rem, 4vw, 3.6rem);
      line-height: 0.95;
      letter-spacing: -0.05em;
      text-transform: uppercase;
    }

    .title-block p,
    .status-line,
    .hint-line {
      margin: 0;
      color: var(--ink-soft);
      font-size: 0.95rem;
      line-height: 1.5;
    }

    .status-chip {
      justify-self: end;
      padding: 10px 14px;
      border-radius: 999px;
      border: 1px solid rgba(16, 34, 44, 0.12);
      background: rgba(255, 255, 255, 0.46);
      font-size: 0.82rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
    }

    .workspace {
      display: grid;
      grid-template-columns: 320px minmax(0, 1fr) 360px;
      gap: 18px;
      min-height: calc(100vh - 150px);
      padding-top: 18px;
    }

    .panel {
      border: 1px solid var(--line);
      border-radius: var(--radius);
      background: var(--panel);
      backdrop-filter: blur(18px);
      overflow: hidden;
      min-height: 0;
    }

    .panel-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 16px 18px 12px;
      border-bottom: 1px solid rgba(16, 34, 44, 0.08);
    }

    .panel-head h2,
    .panel-head h3 {
      margin: 0;
      font-size: 0.88rem;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      font-family: "Courier New", monospace;
      color: var(--ink-soft);
    }

    .panel-body {
      padding: 16px 18px 18px;
      overflow: auto;
      min-height: 0;
      max-height: 100%;
    }

    .stack { display: grid; gap: 14px; }

    .card {
      padding: 14px;
      border-radius: 20px;
      background: var(--panel-strong);
      border: 1px solid rgba(16, 34, 44, 0.08);
      box-shadow: 0 10px 26px rgba(25, 40, 46, 0.06);
      animation: rise 320ms ease both;
    }

    .card.alt { background: rgba(16, 34, 44, 0.045); }

    @keyframes rise {
      from { opacity: 0; transform: translateY(10px); }
      to { opacity: 1; transform: translateY(0); }
    }

    .meta-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 8px;
    }

    .tag {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 5px 10px;
      border-radius: 999px;
      background: rgba(16, 34, 44, 0.06);
      border: 1px solid rgba(16, 34, 44, 0.08);
      font-size: 0.78rem;
      font-family: "Courier New", monospace;
      color: var(--ink-soft);
    }

    .tag.hot {
      background: rgba(196, 82, 45, 0.13);
      color: var(--warning);
      border-color: rgba(196, 82, 45, 0.2);
    }

    .tag.good {
      background: rgba(15, 107, 104, 0.12);
      color: var(--support);
      border-color: rgba(15, 107, 104, 0.2);
    }

    .microcopy {
      margin: 0;
      color: var(--ink-soft);
      font-size: 0.88rem;
      line-height: 1.55;
    }

    .label {
      display: block;
      margin-bottom: 7px;
      font-size: 0.8rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      font-family: "Courier New", monospace;
      color: var(--ink-soft);
    }

    select, textarea, input, button {
      font: inherit;
    }

    select, textarea, input {
      width: 100%;
      border: 1px solid rgba(16, 34, 44, 0.12);
      border-radius: 16px;
      background: rgba(255, 255, 255, 0.72);
      color: var(--ink);
      padding: 12px 14px;
      outline: none;
      transition: border-color 160ms ease, transform 160ms ease, box-shadow 160ms ease;
    }

    select:focus, textarea:focus, input:focus {
      border-color: rgba(196, 82, 45, 0.5);
      box-shadow: 0 0 0 4px rgba(196, 82, 45, 0.08);
    }

    textarea {
      resize: vertical;
      min-height: 120px;
      line-height: 1.5;
      font-size: 0.98rem;
    }

    .button-row {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
    }

    button {
      cursor: pointer;
      border: 0;
      border-radius: 999px;
      padding: 11px 16px;
      transition: transform 180ms ease, box-shadow 180ms ease, opacity 180ms ease;
    }

    button:hover { transform: translateY(-1px); }
    button:disabled { opacity: 0.48; cursor: wait; transform: none; }

    .primary {
      background: linear-gradient(135deg, var(--accent), #dd7d3a);
      color: #fff8f1;
      box-shadow: 0 14px 28px rgba(196, 82, 45, 0.25);
    }

    .secondary {
      background: rgba(16, 34, 44, 0.08);
      color: var(--ink);
      border: 1px solid rgba(16, 34, 44, 0.1);
    }

    .ghost {
      background: transparent;
      border: 1px solid rgba(16, 34, 44, 0.12);
      color: var(--ink-soft);
    }

    .prompt-grid {
      display: grid;
      gap: 10px;
    }

    .prompt {
      width: 100%;
      text-align: left;
      border-radius: 18px;
      padding: 12px 14px;
      background: rgba(196, 82, 45, 0.08);
      border: 1px solid rgba(196, 82, 45, 0.12);
      color: var(--ink);
      line-height: 1.45;
    }

    .session-list {
      display: grid;
      gap: 10px;
    }

    .session-item {
      padding: 12px 14px;
      border-radius: 18px;
      border: 1px solid rgba(16, 34, 44, 0.08);
      background: rgba(255, 255, 255, 0.52);
      cursor: pointer;
    }

    .session-item.active {
      border-color: rgba(15, 107, 104, 0.26);
      background: rgba(15, 107, 104, 0.1);
    }

    .session-item strong {
      display: block;
      margin-bottom: 6px;
      font-size: 0.95rem;
    }

    .session-item span {
      display: block;
      color: var(--ink-soft);
      font-size: 0.82rem;
      line-height: 1.4;
    }

    .chat-shell {
      display: grid;
      grid-template-rows: auto minmax(0, 1fr) auto;
      min-height: 0;
    }

    .chat-stream {
      padding: 18px;
      overflow: auto;
      display: grid;
      gap: 14px;
      min-height: 0;
    }

    .bubble {
      max-width: min(88%, 900px);
      padding: 16px 18px;
      border-radius: 22px;
      border: 1px solid rgba(16, 34, 44, 0.08);
      background: rgba(255, 255, 255, 0.76);
      box-shadow: 0 10px 24px rgba(16, 34, 44, 0.08);
      line-height: 1.62;
    }

    .bubble.user {
      justify-self: end;
      background: linear-gradient(135deg, rgba(16, 34, 44, 0.95), rgba(53, 81, 93, 0.95));
      color: #f9f2e5;
    }

    .bubble .section-title {
      margin: 14px 0 6px;
      font-size: 0.76rem;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      font-family: "Courier New", monospace;
      color: var(--ink-soft);
    }

    .bubble.user .section-title { color: rgba(255, 248, 240, 0.66); }
    .bubble p { margin: 0; }
    .bubble p + p { margin-top: 8px; }
    .bubble ul {
      margin: 8px 0 0;
      padding-left: 18px;
    }

    .composer {
      padding: 16px 18px 18px;
      border-top: 1px solid rgba(16, 34, 44, 0.08);
      background: rgba(255, 252, 246, 0.78);
    }

    .composer-tools {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 12px;
      align-items: end;
    }

    .empty {
      padding: 28px 18px;
      border: 1px dashed rgba(16, 34, 44, 0.16);
      border-radius: 22px;
      color: var(--ink-soft);
      background: rgba(255, 255, 255, 0.28);
      text-align: center;
    }

    .checklist {
      display: grid;
      gap: 10px;
    }

    .check-item {
      display: grid;
      grid-template-columns: 18px minmax(0, 1fr);
      gap: 10px;
      align-items: start;
      padding: 10px 12px;
      border-radius: 16px;
      background: rgba(15, 107, 104, 0.08);
      border: 1px solid rgba(15, 107, 104, 0.12);
    }

    .dot {
      width: 10px;
      height: 10px;
      border-radius: 999px;
      margin-top: 6px;
      background: var(--support);
      box-shadow: 0 0 0 5px rgba(15, 107, 104, 0.12);
    }

    .mono {
      font-family: "Courier New", monospace;
      word-break: break-all;
    }

    .evidence-grid {
      display: grid;
      gap: 12px;
    }

    .evidence-card {
      padding: 14px;
      border-radius: 18px;
      background: rgba(255, 255, 255, 0.72);
      border: 1px solid rgba(16, 34, 44, 0.08);
    }

    .evidence-card h4 {
      margin: 0 0 8px;
      font-size: 1rem;
      line-height: 1.35;
    }

    .context-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }

    .context-stat {
      padding: 12px;
      border-radius: 16px;
      background: rgba(16, 34, 44, 0.05);
      border: 1px solid rgba(16, 34, 44, 0.08);
    }

    .context-stat strong {
      display: block;
      margin-bottom: 5px;
      font-size: 0.76rem;
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--ink-soft);
      font-family: "Courier New", monospace;
    }

    .context-stat span {
      display: block;
      font-size: 0.95rem;
      line-height: 1.4;
    }

    @media (max-width: 1220px) {
      .workspace {
        grid-template-columns: 280px minmax(0, 1fr);
      }
      .right-panel {
        grid-column: 1 / -1;
      }
    }

    @media (max-width: 900px) {
      .shell {
        width: calc(100vw - 16px);
        margin: 8px auto;
        padding: 10px;
        border-radius: 24px;
      }

      .masthead {
        grid-template-columns: 1fr;
      }

      .status-chip {
        justify-self: start;
      }

      .workspace {
        grid-template-columns: 1fr;
        min-height: auto;
      }

      .chat-shell {
        min-height: 60vh;
      }

      .bubble {
        max-width: 100%;
      }

      .composer-tools {
        grid-template-columns: 1fr;
      }

      .context-grid {
        grid-template-columns: 1fr;
      }
    }
  </style>
</head>
<body>
  <div class="shell">
    <header class="masthead">
      <div class="title-block">
        <p class="status-line">Student-facing OS learning assistant</p>
        <h1>OS Assistant</h1>
      </div>
      <p class="hint-line">把概念、实验、代码和 tests 串成一条下一步行动链。页面直接连接现有检索后端，不需要理解 Swagger 才能使用。</p>
      <div style="display:flex; gap:10px; align-items:center; flex-wrap:wrap; justify-self:end;">
        <a class="tag" href="/instructors" style="text-decoration:none;">Teacher Dashboard</a>
        <div class="status-chip" id="runtimeChip">loading</div>
      </div>
    </header>

    <div class="workspace">
      <aside class="panel">
        <div class="panel-head">
          <h2>Scope Deck</h2>
          <button class="ghost" id="newSessionBtn" type="button">新会话</button>
        </div>
        <div class="panel-body stack">
          <div class="card alt">
            <label class="label" for="stageSelect">课程阶段</label>
            <select id="stageSelect"></select>
          </div>
          <div class="card alt">
            <label class="label" for="labSelect">实验 / 模块</label>
            <select id="labSelect"></select>
          </div>
          <div class="card alt">
            <label class="label" for="userIdInput">Student ID</label>
            <input id="userIdInput" type="text" placeholder="可选：用于跨 session 学习档案" />
          </div>
          <div class="card">
            <div class="panel-head" style="padding: 0 0 10px; border: 0;">
              <h3>示例提问</h3>
            </div>
            <div class="prompt-grid" id="promptGrid"></div>
          </div>
          <div class="card">
            <div class="panel-head" style="padding: 0 0 10px; border: 0;">
              <h3>学习档案</h3>
            </div>
            <div class="stack" id="profileCard"></div>
          </div>
          <div class="card">
            <div class="panel-head" style="padding: 0 0 10px; border: 0;">
              <h3>会话历史</h3>
            </div>
            <div class="session-list" id="sessionList"></div>
          </div>
        </div>
      </aside>

      <main class="panel chat-shell">
        <div class="panel-head">
          <h2>Teaching Thread</h2>
          <span class="tag good" id="activeSessionTag">未创建会话</span>
        </div>
        <div class="chat-stream" id="chatStream"></div>
        <div class="composer">
          <div class="composer-tools">
            <div>
              <label class="label" for="composer">提问</label>
              <textarea id="composer" placeholder="例如：task-switch-base-novice 里 SCHED_YIELD 为什么不能只写回返回值？"></textarea>
            </div>
            <div class="button-row">
              <button class="secondary" type="button" id="useSelectedPromptBtn">填入示例</button>
              <button class="primary" type="button" id="sendBtn">发送问题</button>
            </div>
          </div>
        </div>
      </main>

      <aside class="panel right-panel">
        <div class="panel-head">
          <h2>Evidence & Context</h2>
          <button class="secondary" type="button" id="autoContextBtn">恢复自动推断</button>
        </div>
        <div class="panel-body stack">
          <div class="card">
            <div class="panel-head" style="padding: 0 0 10px; border: 0;">
              <h3>当前上下文</h3>
            </div>
            <div class="context-grid" id="contextGrid"></div>
            <div class="stack" style="margin-top: 14px;">
              <div>
                <label class="label" for="contextTaskSelect">手动任务类型</label>
                <select id="contextTaskSelect">
                  <option value="unknown">自动推断</option>
                  <option value="concept">概念解释</option>
                  <option value="implementation">实现定位</option>
                  <option value="debug">调试排查</option>
                  <option value="comparison">概念比较</option>
                  <option value="summary">总结梳理</option>
                </select>
              </div>
              <div>
                <label class="label" for="answerModeSelect">回答模式</label>
                <select id="answerModeSelect">
                  <option value="default">默认</option>
                  <option value="explain_simple">Explain Simply</option>
                  <option value="locate_code">Locate Code Directly</option>
                  <option value="hint_only">Hint Only</option>
                  <option value="learning_path">Learning Path</option>
                  <option value="debug_workflow">Debug Workflow</option>
                  <option value="practice">Practice</option>
                </select>
              </div>
              <div>
                <label class="label" for="courseVersionInput">课程版本</label>
                <input id="courseVersionInput" type="text" value="student-os-assistant-2026.04" />
              </div>
              <div class="button-row">
                <button class="primary" type="button" id="saveContextBtn">保存人工上下文</button>
              </div>
            </div>
          </div>

          <div class="card">
            <div class="panel-head" style="padding: 0 0 10px; border: 0;">
              <h3>下一步</h3>
            </div>
            <div class="checklist" id="nextSteps"></div>
          </div>

          <div class="card">
            <div class="panel-head" style="padding: 0 0 10px; border: 0;">
              <h3>学习路径 / 自测</h3>
            </div>
            <div class="stack" id="teachingModes"></div>
          </div>

          <div class="card">
            <div class="panel-head" style="padding: 0 0 10px; border: 0;">
              <h3>证据卡片</h3>
            </div>
            <div class="evidence-grid" id="evidenceGrid"></div>
          </div>
        </div>
      </aside>
    </div>
  </div>

  <script>
    const state = {
      catalog: { stages: [], labs: [], sample_prompts: [] },
      sessions: [],
      sessionId: null,
      session: null,
      turns: [],
      userId: "",
      profile: null,
      selectedPrompt: "",
      busy: false,
    };

    const els = {
      runtimeChip: document.getElementById("runtimeChip"),
      stageSelect: document.getElementById("stageSelect"),
      labSelect: document.getElementById("labSelect"),
      userIdInput: document.getElementById("userIdInput"),
      promptGrid: document.getElementById("promptGrid"),
      profileCard: document.getElementById("profileCard"),
      sessionList: document.getElementById("sessionList"),
      chatStream: document.getElementById("chatStream"),
      composer: document.getElementById("composer"),
      sendBtn: document.getElementById("sendBtn"),
      newSessionBtn: document.getElementById("newSessionBtn"),
      activeSessionTag: document.getElementById("activeSessionTag"),
      contextGrid: document.getElementById("contextGrid"),
      contextTaskSelect: document.getElementById("contextTaskSelect"),
      answerModeSelect: document.getElementById("answerModeSelect"),
      courseVersionInput: document.getElementById("courseVersionInput"),
      saveContextBtn: document.getElementById("saveContextBtn"),
      autoContextBtn: document.getElementById("autoContextBtn"),
      evidenceGrid: document.getElementById("evidenceGrid"),
      nextSteps: document.getElementById("nextSteps"),
      teachingModes: document.getElementById("teachingModes"),
      useSelectedPromptBtn: document.getElementById("useSelectedPromptBtn"),
    };

    function escapeHtml(value) {
      return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;");
    }

    async function request(path, options = {}) {
      const response = await fetch(path, {
        headers: { "Content-Type": "application/json" },
        ...options,
      });
      const contentType = response.headers.get("content-type") || "";
      const payload = contentType.includes("application/json") ? await response.json() : await response.text();
      if (!response.ok) {
        const message = payload?.detail || payload?.message || response.statusText;
        throw new Error(message);
      }
      return payload;
    }

    function setBusy(flag) {
      state.busy = flag;
      els.sendBtn.disabled = flag;
      els.saveContextBtn.disabled = flag;
      els.autoContextBtn.disabled = flag;
      els.newSessionBtn.disabled = flag;
    }

    function renderStageOptions() {
      const options = ['<option value="">自动识别</option>']
        .concat(state.catalog.stages.map((stage) => `<option value="${escapeHtml(stage)}">${escapeHtml(stage)}</option>`));
      els.stageSelect.innerHTML = options.join("");
    }

    function renderLabOptions() {
      const options = ['<option value="">自动识别</option>']
        .concat(state.catalog.labs.map((lab) => {
          const value = lab.experiment || lab.stage;
          const label = lab.experiment ? `${lab.experiment} · ${lab.title}` : `${lab.stage} · ${lab.title}`;
          return `<option value="${escapeHtml(value)}">${escapeHtml(label)}</option>`;
        }));
      els.labSelect.innerHTML = options.join("");
    }

    function selectedLab() {
      const value = els.labSelect.value;
      return state.catalog.labs.find((lab) => (lab.experiment || lab.stage) === value) || null;
    }

    function currentContextFromSession() {
      const latestTurn = state.turns[state.turns.length - 1];
      const inferred = latestTurn?.assistant_answer?.context_inference || {};
      const snap = latestTurn?.session_state_snapshot || state.session?.state || {};
      return {
        stage: inferred.stage || snap.current_stage || "",
        experiment: inferred.experiment || (snap.current_artifact_kind === "experiment" ? snap.current_artifact_id : "") || "",
        task_type: inferred.task_type || snap.manual_task_type || snap.learning_goal || "unknown",
        answer_mode: snap.manual_answer_mode || snap.answer_mode || latestTurn?.assistant_answer?.answer_mode || "default",
        course_version: latestTurn?.assistant_answer?.course_version || snap.course_version || "student-os-assistant-2026.04",
        source: inferred.source || snap.context_source || "none",
        confidence: inferred.confidence || "low",
        rationale: inferred.rationale || "当前还没有足够上下文。",
      };
    }

    function renderPrompts() {
      const lab = selectedLab();
      const prompts = (lab?.sample_prompts?.length ? lab.sample_prompts : state.catalog.sample_prompts).slice(0, 6);
      if (!prompts.length) {
        els.promptGrid.innerHTML = '<div class="empty">还没有可用示例提问。</div>';
        return;
      }
      els.promptGrid.innerHTML = prompts.map((prompt) => (
        `<button class="prompt" type="button" data-prompt="${escapeHtml(prompt)}">${escapeHtml(prompt)}</button>`
      )).join("");
      els.promptGrid.querySelectorAll("[data-prompt]").forEach((button) => {
        button.addEventListener("click", () => {
          state.selectedPrompt = button.getAttribute("data-prompt") || "";
          els.composer.value = state.selectedPrompt;
        });
      });
    }

    function renderSessions() {
      if (!state.sessions.length) {
        els.sessionList.innerHTML = '<div class="empty">还没有历史会话。先发起第一个问题。</div>';
        return;
      }
      els.sessionList.innerHTML = state.sessions.map((session) => {
        const active = session.session_id === state.sessionId ? "active" : "";
        const title = session.state.current_artifact_id || session.state.current_stage || session.state.latest_query || "未命名会话";
        const digest = session.state.last_answer_digest || "还没有回答摘要";
        return `
          <div class="session-item ${active}" data-session-id="${escapeHtml(session.session_id)}">
            <strong>${escapeHtml(title)}</strong>
            <span>${escapeHtml(digest)}</span>
            <span>${escapeHtml(new Date(session.updated_at).toLocaleString())}</span>
          </div>
        `;
      }).join("");
      els.sessionList.querySelectorAll("[data-session-id]").forEach((item) => {
        item.addEventListener("click", () => loadSession(item.getAttribute("data-session-id")));
      });
    }

    function renderProfile() {
      if (!state.userId) {
        els.profileCard.innerHTML = '<div class="empty">填入 Student ID 后，系统会跨 session 汇总偏好、已学实验和推荐模式。</div>';
        return;
      }
      if (!state.profile) {
        els.profileCard.innerHTML = '<div class="empty">当前还没有档案数据。发送问题后会自动积累。</div>';
        return;
      }
      const profile = state.profile;
      els.profileCard.innerHTML = `
        <div class="card alt">
          <p class="microcopy"><strong>${escapeHtml(profile.user_id)}</strong></p>
          <p class="microcopy" style="margin-top:6px;">course version: ${escapeHtml(profile.course_version || "default")}</p>
          <p class="microcopy" style="margin-top:10px;">visited labs: ${escapeHtml((profile.visited_labs || []).join(", ") || "none")}</p>
          <p class="microcopy" style="margin-top:10px;">recent modes: ${escapeHtml((profile.recent_answer_modes || []).join(", ") || "none")}</p>
          <p class="microcopy" style="margin-top:10px;">next recommended: ${escapeHtml((profile.recommended_next_modes || []).join(", ") || "none")}</p>
        </div>
      `;
    }

    function renderChat() {
      if (!state.turns.length) {
        els.chatStream.innerHTML = `
          <div class="empty">
            <p>先从一个真实问题开始。</p>
            <p class="microcopy">这不是通用聊天窗口。它会把问题尽量映射到当前课程实验、代码落点和验证方式。</p>
          </div>
        `;
        return;
      }
      const html = [];
      state.turns.forEach((turn) => {
        html.push(`<div class="bubble user"><p>${escapeHtml(turn.user_message)}</p></div>`);
        const answer = turn.assistant_answer;
        const mappingList = (answer.implementation_mapping || []).map((item) => (
          `<li><span class="mono">${escapeHtml(item.path)}</span>${item.symbols?.[0] ? ` · ${escapeHtml(item.symbols[0])}` : ""}${item.tests?.[0] ? ` · test: ${escapeHtml(item.tests[0])}` : ""}</li>`
        )).join("");
        const validationList = (answer.validation_steps || []).map((item) => `<li>${escapeHtml(item)}</li>`).join("");
        const debugList = (answer.debug_checks || []).map((item) => `<li>${escapeHtml(item)}</li>`).join("");
        const mistakeList = (answer.misconceptions || answer.common_misunderstandings || []).map((item) => `<li>${escapeHtml(item)}</li>`).join("");
        const learningPathList = (answer.learning_path || []).map((item) => (
          `<li><strong>${escapeHtml(item.title)}</strong>${item.experiment ? ` · ${escapeHtml(item.experiment)}` : ""}<br/>${escapeHtml(item.first_action || item.goal || "")}</li>`
        )).join("");
        const practiceList = (answer.practice_questions || []).map((item) => (
          `<li>${escapeHtml(item.prompt)}${item.hint ? `<br/><span class="microcopy">hint: ${escapeHtml(item.hint)}</span>` : ""}</li>`
        )).join("");
        html.push(`
          <div class="bubble assistant">
            <div class="meta-row">
              <span class="tag ${answer.confidence === "high" ? "good" : answer.confidence === "low" ? "hot" : ""}">${escapeHtml(answer.confidence || "medium")}</span>
              <span class="tag">${escapeHtml(answer.route || "retrieve")}</span>
              <span class="tag">${escapeHtml(answer.answer_mode || "default")}</span>
              ${answer.degraded_reason ? `<span class="tag hot">degraded</span>` : ""}
            </div>
            <p><strong>${escapeHtml(answer.summary || answer.direct_answer)}</strong></p>
            <div class="section-title">Why</div>
            <p>${escapeHtml(answer.concept_explanation)}</p>
            <div class="section-title">In This Course</div>
            <p>${escapeHtml(answer.course_mapping || "")}</p>
            ${answer.confidence_explanation ? `<div class="section-title">Confidence</div><p>${escapeHtml(answer.confidence_explanation)}</p>` : ""}
            ${mappingList ? `<div class="section-title">Relevant Files</div><ul>${mappingList}</ul>` : ""}
            ${validationList ? `<div class="section-title">Validation</div><ul>${validationList}</ul>` : ""}
            ${debugList ? `<div class="section-title">Debug Checklist</div><ul>${debugList}</ul>` : ""}
            ${learningPathList ? `<div class="section-title">Learning Path</div><ul>${learningPathList}</ul>` : ""}
            ${practiceList ? `<div class="section-title">Self-check</div><ul>${practiceList}</ul>` : ""}
            ${mistakeList ? `<div class="section-title">Common Mistakes</div><ul>${mistakeList}</ul>` : ""}
            ${answer.needs_clarification ? `<div class="section-title">Need</div><p>${escapeHtml(answer.clarification_question || "")}</p>` : ""}
          </div>
        `);
      });
      els.chatStream.innerHTML = html.join("");
      els.chatStream.scrollTop = els.chatStream.scrollHeight;
    }

    function renderSidebar() {
      const latestTurn = state.turns[state.turns.length - 1];
      const answer = latestTurn?.assistant_answer;
      const ctx = currentContextFromSession();
      els.contextTaskSelect.value = ctx.task_type || "unknown";
      els.answerModeSelect.value = ctx.answer_mode || "default";
      els.courseVersionInput.value = ctx.course_version || "student-os-assistant-2026.04";
      els.contextGrid.innerHTML = [
        ["当前阶段", ctx.stage || "未锁定"],
        ["当前实验", ctx.experiment || "未锁定"],
        ["任务类型", ctx.task_type || "unknown"],
        ["回答模式", ctx.answer_mode || "default"],
        ["来源 / 置信度", `${ctx.source || "none"} / ${ctx.confidence || "low"}`],
        ["课程版本", ctx.course_version || "default"],
      ].map(([label, value]) => (
        `<div class="context-stat"><strong>${escapeHtml(label)}</strong><span>${escapeHtml(value)}</span></div>`
      )).join("");
      els.contextGrid.insertAdjacentHTML("beforeend", `<div class="context-stat" style="grid-column: 1 / -1;"><strong>说明</strong><span>${escapeHtml(ctx.rationale)}</span></div>`);

      const steps = answer?.next_steps || answer?.validation_steps || [];
      if (!steps.length) {
        els.nextSteps.innerHTML = '<div class="empty">发送问题后，这里会给出清晰的下一步。</div>';
      } else {
        els.nextSteps.innerHTML = steps.map((item) => (
          `<div class="check-item"><span class="dot"></span><span>${escapeHtml(item)}</span></div>`
        )).join("");
      }

      const evidence = answer?.evidence || [];
      if (!evidence.length) {
        els.evidenceGrid.innerHTML = '<div class="empty">发送问题后，这里会展示和回答直接相关的 spec / code / test 卡片。</div>';
      } else {
        els.evidenceGrid.innerHTML = evidence.map((item) => `
          <div class="evidence-card">
            <div class="meta-row">
              <span class="tag">${escapeHtml(item.evidence_kind || item.asset_type)}</span>
              <span class="tag">${escapeHtml(item.asset_type)}</span>
            </div>
            <h4>${escapeHtml(item.title || item.path)}</h4>
            <p class="microcopy mono">${escapeHtml(item.path)}</p>
            <p class="microcopy" style="margin-top: 8px;">${escapeHtml(item.relevance_reason)}</p>
            <p class="microcopy" style="margin-top: 8px;">看点：${escapeHtml(item.focus_hint || "")}</p>
            <p class="microcopy" style="margin-top: 8px;">追问：${escapeHtml(item.follow_up_prompt || "")}</p>
          </div>
        `).join("");
      }

      const learningPath = answer?.learning_path || [];
      const practiceQuestions = answer?.practice_questions || [];
      if (!learningPath.length && !practiceQuestions.length) {
        els.teachingModes.innerHTML = '<div class="empty">当你切换到 learning path / practice 模式，或系统自动识别到入门问题时，这里会出现额外教学块。</div>';
      } else {
        const blocks = [];
        if (learningPath.length) {
          blocks.push(`
            <div class="card alt">
              <span class="eyebrow-like" style="display:block;margin-bottom:8px;font-size:0.76rem;letter-spacing:0.1em;text-transform:uppercase;color:var(--ink-soft);font-family:'Courier New',monospace;">Learning Path</span>
              <div class="checklist">
                ${learningPath.map((item) => `<div class="check-item"><span class="dot"></span><span><strong>${escapeHtml(item.title)}</strong><br/>${escapeHtml(item.first_action || item.goal || "")}</span></div>`).join("")}
              </div>
            </div>
          `);
        }
        if (practiceQuestions.length) {
          blocks.push(`
            <div class="card alt">
              <span class="eyebrow-like" style="display:block;margin-bottom:8px;font-size:0.76rem;letter-spacing:0.1em;text-transform:uppercase;color:var(--ink-soft);font-family:'Courier New',monospace;">Self-check</span>
              <div class="stack">
                ${practiceQuestions.map((item) => `<div class="evidence-card"><p>${escapeHtml(item.prompt)}</p>${item.expected_focus ? `<p class="microcopy" style="margin-top:8px;">focus: ${escapeHtml(item.expected_focus)}</p>` : ""}${item.hint ? `<p class="microcopy" style="margin-top:8px;">hint: ${escapeHtml(item.hint)}</p>` : ""}</div>`).join("")}
              </div>
            </div>
          `);
        }
        els.teachingModes.innerHTML = blocks.join("");
      }
    }

    function renderAll() {
      renderSessions();
      renderPrompts();
      renderProfile();
      renderChat();
      renderSidebar();
      els.userIdInput.value = state.userId || "";
      els.activeSessionTag.textContent = state.sessionId ? `session ${state.sessionId.slice(0, 8)}` : "未创建会话";
      if (state.session?.state) {
        const currentStage = state.session.state.current_stage || "";
        const currentExperiment = state.session.state.current_artifact_kind === "experiment" ? state.session.state.current_artifact_id : "";
        els.stageSelect.value = currentStage;
        if (currentExperiment) {
          els.labSelect.value = currentExperiment;
        }
        state.userId = state.session.user_id || state.userId || "";
        els.userIdInput.value = state.userId;
      }
    }

    async function loadRuntime() {
      try {
        const payload = await request("/healthz");
        els.runtimeChip.textContent = `${payload.status || "ok"} · ${payload.models?.answer_model || "unknown model"}`;
      } catch (error) {
        els.runtimeChip.textContent = "runtime unavailable";
      }
    }

    async function loadCatalog() {
      state.catalog = await request("/v1/catalog/labs");
      renderStageOptions();
      renderLabOptions();
      renderPrompts();
    }

    async function loadSessions() {
      state.sessions = await request("/v1/sessions?limit=20");
      if (!state.sessionId && state.sessions.length) {
        state.sessionId = state.sessions[0].session_id;
      }
      renderSessions();
    }

    async function loadSession(sessionId) {
      if (!sessionId) {
        return;
      }
      state.sessionId = sessionId;
      state.session = await request(`/v1/sessions/${sessionId}`);
      state.turns = await request(`/v1/sessions/${sessionId}/turns`);
      state.userId = state.session.user_id || state.userId || "";
      if (state.userId) {
        try {
          state.profile = await request(`/v1/users/${state.userId}/profile`);
        } catch (error) {
          state.profile = null;
        }
      } else {
        state.profile = null;
      }
      renderAll();
    }

    async function ensureSession() {
      if (state.sessionId) {
        return state.sessionId;
      }
      const created = await request("/v1/sessions", {
        method: "POST",
        body: JSON.stringify({ user_id: state.userId || null }),
      });
      state.sessionId = created.session_id;
      state.session = created;
      return state.sessionId;
    }

    async function refreshHistoryAndSession() {
      await loadSessions();
      if (state.sessionId) {
        await loadSession(state.sessionId);
      } else {
        renderAll();
      }
    }

    function selectedPromptText() {
      if (state.selectedPrompt) {
        return state.selectedPrompt;
      }
      const lab = selectedLab();
      return lab?.sample_prompts?.[0] || state.catalog.sample_prompts?.[0] || "";
    }

    async function sendMessage() {
      const message = els.composer.value.trim();
      if (!message) {
        return;
      }
      state.userId = els.userIdInput.value.trim();
      setBusy(true);
      try {
        const sessionId = await ensureSession();
        await request(`/v1/sessions/${sessionId}/messages`, {
          method: "POST",
          body: JSON.stringify({ message }),
        });
        els.composer.value = "";
        state.selectedPrompt = "";
        await refreshHistoryAndSession();
      } catch (error) {
        state.turns.push({
          user_message: message,
          assistant_answer: {
            summary: "请求失败",
            direct_answer: "请求失败",
            concept_explanation: error.message,
            course_mapping: "服务暂时无法完成回答。",
            implementation_mapping: [],
            evidence: [],
            next_steps: ["检查模型配置、索引状态或稍后重试。"],
            validation_steps: [],
            debug_checks: [],
            common_misunderstandings: [],
            misconceptions: [],
            context_inference: {},
            route: "retrieve",
            confidence: "low",
            degraded_reason: "接口请求失败。",
            session_actions: [],
          },
          session_state_snapshot: state.session?.state || {},
        });
        renderAll();
      } finally {
        setBusy(false);
      }
    }

    async function saveManualContext(clearManualContext = false) {
      if (!state.sessionId) {
        return;
      }
      setBusy(true);
      try {
        const selectedStage = els.stageSelect.value || null;
        const lab = selectedLab();
        const payload = clearManualContext ? { clear_manual_context: true } : {
          current_stage: selectedStage,
          current_artifact_kind: lab?.experiment ? "experiment" : (selectedStage ? "stage" : "none"),
          current_artifact_id: lab?.experiment || null,
          task_type: els.contextTaskSelect.value || null,
          answer_mode: els.answerModeSelect.value || null,
          course_version: els.courseVersionInput.value || null,
        };
        await request(`/v1/sessions/${state.sessionId}/context`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
        await refreshHistoryAndSession();
      } catch (error) {
        console.error(error);
      } finally {
        setBusy(false);
      }
    }

    function bindEvents() {
      els.sendBtn.addEventListener("click", sendMessage);
      els.newSessionBtn.addEventListener("click", async () => {
        setBusy(true);
        try {
          state.userId = els.userIdInput.value.trim();
          const created = await request("/v1/sessions", {
            method: "POST",
            body: JSON.stringify({ user_id: state.userId || null }),
          });
          state.sessionId = created.session_id;
          state.session = created;
          state.turns = [];
          if (state.userId) {
            state.profile = await request(`/v1/users/${state.userId}/profile`);
          }
          await refreshHistoryAndSession();
        } finally {
          setBusy(false);
        }
      });
      els.stageSelect.addEventListener("change", () => {
        const chosen = state.catalog.labs.find((lab) => lab.stage === els.stageSelect.value && !lab.experiment);
        if (chosen) {
          els.labSelect.value = chosen.stage;
        }
        renderPrompts();
      });
      els.labSelect.addEventListener("change", () => {
        const lab = selectedLab();
        if (lab?.stage) {
          els.stageSelect.value = lab.stage;
        }
        renderPrompts();
      });
      els.useSelectedPromptBtn.addEventListener("click", () => {
        const prompt = selectedPromptText();
        if (prompt) {
          els.composer.value = prompt;
        }
      });
      els.saveContextBtn.addEventListener("click", () => saveManualContext(false));
      els.autoContextBtn.addEventListener("click", () => saveManualContext(true));
      els.userIdInput.addEventListener("change", async () => {
        state.userId = els.userIdInput.value.trim();
        if (!state.userId) {
          state.profile = null;
          renderAll();
          return;
        }
        try {
          state.profile = await request(`/v1/users/${state.userId}/profile`);
        } catch (error) {
          state.profile = null;
        }
        renderAll();
      });
      els.composer.addEventListener("keydown", (event) => {
        if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
          sendMessage();
        }
      });
    }

    async function boot() {
      bindEvents();
      await loadRuntime();
      await loadCatalog();
      await loadSessions();
      if (state.sessionId) {
        await loadSession(state.sessionId);
      } else {
        renderAll();
      }
    }

    boot();
  </script>
</body>
</html>
"""
