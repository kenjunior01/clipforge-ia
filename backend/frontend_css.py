# ClipForge IA — Folha de estilos da aplicação web (servida em /)
CSS = """
:root {
  color-scheme: dark;
  --bg: #0B1411;
  --surface: #111E19;
  --surface-2: #172822;
  --line: #22382F;
  --line-strong: #31493F;
  --text: #EEF2EC;
  --muted: #97ABA1;
  --brand: #34D399;
  --brand-ink: #052E20;
  --accent: #FFB454;
  --danger: #FF7A6B;
  --radius: 14px;
  --font-display: "Sora", ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
}

* { box-sizing: border-box; }

html, body { margin: 0; padding: 0; }

body {
  background: var(--bg);
  color: var(--text);
  font-family: var(--font-display);
  font-size: 15px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
}

h1, h2, h3, p, ul, ol { margin: 0; }
ul { padding: 0; list-style: none; }
a { color: var(--brand); text-decoration: none; }
a:hover { text-decoration: underline; }
button, input, select, textarea { font: inherit; color: inherit; }
[hidden] { display: none !important; }

:focus-visible {
  outline: 2px solid var(--brand);
  outline-offset: 2px;
  border-radius: 6px;
}

.mono { font-family: var(--font-mono); }
.muted { color: var(--muted); }
.small { font-size: 13px; }
code { font-family: var(--font-mono); font-size: 0.9em; }
.mt-3 { margin-top: 12px; }
.mt-4 { margin-top: 16px; }
.mb-0 { margin-bottom: 0 !important; }
.mb-3 { margin-bottom: 12px; }
.mb-4 { margin-bottom: 16px; }

/* ---------- Marca ---------- */
.brand { display: inline-flex; align-items: center; gap: 10px; }
.mark {
  width: 34px; height: 34px; border-radius: 9px;
  background: var(--brand); color: var(--brand-ink);
  display: grid; place-items: center; flex: none;
  font-weight: 700; font-size: 16px; letter-spacing: -0.02em;
}
.brand-name { font-weight: 600; font-size: 16px; letter-spacing: -0.01em; }
.brand-name span { color: var(--brand); }

/* ---------- Autenticação ---------- */
.auth {
  min-height: 100vh;
  display: grid;
  grid-template-columns: minmax(0, 1.1fr) minmax(0, 0.9fr);
}
.hero {
  position: relative;
  padding: 40px clamp(24px, 5vw, 72px);
  display: flex; flex-direction: column; justify-content: space-between; gap: 40px;
  border-right: 1px solid var(--line);
  overflow: hidden;
}
.hero-body { max-width: 560px; }
.kicker {
  font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.14em;
  text-transform: uppercase; color: var(--brand); margin-bottom: 18px;
}
.hero h1 {
  font-size: clamp(36px, 5.2vw, 62px); line-height: 1.04; letter-spacing: -0.03em;
  font-weight: 600; text-wrap: balance;
}
.hero h1 em { font-style: normal; color: var(--brand); }
.lede { margin-top: 20px; color: var(--muted); font-size: 17px; line-height: 1.6; max-width: 46ch; }
.points { margin-top: 30px; display: grid; gap: 12px; }
.points li { display: flex; gap: 12px; align-items: flex-start; font-size: 15px; }
.points svg { flex: none; margin-top: 3px; color: var(--brand); }

.formats {
  display: flex; align-items: flex-end; gap: 14px;
  padding-top: 8px;
}
.frame {
  border: 1px solid var(--line-strong); border-radius: 10px;
  background: var(--surface);
  display: grid; place-items: center;
  font-family: var(--font-mono); font-size: 12px; color: var(--muted);
}
.frame-v { width: 74px; height: 132px; border-top: 3px solid var(--brand); }
.frame-w { width: 148px; height: 84px; border-top: 3px solid var(--accent); }
.frame-s { width: 96px; height: 96px; border-top: 3px solid var(--text); }
.frame-note { font-family: var(--font-mono); font-size: 12px; color: var(--muted); margin-left: 4px; }

.auth-panel {
  display: flex; align-items: center; justify-content: center;
  padding: 40px clamp(20px, 4vw, 56px);
  background: linear-gradient(180deg, rgba(23,40,34,0.55), rgba(11,20,17,0) 55%);
}
.auth-card { width: min(100%, 420px); }
.auth-card h2 { font-size: 26px; letter-spacing: -0.02em; font-weight: 600; }
.auth-card .sub { color: var(--muted); margin-top: 6px; font-size: 14px; }

.seg-tabs {
  display: grid; grid-template-columns: 1fr 1fr; gap: 4px;
  background: var(--surface); border: 1px solid var(--line);
  border-radius: 12px; padding: 4px; margin: 24px 0 22px;
}
.seg-tabs button {
  background: transparent; border: 0; border-radius: 9px;
  padding: 9px 12px; font-weight: 500; color: var(--muted); cursor: pointer;
}
.seg-tabs button[aria-selected="true"] {
  background: var(--surface-2); color: var(--text);
  box-shadow: inset 0 0 0 1px var(--line-strong);
}

/* ---------- Formulários ---------- */
.field { display: grid; gap: 7px; margin-bottom: 16px; }
.field label, .field .label { font-size: 13px; font-weight: 500; color: var(--text); }
.field label .muted { font-weight: 400; }
.field .hint { font-size: 12.5px; color: var(--muted); }
.input, select.input, textarea.input {
  width: 100%;
  background: var(--bg);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 11px 13px;
  color: var(--text);
  transition: border-color 0.15s ease;
}
.input::placeholder { color: #6E857B; }
.input:hover { border-color: var(--line-strong); }
.input:focus { border-color: var(--brand); outline: none; box-shadow: 0 0 0 3px rgba(52, 211, 153, 0.16); }
textarea.input { resize: vertical; min-height: 120px; line-height: 1.55; }
select.input { appearance: none; background-image: linear-gradient(45deg, transparent 50%, var(--muted) 50%), linear-gradient(135deg, var(--muted) 50%, transparent 50%); background-position: calc(100% - 18px) 50%, calc(100% - 13px) 50%; background-size: 5px 5px, 5px 5px; background-repeat: no-repeat; padding-right: 36px; }

.field-row { display: flex; gap: 10px; align-items: flex-end; }
.field-row .field { flex: 1; margin-bottom: 0; }
.field-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }

/* ---------- Botões ---------- */
.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 8px;
  border: 1px solid transparent; border-radius: 10px;
  padding: 10px 16px; font-weight: 600; font-size: 14px;
  cursor: pointer; transition: background 0.15s ease, border-color 0.15s ease, opacity 0.15s ease;
  white-space: nowrap;
}
.btn svg { flex: none; }
.btn-primary { background: var(--brand); color: var(--brand-ink); }
.btn-primary:hover { background: #4BE0AC; }
.btn-ghost { background: transparent; color: var(--text); border-color: var(--line-strong); }
.btn-ghost:hover { background: var(--surface-2); }
.btn-soft { background: var(--surface-2); color: var(--text); border-color: var(--line); }
.btn-soft:hover { border-color: var(--line-strong); }
.btn-danger { background: transparent; color: var(--danger); border-color: rgba(255, 122, 107, 0.35); }
.btn-danger:hover { background: rgba(255, 122, 107, 0.1); }
.btn-block { width: 100%; }
.btn-sm { padding: 6px 11px; font-size: 13px; border-radius: 8px; }
.btn[disabled] { opacity: 0.55; cursor: not-allowed; }
.btn .spin { width: 14px; height: 14px; border-radius: 50%; border: 2px solid currentColor; border-right-color: transparent; animation: spin 0.7s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

/* ---------- Alertas e toasts ---------- */
.alert {
  border-radius: 10px; padding: 11px 13px; font-size: 14px; line-height: 1.5;
  border: 1px solid var(--line); background: var(--surface); color: var(--text);
}
.alert + .alert { margin-top: 10px; }
.alert-error { border-color: rgba(255, 122, 107, 0.45); background: rgba(255, 122, 107, 0.09); color: #FFD5CF; }
.alert-ok { border-color: rgba(52, 211, 153, 0.4); background: rgba(52, 211, 153, 0.09); color: #CFF7E4; }
.alert-info { border-color: rgba(255, 180, 84, 0.4); background: rgba(255, 180, 84, 0.08); color: #FFE2BC; }
.alert a { color: inherit; text-decoration: underline; }

.toasts {
  position: fixed; right: 18px; bottom: 18px; z-index: 60;
  display: grid; gap: 10px; width: min(360px, calc(100vw - 36px));
}
.toast {
  border-radius: 12px; padding: 12px 14px; font-size: 14px;
  background: var(--surface-2); border: 1px solid var(--line-strong);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
  animation: rise 0.2s ease-out;
}
.toast.error { border-color: rgba(255, 122, 107, 0.6); color: #FFD5CF; }
.toast.ok { border-color: rgba(52, 211, 153, 0.55); color: #CFF7E4; }
@keyframes rise { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: none; } }

/* ---------- App shell ---------- */
.topbar {
  position: sticky; top: 0; z-index: 40;
  background: rgba(11, 20, 17, 0.88);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--line);
}
.topbar-inner {
  width: min(100%, 1140px); margin: 0 auto;
  padding: 12px 20px;
  display: flex; align-items: center; gap: 18px; flex-wrap: wrap;
}
.tabs { display: flex; gap: 4px; flex-wrap: wrap; }
.tab-btn {
  background: transparent; border: 0; border-radius: 9px;
  padding: 8px 13px; font-size: 14px; font-weight: 500;
  color: var(--muted); cursor: pointer;
}
.tab-btn:hover { color: var(--text); background: var(--surface); }
.tab-btn[aria-selected="true"] { color: var(--text); background: var(--surface-2); box-shadow: inset 0 0 0 1px var(--line-strong); }
.topbar-right { margin-left: auto; display: flex; align-items: center; gap: 10px; }
.chip {
  display: inline-flex; align-items: center; gap: 6px;
  font-family: var(--font-mono); font-size: 12.5px;
  border: 1px solid var(--line); border-radius: 999px;
  padding: 5px 11px; background: var(--surface); color: var(--text);
}
.chip svg { color: var(--brand); }
.badge {
  display: inline-flex; align-items: center;
  font-family: var(--font-mono); font-size: 11.5px; letter-spacing: 0.04em;
  text-transform: uppercase; border-radius: 999px; padding: 4px 10px;
  border: 1px solid var(--line-strong); color: var(--muted);
}
.badge-brand { color: var(--brand); border-color: rgba(52, 211, 153, 0.45); background: rgba(52, 211, 153, 0.08); }
.badge-amber { color: var(--accent); border-color: rgba(255, 180, 84, 0.45); background: rgba(255, 180, 84, 0.08); }
.badge-danger { color: var(--danger); border-color: rgba(255, 122, 107, 0.45); background: rgba(255, 122, 107, 0.08); }
.avatar {
  width: 34px; height: 34px; border-radius: 50%;
  background: var(--surface-2); border: 1px solid var(--line-strong);
  display: grid; place-items: center; font-size: 13px; font-weight: 600;
  text-transform: uppercase;
}
.icon-btn {
  width: 34px; height: 34px; border-radius: 9px;
  border: 1px solid var(--line); background: transparent; color: var(--muted);
  display: grid; place-items: center; cursor: pointer;
}
.icon-btn:hover { color: var(--text); border-color: var(--line-strong); background: var(--surface); }

.view { width: min(100%, 1140px); margin: 0 auto; padding: 32px 20px 72px; }
.page-head { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 16px; margin-bottom: 26px; }
.page-head h1 { font-size: clamp(26px, 3.4vw, 34px); letter-spacing: -0.025em; font-weight: 600; }
.page-head .sub { color: var(--muted); margin-top: 6px; max-width: 62ch; }

.foot {
  width: min(100%, 1140px); margin: 0 auto; padding: 0 20px 32px;
  color: var(--muted); font-size: 13px;
  display: flex; flex-wrap: wrap; gap: 8px 16px;
}

/* ---------- Cartões ---------- */
.card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 20px;
}
.card-head { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin-bottom: 16px; }
.card-head h2 { font-size: 18px; font-weight: 600; letter-spacing: -0.015em; }
.card-head .mono { color: var(--muted); font-size: 12px; }

.stats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 22px; }
.stat {
  background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius);
  padding: 16px 18px;
}
.stat .label { font-family: var(--font-mono); font-size: 11.5px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }
.stat .value { font-size: 26px; font-weight: 600; letter-spacing: -0.02em; margin-top: 6px; line-height: 1.1; }
.stat .value small { font-size: 14px; color: var(--muted); font-weight: 400; }

.studio-grid { display: grid; grid-template-columns: minmax(0, 1.02fr) minmax(0, 0.98fr); gap: 18px; align-items: start; }
.stack { display: grid; gap: 18px; }

/* ---------- Seletor de formato ---------- */
.ratio-group { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.ratio {
  border: 1px solid var(--line); background: var(--bg); border-radius: 10px;
  padding: 10px 8px; cursor: pointer; text-align: center;
  display: grid; justify-items: center; gap: 6px;
  color: var(--muted); font-size: 13px;
}
.ratio:hover { border-color: var(--line-strong); color: var(--text); }
.ratio[aria-pressed="true"] { border-color: var(--brand); color: var(--text); background: rgba(52, 211, 153, 0.07); box-shadow: 0 0 0 1px var(--brand) inset; }
.ratio-box { border: 1.5px solid currentColor; border-radius: 3px; }
.ratio-box.v { width: 14px; height: 24px; }
.ratio-box.w { width: 26px; height: 15px; }
.ratio-box.s { width: 19px; height: 19px; }
.ratio b { font-weight: 600; font-family: var(--font-mono); font-size: 12.5px; }

.cost-line {
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
  border: 1px dashed var(--line-strong); border-radius: 10px;
  padding: 10px 13px; font-size: 13.5px; color: var(--muted);
  margin: 4px 0 16px;
}
.cost-line strong { color: var(--text); font-weight: 600; }

details.batch { margin-top: 16px; border-top: 1px solid var(--line); padding-top: 14px; }
details.batch summary { cursor: pointer; color: var(--muted); font-size: 13.5px; }
details.batch summary:hover { color: var(--text); }
details.batch .batch-body { margin-top: 12px; display: grid; gap: 10px; }
.batch-row { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.batch-row .input { flex: 1; min-width: 200px; padding: 8px 10px; }

/* ---------- Lista de vídeos ---------- */
.task-list { display: grid; gap: 10px; }
.task {
  position: relative;
  border: 1px solid var(--line); border-radius: 12px; background: var(--bg);
  padding: 14px 14px 14px 20px; overflow: hidden;
}
.task::before {
  content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 7px;
  background-image: radial-gradient(circle, var(--line-strong) 2.2px, transparent 2.6px);
  background-size: 7px 10px; background-position: center;
}
.task-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
.task-title { font-weight: 500; font-size: 15px; line-height: 1.4; overflow-wrap: anywhere; }
.task-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 8px; color: var(--muted); font-size: 12.5px; font-family: var(--font-mono); }
.bar { height: 5px; border-radius: 999px; background: var(--surface-2); margin-top: 12px; overflow: hidden; }
.bar > span { display: block; height: 100%; background: var(--brand); border-radius: inherit; transition: width 0.3s ease; }
.task-error { margin-top: 10px; font-size: 13px; color: #FFD5CF; }
.task-actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
.empty {
  border: 1px dashed var(--line-strong); border-radius: 12px;
  padding: 28px 18px; text-align: center; color: var(--muted); font-size: 14px;
}
.empty strong { display: block; color: var(--text); margin-bottom: 4px; font-weight: 500; }

/* ---------- Planos ---------- */
.plan-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; }
.plan {
  background: var(--surface); border: 1px solid var(--line); border-radius: var(--radius);
  padding: 20px 18px; display: flex; flex-direction: column; gap: 14px;
}
.plan.current { border-color: var(--brand); box-shadow: 0 0 0 1px var(--brand) inset; }
.plan-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.plan-name { font-weight: 600; font-size: 17px; letter-spacing: -0.01em; }
.plan-price { font-family: var(--font-mono); font-size: 25px; font-weight: 500; letter-spacing: -0.02em; }
.plan-price small { font-size: 12.5px; color: var(--muted); font-weight: 400; display: block; margin-top: 2px; }
.plan-meta { font-size: 13.5px; color: var(--muted); display: grid; gap: 4px; }
.plan-meta strong { color: var(--text); font-weight: 500; }
.features { display: grid; gap: 8px; font-size: 13.5px; flex: 1; align-content: start; }
.features li { display: flex; gap: 8px; align-items: flex-start; }
.features svg { flex: none; margin-top: 3px; color: var(--brand); }
.plan-actions { display: grid; gap: 8px; }
.pay-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }

/* ---------- Créditos e pagamentos ---------- */
.credits-layout { display: grid; grid-template-columns: minmax(0, 0.85fr) minmax(0, 1.15fr); gap: 18px; align-items: start; }
.balance-card { display: grid; gap: 6px; }
.balance-number { font-family: var(--font-mono); font-size: clamp(42px, 6vw, 60px); font-weight: 500; letter-spacing: -0.04em; line-height: 1; color: var(--brand); }
.balance-label { font-family: var(--font-mono); font-size: 12px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--muted); }
.pkg-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.pkg {
  border: 1px solid var(--line); border-radius: 12px; background: var(--bg);
  padding: 14px; display: grid; gap: 10px; align-content: start;
}
.pkg-name { font-weight: 600; font-size: 15px; }
.pkg-price { font-family: var(--font-mono); font-size: 18px; }
.pkg-actions { display: grid; gap: 6px; }

.tx-list { display: grid; }
.tx {
  display: flex; align-items: baseline; justify-content: space-between; gap: 12px;
  padding: 11px 0; border-top: 1px solid var(--line);
}
.tx:first-child { border-top: 0; }
.tx-desc { font-size: 14px; }
.tx-meta { color: var(--muted); font-size: 12px; font-family: var(--font-mono); margin-top: 2px; }
.tx-amount { font-family: var(--font-mono); font-size: 14px; font-weight: 500; white-space: nowrap; }
.tx-amount.plus { color: var(--brand); }
.tx-amount.minus { color: var(--accent); }

.pay-list { display: grid; gap: 10px; }
.pay {
  display: grid; gap: 10px;
  border: 1px solid var(--line); border-radius: 12px; background: var(--bg);
  padding: 14px;
}
.pay-top { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
.pay-title { font-weight: 500; }
.pay-meta { display: flex; flex-wrap: wrap; gap: 6px 16px; color: var(--muted); font-size: 12.5px; font-family: var(--font-mono); }
.pay-actions { display: flex; flex-wrap: wrap; gap: 8px; }

.tracker { display: grid; gap: 10px; border-color: var(--line-strong); }
.tracker h2 { font-size: 16px; font-weight: 600; margin-bottom: 3px; }
.tracker-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
.tracker .mono { color: var(--muted); font-size: 12px; }
.tracker-actions { display: flex; flex-wrap: wrap; gap: 8px; }

.kv { display: grid; grid-template-columns: 140px 1fr; gap: 10px 16px; font-size: 14px; }
.kv dt { color: var(--muted); }
.kv dd { margin: 0; overflow-wrap: anywhere; }

.account-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; align-items: start; }

/* ---------- Recursos visuais ---------- */
.material-tools { display: flex; flex-wrap: wrap; gap: 8px; }
.material-status { display: flex; align-items: center; gap: 8px; }
.material-status .spin { width: 12px; height: 12px; border-radius: 50%; border: 2px solid var(--muted); border-right-color: transparent; animation: spin 0.7s linear infinite; }
.material-grid {
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px;
  margin: 6px 0 4px;
}
.material {
  position: relative; display: block; width: 100%;
  aspect-ratio: 4 / 3; padding: 0; overflow: hidden;
  border: 1px solid var(--line); border-radius: 10px; background: var(--bg);
  cursor: pointer; text-align: left;
  transition: border-color 0.15s ease, transform 0.15s ease;
}
.material:hover { border-color: var(--line-strong); }
.material:focus-visible { outline: 2px solid var(--brand); outline-offset: 2px; }
.material img { width: 100%; height: 100%; object-fit: cover; display: block; }
.material .material-meta {
  position: absolute; left: 0; right: 0; bottom: 0;
  padding: 5px 7px; font-size: 10.5px; line-height: 1.3; color: #F3F7F4;
  background: linear-gradient(180deg, rgba(5, 12, 9, 0), rgba(5, 12, 9, 0.88));
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.material .material-meta strong { color: #FFFFFF; font-weight: 600; }
.material .material-kind {
  position: absolute; top: 6px; left: 6px; padding: 2px 6px; border-radius: 5px;
  font-family: var(--font-mono); font-size: 9.5px; letter-spacing: 0.06em;
  background: rgba(5, 12, 9, 0.78); color: #FFFFFF;
}
.material .material-check {
  position: absolute; top: 6px; right: 6px; width: 20px; height: 20px; border-radius: 50%;
  display: grid; place-items: center;
  border: 1px solid rgba(255, 255, 255, 0.65); background: rgba(5, 12, 9, 0.55); color: var(--brand-ink);
}
.material .material-check svg { width: 12px; height: 12px; }
.material.selected { border-color: var(--brand); box-shadow: 0 0 0 1px var(--brand) inset; }
.material.selected .material-check { background: var(--brand); border-color: var(--brand); }
.task-materials { display: flex; align-items: center; gap: 5px; margin-top: 10px; flex-wrap: wrap; }
.task-materials img {
  width: 44px; height: 32px; object-fit: cover; border-radius: 6px;
  border: 1px solid var(--line-strong); display: block;
}
.task-materials-more { font-family: var(--font-mono); font-size: 11px; color: var(--muted); }

/* ---------- Responsivo ---------- */
@media (max-width: 980px) {
  .studio-grid, .credits-layout, .account-grid { grid-template-columns: 1fr; }
  .plan-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 860px) {
  .auth { grid-template-columns: 1fr; }
  .hero { border-right: 0; border-bottom: 1px solid var(--line); padding: 28px 22px; gap: 24px; }
  .formats { display: none; }
  .auth-panel { padding: 28px 22px 44px; }
}
@media (max-width: 680px) {
  .stats, .pkg-grid { grid-template-columns: 1fr; }
  .material-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .plan-grid { grid-template-columns: 1fr; }
  .topbar-inner { padding: 10px 14px; gap: 10px; }
  .topbar-right { margin-left: 0; width: 100%; justify-content: space-between; }
  .tabs { order: 3; width: 100%; overflow-x: auto; flex-wrap: nowrap; padding-bottom: 2px; }
  .tab-btn { white-space: nowrap; padding: 7px 10px; font-size: 13px; }
  .view { padding: 22px 14px 56px; }
  .kv { grid-template-columns: 1fr; gap: 2px 0; }
  .kv dt { margin-top: 10px; }
}
"""
