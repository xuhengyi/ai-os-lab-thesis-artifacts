from __future__ import annotations


def render_teacher_dashboard() -> str:
    return r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>OS-Assistant Instructor Dashboard</title>
  <style>
    :root {
      --bg: #f1efe7;
      --ink: #122028;
      --soft: #4a5e67;
      --card: rgba(255, 255, 255, 0.72);
      --line: rgba(18, 32, 40, 0.1);
      --accent: #0f6b68;
      --accent-2: #c4522d;
      --warn: #8d3b2e;
      --shadow: 0 22px 60px rgba(18, 32, 40, 0.12);
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      font-family: "Georgia", "Songti SC", serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top right, rgba(15, 107, 104, 0.14), transparent 22%),
        radial-gradient(circle at 10% 20%, rgba(196, 82, 45, 0.16), transparent 24%),
        linear-gradient(180deg, #f5f1e7 0%, #ece7da 100%);
    }

    .shell {
      width: min(1440px, calc(100vw - 24px));
      margin: 12px auto;
      padding: 18px;
      border-radius: 28px;
      background: rgba(255, 250, 242, 0.58);
      border: 1px solid rgba(18, 32, 40, 0.1);
      box-shadow: var(--shadow);
      backdrop-filter: blur(14px);
    }

    .masthead {
      display: flex;
      justify-content: space-between;
      gap: 16px;
      align-items: end;
      border-bottom: 1px solid var(--line);
      padding-bottom: 16px;
    }

    h1 {
      margin: 0;
      font-size: clamp(2rem, 5vw, 3.4rem);
      letter-spacing: -0.06em;
      text-transform: uppercase;
      line-height: 0.95;
    }

    p { margin: 0; line-height: 1.55; color: var(--soft); }

    .link {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 10px 14px;
      border-radius: 999px;
      border: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.58);
      color: var(--ink);
      text-decoration: none;
      font-size: 0.9rem;
    }

    .grid {
      display: grid;
      grid-template-columns: repeat(12, minmax(0, 1fr));
      gap: 16px;
      padding-top: 18px;
    }

    .card {
      border-radius: 22px;
      background: var(--card);
      border: 1px solid var(--line);
      padding: 16px;
      box-shadow: 0 10px 30px rgba(18, 32, 40, 0.06);
    }

    .span-3 { grid-column: span 3; }
    .span-4 { grid-column: span 4; }
    .span-6 { grid-column: span 6; }
    .span-8 { grid-column: span 8; }

    .eyebrow {
      display: block;
      margin-bottom: 8px;
      font-size: 0.78rem;
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--soft);
      font-family: "Courier New", monospace;
    }

    .metric {
      font-size: clamp(1.9rem, 4vw, 3rem);
      line-height: 1;
      margin: 0 0 6px;
    }

    .list {
      display: grid;
      gap: 12px;
    }

    .list-item {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 12px;
      align-items: center;
      padding: 12px 14px;
      border-radius: 16px;
      background: rgba(18, 32, 40, 0.04);
      border: 1px solid rgba(18, 32, 40, 0.06);
    }

    .pill {
      padding: 4px 10px;
      border-radius: 999px;
      font-family: "Courier New", monospace;
      font-size: 0.78rem;
      color: white;
      background: var(--accent);
    }

    .pill.warn { background: var(--warn); }
    .pill.alt { background: var(--accent-2); }

    .empty {
      padding: 24px;
      border-radius: 18px;
      border: 1px dashed var(--line);
      color: var(--soft);
      text-align: center;
    }

    select, input, button {
      font: inherit;
    }

    select, input {
      width: 100%;
      border: 1px solid var(--line);
      border-radius: 14px;
      background: rgba(255,255,255,0.78);
      padding: 10px 12px;
      color: var(--ink);
    }

    .form-grid {
      display: grid;
      gap: 12px;
    }

    .label {
      display: block;
      margin-bottom: 6px;
      font-size: 0.78rem;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--soft);
      font-family: "Courier New", monospace;
    }

    button {
      cursor: pointer;
      border: 0;
      border-radius: 999px;
      padding: 10px 14px;
      background: var(--accent);
      color: white;
    }

    @media (max-width: 980px) {
      .grid { grid-template-columns: 1fr; }
      .span-3, .span-4, .span-6, .span-8 { grid-column: auto; }
      .masthead { flex-direction: column; align-items: start; }
    }
  </style>
</head>
<body>
  <div class="shell">
    <header class="masthead">
      <div>
        <p>Instructor-facing telemetry and misconception view</p>
        <h1>Teaching Dashboard</h1>
      </div>
      <a class="link" href="/">返回学生界面</a>
    </header>

    <section class="grid">
      <article class="card span-3">
        <span class="eyebrow">Total Sessions</span>
        <div class="metric" id="totalSessions">-</div>
        <p>已记录的学生会话总量。</p>
      </article>
      <article class="card span-3">
        <span class="eyebrow">Total Turns</span>
        <div class="metric" id="totalTurns">-</div>
        <p>已进入问答链路的总轮次。</p>
      </article>
      <article class="card span-3">
        <span class="eyebrow">Top Confusion</span>
        <div class="metric" id="topConfusion">-</div>
        <p>当前最容易引发澄清或低置信度的 lab。</p>
      </article>
      <article class="card span-3">
        <span class="eyebrow">Top Degradation</span>
        <div class="metric" id="topDegradation">-</div>
        <p>最常出现的降级/恢复事件。</p>
      </article>

      <article class="card span-4">
        <span class="eyebrow">Question Types</span>
        <div class="list" id="questionTypes"></div>
      </article>

      <article class="card span-4">
        <span class="eyebrow">Question Clusters</span>
        <div class="list" id="questionClusters"></div>
      </article>

      <article class="card span-4">
        <span class="eyebrow">Confusion Hotspots</span>
        <div class="list" id="confusionHotspots"></div>
      </article>

      <article class="card span-4">
        <span class="eyebrow">Misconceptions</span>
        <div class="list" id="misconceptions"></div>
      </article>

      <article class="card span-8">
        <span class="eyebrow">Recovery Events</span>
        <div class="list" id="degradationEvents"></div>
      </article>

      <article class="card span-4">
        <span class="eyebrow">Reading Guide</span>
        <p>这里聚合的是产品面可见的教学遥测，不暴露原始开发 trace。你可以用它回答三个问题：</p>
        <p>1. 学生现在最容易卡在哪个 lab。</p>
        <p>2. 哪类问题最需要补讲。</p>
        <p>3. 当前系统主要在什么地方触发降级恢复。</p>
      </article>

      <article class="card span-6">
        <span class="eyebrow">Teaching Config</span>
        <div class="form-grid">
          <div>
            <label class="label" for="defaultCourseVersion">Default Course Version</label>
            <input id="defaultCourseVersion" type="text" />
          </div>
          <div>
            <label class="label" for="defaultAnswerMode">Default Answer Mode</label>
            <select id="defaultAnswerMode">
              <option value="default">default</option>
              <option value="explain_simple">explain_simple</option>
              <option value="locate_code">locate_code</option>
              <option value="hint_only">hint_only</option>
              <option value="learning_path">learning_path</option>
              <option value="debug_workflow">debug_workflow</option>
              <option value="practice">practice</option>
            </select>
          </div>
          <div>
            <label class="label" for="assignmentPolicy">Assignment Policy</label>
            <select id="assignmentPolicy">
              <option value="normal">normal</option>
              <option value="minimal_hint">minimal_hint</option>
            </select>
          </div>
          <div>
            <label class="label" for="allowExternalDocs">External Docs</label>
            <select id="allowExternalDocs">
              <option value="true">enabled</option>
              <option value="false">disabled</option>
            </select>
          </div>
          <div style="display:flex; gap:10px; align-items:center;">
            <button type="button" id="saveConfigBtn">保存配置</button>
            <span id="configStatus" style="color:var(--soft); font-size:0.9rem;"></span>
          </div>
        </div>
      </article>
    </section>
  </div>

  <script>
    function escapeHtml(value) {
      return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;");
    }

    function renderList(id, items, pillClass = "") {
      const el = document.getElementById(id);
      if (!items || !items.length) {
        el.innerHTML = '<div class="empty">还没有足够数据。</div>';
        return;
      }
      el.innerHTML = items.map((item) => `
        <div class="list-item">
          <span>${escapeHtml(item.label)}</span>
          <span class="pill ${pillClass}">${escapeHtml(item.count)}</span>
        </div>
      `).join("");
    }

    async function boot() {
      const [analyticsResp, configResp] = await Promise.all([
        fetch('/v1/instructors/analytics'),
        fetch('/v1/instructors/config'),
      ]);
      const payload = await analyticsResp.json();
      const config = await configResp.json();
      document.getElementById('totalSessions').textContent = payload.total_sessions ?? 0;
      document.getElementById('totalTurns').textContent = payload.total_turns ?? 0;
      document.getElementById('topConfusion').textContent = payload.labs_with_confusion?.[0]?.label ?? 'none';
      document.getElementById('topDegradation').textContent = payload.degradation_events?.[0]?.label ?? 'none';
      renderList('questionTypes', payload.question_types || [], 'alt');
      renderList('questionClusters', payload.question_clusters || [], 'alt');
      renderList('confusionHotspots', payload.labs_with_confusion || [], 'warn');
      renderList('misconceptions', payload.misconceptions || []);
      renderList('degradationEvents', payload.degradation_events || [], 'warn');

      document.getElementById('defaultCourseVersion').value = config.default_course_version || '';
      document.getElementById('defaultAnswerMode').value = config.default_answer_mode || 'default';
      document.getElementById('assignmentPolicy').value = config.assignment_policy || 'normal';
      document.getElementById('allowExternalDocs').value = String(config.allow_external_docs ?? true);

      document.getElementById('saveConfigBtn').addEventListener('click', async () => {
        const body = {
          default_course_version: document.getElementById('defaultCourseVersion').value,
          default_answer_mode: document.getElementById('defaultAnswerMode').value,
          assignment_policy: document.getElementById('assignmentPolicy').value,
          allow_external_docs: document.getElementById('allowExternalDocs').value === 'true',
        };
        const response = await fetch('/v1/instructors/config', {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        });
        const result = await response.json();
        document.getElementById('configStatus').textContent = response.ok
          ? `已保存: ${result.default_course_version}`
          : `保存失败: ${result.detail || 'unknown error'}`;
      });
    }

    boot();
  </script>
</body>
</html>
"""
