# ClipForge IA — Lógica da aplicação web (JavaScript sem dependências, servido em /)
JS = r"""
(function () {
  'use strict';

  const TOKEN_KEY = 'cf_token';

  const TABS = [
    { id: 'studio', label: 'Estúdio' },
    { id: 'plans', label: 'Planos' },
    { id: 'credits', label: 'Créditos' },
    { id: 'payments', label: 'Pagamentos' },
    { id: 'account', label: 'Conta' }
  ];

  const PLAN_LABELS = { free: 'Grátis', starter: 'Starter', pro: 'Pro', business: 'Business' };
  const METHOD_LABELS = { paypal: 'PayPal', mpesa: 'Pagamento online', emola: 'Pagamento online', link: 'Pagamento online' };
  const PROVIDER_LABELS = { pexels: 'Pexels', pixabay: 'Pixabay', openverse: 'Openverse', wikimedia: 'Wikimedia Commons' };
  const RATIOS = [
    { id: '9:16', name: 'Vertical', hint: 'Reels · TikTok · Shorts', box: 'v' },
    { id: '16:9', name: 'Horizontal', hint: 'YouTube', box: 'w' },
    { id: '1:1', name: 'Quadrado', hint: 'Feed', box: 's' }
  ];
  const VIDEO_STATUS = {
    pending: { label: 'Na fila', cls: 'badge-amber' },
    processing: { label: 'A processar', cls: 'badge-brand' },
    completed: { label: 'Concluído', cls: 'badge-brand' },
    failed: { label: 'Falhou', cls: 'badge-danger' }
  };
  const PAY_STATUS = {
    pending: { label: 'Pendente', cls: 'badge-amber' },
    completed: { label: 'Concluído', cls: 'badge-brand' },
    failed: { label: 'Falhado', cls: 'badge-danger' },
    refunded: { label: 'Reembolsado', cls: '' }
  };
  const FEATURE_LABELS = {
    roteiro_ia: 'Roteiro com IA',
    legendas: 'Legendas automáticas',
    musica_fundo: 'Música de fundo',
    sem_marca_dagua: "Sem marca d'água",
    upload_imagens: 'Upload de imagens',
    publicacao_auto: 'Publicação automática',
    suporte_prioritario: 'Suporte prioritário',
    api_acesso: 'Acesso à API',
    multi_usuario: 'Vários utilizadores'
  };
  const TX_LABELS = {
    bonus: 'Bónus',
    purchase: 'Compra',
    consumption: 'Consumo',
    refund: 'Estorno'
  };

  const SVG_OPEN = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">';
  const ICONS = {
    check: SVG_OPEN + '<path d="M20 6 9 17l-5-5"/></svg>',
    coin: SVG_OPEN + '<circle cx="12" cy="12" r="9"/><path d="M14.5 9.5a3.5 3.5 0 1 0 0 5"/></svg>',
    logout: SVG_OPEN + '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/></svg>',
    plus: SVG_OPEN + '<path d="M12 5v14M5 12h14"/></svg>',
    trash: SVG_OPEN + '<path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14H6L5 6"/></svg>',
    external: SVG_OPEN + '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/></svg>',
    refresh: SVG_OPEN + '<path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 3v6h-6"/></svg>',
    play: SVG_OPEN + '<path d="M7 4.5v15l12-7.5z"/></svg>',
    film: SVG_OPEN + '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/></svg>',
    spark: SVG_OPEN + '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6.3 6.3l2.8 2.8M14.9 14.9l2.8 2.8M17.7 6.3l-2.8 2.8M9.1 14.9l-2.8 2.8"/></svg>',
    image: SVG_OPEN + '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9.5" r="1.5"/><path d="m21 16-5-5-9 9"/></svg>',
    search: SVG_OPEN + '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>'
  };
  const icon = (name) => ICONS[name] || '';

  const state = {
    token: sessionStorage.getItem(TOKEN_KEY) || '',
    user: null,
    stats: null,
    cost: null,
    balance: null,
    options: null,
    ai: null,
    templates: [],
    videos: null,
    payments: null,
    transactions: null,
    tab: 'studio',
    authMode: 'login',
    ratio: '9:16',
    templateId: '',
    materials: [],
    materialResults: [],
    materialNotice: '',
    materialLoading: '',
    loading: {},
    tracking: null,
    trackerTimer: null,
    trackerTicks: 0,
    videoTimer: null
  };

  // ---------------------------------------------------------------------------
  // Utilitários
  // ---------------------------------------------------------------------------
  const ESC_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  function esc(value) {
    return String(value === null || value === undefined ? '' : value).replace(/[&<>"']/g, (c) => ESC_MAP[c]);
  }
  function safeUrl(value) {
    const s = String(value || '').trim();
    return /^https?:\/\//i.test(s) ? s : '';
  }
  function fmtUsd(value, opts) {
    const num = Number(value);
    if (!isFinite(num)) return '—';
    const zero = opts && opts.zero;
    if (num === 0 && !zero) return '';
    return '$' + num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function paypalEnabled() {
    return !!(state.options && state.options.paypal_configured);
  }
  function itemPaymentButtons(kind, item) {
    if (kind !== 'plan' || !paypalEnabled()) return '';
    const usd = fmtUsd(item.price_usd);
    return `<div class="plan-actions">
      <button class="btn btn-primary btn-block" type="button" data-action="buy-plan" data-plan="${esc(item.id)}" data-method="paypal">Assinar com PayPal${usd ? ' · ' + esc(usd) : ''}</button>
    </div>`;
  }
  function paymentsReady() {
    return paypalEnabled();
  }
  function catalogPlanPriceUsd(planId) {
    const plans = (state.options && state.options.plans) || [];
    const plan = plans.find((p) => p.id === planId);
    return plan ? Number(plan.price_usd) : 0;
  }
  function catalogPackagePriceUsd(packageId) {
    const pkg = creditPackages().find((p) => p.id === packageId);
    return pkg ? Number(pkg.price_usd) : 0;
  }
  function paymentAmountUsd(payment) {
    if (!payment) return '';
    if (String(payment.currency || '').toUpperCase() === 'USD') {
      const charged = payment.amount_charged !== null && payment.amount_charged !== undefined
        ? Number(payment.amount_charged)
        : Number(payment.amount_mzn);
      return fmtUsd(charged, { zero: true });
    }
    const usd = payment.purpose === 'subscription'
      ? catalogPlanPriceUsd(payment.plan)
      : catalogPackagePriceUsd(payment.credit_package);
    return usd > 0 ? fmtUsd(usd, { zero: true }) : '—';
  }
  function parseDate(iso) {
    if (!iso) return null;
    const s = String(iso);
    const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(s) ? s : s + 'Z');
    return isNaN(d.getTime()) ? null : d;
  }
  function fmtDateTime(iso) {
    const d = parseDate(iso);
    if (!d) return '—';
    return d.toLocaleString('pt-PT', { day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit' });
  }
  function fmtDate(iso) {
    const d = parseDate(iso);
    if (!d) return '—';
    return d.toLocaleDateString('pt-PT', { day: '2-digit', month: 'long', year: 'numeric' });
  }
  function initialsOf(name) {
    const parts = String(name || '?').replace(/@.*/, '').split(/[\s._-]+/).filter(Boolean);
    return ((parts[0] || '?')[0] + (parts[1] ? parts[1][0] : '')).toUpperCase();
  }
  function creditsWord(n) {
    return Math.abs(Number(n)) === 1 ? 'crédito' : 'créditos';
  }
  function creditPackages() {
    return (state.options && state.options.credit_packages) || [];
  }
  function packageName(id) {
    const pkg = creditPackages().find((p) => p.id === id);
    return pkg ? pkg.name : '';
  }
  function paymentTitle(p) {
    if (p.purpose === 'subscription') return 'Assinatura ' + (PLAN_LABELS[p.plan] || p.plan || '');
    const name = packageName(p.credit_package);
    return name ? 'Pacote ' + name : 'Créditos';
  }

  function toast(message, kind) {
    const box = document.getElementById('toasts');
    if (!box) return;
    const node = document.createElement('div');
    node.className = 'toast' + (kind === 'error' ? ' error' : kind === 'ok' ? ' ok' : '');
    node.textContent = message;
    box.appendChild(node);
    window.setTimeout(() => { if (node.parentNode) node.parentNode.removeChild(node); }, 5000);
  }

  function showError(id, message) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = message;
    el.hidden = false;
  }
  function hideError(id) {
    const el = document.getElementById(id);
    if (el) { el.hidden = true; el.textContent = ''; }
  }

  function setBusy(btn, busy, label) {
    if (!btn) return;
    if (busy) {
      if (!btn.dataset.idleHtml) btn.dataset.idleHtml = btn.innerHTML;
      btn.disabled = true;
      btn.innerHTML = '<span class="spin" aria-hidden="true"></span>' + esc(label || 'A processar…');
    } else {
      btn.disabled = false;
      if (btn.dataset.idleHtml) btn.innerHTML = btn.dataset.idleHtml;
    }
  }

  // ---------------------------------------------------------------------------
  // API
  // ---------------------------------------------------------------------------
  function errorMessage(data, status) {
    if (data && typeof data.detail === 'string') return data.detail;
    if (data && Array.isArray(data.detail)) {
      return data.detail.map((d) => {
        const field = Array.isArray(d.loc) && d.loc.length > 1 ? d.loc.slice(1).join('.') + ': ' : '';
        return field + (d.msg || 'valor inválido');
      }).join(' · ');
    }
    if (status === 422) return 'Dados inválidos. Verifique os campos.';
    if (status === 503) return 'Serviço temporariamente indisponível.';
    if (status >= 500) return 'Erro interno do servidor (' + status + '). Tente novamente.';
    return 'O pedido falhou (' + status + ').';
  }

  async function api(path, options) {
    const opts = options || {};
    const headers = { Accept: 'application/json' };
    if (state.token) headers.Authorization = 'Bearer ' + state.token;
    let payload;
    if (opts.form) {
      payload = opts.form;
    } else if (opts.body !== undefined) {
      headers['Content-Type'] = 'application/json';
      payload = JSON.stringify(opts.body);
    }
    let res;
    try {
      res = await fetch(path, { method: opts.method || 'GET', headers: headers, body: payload });
    } catch (err) {
      throw new Error('Não foi possível contactar o servidor. Verifique a ligação.');
    }
    let data = null;
    const text = await res.text();
    if (text) { try { data = JSON.parse(text); } catch (err) { data = null; } }
    if (!res.ok) {
      if (res.status === 401 && state.token) {
        logout(true);
        throw new Error('Sessão expirada. Entre novamente.');
      }
      throw new Error(errorMessage(data, res.status));
    }
    return data;
  }

  // ---------------------------------------------------------------------------
  // Sessão e dados
  // ---------------------------------------------------------------------------
  async function refreshCore() {
    const results = await Promise.all([
      api('/auth/me'),
      api('/users/me/stats'),
      api('/credits/balance'),
      api('/credits/video-cost')
    ]);
    state.user = results[0];
    state.stats = results[1];
    state.balance = results[2];
    state.cost = results[3];
  }

  async function refreshCatalog() {
    const results = await Promise.all([
      api('/payments/options'),
      api('/templates/scripts'),
      api('/ai/status')
    ]);
    state.options = results[0];
    state.templates = results[1] || [];
    state.ai = results[2] || { configured: false, model: '' };
  }

  async function loadTabData(tab) {
    if (tab === 'studio') {
      const results = await Promise.all([api('/users/me/videos'), refreshCore()]);
      state.videos = results[0];
    } else if (tab === 'plans') {
      await Promise.all([refreshCore(), refreshCatalog()]);
    } else if (tab === 'credits') {
      const results = await Promise.all([
        api('/credits/transactions?limit=50'),
        refreshCore(),
        refreshCatalog()
      ]);
      state.transactions = results[0];
    } else if (tab === 'payments') {
      const results = await Promise.all([api('/payments/me'), refreshCore()]);
      state.payments = results[0];
    } else if (tab === 'account') {
      await refreshCore();
    }
  }

  function hasDataForTab(tab) {
    if (tab === 'studio') return state.videos !== null;
    if (tab === 'plans') return !!state.options;
    if (tab === 'credits') return state.transactions !== null && !!state.options;
    if (tab === 'payments') return state.payments !== null;
    return true;
  }

  async function reloadTabData(tab) {
    try {
      await loadTabData(tab);
    } catch (err) {
      toast(err.message, 'error');
    }
    if (state.token) {
      renderTopbar();
      if (state.tab === tab) renderView();
      schedulePolling();
    }
  }

  function clearSession() {
    state.token = '';
    sessionStorage.removeItem(TOKEN_KEY);
    state.user = null;
    state.stats = null;
    state.cost = null;
    state.balance = null;
    state.options = null;
    state.ai = null;
    state.templates = [];
    state.videos = null;
    state.payments = null;
    state.transactions = null;
    state.loading = {};
    state.tracking = null;
    state.tab = 'studio';
    state.ratio = '9:16';
    state.templateId = '';
    state.materials = [];
    state.materialResults = [];
    state.materialNotice = '';
    state.materialLoading = '';
    stopTrackerTimer();
    stopVideoPolling();
  }

  function logout(expired) {
    clearSession();
    state.authMode = 'login';
    renderAuth(expired ? 'A sua sessão expirou. Entre novamente.' : '');
  }

  async function completeLogin(token) {
    state.token = token;
    sessionStorage.setItem(TOKEN_KEY, token);
    await Promise.all([refreshCore(), refreshCatalog(), loadTabData('studio')]);
    state.tab = 'studio';
    state.loading = {};
    renderApp();
    schedulePolling();
  }

  // ---------------------------------------------------------------------------
  // Autenticação (ecrã)
  // ---------------------------------------------------------------------------
  function loginFormHtml() {
    return `
    <form data-form="login">
      <div class="field">
        <label for="login-email">Email</label>
        <input class="input" id="login-email" name="email" type="email" autocomplete="email" required placeholder="you@example.com">
      </div>
      <div class="field">
        <label for="login-password">Senha</label>
        <input class="input" id="login-password" name="password" type="password" autocomplete="current-password" required minlength="6" placeholder="A sua senha">
      </div>
      <button class="btn btn-primary btn-block" type="submit">Entrar</button>
    </form>`;
  }

  function registerFormHtml() {
    return `
    <form data-form="register">
      <div class="field">
        <label for="reg-name">Nome completo <span class="muted">(opcional)</span></label>
        <input class="input" id="reg-name" name="full_name" type="text" autocomplete="name" maxlength="255" placeholder="Ex.: Ana Silva">
      </div>
      <div class="field">
        <label for="reg-email">Email</label>
        <input class="input" id="reg-email" name="email" type="email" autocomplete="email" required placeholder="you@example.com">
      </div>
      <div class="field">
        <label for="reg-phone">Telefone <span class="muted">(opcional)</span></label>
        <input class="input" id="reg-phone" name="phone" type="tel" autocomplete="tel" maxlength="30" placeholder="+1 555 010 0000">
      </div>
      <div class="field">
        <label for="reg-password">Senha</label>
        <input class="input" id="reg-password" name="password" type="password" autocomplete="new-password" required minlength="6" maxlength="72" placeholder="Mínimo 6 caracteres">
        <span class="hint">Mínimo 6 caracteres. Evite caracteres acentuados em excesso.</span>
      </div>
      <button class="btn btn-primary btn-block" type="submit">Criar conta</button>
    </form>`;
  }

  function renderAuth(notice) {
    const appEl = document.getElementById('app-screen');
    if (appEl) appEl.hidden = true;
    const authEl = document.getElementById('auth-screen');
    if (!authEl) return;
    authEl.hidden = false;
    const isLogin = state.authMode === 'login';
    authEl.innerHTML = `
    <div class="auth">
      <section class="hero">
        <span class="brand"><span class="mark" aria-hidden="true">C</span><span class="brand-name">ClipForge <span>IA</span></span></span>
        <div class="hero-body">
          <p class="kicker">Estúdio de vídeo com IA</p>
          <h1>Roteiros viram <em>clips</em> verticais.</h1>
          <p class="lede">Escreva o tema, escolha o formato e acompanhe a fila de renderização. Assinaturas simples e seguras com PayPal, em dólares.</p>
          <ul class="points">
            <li>${icon('check')}<span><strong>10 créditos de boas-vindas</strong> — dá para 5 vídeos no plano Grátis.</span></li>
            <li>${icon('check')}<span>Pagamentos internacionais com <strong>PayPal</strong> e preços em <strong>USD</strong>.</span></li>
            <li>${icon('check')}<span>Recursos visuais gratuitos, roteiros com IA e formatos <strong>9:16</strong>, <strong>16:9</strong> e <strong>1:1</strong>.</span></li>
          </ul>
        </div>
        <div class="formats" aria-hidden="true">
          <div class="frame frame-v">9:16</div>
          <div class="frame frame-w">16:9</div>
          <div class="frame frame-s">1:1</div>
          <span class="frame-note">formatos<br>suportados</span>
        </div>
      </section>
      <section class="auth-panel">
        <div class="auth-card">
          <h2>${isLogin ? 'Entrar na conta' : 'Criar conta'}</h2>
          <p class="sub">${isLogin ? 'Use o email e a senha com que se registou.' : 'Comece com 10 créditos de boas-vindas.'}</p>
          <div class="seg-tabs" role="tablist" aria-label="Entrar ou criar conta">
            <button type="button" role="tab" aria-selected="${isLogin}" data-action="auth-mode" data-mode="login">Entrar</button>
            <button type="button" role="tab" aria-selected="${!isLogin}" data-action="auth-mode" data-mode="register">Criar conta</button>
          </div>
          ${notice ? `<p class="alert alert-info mb-3" role="status">${esc(notice)}</p>` : ''}
          <p class="alert alert-error mb-3" id="auth-error" role="alert" hidden></p>
          ${isLogin ? loginFormHtml() : registerFormHtml()}
          <p class="small muted mt-4">Pagamentos processados com segurança pelo PayPal.</p>
        </div>
      </section>
    </div>`;
  }

  async function handleLogin(form) {
    hideError('auth-error');
    const btn = form.querySelector('button[type="submit"]');
    setBusy(btn, true, 'A entrar…');
    try {
      const res = await api('/auth/token', {
        method: 'POST',
        body: { email: form.elements.email.value.trim(), password: form.elements.password.value }
      });
      await completeLogin(res.access_token);
      toast('Bem-vindo de volta.', 'ok');
    } catch (err) {
      showError('auth-error', err.message);
      setBusy(btn, false);
    }
  }

  async function handleRegister(form) {
    hideError('auth-error');
    const btn = form.querySelector('button[type="submit"]');
    const email = form.elements.email.value.trim();
    const password = form.elements.password.value;
    setBusy(btn, true, 'A criar conta…');
    try {
      await api('/auth/register', {
        method: 'POST',
        body: {
          email: email,
          password: password,
          full_name: form.elements.full_name.value.trim() || null,
          phone: form.elements.phone.value.trim() || null
        }
      });
      const res = await api('/auth/token', { method: 'POST', body: { email: email, password: password } });
      await completeLogin(res.access_token);
      toast('Conta criada com 10 créditos de boas-vindas.', 'ok');
    } catch (err) {
      showError('auth-error', err.message);
      setBusy(btn, false);
    }
  }

  // ---------------------------------------------------------------------------
  // Shell da aplicação
  // ---------------------------------------------------------------------------
  function renderTopbar() {
    const el = document.getElementById('topbar');
    if (!el || !state.user) return;
    const planLabel = PLAN_LABELS[state.user.plan] || state.user.plan;
    const name = state.user.full_name || state.user.email;
    const credits = state.balance ? state.balance.balance : '…';
    el.innerHTML = `
      <div class="topbar-inner">
        <span class="brand"><span class="mark" aria-hidden="true">C</span><span class="brand-name">ClipForge <span>IA</span></span></span>
        <nav class="tabs" role="tablist" aria-label="Secções da aplicação">
          ${TABS.map((t) => `<button class="tab-btn" role="tab" type="button" aria-selected="${state.tab === t.id}" data-action="switch-tab" data-tab="${t.id}">${t.label}</button>`).join('')}
        </nav>
        <div class="topbar-right">
          <span class="chip" title="Créditos disponíveis">${icon('coin')}<span id="chip-credits">${esc(credits)}</span> cr</span>
          <span class="badge ${state.user.plan === 'free' ? '' : 'badge-brand'}" title="Plano atual">${esc(planLabel)}</span>
          <span class="avatar" title="${esc(name)}">${esc(initialsOf(name))}</span>
          <button class="icon-btn" type="button" data-action="logout" aria-label="Terminar sessão" title="Terminar sessão">${icon('logout')}</button>
        </div>
      </div>`;
  }

  function renderApp() {
    const authEl = document.getElementById('auth-screen');
    if (authEl) authEl.hidden = true;
    const appEl = document.getElementById('app-screen');
    if (appEl) appEl.hidden = false;
    renderTopbar();
    renderView();
  }

  function renderView() {
    const view = document.getElementById('view');
    if (!view || !state.user) return;
    if (state.loading[state.tab] && !hasDataForTab(state.tab)) {
      view.innerHTML = `<div class="empty"><strong>A carregar…</strong>Um instante.</div>`;
      return;
    }
    const views = { studio: viewStudio, plans: viewPlans, credits: viewCredits, payments: viewPayments, account: viewAccount };
    view.innerHTML = (views[state.tab] || viewStudio)();
    updateTrackerSlot();
  }

  async function switchTab(tab) {
    if (!TABS.some((t) => t.id === tab)) return;
    state.tab = tab;
    state.loading[tab] = true;
    stopVideoPolling();
    renderTopbar();
    renderView();
    try {
      await loadTabData(tab);
    } catch (err) {
      toast(err.message, 'error');
    }
    state.loading[tab] = false;
    if (state.tab === tab && state.token) {
      renderTopbar();
      renderView();
      schedulePolling();
    }
  }

  // ---------------------------------------------------------------------------
  // Estúdio
  // ---------------------------------------------------------------------------
  function videosStatHtml(stats) {
    if (!stats) return '–';
    if (stats.videos_limit === -1) return 'Ilimitado';
    return `${stats.videos_this_month} <small>/ ${stats.videos_limit} vídeos</small>`;
  }

  function taskListHtml() {
    const videos = state.videos || [];
    if (!videos.length) {
      return `<div class="empty"><strong>Ainda sem tarefas</strong>Crie o primeiro vídeo no formulário ao lado.</div>`;
    }
    return `<div class="task-list">${videos.map((v) => {
      const st = VIDEO_STATUS[v.status] || { label: v.status, cls: '' };
      const title = v.video_subject || v.title || 'Vídeo sem título';
      const active = v.status === 'pending' || v.status === 'processing';
      const progress = active
        ? `<div class="bar" role="progressbar" aria-label="Progresso" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Number(v.progress) || 0}"><span style="width:${Math.max(Number(v.progress) || 0, v.status === 'pending' ? 4 : 8)}%"></span></div>`
        : '';
      const videoUrl = safeUrl(v.video_url);
      const error = v.status === 'failed' && v.error_message
        ? `<p class="task-error">${esc(v.error_message)}</p>`
        : '';
      return `
      <article class="task">
        <div class="task-top">
          <div class="task-title">${esc(title)}</div>
          <span class="badge ${st.cls}">${esc(st.label)}</span>
        </div>
        <div class="task-meta">
          <span>${esc(v.aspect_ratio || '9:16')}</span>
          <span>·</span>
          <span>${esc(fmtDateTime(v.created_at))}</span>
        </div>
        ${taskMaterialsHtml(v.materials)}
        ${progress}
        ${error}
        <div class="task-actions">
          ${videoUrl ? `<a class="btn btn-primary btn-sm" href="${esc(videoUrl)}" target="_blank" rel="noopener noreferrer">${icon('play')} Ver vídeo</a>` : ''}
          <button class="btn btn-danger btn-sm" type="button" data-action="delete-video" data-task="${esc(v.task_id)}" data-title="${esc(title)}">${icon('trash')} Excluir</button>
        </div>
      </article>`;
    }).join('')}</div>`;
  }

  function taskMaterialsHtml(materials) {
    const list = Array.isArray(materials)
      ? materials.filter((m) => m && safeUrl(m.preview_url))
      : [];
    if (!list.length) return '';
    const thumbs = list.slice(0, 4).map((m) => `<img src="${esc(safeUrl(m.preview_url))}" alt="${esc(m.title || 'Recurso visual')}" loading="lazy" referrerpolicy="no-referrer" title="${esc(PROVIDER_LABELS[m.provider] || m.provider || '')}">`).join('');
    const more = list.length > 4 ? `<span class="task-materials-more">+${list.length - 4}</span>` : '';
    return `<div class="task-materials">${thumbs}${more}</div>`;
  }

  function materialResultsHtml() {
    if (state.materialLoading) {
      return `<p class="hint material-status"><span class="spin" aria-hidden="true"></span> A buscar recursos visuais…</p>`;
    }
    const results = state.materialResults || [];
    if (!results.length) {
      return state.materialNotice ? `<p class="hint material-status">${esc(state.materialNotice)}</p>` : '';
    }
    const cards = results.map((item, idx) => {
      const selected = state.materials.some((m) => m.id === item.id && m.provider === item.provider);
      const preview = safeUrl(item.preview_url);
      const provider = PROVIDER_LABELS[item.provider] || item.provider || '';
      const kind = item.media_type === 'video' ? '<span class="material-kind">VÍDEO</span>' : '';
      return `<button type="button" class="material${selected ? ' selected' : ''}" data-action="toggle-material" data-index="${idx}" aria-pressed="${selected}" title="${esc(item.title || provider)}">
        ${preview ? `<img src="${esc(preview)}" alt="${esc(item.title || 'Recurso visual')}" loading="lazy" referrerpolicy="no-referrer">` : ''}
        ${kind}
        <span class="material-check" aria-hidden="true">${selected ? icon('check') : ''}</span>
        <span class="material-meta"><strong>${esc(provider)}</strong>${item.author ? ' · ' + esc(item.author) : ''}</span>
      </button>`;
    }).join('');
    return `<div class="material-grid" role="group" aria-label="Recursos visuais sugeridos">${cards}</div>
      <p class="hint">${esc(state.materials.length)} de 6 selecionado(s). Toque num recurso para o incluir ou remover do vídeo.</p>`;
  }

  function syncMaterialResults() {
    const box = document.getElementById('material-results');
    if (box) box.innerHTML = materialResultsHtml();
    const counter = document.getElementById('material-count');
    if (counter) counter.textContent = state.materials.length ? state.materials.length + ' selecionado(s)' : '';
  }

  function toggleMaterial(index) {
    const item = (state.materialResults || [])[index];
    if (!item) return;
    const existing = state.materials.findIndex((m) => m.id === item.id && m.provider === item.provider);
    if (existing >= 0) {
      state.materials.splice(existing, 1);
    } else {
      if (state.materials.length >= 6) {
        toast('Pode selecionar até 6 recursos visuais por vídeo.', 'info');
        return;
      }
      state.materials.push(item);
    }
    syncMaterialResults();
  }

  async function runMaterialSearch(subject, media, btn) {
    hideError('v-form-error');
    if (btn) setBusy(btn, true, 'A buscar…');
    state.materialLoading = media;
    state.materialNotice = '';
    syncMaterialResults();
    try {
      const query = 'query=' + encodeURIComponent(subject) + '&media_type=' + encodeURIComponent(media) + '&count=8';
      const res = await api('/materials/search?' + query);
      state.materialResults = res.results || [];
      state.materialNotice = res.notice || '';
      const found = state.materialResults.length;
      if (found) toast(found + ' recurso(s) encontrado(s).', 'ok');
    } catch (err) {
      state.materialResults = [];
      state.materialNotice = 'Não foi possível buscar recursos visuais agora. Tente novamente.';
      toast(err.message, 'error');
    } finally {
      state.materialLoading = '';
      if (btn) setBusy(btn, false);
      syncMaterialResults();
    }
  }

  function handleSearchMaterials(btn, media) {
    const subjectEl = document.getElementById('video-subject');
    const subject = subjectEl ? subjectEl.value.trim() : '';
    if (subject.length < 2) {
      showError('v-form-error', 'Escreva primeiro o tema do vídeo para buscar recursos visuais.');
      return;
    }
    runMaterialSearch(subject, media === 'video' ? 'video' : 'image', btn);
  }

  function viewStudio() {
    const stats = state.stats;
    const costItems = state.cost ? state.cost.cost_credits : null;
    const balance = state.balance ? state.balance.balance : null;
    const planLabel = PLAN_LABELS[state.user.plan] || state.user.plan;
    const costText = state.user.plan === 'business'
      ? 'No plano Business os vídeos não consomem créditos.'
      : `Custo deste vídeo: <strong>${costItems === null ? '–' : costItems} ${creditsWord(costItems)}</strong>`;
    const balanceText = balance === null ? '–' : `${balance} ${creditsWord(balance)}`;
    const templates = state.templates || [];
    const aiReady = !!(state.ai && state.ai.configured);

    return `
    <div class="page-head">
      <div>
        <h1>Estúdio</h1>
        <p class="sub">Crie uma tarefa a partir de um tema ou roteiro. A tarefa entra na fila de renderização.</p>
      </div>
    </div>
    <div class="stats">
      <div class="stat"><div class="label">Plano</div><div class="value">${esc(planLabel)}</div></div>
      <div class="stat"><div class="label">Vídeos este mês</div><div class="value" id="stat-videos">${videosStatHtml(stats)}</div></div>
      <div class="stat"><div class="label">Créditos</div><div class="value" id="stat-credits">${esc(balance === null ? '–' : balance)}</div></div>
    </div>
    <div class="studio-grid">
      <section class="card">
        <div class="card-head"><h2>Novo vídeo</h2><span class="mono">FORMULÁRIO</span></div>
        <p class="alert alert-error mb-3" id="v-form-error" role="alert" hidden></p>
        <form data-form="video">
          <div class="field">
            <label for="video-subject">Tema do vídeo</label>
            <input class="input" id="video-subject" name="video_subject" type="text" maxlength="500" placeholder="Ex.: Como poupar energia em casa">
          </div>
          <div class="field">
            <div class="field-head">
              <label for="video-script">Roteiro <span class="muted">(opcional se já indicou o tema)</span></label>
              ${aiReady ? `<button class="btn btn-soft btn-sm" type="button" data-action="generate-script">${icon('spark')} Gerar roteiro com IA</button>` : ''}
            </div>
            <textarea class="input" id="video-script" name="video_script" maxlength="20000" placeholder="Escreva ou cole o roteiro. Se deixar em branco, a tarefa usa apenas o tema."></textarea>
            <p class="hint" id="script-hashtags" hidden></p>
          </div>
          <div class="field">
            <span class="label" id="ratio-label">Formato</span>
            <div class="ratio-group" role="group" aria-labelledby="ratio-label">
              ${RATIOS.map((r) => `
                <button class="ratio" type="button" data-action="set-ratio" data-ratio="${r.id}" aria-pressed="${state.ratio === r.id}">
                  <span class="ratio-box ${r.box}" aria-hidden="true"></span>
                  <span><b>${r.id}</b> · ${r.name}</span>
                  <span class="small muted">${r.hint}</span>
                </button>`).join('')}
            </div>
          </div>
          <div class="field">
            <label for="template-select">Modelo de roteiro</label>
            <div class="field-row">
              <div class="field">
                <select class="input" id="template-select">
                  <option value="">Sem modelo — escrevo o meu</option>
                  ${templates.map((t) => `<option value="${esc(t.id)}" ${state.templateId === t.id ? 'selected' : ''}>${esc(t.name)} · ${esc(t.niche)}</option>`).join('')}
                </select>
              </div>
              <button class="btn btn-soft" type="button" data-action="apply-template">Aplicar</button>
            </div>
          </div>
          <div class="field">
            <div class="field-head">
              <span class="label">Recursos visuais <span class="muted">(opcional · gratuitos)</span></span>
              <div class="material-tools">
                <button class="btn btn-soft btn-sm" type="button" data-action="search-materials" data-media="image">${icon('image')} Sugerir imagens</button>
                <button class="btn btn-ghost btn-sm" type="button" data-action="search-materials" data-media="video">${icon('film')} Vídeos</button>
              </div>
            </div>
            <p class="hint">Busque imagens e vídeos gratuitos (Pexels, Openverse, Wikimedia Commons) para acompanhar o seu vídeo. <span id="material-count">${state.materials.length ? esc(state.materials.length + ' selecionado(s)') : ''}</span></p>
            <div id="material-results">${materialResultsHtml()}</div>
          </div>
          <div class="cost-line">
            <span>${costText}</span>
            <span>Saldo: <strong id="form-balance">${esc(balanceText)}</strong></span>
          </div>
          <button class="btn btn-primary btn-block" type="submit">${icon('plus')} Criar tarefa de vídeo</button>
        </form>
        <details class="batch">
          <summary>Importar lote por CSV</summary>
          <div class="batch-body">
            <p class="small muted">Colunas: <code>video_subject</code> (obrigatória), <code>video_script</code>, <code>aspect_ratio</code>, <code>watermark_url</code>. Máx. 100 linhas, 1 MB.</p>
            <form data-form="batch" class="batch-row">
              <input class="input" type="file" name="file" accept=".csv,text/csv" required aria-label="Ficheiro CSV">
              <button class="btn btn-soft" type="submit">Enviar lote</button>
            </form>
            <div id="batch-result"></div>
          </div>
        </details>
      </section>
      <section class="card">
        <div class="card-head"><h2>Fila de renderização</h2><span class="mono">${esc((state.videos || []).length)} TAREFA(S)</span></div>
        <div id="task-list">${taskListHtml()}</div>
      </section>
    </div>`;
  }

  async function handleCreateVideo(form) {
    const subject = form.elements.video_subject.value.trim();
    const script = form.elements.video_script.value.trim();
    if (!subject && !script) {
      showError('v-form-error', 'Informe o tema do vídeo ou o roteiro.');
      return;
    }
    hideError('v-form-error');
    const btn = form.querySelector('button[type="submit"]');
    setBusy(btn, true, 'A criar tarefa…');
    try {
      await api('/videos', {
        method: 'POST',
        body: {
          video_subject: subject || null,
          video_script: script || null,
          aspect_ratio: state.ratio,
          materials: state.materials
        }
      });
      await refreshCore();
      state.videos = await api('/users/me/videos');
      toast('Tarefa criada e colocada na fila.', 'ok');
      state.templateId = '';
      state.materials = [];
      state.materialResults = [];
      state.materialNotice = '';
      renderTopbar();
      renderView();
      schedulePolling();
    } catch (err) {
      showError('v-form-error', err.message);
      setBusy(btn, false);
    }
  }

  async function handleApplyTemplate(btn) {
    if (!state.templateId) {
      showError('v-form-error', 'Escolha um modelo de roteiro primeiro.');
      return;
    }
    const subjectEl = document.getElementById('video-subject');
    const scriptEl = document.getElementById('video-script');
    const custom = subjectEl ? subjectEl.value.trim() : '';
    hideError('v-form-error');
    setBusy(btn, true, 'A aplicar…');
    try {
      const res = await api('/templates/scripts/apply', {
        method: 'POST',
        body: { template_id: state.templateId, custom_subject: custom }
      });
      if (subjectEl && !subjectEl.value.trim()) subjectEl.value = res.subject || '';
      if (scriptEl) scriptEl.value = res.script || '';
      toast('Modelo "' + res.template_name + '" aplicado ao roteiro.', 'ok');
    } catch (err) {
      showError('v-form-error', err.message);
    } finally {
      setBusy(btn, false);
    }
  }

  async function handleGenerateScript(btn) {
    const subjectEl = document.getElementById('video-subject');
    const scriptEl = document.getElementById('video-script');
    const tagsEl = document.getElementById('script-hashtags');
    const subject = subjectEl ? subjectEl.value.trim() : '';
    if (subject.length < 3) {
      showError('v-form-error', 'Escreva primeiro o tema do vídeo para gerar o roteiro com IA.');
      return;
    }
    hideError('v-form-error');
    setBusy(btn, true, 'A gerar roteiro…');
    try {
      const res = await api('/ai/script', {
        method: 'POST',
        body: { subject: subject, aspect_ratio: state.ratio }
      });
      if (scriptEl) scriptEl.value = res.script || '';
      if (tagsEl) {
        if (res.hashtags && res.hashtags.length) {
          tagsEl.textContent = res.hashtags.join(' ');
          tagsEl.hidden = false;
        } else {
          tagsEl.textContent = '';
          tagsEl.hidden = true;
        }
      }
      toast('Roteiro gerado com IA e preenchido no formulário.', 'ok');
      runMaterialSearch(subject, 'image', null);
    } catch (err) {
      showError('v-form-error', err.message);
    } finally {
      setBusy(btn, false);
    }
  }

  async function handleBatch(form) {
    const fileInput = form.elements.file;
    if (!fileInput.files || !fileInput.files[0]) {
      toast('Escolha um ficheiro CSV.', 'error');
      return;
    }
    const btn = form.querySelector('button[type="submit"]');
    const formData = new FormData();
    formData.append('file', fileInput.files[0]);
    setBusy(btn, true, 'A enviar…');
    try {
      const res = await api('/videos/batch', { method: 'POST', form: formData });
      const failedRows = (res.results || []).filter((r) => r.status === 'failed');
      const box = document.getElementById('batch-result');
      if (box) {
        const details = failedRows.slice(0, 3).map((f) => 'Linha ' + f.index + ': ' + esc(f.error || 'erro')).join('<br>');
        box.innerHTML = '<div class="alert ' + (res.failed ? 'alert-info' : 'alert-ok') + '"><strong>' + esc(res.succeeded) + ' de ' + esc(res.total) + '</strong> tarefas criadas' + (res.failed ? ' · ' + esc(res.failed) + ' linha(s) falharam' : '') + '.' + (details ? '<br>' + details : '') + '</div>';
      }
      await refreshCore();
      state.videos = await api('/users/me/videos');
      updateStudioLive();
      renderTopbar();
      schedulePolling();
      form.reset();
    } catch (err) {
      toast(err.message, 'error');
    } finally {
      if (document.body.contains(btn)) setBusy(btn, false);
    }
  }

  async function handleDeleteVideo(btn) {
    const taskId = btn.dataset.task;
    const title = btn.dataset.title || 'este vídeo';
    if (!window.confirm('Excluir "' + title + '"? Esta ação não pode ser desfeita.')) return;
    setBusy(btn, true, 'A excluir…');
    try {
      await api('/videos/' + encodeURIComponent(taskId), { method: 'DELETE' });
      state.videos = await api('/users/me/videos');
      toast('Vídeo excluído.', 'ok');
      renderView();
      schedulePolling();
    } catch (err) {
      toast(err.message, 'error');
      setBusy(btn, false);
    }
  }

  function updateStudioLive() {
    const list = document.getElementById('task-list');
    if (list) list.innerHTML = taskListHtml();
    const statVideos = document.getElementById('stat-videos');
    if (statVideos && state.stats) statVideos.innerHTML = videosStatHtml(state.stats);
    const statCredits = document.getElementById('stat-credits');
    if (statCredits && state.balance) statCredits.textContent = String(state.balance.balance);
    const chip = document.getElementById('chip-credits');
    if (chip && state.balance) chip.textContent = String(state.balance.balance);
    const formBalance = document.getElementById('form-balance');
    if (formBalance && state.balance) {
      formBalance.textContent = state.balance.balance + ' ' + creditsWord(state.balance.balance);
    }
  }

  // ---------------------------------------------------------------------------
  // Planos
  // ---------------------------------------------------------------------------
  function planCardHtml(plan) {
    const isCurrent = state.user.plan === plan.id;
    const paid = Number(plan.price_usd) > 0;
    const videos = plan.videos_per_month === -1 ? 'Ilimitado' : plan.videos_per_month + ' por mês';
    const minutes = plan.max_duration_seconds >= 60
      ? (plan.max_duration_seconds / 60) + ' min'
      : plan.max_duration_seconds + ' s';
    const features = (plan.features || []).map((f) => `<li>${icon('check')}<span>${esc(FEATURE_LABELS[f] || f)}</span></li>`).join('');
    const paymentButtons = paid ? itemPaymentButtons('plan', plan) : '';
    const actions = paid
      ? (paymentButtons || `<p class="small muted">Pagamento com PayPal temporariamente indisponível.</p>`)
      : `<p class="small muted">Plano de entrada, incluído automaticamente.</p>`;
    const price = paid ? fmtUsd(plan.price_usd, { zero: true }) : '$0';
    return `
    <article class="plan ${isCurrent ? 'current' : ''}">
      <div class="plan-top">
        <span class="plan-name">${esc(plan.name)}</span>
        ${isCurrent ? `<span class="badge badge-brand">Plano atual</span>` : ''}
      </div>
      <div class="plan-price">${esc(price)}${paid ? '<small>por 30 dias · USD</small>' : '<small>para sempre</small>'}</div>
      <div class="plan-meta">
        <span>Vídeos: <strong>${esc(videos)}</strong></span>
        <span>Duração máx.: <strong>${esc(minutes)}</strong></span>
        ${plan.monthly_credits > 0 ? `<span>Créditos mensais: <strong>${esc(plan.monthly_credits)}</strong></span>` : ''}
      </div>
      <ul class="features">${features}</ul>
      ${actions}
    </article>`;
  }

  function viewPlans() {
    const plans = (state.options && state.options.plans) || [];
    return `
    <div class="page-head">
      <div>
        <h1>Planos</h1>
        <p class="sub">Assinaturas de 30 dias em dólares (USD). O plano é ativado automaticamente assim que o pagamento no PayPal é confirmado.</p>
      </div>
    </div>
    <div id="tracker-slot">${trackerHtml()}</div>
    ${paymentsReady() ? '' : `<p class="alert alert-info mb-4">Os pagamentos com PayPal estão temporariamente indisponíveis. Pode continuar a explorar o estúdio e o seu histórico.</p>`}
    <div class="plan-grid">${plans.map(planCardHtml).join('')}</div>`;
  }

  // ---------------------------------------------------------------------------
  // Créditos
  // ---------------------------------------------------------------------------
  function transactionsHtml() {
    const txs = state.transactions || [];
    if (!txs.length) return `<p class="empty">Sem movimentos de créditos.</p>`;
    return `<div class="tx-list">${txs.map((tx) => {
      const positive = Number(tx.amount) > 0;
      const typeLabel = TX_LABELS[tx.type] || tx.type;
      return `
      <div class="tx">
        <div>
          <div class="tx-desc">${esc(tx.description || typeLabel)}</div>
          <div class="tx-meta">${esc(typeLabel)} · ${esc(fmtDateTime(tx.created_at))}</div>
        </div>
        <span class="tx-amount ${positive ? 'plus' : 'minus'}">${positive ? '+' : ''}${esc(tx.amount)}</span>
      </div>`;
    }).join('')}</div>`;
  }

  function viewCredits() {
    const balance = state.balance ? state.balance.balance : 0;
    const unit = state.cost ? state.cost.cost_credits : null;
    const planLabel = PLAN_LABELS[state.user.plan] || state.user.plan;
    let costLine = '';
    if (state.user.plan === 'business') {
      costLine = 'O plano Business gera vídeos sem consumir créditos.';
    } else if (unit) {
      const videos = Math.floor(balance / unit);
      costLine = 'Cada vídeo no plano ' + esc(planLabel) + ' custa <strong>' + esc(unit) + ' ' + creditsWord(unit) + '</strong>. O saldo dá para <strong>' + esc(videos) + '</strong> ' + (videos === 1 ? 'vídeo' : 'vídeos') + '.';
    }
    return `
    <div class="page-head">
      <div>
        <h1>Créditos</h1>
        <p class="sub">Os créditos fazem parte da sua subscrição: cada plano inclui créditos mensais e os novos membros recebem créditos de boas-vindas.</p>
      </div>
    </div>
    <div id="tracker-slot">${trackerHtml()}</div>
    <div class="credits-layout">
      <div class="stack">
        <section class="card balance-card">
          <span class="balance-label">Saldo disponível</span>
          <span class="balance-number">${esc(balance)}</span>
          <span class="small muted">${creditsWord(balance)}</span>
          <p class="small mt-3">${costLine}</p>
        </section>
        <section class="card">
          <div class="card-head"><h2>Histórico</h2><span class="mono">ÚLTIMOS 50</span></div>
          ${transactionsHtml()}
        </section>
      </div>
      <section class="card">
        <div class="card-head"><h2>Obter mais créditos</h2><span class="mono">PLANOS</span></div>
        <p class="small muted">Os créditos são incluídos automaticamente em cada subscrição ativada via PayPal. Escolha o plano que melhor se adapta ao seu ritmo de produção.</p>
        <ul class="features mt-4">
          <li>${icon('check')}<span><strong>Starter</strong> — 30 créditos por mês.</span></li>
          <li>${icon('check')}<span><strong>Pro</strong> — 100 créditos por mês e mais recursos.</span></li>
          <li>${icon('check')}<span><strong>Business</strong> — vídeos ilimitados sem consumir créditos.</span></li>
        </ul>
        <div class="mt-4"><button class="btn btn-primary" type="button" data-action="switch-tab" data-tab="plans">Ver planos</button></div>
      </section>
    </div>`;
  }

  // ---------------------------------------------------------------------------
  // Pagamentos e acompanhamento
  // ---------------------------------------------------------------------------
  function paymentCardHtml(p) {
    const st = PAY_STATUS[p.status] || { label: p.status, cls: '' };
    const url = safeUrl(p.checkout_url);
    const pending = p.status === 'pending';
    return `
    <article class="pay">
      <div class="pay-top">
        <span class="pay-title">${esc(paymentTitle(p))}</span>
        <span class="badge ${st.cls}">${esc(st.label)}</span>
      </div>
      <div class="pay-meta">
        <span>REF ${esc(p.reference)}</span>
        <span>${esc(paymentAmountUsd(p))}</span>
        <span>${esc(METHOD_LABELS[p.method] || p.method)}</span>
        <span>${esc(fmtDateTime(p.created_at))}</span>
      </div>
      ${pending ? `<div class="pay-actions">
        <button class="btn btn-soft btn-sm" type="button" data-action="sync-payment" data-id="${esc(p.id)}">${icon('refresh')} Sincronizar</button>
        <button class="btn btn-ghost btn-sm" type="button" data-action="track-payment" data-id="${esc(p.id)}">Acompanhar</button>
        ${url ? `<a class="btn btn-ghost btn-sm" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${icon('external')} Abrir checkout</a>` : ''}
      </div>` : ''}
    </article>`;
  }

  function viewPayments() {
    const list = state.payments || [];
    return `
    <div class="page-head">
      <div>
        <h1>Pagamentos</h1>
        <p class="sub">Histórico das suas subscrições pagas com PayPal. Um pagamento pendente é confirmado automaticamente após a aprovação no PayPal.</p>
      </div>
      <button class="btn btn-ghost" type="button" data-action="refresh-payments">${icon('refresh')} Atualizar</button>
    </div>
    <div id="tracker-slot">${trackerHtml()}</div>
    ${list.length
      ? `<div class="pay-list">${list.map(paymentCardHtml).join('')}</div>`
      : `<div class="empty"><strong>Sem pagamentos</strong>Quando subscrever um plano, o registo aparece aqui.</div>`}`;
  }

  function trackerHtml() {
    const t = state.tracking;
    if (!t) return '';
    const st = PAY_STATUS[t.status] || { label: t.status, cls: '' };
    const pending = t.status === 'pending';
    const url = safeUrl(t.checkout_url);
    const pendingMessage = 'Conclua o pagamento na janela do PayPal. Assim que aprovar, a confirmação chega automaticamente — esta página verifica o estado a cada 4 segundos.';
    const message = pending
      ? pendingMessage
      : t.status === 'completed'
        ? 'Pagamento confirmado. A sua subscrição já está ativa.'
        : 'O pagamento não foi concluído. Pode fechar e tentar novamente.';
    return `
    <section class="card tracker mb-4" aria-live="polite">
      <div class="tracker-head">
        <div>
          <h2>Acompanhamento do pagamento</h2>
          <p class="mono">${esc(t.label)} · REF ${esc(t.reference)} · ${esc(t.amount_display || '—')} · ${esc(METHOD_LABELS[t.method] || t.method || '')}</p>
        </div>
        <span class="badge ${st.cls}">${esc(st.label)}</span>
      </div>
      <p class="small ${pending ? 'muted' : ''}">${esc(message)}</p>
      <div class="tracker-actions">
        ${pending ? `<button class="btn btn-primary btn-sm" type="button" data-action="verify-payment">${icon('refresh')} Já paguei — verificar agora</button>` : ''}
        ${pending && url ? `<a class="btn btn-ghost btn-sm" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${icon('external')} Abrir página de pagamento</a>` : ''}
        <button class="btn btn-ghost btn-sm" type="button" data-action="dismiss-tracker">Fechar</button>
      </div>
    </section>`;
  }

  function updateTrackerSlot() {
    const slot = document.getElementById('tracker-slot');
    if (slot) slot.innerHTML = trackerHtml();
  }

  function stopTrackerTimer() {
    if (state.trackerTimer) {
      window.clearInterval(state.trackerTimer);
      state.trackerTimer = null;
    }
  }

  function startTracker() {
    stopTrackerTimer();
    state.trackerTicks = 0;
    if (!state.tracking || state.tracking.status !== 'pending') return;
    state.trackerTimer = window.setInterval(() => { checkTracking(false); }, 4000);
  }

  async function finishTracking(notify) {
    stopTrackerTimer();
    if (state.tracking) state.tracking.status = 'completed';
    if (notify) toast('Pagamento confirmado — subscrição atualizada.', 'ok');
    try {
      await refreshCore();
    } catch (err) {
      toast(err.message, 'error');
      return;
    }
    await reloadTabData(state.tab);
    updateTrackerSlot();
  }

  async function checkTracking(manual) {
    const t = state.tracking;
    if (!t || !state.token) return;
    state.trackerTicks += 1;
    if (!manual && state.trackerTicks > 45) {
      stopTrackerTimer();
      toast('O pagamento continua pendente. Use "Verificar agora" mais tarde.', 'info');
      return;
    }
    try {
      const payment = await api('/payments/' + t.id);
      t.status = payment.status;
      if (payment.status === 'completed') {
        await finishTracking(true);
        return;
      }
      if (payment.status === 'failed') {
        stopTrackerTimer();
        toast('O pagamento falhou ou expirou. Tente novamente.', 'error');
        updateTrackerSlot();
        if (state.tab === 'payments') await reloadTabData('payments');
        return;
      }
      updateTrackerSlot();
    } catch (err) {
      if (manual) toast(err.message, 'error');
    }
  }

  async function verifyTracking(btn) {
    const t = state.tracking;
    if (!t) return;
    setBusy(btn, true, 'A verificar…');
    try {
      const payment = await api('/payments/' + t.id + '/sync', { method: 'POST' });
      t.status = payment.status;
      if (payment.status === 'completed') {
        await finishTracking(true);
        return;
      }
      if (payment.status === 'failed') {
        stopTrackerTimer();
        toast('O pagamento falhou ou expirou. Tente novamente.', 'error');
        updateTrackerSlot();
        return;
      }
      toast('Ainda pendente. Conclua o pagamento no PayPal e tente novamente.', 'info');
      updateTrackerSlot();
    } catch (err) {
      toast(err.message, 'error');
      setBusy(btn, false);
    }
  }

  async function handleCheckout(btn, payload) {
    const placeholder = window.open('about:blank', '_blank');
    hideError('v-form-error');
    setBusy(btn, true, 'A iniciar pagamento…');
    try {
      const res = await api('/payments/checkout', { method: 'POST', body: payload });
      if (placeholder) {
        if (res.checkout_url) {
          try { placeholder.opener = null; } catch (err) { /* ignore */ }
          placeholder.location.href = res.checkout_url;
        } else {
          placeholder.close();
        }
      }
      const label = payload.purpose === 'subscription'
        ? 'Assinatura ' + (PLAN_LABELS[payload.plan] || payload.plan)
        : 'Créditos';
      const charged = res.amount_charged !== null && res.amount_charged !== undefined
        ? res.amount_charged
        : res.amount_mzn;
      state.tracking = {
        id: res.payment_id,
        reference: res.reference,
        amount_display: String(res.currency || '').toUpperCase() === 'USD'
          ? fmtUsd(charged, { zero: true })
          : paymentAmountUsd({ purpose: payload.purpose, plan: payload.plan, credit_package: payload.package, currency: res.currency, amount_charged: res.amount_charged, amount_mzn: res.amount_mzn }),
        status: res.status,
        checkout_url: res.checkout_url,
        method: res.method,
        label: label
      };
      startTracker();
      toast('Pagamento iniciado. Conclua a subscrição na janela do PayPal.', 'ok');
      renderTopbar();
      renderView();
    } catch (err) {
      if (placeholder) { try { placeholder.close(); } catch (e) { /* ignore */ } }
      toast(err.message, 'error');
      setBusy(btn, false);
    }
  }

  async function handleSyncPayment(btn) {
    const id = btn.dataset.id;
    setBusy(btn, true, 'A sincronizar…');
    try {
      const payment = await api('/payments/' + id + '/sync', { method: 'POST' });
      if (payment.status === 'completed') toast('Pagamento confirmado.', 'ok');
      else if (payment.status === 'failed') toast('Pagamento falhou ou expirou.', 'error');
      else toast('O pagamento continua pendente.', 'info');
      await refreshCore();
      await reloadTabData('payments');
    } catch (err) {
      toast(err.message, 'error');
      setBusy(btn, false);
    }
  }

  function handleTrackPayment(btn) {
    const id = Number(btn.dataset.id);
    const payment = (state.payments || []).find((p) => p.id === id);
    if (!payment) return;
    state.tracking = {
      id: payment.id,
      reference: payment.reference,
      amount_display: paymentAmountUsd(payment),
      status: payment.status,
      checkout_url: payment.checkout_url,
      method: payment.method,
      label: paymentTitle(payment)
    };
    startTracker();
    renderView();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  // ---------------------------------------------------------------------------
  // Conta
  // ---------------------------------------------------------------------------
  function viewAccount() {
    const u = state.user;
    const stats = state.stats;
    const planLabel = PLAN_LABELS[u.plan] || u.plan;
    const limit = !stats
      ? '–'
      : stats.videos_limit === -1
        ? 'Ilimitado'
        : stats.videos_this_month + ' de ' + stats.videos_limit;
    const cost = state.cost
      ? state.cost.cost_credits + ' ' + creditsWord(state.cost.cost_credits)
      : '–';
    return `
    <div class="page-head">
      <div>
        <h1>Conta</h1>
        <p class="sub">Os seus dados, plano e utilização.</p>
      </div>
    </div>
    <div class="account-grid">
      <section class="card">
        <div class="card-head"><h2>Dados pessoais</h2><span class="badge ${u.plan === 'free' ? '' : 'badge-brand'}">${esc(planLabel)}</span></div>
        <dl class="kv">
          <dt>Nome</dt><dd>${esc(u.full_name || '—')}</dd>
          <dt>Email</dt><dd>${esc(u.email)}</dd>
          <dt>Telefone</dt><dd>${esc(u.phone || '—')}</dd>
          <dt>Membro desde</dt><dd>${esc(fmtDate(u.created_at))}</dd>
        </dl>
        <div class="mt-4"><button class="btn btn-danger" type="button" data-action="logout">${icon('logout')} Terminar sessão</button></div>
      </section>
      <section class="card">
        <div class="card-head"><h2>Utilização</h2><span class="mono">ESTE MÊS</span></div>
        <dl class="kv">
          <dt>Vídeos este mês</dt><dd>${esc(limit)}</dd>
          <dt>Vídeos no total</dt><dd>${stats ? esc(stats.total_videos) : '–'}</dd>
          <dt>Créditos</dt><dd>${state.balance ? esc(state.balance.balance) : '–'}</dd>
          <dt>Custo por vídeo</dt><dd>${esc(cost)}</dd>
        </dl>
        <p class="small muted mt-4">Precisa de ajuda? Contacte o suporte da ClipForge IA.</p>
      </section>
    </div>`;
  }

  // ---------------------------------------------------------------------------
  // Polling de tarefas
  // ---------------------------------------------------------------------------
  function stopVideoPolling() {
    if (state.videoTimer) {
      window.clearInterval(state.videoTimer);
      state.videoTimer = null;
    }
  }

  function schedulePolling() {
    stopVideoPolling();
    if (!state.token || state.tab !== 'studio' || !state.videos) return;
    const active = state.videos.some((v) => v.status === 'pending' || v.status === 'processing');
    if (active) state.videoTimer = window.setInterval(refreshVideosSilently, 8000);
  }

  async function refreshVideosSilently() {
    if (!state.token || state.tab !== 'studio') return;
    try {
      const results = await Promise.all([api('/users/me/videos'), api('/users/me/stats'), api('/credits/balance')]);
      state.videos = results[0];
      state.stats = results[1];
      state.balance = results[2];
      updateStudioLive();
      if (!state.videos.some((v) => v.status === 'pending' || v.status === 'processing')) stopVideoPolling();
    } catch (err) {
      stopVideoPolling();
    }
  }

  // ---------------------------------------------------------------------------
  // Eventos
  // ---------------------------------------------------------------------------
  document.addEventListener('change', (event) => {
    if (event.target && event.target.id === 'template-select') {
      state.templateId = event.target.value;
    }
  });

  document.addEventListener('submit', (event) => {
    const form = event.target.closest ? event.target.closest('form[data-form]') : null;
    if (!form) return;
    event.preventDefault();
    const kind = form.dataset.form;
    if (kind === 'login') handleLogin(form);
    else if (kind === 'register') handleRegister(form);
    else if (kind === 'video') handleCreateVideo(form);
    else if (kind === 'batch') handleBatch(form);
  });

  document.addEventListener('click', (event) => {
    const el = event.target.closest ? event.target.closest('[data-action]') : null;
    if (!el) return;
    const action = el.dataset.action;
    if (action === 'switch-tab') { switchTab(el.dataset.tab); return; }
    if (action === 'logout') { logout(false); return; }
    if (action === 'auth-mode') {
      hideError('auth-error');
      state.authMode = el.dataset.mode === 'register' ? 'register' : 'login';
      renderAuth('');
      return;
    }
    if (action === 'set-ratio') {
      const ratio = el.dataset.ratio;
      if (ratio !== '9:16' && ratio !== '16:9' && ratio !== '1:1') return;
      state.ratio = ratio;
      const all = document.querySelectorAll('.ratio');
      for (let i = 0; i < all.length; i += 1) {
        all[i].setAttribute('aria-pressed', all[i].dataset.ratio === ratio ? 'true' : 'false');
      }
      return;
    }
    if (action === 'apply-template') { handleApplyTemplate(el); return; }
    if (action === 'generate-script') { handleGenerateScript(el); return; }
    if (action === 'search-materials') { handleSearchMaterials(el, el.dataset.media); return; }
    if (action === 'toggle-material') { toggleMaterial(Number(el.dataset.index)); return; }
    if (action === 'buy-plan') { handleCheckout(el, { purpose: 'subscription', plan: el.dataset.plan, method: el.dataset.method }); return; }
    if (action === 'buy-credits') { handleCheckout(el, { purpose: 'credits', package: el.dataset.package, method: el.dataset.method }); return; }
    if (action === 'delete-video') { handleDeleteVideo(el); return; }
    if (action === 'verify-payment') { verifyTracking(el); return; }
    if (action === 'dismiss-tracker') { stopTrackerTimer(); state.tracking = null; renderView(); updateTrackerSlot(); return; }
    if (action === 'sync-payment') { handleSyncPayment(el); return; }
    if (action === 'track-payment') { handleTrackPayment(el); return; }
    if (action === 'refresh-payments') { switchTab('payments'); return; }
  });

  // ---------------------------------------------------------------------------
  // Arranque
  // ---------------------------------------------------------------------------
  async function bootstrap() {
    renderAuth('');
    if (window.location.search.indexOf('pagamento=cancelado') !== -1) {
      toast('Pagamento cancelado. Pode tentar novamente quando quiser.', 'info');
    }
    if (!state.token) return;
    try {
      await Promise.all([refreshCore(), refreshCatalog()]);
      state.tab = 'studio';
      await loadTabData('studio');
      renderApp();
      schedulePolling();
    } catch (err) {
      if (state.token) renderAuth(err.message || 'Não foi possível carregar a sessão.');
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', bootstrap);
  } else {
    bootstrap();
  }
})();
"""
