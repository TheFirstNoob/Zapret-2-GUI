// ══════════════════════════ ПРОВЕРКА СИСТЕМЫ ══════════════════════════

const DiagnosticsPage = {
  _last: '',

  onShow() {
    if (!this._bound) {
      this._bound = true;
      $('diagRunBtn').addEventListener('click', () => this.run());
      $('diagCopyBtn').addEventListener('click', () => this.copyReport());
      $('discordFixScanBtn').addEventListener('click', () => this.discordFixScan());
      $('discordFixEnableHostsBtn').addEventListener('click', () => this.discordFixEnable('hosts'));
      $('discordFixEnableBtn').addEventListener('click', () => this.discordFixEnable('full'));
      $('discordFixRotateBtn').addEventListener('click', () => this.discordFixRotate());
      $('discordFixDisableBtn').addEventListener('click', () => this.discordFixDisable());
      $('ydStartBtn').addEventListener('click', () => this.youtubeDeliveryStart());
      $('ydCancelBtn').addEventListener('click', () => this.youtubeDeliveryCancel());
      $('ynScanBtn').addEventListener('click', () => this.youtubeNodesScan());
      $('yqStartBtn').addEventListener('click', () => this.youtubeQuicStart());
      $('yqCloseBtn').addEventListener('click', () => this.youtubeQuicClose());
      $('yrmBtn').addEventListener('click', () => this.youtubeReportMappingCheck());
      $('ydiagBtn').addEventListener('click', () => this.youtubeDiagnosticsStart());
      $('yqbStartBtn').addEventListener('click', () => this.youtubeQuicBatteryStart());
      $('yqbCancelBtn').addEventListener('click', () => this.youtubeQuicBatteryCancel());
    }
    const preset = MainPage._configLoaded && ($('strategySelect').value || MainPage._savedProfile);
    const presetLabel = $('youtubePreset');
    presetLabel.textContent = preset ? 'Пресет: ' + preset : '';
    presetLabel.hidden = !preset;
    this.discordFixLoad();
    this.youtubeDeliveryLoad();
    this.youtubeQuicLoad();
    this.youtubeQuicBatteryLoad();
    this.youtubeDiagnosticsLoad();
  },

  // ── Тест: узлы кэшей пула ────────────────────────────────
  async youtubeNodesScan() {
    const target = ($('ynTarget').value || '').trim();
    if (!target) { showToast('Вставьте ссылку или имя пула', 'warn'); return; }
    $('ynScanBtn').disabled = true;
    $('ynScanBtn').textContent = 'Проверяю…';
    $('ynStatus').textContent = 'Проверяю узлы пула (до ~10 с)…';
    try {
      const r = await apiPost('/youtube-nodes/scan', { target });
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      const res = r.result || {};
      const rows = (res.nodes || []).map(n =>
        '<tr><td>' + n.index + '</td><td>' + (n.ip || '—') +
        '</td><td>' + (n.tcp ? 'OK' : '—') +
        '</td><td>' + (n.tls ? 'OK' : '—') +
        '</td><td>' + (n.http80 ? 'OK' : '—') + '</td></tr>');
      $('ynTableBody').innerHTML = rows.join('');
      $('ynNote').textContent = 'Пул ' + (res.pool || '?') + ': ' + (res.note || '') +
        ' (живых по TLS: ' + (res.alive || 0) + ' из ' + ((res.nodes || []).length) + ')';
      const lines = res.hosts_suggest || [];
      $('ynHosts').hidden = !lines.length;
      $('ynHosts').textContent = lines.length ? lines.join('\n') : '';
      $('ynResults').hidden = false;
      const dnsFailed = res.dns_failed || 0;
      let status;
      if (res.mode === 'no_dns') {
        status = 'Google DoH не вернул IPv4-адреса (' + dnsFailed + ' из ' +
          ((res.nodes || []).length) + '): это не мёртвый пул — проверьте DNS/VPN/hosts.';
      } else if (res.mode === 'all_alive') {
        status = 'Все узлы пула отвечают по TLS — hosts не нужен.';
      } else if (lines.length) {
        status = 'Часть узлов жива. Строки hosts — кандидаты: применить вручную и проверить в браузере.';
      } else if (res.mode === 'tls_blocked') {
        status = 'TCP есть, TLS не проходит на всех узлах: hosts не поможет — нужен QUIC или другой маршрут.';
      } else {
        status = 'Весь пул недоступен по TCP: hosts не поможет — нужен другой маршрут.';
      }
      $('ynStatus').textContent = status;
    } catch (e) {
      $('ynStatus').textContent = 'Ошибка: ' + String(e.message || e);
    } finally {
      $('ynScanBtn').disabled = false;
      $('ynScanBtn').textContent = 'Проверить узлы';
    }
  },

  // ── Тест: Edge + принудительный QUIC ─────────────────────
  _yqTimer: null,

  async youtubeQuicLoad() {
    try {
      const r = await apiGet('/youtube-quic/status');
      const active = r.state === 'starting' || r.state === 'running';
      $('yqStartBtn').disabled = active;
      if (r.state === 'done') {
        const res = r.result || {};
        const h3 = res.h3_share;
        const mc = res.media_check || {};
        const bytes = mc.media_bytes || 0;
        let detail = '';
        if (h3 != null) {
          detail += ' · QUIC: ' + Math.round(h3 * 100) + '%';
          if (!h3) detail += ' (не подтверждён — проверьте Protocol в F12)';
        }
        if (bytes) detail += ' · медиа ' + (bytes / 1048576).toFixed(1) + ' МБ';
        $('yqStatus').textContent = 'Окно открыто: ' +
          (res.url ? res.url : '') + ' · порт ' + (res.port ? res.port : '?') + detail;
      } else if (r.state === 'error') {
        $('yqStatus').textContent = 'Ошибка: ' + (r.error || 'неизвестно');
      } else if (active) {
        $('yqStatus').textContent = 'Идёт: ' + (r.phase || '…');
      }
      if (active && !this._yqTimer) {
        this._yqTimer = setInterval(() => this.youtubeQuicLoad(), 1500);
      }
      if (!active && this._yqTimer) {
        clearInterval(this._yqTimer);
        this._yqTimer = null;
      }
    } catch (e) {
      $('yqStatus').textContent = 'Не удалось прочитать состояние: ' + String(e.message || e);
    }
  },

  async youtubeQuicStart() {
    const url = ($('yqUrl').value || '').trim();
    if (!url) { showToast('Укажите ссылку на ролик', 'warn'); return; }
    $('yqStartBtn').disabled = true;
    $('yqStatus').textContent = 'Запускаю…';
    try {
      const r = await apiPost('/youtube-quic/start', { url });
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast('Открываю окно с принудительным QUIC', 'ok');
    } catch (e) {
      showToast('Не удалось запустить: ' + String(e.message || e), 'error');
      $('yqStartBtn').disabled = false;
    }
    this.youtubeQuicLoad();
  },

  async youtubeQuicClose() {
    try {
      const r = await apiPost('/youtube-quic/close', {});
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast(r.message || 'Окно закрыто', 'ok');
    } catch (e) {
      showToast('Не удалось закрыть: ' + String(e.message || e), 'error');
    }
    this.youtubeQuicLoad();
  },

  // ── Быстрый чек: куда Google направляет IP ──────────────
  async youtubeReportMappingCheck() {
    const btn = $('yrmBtn');
    btn.disabled = true;
    $('yrmStatus').textContent = 'Проверяю…';
    try {
      const r = await apiGet('/youtube-report-mapping');
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      const where = r.kind === 'local'
        ? 'локальный GGC оператора'
        : 'тип не определён — проверьте, не включён ли VPN/WARP/Amnezia, и повторите без него';
      $('yrmStatus').textContent = 'Google назначил кластер ' + (r.cluster || '—') +
        ' (' + (r.prefix || '—') + '): ' + where;
    } catch (e) {
      $('yrmStatus').textContent = 'Ошибка: ' + String(e.message || e);
    } finally {
      btn.disabled = false;
    }
  },

  // ── Отчёт одной кнопкой (сбор логов для отправки) ───────
  _ydiagTimer: null,

  async youtubeDiagnosticsLoad() {
    try {
      const r = await apiGet('/youtube-diagnostics/status');
      const active = r.state === 'running';
      $('ydiagBtn').disabled = active;
      if (active) {
        $('ydiagStatus').textContent = 'Собираю: ' + (r.phase || '…');
      } else if (r.state === 'done') {
        const res = r.result || {};
        const h3 = res.h3_share;
        $('ydiagStatus').textContent = 'Готово' +
          (h3 != null ? ', h3: ' + Math.round(h3 * 100) + '%' : '') +
          ' · файл: ' + (r.log || '—');
        $('ydiagPath').hidden = !r.log;
        $('ydiagPath').textContent = r.log ? 'Отправьте этот файл: ' + r.log : '';
      } else if (r.state === 'error') {
        $('ydiagStatus').textContent = 'Ошибка: ' + (r.error || 'неизвестно');
      } else {
        $('ydiagStatus').textContent = 'Не запускалось.';
      }
      if (active && !this._ydiagTimer) {
        this._ydiagTimer = setInterval(() => this.youtubeDiagnosticsLoad(), 1500);
      }
      if (!active && this._ydiagTimer) {
        clearInterval(this._ydiagTimer);
        this._ydiagTimer = null;
      }
    } catch (e) {
      $('ydiagStatus').textContent = 'Не удалось прочитать состояние: ' + String(e.message || e);
    }
  },

  async youtubeDiagnosticsStart() {
    $('ydiagBtn').disabled = true;
    $('ydiagStatus').textContent = 'Запускаю сбор…';
    $('ydiagPath').hidden = true;
    try {
      const r = await apiPost('/youtube-diagnostics/collect', {});
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast('Собираю отчёт (до ~30 с)', 'ok');
    } catch (e) {
      showToast('Не удалось запустить: ' + String(e.message || e), 'error');
      $('ydiagBtn').disabled = false;
    }
    this.youtubeDiagnosticsLoad();
  },

  // ── Тест: QUIC-батарея (native vs обход, сбор логов) ─────
  _yqbTimer: null,

  async youtubeQuicBatteryLoad() {
    try {
      const r = await apiGet('/youtube-quic-battery/status');
      const active = r.state === 'starting' || r.state === 'running';
      $('yqbStartBtn').disabled = active;
      if (active) {
        $('yqbStatus').textContent = 'Идёт: ' + (r.phase || '…');
      } else if (r.state === 'done' || r.state === 'cancelled') {
        const res = r.result || {};
        $('yqbStatus').textContent = r.state === 'cancelled'
          ? 'Проверка отменена. Лог: ' + (r.log || '—')
          : 'Готово. Лог: ' + (r.log || '—');
        const nativeMeasured = res.native_total > 0;
        $('yqbNative').textContent = nativeMeasured
          ? (res.native_ok != null ? res.native_ok : '—') : 'не измерен';
        $('yqbNativeTotal').textContent = nativeMeasured ? res.native_total : '—';
        $('yqbBypass').textContent = res.bypass_ok != null ? res.bypass_ok : '—';
        $('yqbBypassTotal').textContent = res.bypass_total != null ? res.bypass_total : '—';
        $('yqbVerdict').textContent = (res.verdict && res.verdict.text) || '';
        $('yqbLogPath').hidden = !r.log;
        $('yqbLogPath').textContent = r.log ? 'Лог: ' + r.log : '';
        $('yqbResults').hidden = false;
      } else if (r.state === 'error') {
        $('yqbStatus').textContent = 'Ошибка: ' + (r.error || 'неизвестно');
      } else {
        $('yqbStatus').textContent = 'Не запускалась.';
      }
      if (active && !this._yqbTimer) {
        this._yqbTimer = setInterval(() => this.youtubeQuicBatteryLoad(), 1500);
      }
      if (!active && this._yqbTimer) {
        clearInterval(this._yqbTimer);
        this._yqbTimer = null;
      }
    } catch (e) {
      $('yqbStatus').textContent = 'Не удалось прочитать состояние: ' + String(e.message || e);
    }
  },

  async youtubeQuicBatteryStart() {
    const url = ($('yqbUrl').value || '').trim();
    $('yqbStartBtn').disabled = true;
    $('yqbStatus').textContent = 'Запускаю…';
    $('yqbResults').hidden = true;
    try {
      const r = await apiPost('/youtube-quic-battery/start', { url });
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast('Проверка QUIC запущена: служба будет кратко остановлена', 'ok');
    } catch (e) {
      showToast('Не удалось запустить: ' + String(e.message || e), 'error');
      $('yqbStartBtn').disabled = false;
    }
    this.youtubeQuicBatteryLoad();
  },

  async youtubeQuicBatteryCancel() {
    try {
      const r = await apiPost('/youtube-quic-battery/cancel', {});
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast('Отмена проверки', 'warn');
    } catch (e) {
      showToast('Не удалось отменить: ' + String(e.message || e), 'error');
    }
    this.youtubeQuicBatteryLoad();
  },

  async run() {
    if (App.testActive) {
      showToast('Идёт другая проверка - дождитесь завершения', 'warn');
      return;
    }
    App.setTestActive(true);
    const btn = $('diagRunBtn');
    btn.disabled = true;
    btn.textContent = 'Проверяю…';
    $('diagCopyBtn').hidden = true;
    $('diagIdle').hidden = true;
    $('diagResults').hidden = true;
    $('diagLoading').hidden = false;
    const t0 = Date.now();
    const timer = setInterval(() => {
      const el = $('diagTimer');
      if (el) el.textContent = Math.round((Date.now() - t0) / 1000);
    }, 1000);
    try {
      const started = await apiPost('/diagnose/action', {});
      if (started.status !== 'ok') throw new Error(started.message || 'ошибка');
      let report = null;
      let pollFails = 0;
      // Страховка от вечного цикла: диагностика на бэкенде не живёт дольше
      // трёх минут - если статус не пришёл, считаем backend зависшим.
      const deadline = Date.now() + 3 * 60 * 1000;
      while (report === null) {
        await new Promise(res => setTimeout(res, 300));
        if (Date.now() > deadline) throw new Error('backend не отвечает');
        let st;
        try {
          st = await apiGet('/diagnose/status');
          pollFails = 0;
        } catch (e) {
          // Единичный сбой HTTP не означает, что диагностика остановилась:
          // сервер продолжает проверку, поэтому коротко терпим и опрашиваем.
          pollFails += 1;
          if (pollFails < 5) continue;
          throw e;
        }
        if (st.error) throw new Error(st.error);
        const cur = $('diagCurrent');
        if (cur && st.progress) cur.textContent = st.progress;
        if (st.running) Activity.set('diagnostics', st.progress || 'Проверка системы');
        if (!st.running) report = st.report;
      }
      if (!report) throw new Error('нет результата');
      Activity.done('Проверка системы завершена');
      localStorage.setItem('z2_diag_done', String(Date.now()));
      const note = $('diagDoneNote');
      if (note) note.hidden = false;
      this.render(report);
    } catch (e) {
      Activity.fail('Проверка системы: ' + String(e.message || e));
      $('diagLoading').hidden = true;
      $('diagResults').hidden = false;
      $('diagSummary').innerHTML = '';
      $('diagList').innerHTML = '<div class="diag-err">Ошибка диагностики: ' + escapeHtml(String(e.message || e)) + '</div>';
      $('diagRecommend').hidden = true;
    }
    clearInterval(timer);
    App.setTestActive(false);
    btn.disabled = false;
    btn.textContent = this._last ? 'Повторить' : 'Проверить';
  },

  render(report) {
    const s = report.summary || {};
    $('diagLoading').hidden = true;
    $('diagResults').hidden = false;

    const badges = [];
    if (s.ok) badges.push(`<span class="badge badge-ok">✓ ${s.ok} пройдено</span>`);
    if (s.warn) badges.push(`<span class="badge badge-warn">! ${s.warn} внимание</span>`);
    if (s.fail) badges.push(`<span class="badge badge-err">✕ ${s.fail} ошибок</span>`);
    if (s.skip) badges.push(`<span class="badge badge-mute">- ${s.skip} пропущено</span>`);
    if (report.elapsed_sec != null) badges.push(`<span class="badge badge-mute">⏱ ${report.elapsed_sec} с</span>`);
    $('diagSummary').innerHTML = badges.join('');

    const ICONS = {
      ok: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
      warn: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
      fail: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',
      skip: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"/></svg>',
    };

    const rows = (report.checks || []).map(c => `
      <div class="diag-row chk-${c.status}">
        <div class="diag-icon">${ICONS[c.status] || ICONS.skip}</div>
        <div class="diag-param">${escapeHtml(c.name)}</div>
        <div class="diag-value"${c.tech ? ` data-popover-title="Технические детали" data-popover="${escapeHtml(c.tech)}"` : ''}>${escapeHtml(c.detail || '')}</div>
      </div>`).join('');
    $('diagList').innerHTML = rows || '<div class="empty-note">Нет результатов</div>';

    $('diagRecommend').hidden = !((s.fail || 0) > 0);

    this._last = report.report_text || '';
    $('diagCopyBtn').hidden = !this._last;
  },

  async copyReport() {
    if (!this._last) return;
    try {
      await navigator.clipboard.writeText(this._last);
      showToast('Отчёт скопирован', 'ok');
    } catch (e) {
      const ta = document.createElement('textarea');
      ta.value = this._last;
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); showToast('Отчёт скопирован', 'ok'); }
      catch (e2) { showToast('Не удалось скопировать', 'warn'); }
      document.body.removeChild(ta);
    }
  },
  // ── Проверка доставки YouTube ───────────────────────────
  _ydTimer: null,

  _ydBusy(on) {
    const start = $('ydStartBtn');
    const cancel = $('ydCancelBtn');
    if (start) start.disabled = !!on;
    if (start) start.textContent = on ? 'Проверяю…' : 'Сравнить воспроизведение';
    if (cancel) cancel.hidden = !on;
    App.setTestActive(!!on);
  },

  _ydRender(job) {
    const status = $('ydStatus');
    if (!job || job.state === 'idle') {
      status.textContent = 'Проверка не запускалась.';
      return;
    }
    if (job.state === 'starting' || job.state === 'running') {
      status.textContent = 'Идёт проверка: ' + (job.phase || '…');
      return;
    }
    if (job.state === 'error') {
      status.textContent = 'Ошибка: ' + (job.error || 'неизвестно');
      return;
    }
    if (job.state === 'cancelled') {
      status.textContent = 'Проверка отменена.';
      return;
    }
    const ref = job.reference || null;
    const prob = job.problem || null;
    const cmp = job.comparison || null;
    const rows = [];
    for (const [label, run] of [['Рабочий', ref], ['Проблемный', prob]]) {
      if (!run) continue;
      const m = run.metrics || {};
      rows.push('<tr><td>' + label + '</td><td>' + (m.startup_ms == null ? '—' : Math.round(m.startup_ms) + ' мс') +
        '</td><td>' + Math.round((m.advancement || 0) * 100) + '%</td><td>' + (m.stalls || 0) +
        '</td><td>' + (m.buffer_ahead_min_s == null ? '—' : m.buffer_ahead_min_s + ' с') +
        '</td><td>' + (m.resolution_max || '—') + '</td><td>' + ((run.verdict || {}).label || '—') + '</td></tr>');
    }
    $('ydTableBody').innerHTML = rows.join('');
    const cmpEl = $('ydCompare');
    cmpEl.className = 'yd-compare yd-' + ((cmp || {}).code || 'incomplete');
    cmpEl.textContent = (cmp || {}).label ? (cmp.label + ': ' + (cmp.text || '')) : '';
    $('ydResults').hidden = false;
    status.textContent = 'Готово. Трафик: ' +
      Math.round(((ref && ref.metrics ? ref.metrics.traffic_mb : 0) + (prob && prob.metrics ? prob.metrics.traffic_mb : 0)) * 10) / 10 + ' МБ.';
  },

  async youtubeDeliveryLoad() {
    try {
      const r = await apiGet('/youtube-delivery/status');
      const active = r.state === 'starting' || r.state === 'running';
      this._ydBusy(active);
      this._ydRender(r);
      if (active && !this._ydTimer) {
        this._ydTimer = setInterval(() => this.youtubeDeliveryLoad(), 1500);
      }
      if (!active && this._ydTimer) {
        clearInterval(this._ydTimer);
        this._ydTimer = null;
      }
    } catch (e) {
      $('ydStatus').textContent = 'Не удалось прочитать состояние: ' + String(e.message || e);
    }
  },

  async youtubeDeliveryStart() {
    if (App.testActive) {
      showToast('Идёт другая проверка - дождитесь завершения', 'warn');
      return;
    }
    const reference = ($('ydReferenceUrl').value || '').trim();
    const problem = ($('ydProblemUrl').value || '').trim();
    if (!reference || !problem) {
      showToast('Укажите обе ссылки', 'warn');
      return;
    }
    $('ydResults').hidden = true;
    this._ydBusy(true);
    try {
      const r = await apiPost('/youtube-delivery/start', {
        reference_url: reference, problem_url: problem,
      });
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast('Проверка запущена', 'ok');
    } catch (e) {
      showToast('Не удалось запустить: ' + String(e.message || e), 'error');
      this._ydBusy(false);
    }
    this.youtubeDeliveryLoad();
  },

  async youtubeDeliveryCancel() {
    try {
      await apiPost('/youtube-delivery/cancel', {});
      showToast('Отмена запрошена', 'warn');
    } catch (e) {
      showToast('Не удалось отменить: ' + String(e.message || e), 'error');
    }
    this.youtubeDeliveryLoad();
  },

  async discordFixLoad() {
    try {
      const r = await apiGet('/discord-fix/status');
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      const active = !!r.enabled;
      $('discordFixEnableBtn').hidden = active;
      $('discordFixEnableHostsBtn').hidden = active;
      $('discordFixDisableBtn').hidden = !active;
      $('discordFixRotateBtn').hidden = !active;
      const dnsState = r.mode === 'hosts'
        ? 'hosts-only (без задачи/DNS)'
        : (r.mode === 'task'
          ? 'автозапуск: ' + (r.task_state || '?')
          : (r.dns_running ? 'DNS работает (GUI)' : 'DNS не запущен'));
      const mapped = Object.keys(r.mapped_hosts || {}).length;
      const skipped = (r.skipped_hosts || []).length;
      $('discordFixStatus').textContent = active
        ? 'Включён: ' + dnsState + ' · IP ' + (r.selected_ip || '?') + ' · hosts ' + (r.hosts_block ? 'OK' : 'нет') + (r.mode === 'hosts' ? ' · исправлено доменов: ' + mapped + (skipped ? ' · не удалось: ' + skipped : '') : '')
        : 'Выключен. «Лёгкий» правит только hosts для статических доменов; полный добавляет локальный DNS/задачу для динамических хостов (голос/стрим).';
    } catch (e) {
      $('discordFixStatus').textContent = 'Не удалось прочитать состояние: ' + String(e.message || e);
    }
  },

  _discordFixBusy(on) {
    for (const id of ['discordFixScanBtn', 'discordFixEnableBtn', 'discordFixEnableHostsBtn', 'discordFixRotateBtn', 'discordFixDisableBtn']) {
      const el = $(id);
      if (el) el.disabled = !!on;
    }
  },

  async discordFixScan() {
    this._discordFixBusy(true);
    try {
      const r = await apiGet('/discord-fix/scan');
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      const box = $('discordFixScanResult');
      const lines = (r.entries || []).slice(0, 12).map(e => e.host + ' -> ' + e.ip);
      box.hidden = false;
      box.textContent = 'Найдено записей Discord/CF в hosts: ' + (r.count || 0) + (lines.length ? '\n' + lines.join('\n') : '') + ((r.count || 0) > lines.length ? '\n…' : '');
      showToast('hosts: найдено ' + (r.count || 0) + ' записей', 'ok');
    } catch (e) {
      showToast('Проверка hosts: ' + String(e.message || e), 'error');
    } finally {
      this._discordFixBusy(false);
      this.discordFixLoad();
    }
  },

  async discordFixEnable(mode = 'full') {
    const light = mode === 'hosts';
    const ok = await Confirm.ask({
      title: light ? 'Включить лёгкий hosts-обход?' : 'Включить полный обход Discord/Cloudflare?',
      text: light
        ? 'Программа проверит статические домены и пропишет в hosts только те, где текущий адрес не работает. Задача автозапуска и локальный DNS не создаются. Динамические c-*.discord.media (голос/стрим) этот режим не покрывает.'
        : 'Будут изменены system hosts, добавлены NRPT-правила и создана задача автозапуска при старте Windows для локального DNS на 127.0.0.1:53. GUI можно закрыть. Это временный обход, не VPN. При блокировке пула IP понадобится WARP/другой маршрут.',
      ok: 'Включить',
    });
    if (!ok) return;
    this._discordFixBusy(true);
    try {
      const r = await apiPost('/discord-fix/enable', { mode: light ? 'hosts' : 'full' });
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast(r.message || 'Обход включён', 'ok');
    } catch (e) {
      showToast('Не удалось включить: ' + String(e.message || e), 'error');
    } finally {
      this._discordFixBusy(false);
      this.discordFixLoad();
    }
  },

  async discordFixRotate() {
    const ok = await Confirm.ask({
      title: 'Сменить рабочий IP?',
      text: 'Будет выбран другой случайный рабочий IP из пула. Discord переподключится к новому адресу.',
      ok: 'Сменить',
    });
    if (!ok) return;
    this._discordFixBusy(true);
    try {
      const r = await apiPost('/discord-fix/rotate', {});
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast(r.message || 'IP сменён', 'ok');
    } catch (e) {
      showToast('Не удалось сменить IP: ' + String(e.message || e), 'error');
    } finally {
      this._discordFixBusy(false);
      this.discordFixLoad();
    }
  },

  async discordFixDisable() {
    this._discordFixBusy(true);
    try {
      const r = await apiPost('/discord-fix/disable', {});
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast(r.message || 'Обход выключен', 'ok');
    } catch (e) {
      showToast('Не удалось выключить: ' + String(e.message || e), 'error');
    } finally {
      this._discordFixBusy(false);
      this.discordFixLoad();
    }
  },
};
const DNS_PROVIDER_PRESETS = {
  google: { primary: '8.8.8.8', secondary: '8.8.4.4' },
  cloudflare: { primary: '1.1.1.1', secondary: '1.0.0.1' },
  quad9: { primary: '9.9.9.9', secondary: '149.112.112.112' },
  comss: { primary: '212.109.221.20', secondary: '212.109.195.93' },
};

const DnsPanel = {
  _bound: false,
  _busy: false,
  _canReset: false,

  onShow() {
    if (!this._bound) {
      this._bound = true;
      $('dnsApplyBtn').addEventListener('click', () => this.apply());
      $('dnsResetBtn').addEventListener('click', () => this.reset());
      $('dnsMainProvider').addEventListener('change', e => this._fillProvider('main', e.target.value));
      $('dnsReserveProvider').addEventListener('change', e => this._fillProvider('reserve', e.target.value));
      for (const id of ['dnsMainPrimary', 'dnsMainSecondary', 'dnsReservePrimary', 'dnsReserveSecondary']) {
        $(id).addEventListener('input', () => this._syncProviderSelects());
      }
    }
    this.load();
  },

  async load() {
    try {
      const r = await apiGet('/dns/status');
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      this._render(r);
    } catch (e) {
      $('dnsCurrent').textContent = 'Не удалось прочитать DNS: ' + String(e.message || e);
      $('dnsActive').textContent = '';
      const resetBtn = $('dnsResetBtn');
      if (resetBtn) resetBtn.disabled = true;
    }
  },

  _render(r) {
    const st = r.state || {};
    const cur = (st.servers || []).join(', ');
    if (st.ok) {
      const adapter = st.adapter ? st.adapter + ': ' : '';
      $('dnsCurrent').textContent = adapter + (cur || 'авто / DHCP') +
        (st.dhcp ? ' (DHCP)' : ' (вручную)');
    } else {
      $('dnsCurrent').textContent = 'DNS не прочитан: ' + (st.error || 'нет активного адаптера');
    }
    const active = r.active || 'unknown';
    const labels = { main: 'текущий: Основной', reserve: 'текущий: Резервный',
                     custom: 'текущий DNS не совпадает с профилями', system: 'текущий: системный',
                     unknown: '' };
    $('dnsActive').textContent = labels[active] || '';
    const profiles = r.profiles || {};
    this._setProfile('main', profiles.main);
    this._setProfile('reserve', profiles.reserve);
    if (active === 'main' || active === 'reserve') $('dnsProfile').value = active;
    const resetBtn = $('dnsResetBtn');
    this._canReset = !!r.can_reset;
    if (resetBtn) {
      resetBtn.disabled = !this._canReset;
      resetBtn.title = this._canReset
        ? 'Вернуть DNS, сохранённый перед первым применением профиля'
        : 'Нет сохранённого исходного DNS: сначала примените профиль';
    }
    this._syncProviderSelects();
  },

  _setProfile(key, p) {
    if (!p) return;
    const cap = key === 'main' ? 'Main' : 'Reserve';
    $('dns' + cap + 'Primary').value = p.primary || '';
    $('dns' + cap + 'Secondary').value = p.secondary || '';
  },

  _fillProvider(key, provider) {
    const p = DNS_PROVIDER_PRESETS[provider];
    if (!p) return;
    const cap = key === 'main' ? 'Main' : 'Reserve';
    $('dns' + cap + 'Primary').value = p.primary;
    $('dns' + cap + 'Secondary').value = p.secondary;
  },

  _syncProviderSelects() {
    for (const [key, cap] of [['main', 'Main'], ['reserve', 'Reserve']]) {
      const p = $('dns' + cap + 'Primary').value.trim().toLowerCase();
      const s = $('dns' + cap + 'Secondary').value.trim().toLowerCase();
      let match = 'custom';
      for (const [name, preset] of Object.entries(DNS_PROVIDER_PRESETS)) {
        if (p === preset.primary && s === preset.secondary) match = name;
      }
      $('dns' + cap + 'Provider').value = match;
    }
  },

  _profiles() {
    return {
      main: { primary: $('dnsMainPrimary').value.trim(), secondary: $('dnsMainSecondary').value.trim() },
      reserve: { primary: $('dnsReservePrimary').value.trim(), secondary: $('dnsReserveSecondary').value.trim() },
    };
  },

  async apply() {
    if (this._busy) return;
    this._busy = true;
    const btn = $('dnsApplyBtn');
    btn.disabled = true;
    btn.textContent = 'Применяю…';
    try {
      const r = await apiPost('/dns/apply', {
        profile: $('dnsProfile').value,
        profiles: this._profiles(),
      });
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast('DNS применён', 'ok');
      this._render(r);
    } catch (e) {
      showToast('DNS не изменён: ' + String(e.message || e), 'error');
    } finally {
      this._busy = false;
      btn.disabled = false;
      btn.textContent = 'Применить';
    }
  },

  async reset() {
    if (this._busy) return;
    this._busy = true;
    const btn = $('dnsResetBtn');
    btn.disabled = true;
    btn.textContent = 'Возвращаю…';
    try {
      const r = await apiPost('/dns/reset', {});
      if (r.status !== 'ok') throw new Error(r.message || 'ошибка');
      showToast('DNS возвращён к исходному', 'ok');
      this._render(r);
    } catch (e) {
      showToast('Не удалось вернуть DNS: ' + String(e.message || e), 'error');
    } finally {
      this._busy = false;
      btn.disabled = !this._canReset;
      btn.textContent = 'Вернуть системный DNS';
    }
  },
};
