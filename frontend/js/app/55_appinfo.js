// ── О программе: обновления и техническая информация (подвал меню) ──
const AppInfo = {
  _wired: false,

  async open() {
    try {
      const r = await apiGet('/app-info');
      const i = r.info || {};
      const buildLabel = i.build === 'exe' ? 'EXE (onefile)'
        : i.build === 'portable' ? 'portable (Python)'
        : i.build === 'source' ? 'из исходников (Python)'
        : (i.frozen ? 'EXE (onefile)' : 'portable (Python)');
      const rows = [
        `Версия: <b>${escapeHtml(i.version || '?')}</b>`,
        `Сборка: ${buildLabel}`,
        `Папка: <span class="meta">${escapeHtml(i.path || '')}</span>`,
      ];
      if (i.engine_version) {
        const compat = i.engine_lua_compat ? ` · lua_compat ${escapeHtml(i.engine_lua_compat)}` : '';
        rows.push(`Движок: <b>winws2 ${escapeHtml(i.engine_version)}</b>${compat}`);
      }
      if (i.engine_warning) {
        rows.push(`<span style="color:var(--warn, #b26a00)">⚠ ${escapeHtml(i.engine_warning)}</span>`);
      }
      if (i.engine_sha256) {
        rows.push(`SHA256 движка: <span class="meta">${escapeHtml(i.engine_sha256)}</span>`);
      }
      if (i.exe_sha256) {
        rows.push(`SHA256 exe: <span class="meta">${escapeHtml(i.exe_sha256)}</span>`);
      }
      if (i.update_key) {
        rows.push(`Ключ подписи обновлений: <b>${escapeHtml(i.update_key)}</b>`);
      }
      $('appInfoBody').innerHTML = rows.join('<br>');
      $('appInfoStatus').textContent = '';
      Modal.open('appInfoOverlay');
      this._wire();
    } catch (e) {
      showToast('Не удалось получить сведения: ' + (e.message || e), 'error');
    }
  },

  close() { Modal.close('appInfoOverlay'); },

  _wire() {
    if (this._wired) return;
    this._wired = true;
    $('appInfoClose').addEventListener('click', () => this.close());
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && $('appInfoOverlay').classList.contains('open')) this.close();
    });
    $('appInfoOverlay').addEventListener('click', (ev) => {
      if (ev.target.id === 'appInfoOverlay') this.close();
    });
    $('appInfoCheck').addEventListener('click', async () => {
      const st = $('appInfoStatus');
      st.textContent = 'Проверяю…';
      try {
        const r = await apiGet('/update-check?force=1');
        if (r.error) throw new Error(r.error);
        if (r.available) {
          st.innerHTML = `Доступна версия <b>${escapeHtml(r.latest || '')}</b> - смотрите баннер вверху страницы.`;
          $('updateVersion').textContent = r.latest || '';
          $('updateLink').href = r.url || '#';
          $('updateMirrorLink').href = r.mirror_url || '#';
          App._updateTag = r.tag || '';
          $('updateBanner').hidden = false;
        } else {
          st.textContent = `Установлена последняя версия (${r.current || ''})`;
        }
        if (r.runtime_warning) {
          const warn = document.createElement('div');
          warn.className = 'help-note';
          warn.textContent = 'Внимание: ' + r.runtime_warning;
          st.appendChild(warn);
        }
      } catch (e) {
        st.textContent = 'Ошибка проверки: ' + (e.message || e);
      }
    });
  },
};