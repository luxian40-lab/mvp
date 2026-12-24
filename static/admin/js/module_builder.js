/**
 * Module Builder WA — drag, guardar módulo, estado dirty, panel lateral.
 */
(function () {
  var dirty = false;
  var setDirtyState = null;
  var syncCalendarioHidden = null;
  var calendarioGuardado = '';

  var GENERAL_MODULO_FIELDS = {
    modulo_descripcion: 1,
    modulo_modo_entrega: 1,
    modulo_duracion_dias: 1,
    modulo_habilitado_desde: 1,
    modulo_facilitador_checkpoint: 1,
    modulo_publicado_wa: 1,
    modulo_examen_obligatorio: 1,
    modulo_puntaje_minimo_aprobacion: 1,
  };

  function readCalendarioPostValue() {
    var fecha = document.getElementById('eki-mb-habilitado-fecha');
    var hora = document.getElementById('eki-mb-habilitado-hora');
    var hidden = document.getElementById('eki-mb-habilitado');
    if (!fecha || !hidden) return '';
    var f = (fecha.value || '').trim();
    if (!f) {
      hidden.value = '';
      return '';
    }
    if (hora) hora.disabled = false;
    var h = (hora && hora.value ? hora.value : '08:00').trim().slice(0, 5);
    if (!h) h = '08:00';
    var combined = f + 'T' + h;
    hidden.value = combined;
    return combined;
  }

  function ensureCalendarioSynced() {
    if (typeof syncCalendarioHidden === 'function') {
      syncCalendarioHidden();
      return;
    }
    readCalendarioPostValue();
  }

  function calendarioCambioPendiente() {
    return readCalendarioPostValue() !== calendarioGuardado;
  }

  function actualizarDripGuardado(data, options) {
    var shell = document.getElementById('eki-mb-shell');
    var v2 = shell && shell.classList.contains('eki-mb-shell--v2');
    if (v2 && !(options && options.incluirCalendario)) return;
    var el = document.getElementById('eki-mb-drip-saved');
    if (!el || !data) return;
    var fecha = data.habilitado_desde_fecha || '';
    var hora = data.habilitado_desde_hora || '';
    calendarioGuardado = data.habilitado_desde || '';
    el.hidden = false;
    el.textContent = '';
    if (fecha) {
      el.classList.remove('eki-mb__drip-saved--empty');
      el.appendChild(document.createTextNode('Drip guardado: '));
      var f = document.createElement('strong');
      f.textContent = fecha;
      el.appendChild(f);
      el.appendChild(document.createTextNode(' a las '));
      var h = document.createElement('strong');
      h.textContent = hora || '08:00';
      el.appendChild(h);
    } else {
      el.classList.add('eki-mb__drip-saved--empty');
      el.textContent = 'Sin fecha drip programada.';
    }
  }

  function csrfToken() {
    var el = document.getElementById('eki-mb-csrf') || document.querySelector('[name=csrfmiddlewaretoken]');
    if (el && el.value) return el.value;
    var m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : '';
  }

  function appendBuilderFieldsToParams(shell, body, options) {
    options = options || {};
    var includeModuloTitulo = options.includeModuloTitulo !== false;
    var includeSecciones = options.includeSecciones !== false;
    var includeConfigGeneral = options.includeConfigGeneral !== false;
    var includePasos = options.includePasos !== false;
    var pasoId = options.pasoId ? String(options.pasoId) : '';
    ensureCalendarioSynced();
    shell.querySelectorAll('[name^="modulo_"], [name^="seccion_"], [name^="paso_"]').forEach(function (el) {
      if (el.type === 'file' || !el.name) return;
      if (el.name === 'paso_id' || el.name === 'seccion_id') return;
      if (el.name === 'modulo_titulo' && !includeModuloTitulo) return;
      if (GENERAL_MODULO_FIELDS[el.name] && !includeConfigGeneral) return;
      if (el.name.indexOf('seccion_') === 0 && !includeSecciones) return;
      if (el.name.indexOf('paso_') === 0) {
        if (!includePasos) return;
        if (pasoId) {
          var m = el.name.match(/^paso_(\d+)_/);
          if (!m || m[1] !== pasoId) return;
        }
      }
      if (el.type === 'radio' && !el.checked) return;
      if (el.type === 'checkbox') {
        body.set(el.name, el.checked ? el.value || '1' : '0');
      } else {
        body.set(el.name, el.value);
      }
    });
  }

  function appendBuilderFieldsToForm(shell, form, options) {
    if (!form || !shell) return;
    form.querySelectorAll('input[data-eki-mb-draft-clone]').forEach(function (n) {
      n.remove();
    });
    var body = new URLSearchParams();
    appendBuilderFieldsToParams(shell, body, options);
    body.forEach(function (value, name) {
      var hidden = document.createElement('input');
      hidden.type = 'hidden';
      hidden.name = name;
      hidden.value = value;
      hidden.setAttribute('data-eki-mb-draft-clone', '1');
      form.appendChild(hidden);
    });
  }

  function postReorder(shell, action, fields) {
    var body = new URLSearchParams();
    body.set('action', action);
    body.set('ajax', '1');
    body.set('csrfmiddlewaretoken', csrfToken());
    if (document.getElementById('eki-mb-builder-flag')) {
      body.set('builder', '1');
    }
    Object.keys(fields).forEach(function (k) {
      body.set(k, fields[k]);
    });
    return fetch(window.location.pathname + window.location.search, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-CSRFToken': csrfToken(),
        Accept: 'application/json',
        'X-Requested-With': 'XMLHttpRequest',
      },
      credentials: 'same-origin',
      body: body.toString(),
    }).then(parseJsonResponse);
  }

  function markStatus(label, isDirty) {
    if (typeof setDirtyState === 'function') setDirtyState(label, !!isDirty);
  }

  function revertSortable(evt) {
    if (!evt || !evt.from || !evt.item || evt.oldIndex == null) return;
    var parent = evt.from;
    var item = evt.item;
    parent.removeChild(item);
    var ref = parent.children[evt.oldIndex];
    if (ref) parent.insertBefore(item, ref);
    else parent.appendChild(item);
  }

  function applyOrdenFromResponse(data) {
    if (!data || !data.orden) return;
    Object.keys(data.orden).forEach(function (pid) {
      var row = document.querySelector('.eki-mb__row[data-paso="' + pid + '"]');
      if (!row) return;
      var num = row.querySelector('.eki-mb__step-num');
      if (num) num.textContent = String(data.orden[pid]);
    });
  }

  function idsFromList(listEl, attr) {
    return Array.prototype.map
      .call(listEl.querySelectorAll(':scope > [' + attr + ']'), function (n) {
        return n.getAttribute(attr);
      })
      .filter(Boolean);
  }

  function collectPasoFields(shell, body, pasoId) {
    var prefix = pasoId ? 'paso_' + pasoId + '_' : 'paso_';
    shell.querySelectorAll('[name^="' + prefix + '"]').forEach(function (el) {
      if (el.name === 'paso_id' || el.name === 'seccion_id') return;
      if (el.type === 'radio') {
        if (el.checked) body.set(el.name, el.value);
        return;
      }
      if (el.type === 'checkbox') {
        body.set(el.name, el.checked ? el.value || '1' : '0');
      } else if (el.type !== 'file') {
        body.set(el.name, el.value);
      }
    });
  }

  function collectSaveFields(shell, body, options) {
    options = options || {};
    var calendario = readCalendarioPostValue();
    shell.querySelectorAll('[name^="modulo_"], [name^="seccion_"]').forEach(function (el) {
      if (el.name === 'modulo_habilitado_desde') return;
      if (el.name === 'paso_id' || el.name === 'seccion_id') return;
      if (el.type === 'checkbox') {
        body.set(el.name, el.checked ? el.value || '1' : '0');
      } else if (el.type !== 'file' && el.name) {
        body.set(el.name, el.value);
      }
    });
    var v2 = shell.classList.contains('eki-mb-shell--v2');
    if (!v2 || options.incluirCalendario) {
      body.set('modulo_habilitado_desde', calendario);
    }
    collectPasoFields(shell, body, options.pasoId || null);
  }

  function parseJsonResponse(r) {
    return r.text().then(function (text) {
      if (!text) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return {};
      }
      if (text.charAt(0) === '<') {
        throw new Error(
          'Sesión expirada o respuesta HTML. Recargue (Ctrl+F5) e inicie sesión de nuevo.'
        );
      }
      var data;
      try {
        data = JSON.parse(text);
      } catch (e) {
        throw new Error(
          'Respuesta inválida del servidor. Recargue (Ctrl+F5) e intente de nuevo.'
        );
      }
      if (!r.ok) {
        throw new Error((data && data.error) || 'HTTP ' + r.status);
      }
      return data;
    });
  }

  function postSave(shell, options) {
    options = options || {};
    var body = new URLSearchParams();
    body.set('action', options.action || 'save_modulo');
    body.set('ajax', '1');
    body.set('csrfmiddlewaretoken', csrfToken());
    if (document.getElementById('eki-mb-builder-flag')) {
      body.set('builder', '1');
    }
    if (options.pasoId) {
      body.set('paso_id', String(options.pasoId));
      body.set('guardar_solo', '1');
    }
    collectSaveFields(shell, body, options);
    return fetch(window.location.pathname + window.location.search, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-CSRFToken': csrfToken(),
        Accept: 'application/json',
        'X-Requested-With': 'XMLHttpRequest',
      },
      credentials: 'same-origin',
      body: body.toString(),
    }).then(parseJsonResponse);
  }

  function initUploadDraftPreserve(shell) {
    shell
      .querySelectorAll('.eki-mb__add-micro, .eki-mb__upload-replace, .eki-mb__add-sec, .eki-mb__inline-form')
      .forEach(function (form) {
        form.addEventListener('submit', function (ev) {
          if (form.dataset.ekiMbBypass === '1') {
            return;
          }
          if (dirty) {
            ev.preventDefault();
            if (
              !window.confirm(
                'Hay cambios sin guardar. Se guardarán junto con esta acción. ¿Continuar?'
              )
            ) {
              return;
            }
          }
          var draftOpts = {
            includeModuloTitulo: false,
            includeConfigGeneral: !!dirty,
          };
          var pasoField = form.querySelector('input[name="paso_id"]');
          if (pasoField && pasoField.value && form.classList.contains('eki-mb__upload-replace')) {
            draftOpts.pasoId = pasoField.value;
            draftOpts.includeSecciones = false;
          }
          appendBuilderFieldsToForm(shell, form, draftOpts);
          if (draftOpts.includeConfigGeneral) {
            var pg = document.createElement('input');
            pg.type = 'hidden';
            pg.name = 'persist_general';
            pg.value = '1';
            pg.setAttribute('data-eki-mb-draft-clone', '1');
            form.appendChild(pg);
          }
          if (dirty) {
            form.dataset.ekiMbBypass = '1';
            form.submit();
          }
        });
      });
  }

  function initDirty(shell) {
    var stateEls = [
      document.getElementById('eki-mb-save-state'),
      document.getElementById('eki-mb-save-state-top'),
    ].filter(Boolean);
    var saveBtns = shell.querySelectorAll('.eki-mb-save-trigger');
    var pubLink = document.getElementById('eki-mb-publicar');

    function setState(label, isDirty) {
      dirty = !!isDirty;
      shell.dataset.ekiMbDirty = dirty ? '1' : '0';
      stateEls.forEach(function (el) {
        el.textContent = label;
      });
      saveBtns.forEach(function (btn) {
        btn.disabled = !dirty && label.indexOf('Guardado') === 0;
      });
      if (pubLink) {
        if (dirty) pubLink.classList.add('eki-mb-sticky__pub--disabled');
        else pubLink.classList.remove('eki-mb-sticky__pub--disabled');
      }
    }
    setDirtyState = setState;

    shell.querySelectorAll('.eki-mb-track-dirty').forEach(function (el) {
      el.addEventListener('input', function () {
        setState('Sin guardar', true);
      });
      el.addEventListener('change', function () {
        setState('Sin guardar', true);
      });
    });

    shell.querySelectorAll('.eki-mb__activo-check').forEach(function (el) {
      el.addEventListener('change', function () {
        var edit = el.closest('.eki-mb__row-edit');
        var hint = edit ? edit.querySelector('.eki-mb__activo-hint') : null;
        if (!hint) return;
        if (el.checked) {
          var contenido = edit.querySelector('[name$="_contenido"]');
          var hasMedia = edit.querySelector('.eki-mb__media-url');
          var cVal = contenido ? contenido.value.trim() : '';
          hint.hidden = !!(cVal || hasMedia);
        } else {
          hint.hidden = true;
        }
      });
    });

    window.addEventListener('beforeunload', function (e) {
      if (!dirty) return;
      e.preventDefault();
      e.returnValue = '';
    });

    function finishSave(err, data, options) {
      shell.classList.remove('is-saving');
      shell.removeAttribute('aria-busy');
      shell.querySelectorAll('.eki-mb-save-one').forEach(function (btn) {
        btn.disabled = false;
      });
      if (err) setState(err.message || 'No se pudo guardar', true);
      else {
        actualizarDripGuardado(data, options);
        if (shell.classList.contains('eki-mb-shell--v2') && calendarioCambioPendiente()) {
          setState('Sin guardar', true);
        } else if (shell.classList.contains('eki-mb-shell--v2')) {
          setState(textoGuardado(true), false);
        } else {
          setState('Guardado', false);
        }
      }
    }

    function runSave(options) {
      shell.classList.add('is-saving');
      shell.setAttribute('aria-busy', 'true');
      setState('Guardando…', true);
      postSave(shell, options)
        .then(function (data) {
          if (data && data.ok === false) {
            throw new Error(data.error || 'No se pudo guardar');
          }
          finishSave(null, data, options);
        })
        .catch(function (err) {
          finishSave(err);
        });
    }

    saveBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        runSave({
          action: 'save_modulo',
          incluirCalendario: btn.classList.contains('eki-mb-save-calendario'),
        });
      });
    });

    shell.querySelectorAll('.eki-mb-save-one').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var pid = btn.getAttribute('data-paso-id');
        if (!pid) return;
        btn.disabled = true;
        runSave({ action: 'save_modulo', pasoId: pid });
      });
    });

    setState('Sin cambios', false);
  }

  function initProbLinks(shell) {
    shell.querySelectorAll('.eki-mb__prob-link').forEach(function (a) {
      a.addEventListener('click', function (ev) {
        var target = document.querySelector(a.getAttribute('href'));
        if (!target) return;
        ev.preventDefault();
        target.classList.add('eki-mb__row--highlight');
        target.scrollIntoView({ behavior: 'smooth', block: 'center' });
        setTimeout(function () {
          target.classList.remove('eki-mb__row--highlight');
        }, 2200);
      });
    });
  }

  function initDrag(shell) {
    if (typeof Sortable === 'undefined') return;

    var sectionsWrap = shell.querySelector('#eki-mb-sections');
    if (sectionsWrap) {
      Sortable.create(sectionsWrap, {
        animation: 160,
        handle: '.eki-mb__drag-handle--sec',
        draggable: '.eki-mb__sec',
        ghostClass: 'eki-mb__sec--ghost',
        onEnd: function (evt) {
          if (evt.oldIndex === evt.newIndex) return;
          var orden = idsFromList(sectionsWrap, 'data-seccion').join(',');
          var run = function () {
            markStatus('Guardando orden…', true);
            postReorder(shell, 'reorder_secciones', { orden: orden })
              .then(function (data) {
                applyOrdenFromResponse(data);
                markStatus('Orden guardado', false);
              })
              .catch(function () {
                revertSortable(evt);
                markStatus('No se guardó el orden. Volvió al lugar anterior.', true);
              });
          };
          if (!dirty) {
            run();
            return;
          }
          markStatus('Guardando cambios y luego el orden…', true);
          postSave(shell, { action: 'save_modulo' })
            .then(function (data) {
              actualizarDripGuardado(data, { incluirCalendario: false });
              if (shell.classList.contains('eki-mb-shell--v2') && calendarioCambioPendiente()) {
                markStatus('Sin guardar', true);
              } else {
                markStatus('Guardado', false);
              }
              run();
            })
            .catch(function () {
              revertSortable(evt);
              markStatus('No se pudieron guardar los cambios. El bloque volvió a su sitio.', true);
            });
        },
      });
    }

    shell.querySelectorAll('.eki-mb__list[data-seccion]').forEach(function (list) {
      Sortable.create(list, {
        animation: 140,
        handle: '.eki-mb__drag-handle--micro',
        draggable: '.eki-mb__row[data-paso]',
        ghostClass: 'sortable-ghost',
        group: { name: 'mb-sec-' + list.getAttribute('data-seccion'), pull: false, put: false },
        onEnd: function (evt) {
          if (evt.oldIndex === evt.newIndex) return;
          var sid = list.getAttribute('data-seccion');
          var orden = idsFromList(list, 'data-paso').join(',');
          var run = function () {
            markStatus('Guardando orden…', true);
            postReorder(shell, 'reorder_micros', { seccion_id: sid, orden: orden })
              .then(function (data) {
                applyOrdenFromResponse(data);
                markStatus('Orden guardado', false);
              })
              .catch(function () {
                revertSortable(evt);
                markStatus('No se guardó el orden. El paso volvió a su sitio.', true);
              });
          };
          if (!dirty) {
            run();
            return;
          }
          markStatus('Guardando cambios y luego el orden…', true);
          postSave(shell, { action: 'save_modulo' })
            .then(function (data) {
              actualizarDripGuardado(data, { incluirCalendario: false });
              if (shell.classList.contains('eki-mb-shell--v2') && calendarioCambioPendiente()) {
                markStatus('Sin guardar', true);
              } else {
                markStatus('Guardado', false);
              }
              run();
            })
            .catch(function () {
              revertSortable(evt);
              markStatus('No se pudieron guardar los cambios. El paso volvió a su sitio.', true);
            });
        },
      });
    });
  }

  function applyEncodeRows(shell, pasos) {
    (pasos || []).forEach(function (p) {
      var row = shell.querySelector('.eki-mb__row[data-paso="' + p.id + '"]');
      if (!row) return;
      var badge = row.querySelector('.eki-mb__badge--warn, .eki-mb__badge--bad, .eki-mb__badge--ok');
      if (!badge) return;
      if (p.status === 'pending' || p.status === 'running') {
        badge.className = 'eki-mb__badge eki-mb__badge--warn';
        badge.textContent = 'Procesando video…';
        return;
      }
      if (p.status === 'error') {
        badge.className = 'eki-mb__badge eki-mb__badge--bad';
        badge.textContent = 'Video no apto para WhatsApp';
        return;
      }
      if (p.media_wa_apto === true || (p.media_url && !p.status)) {
        badge.className = 'eki-mb__badge eki-mb__badge--ok';
        badge.textContent = 'Listo para WhatsApp';
      }
    });
  }

  function fetchEncodeStatus(shell) {
    var body = new URLSearchParams();
    body.set('action', 'encode_status');
    body.set('ajax', '1');
    body.set('csrfmiddlewaretoken', csrfToken());
    return fetch(window.location.pathname + window.location.search, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-CSRFToken': csrfToken(),
        Accept: 'application/json',
        'X-Requested-With': 'XMLHttpRequest',
      },
      credentials: 'same-origin',
      body: body.toString(),
    })
      .then(parseJsonResponse)
      .then(function (data) {
        applyEncodeRows(shell, data && data.pasos);
        return data;
      });
  }

  function initEncodePoll(shell) {
    shell.querySelectorAll('.eki-mb-refresh-state').forEach(function (btn) {
      btn.addEventListener('click', function () {
        markStatus('Actualizando video…', false);
        fetchEncodeStatus(shell)
          .then(function () {
            markStatus('Estado del video actualizado', false);
          })
          .catch(function () {
            markStatus('No se pudo leer el estado del video', true);
          });
      });
    });
    if (!shell.querySelector('.eki-mb__badge--warn')) return;
    var polls = 0;
    var timer = window.setInterval(function () {
      polls += 1;
      if (polls > 24 || !shell.querySelector('.eki-mb__badge--warn')) {
        window.clearInterval(timer);
        return;
      }
      fetchEncodeStatus(shell).catch(function () {});
    }, 10000);
  }

  function updateWaPreview(editEl) {
    if (!editEl) return;
    var preview = editEl.querySelector('[data-wa-preview]');
    if (!preview) return;
    var contenido = editEl.querySelector('[name$="_contenido"]');
    var bEl = preview.querySelector('.eki-mb-wa-preview__body');
    var note = preview.querySelector('.eki-mb-wa-preview__media');
    var cVal = contenido ? contenido.value.trim() : '';
    var pasoId = editEl.getAttribute('data-paso-edit');
    var row = pasoId ? document.querySelector('.eki-mb__row[data-paso="' + pasoId + '"]') : null;
    var hasMedia = !!(
      editEl.querySelector('.eki-mb__media-url:not([hidden])')
      || (row && row.querySelector('.eki-mb__row-preview--muted'))
    );
    var v2 = !!editEl.closest('.eki-mb-shell--v2');
    var archivo = preview.querySelector('.eki-mb-wa-preview__archivo');
    if (bEl) {
      if (v2 && cVal && hasMedia) bEl.textContent = cVal;
      else {
        bEl.textContent = cVal || (hasMedia
          ? 'Sin texto. En WhatsApp solo llega el archivo.'
          : 'Sin texto para WhatsApp.');
      }
    }
    if (archivo) archivo.hidden = !(v2 && cVal && hasMedia);
    if (note) note.hidden = !hasMedia || (v2 && cVal && hasMedia);
    preview.hidden = false;
  }

  function syncRowPreview(shell, pasoId) {
    var edit = shell.querySelector('[data-paso-edit="' + pasoId + '"]');
    var row = shell.querySelector('[data-paso="' + pasoId + '"]');
    if (!edit || !row) return;
    var preview = row.querySelector('.eki-mb__row-preview');
    if (!preview) return;
    var contenido = edit.querySelector('[name$="_contenido"]');
    var cVal = contenido ? contenido.value.trim() : '';
    if (cVal) {
      preview.textContent = cVal.length > 100 ? cVal.slice(0, 100) + '…' : cVal;
      preview.classList.remove('eki-mb__row-preview--muted');
    }
  }

  function selectPaso(shell, pasoId) {
    var placeholder = document.getElementById('eki-mb-panel-placeholder');
    shell.querySelectorAll('.eki-mb__row--selected').forEach(function (r) {
      r.classList.remove('eki-mb__row--selected');
    });
    shell.querySelectorAll('.eki-mb__row-edit.is-panel-active').forEach(function (el) {
      el.classList.remove('is-panel-active');
    });
    var row = shell.querySelector('[data-paso="' + pasoId + '"]');
    if (!row) return;
    var edit = shell.querySelector('[data-paso-edit="' + pasoId + '"]');
    if (!edit) return;
    row.classList.add('eki-mb__row--selected');
    edit.classList.add('is-panel-active');
    if (placeholder) placeholder.hidden = true;
    updateWaPreview(edit);
    var panel = document.getElementById('eki-mb-panel');
    if (panel && window.matchMedia('(max-width: 960px)').matches) {
      panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    try {
      window.sessionStorage.setItem('eki-mb-selected', String(pasoId));
    } catch (e) {}
    row.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }

  function initStepPanel(shell) {
    var panel = document.getElementById('eki-mb-panel');
    if (!panel) return;

    shell.querySelectorAll('[data-paso-select]').forEach(function (btn) {
      btn.addEventListener('click', function (ev) {
        ev.preventDefault();
        var pid = btn.getAttribute('data-paso-select');
        if (pid) selectPaso(shell, pid);
      });
    });

    shell.querySelectorAll('.eki-mb__row-edit').forEach(function (edit) {
      var pid = edit.getAttribute('data-paso-edit');
      edit.querySelectorAll('.eki-mb-preview-src, [name$="_contenido"], [name$="_titulo"]').forEach(function (inp) {
        inp.addEventListener('input', function () {
          if (edit.classList.contains('is-panel-active')) {
            updateWaPreview(edit);
            if (pid) syncRowPreview(shell, pid);
          }
        });
      });
    });

    var first = shell.querySelector('[data-paso-select]');
    var fromQuery = '';
    var saved = null;
    try {
      fromQuery = new URLSearchParams(window.location.search).get('paso') || '';
      saved = window.sessionStorage.getItem('eki-mb-selected');
    } catch (e) {}
    if (/^\d+$/.test(fromQuery) && shell.querySelector('[data-paso="' + fromQuery + '"]')) {
      selectPaso(shell, fromQuery);
    } else if (saved && shell.querySelector('[data-paso="' + saved + '"]')) {
      selectPaso(shell, saved);
    } else if (first) {
      selectPaso(shell, first.getAttribute('data-paso-select'));
    }
  }

  function initCalendarioGlobal(shell) {
    var fecha = document.getElementById('eki-mb-habilitado-fecha');
    var hora = document.getElementById('eki-mb-habilitado-hora');
    var hidden = document.getElementById('eki-mb-habilitado');
    var clearBtn = document.getElementById('eki-mb-habilitado-clear');
    if (!fecha || !hora || !hidden) return;

    function syncHidden() {
      readCalendarioPostValue();
    }

    function clearCalendario() {
      fecha.value = '';
      hora.value = '08:00';
      hora.disabled = true;
      hidden.value = '';
      if (typeof setDirtyState === 'function') {
        setDirtyState('Sin guardar', true);
      }
      fecha.dispatchEvent(new Event('change', { bubbles: true }));
    }

    if (hidden.value && hidden.value.indexOf('T') > 0) {
      var parts = hidden.value.split('T');
      fecha.value = parts[0] || '';
      hora.value = (parts[1] || '08:00').slice(0, 5);
    } else if (fecha.value) {
      readCalendarioPostValue();
    } else {
      if (!hora.value) hora.value = '08:00';
      hidden.value = '';
    }
    hora.disabled = !fecha.value;

    syncCalendarioHidden = syncHidden;

    fecha.addEventListener('change', function () {
      syncHidden();
      if (typeof setDirtyState === 'function') setDirtyState('Sin guardar', true);
    });
    fecha.addEventListener('input', function () {
      syncHidden();
      if (typeof setDirtyState === 'function') setDirtyState('Sin guardar', true);
    });
    hora.addEventListener('change', function () {
      syncHidden();
      if (typeof setDirtyState === 'function') setDirtyState('Sin guardar', true);
    });
    hora.addEventListener('input', function () {
      syncHidden();
      if (typeof setDirtyState === 'function') setDirtyState('Sin guardar', true);
    });
    if (clearBtn) {
      clearBtn.addEventListener('click', clearCalendario);
    }
    syncHidden();
    calendarioGuardado = hidden.value || '';
  }

  function initDeleteMedia(shell) {
    shell.querySelectorAll('.eki-mb-delete-media').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var pasoId = btn.getAttribute('data-paso-id');
        if (!pasoId) return;
        if (!window.confirm('¿Quitar este archivo del paso? El texto se conserva.')) {
          return;
        }
        var body = new URLSearchParams();
        body.set('action', 'delete_media');
        body.set('ajax', '1');
        body.set('paso_id', pasoId);
        body.set('csrfmiddlewaretoken', csrfToken());
        if (document.getElementById('eki-mb-builder-flag')) {
          body.set('builder', '1');
        }
        fetch(window.location.pathname + window.location.search, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/x-www-form-urlencoded',
            'X-CSRFToken': csrfToken(),
            Accept: 'application/json',
            'X-Requested-With': 'XMLHttpRequest',
          },
          credentials: 'same-origin',
          body: body.toString(),
        })
          .then(parseJsonResponse)
          .then(function (data) {
            if (!data || !data.ok) {
              throw new Error((data && data.error) || 'No se pudo quitar el archivo.');
            }
            var row = document.getElementById('paso-' + data.paso_id);
            if (row) {
              var preview = row.querySelector('.eki-mb__row-preview--muted');
              if (preview) preview.hidden = true;
            }
            var edit = document.querySelector(
              '.eki-mb__row-edit[data-paso-edit="' + data.paso_id + '"]'
            );
            if (edit) {
              edit.querySelectorAll(
                '.eki-mb__thumb, .eki-mb__media-url, .eki-mb-delete-media'
              ).forEach(function (el) {
                el.hidden = true;
              });
              var clear = edit.querySelector('[name$="_clear_media"]');
              if (clear) {
                clear.checked = false;
                var lab = clear.closest('label');
                if (lab) lab.hidden = true;
              }
            }
            markStatus('Archivo quitado. El texto se conserva.', false);
          })
          .catch(function (err) {
            markStatus(err.message || 'No se pudo quitar el archivo.', true);
          });
      });
    });
  }

  var guardadoEn = 0;

  function textoGuardado(recien) {
    if (recien) guardadoEn = Date.now();
    if (!guardadoEn) return 'Sin cambios';
    var min = Math.floor((Date.now() - guardadoEn) / 60000);
    if (min < 1) return 'Guardado hace un momento';
    if (min === 1) return 'Guardado hace 1 minuto';
    return 'Guardado hace ' + min + ' minutos';
  }

  function initPestanas(shell) {
    if (!shell.classList.contains('eki-mb-shell--v2')) return;
    var botones = shell.querySelectorAll('[data-eki-mb-pestana]');
    if (!botones.length) return;
    function aplicar(nombre) {
      shell.setAttribute('data-pestana', nombre);
      botones.forEach(function (b) {
        var on = b.getAttribute('data-eki-mb-pestana') === nombre;
        b.setAttribute('aria-selected', on ? 'true' : 'false');
      });
      var mostrarContenido = nombre === 'contenido' || nombre === 'vista';
      shell.querySelectorAll('[data-eki-mb-panel]').forEach(function (panel) {
        var id = panel.getAttribute('data-eki-mb-panel');
        panel.hidden = id === 'contenido' ? !mostrarContenido : id !== nombre;
      });
    }
    botones.forEach(function (b) {
      b.addEventListener('click', function () {
        aplicar(b.getAttribute('data-eki-mb-pestana'));
      });
    });
    shell.querySelectorAll('.eki-mb-renombrar').forEach(function (b) {
      b.addEventListener('click', function () {
        var campo = document.getElementById(b.getAttribute('data-eki-mb-focus'));
        if (!campo) return;
        campo.focus();
        campo.select();
      });
    });
    aplicar('contenido');
    window.setInterval(function () {
      if (!guardadoEn || shell.dataset.ekiMbDirty === '1') return;
      var el = document.getElementById('eki-mb-save-state-top');
      var bajo = document.getElementById('eki-mb-save-state');
      var texto = textoGuardado(false);
      if (el) el.textContent = texto;
      if (bajo) bajo.textContent = texto;
    }, 30000);
  }

  function datosJson(id) {
    var nodo = document.getElementById(id);
    if (!nodo) return null;
    try {
      return JSON.parse(nodo.textContent);
    } catch (e) {
      return null;
    }
  }

  function pintarRecepcion(shell) {
    var cuerpo = document.getElementById('eki-mb-recepcion-cuerpo');
    var data = datosJson('eki-mb-recepcion-data');
    if (!cuerpo || !data) return;
    var seleccionado = shell.querySelector('.eki-mb__row--selected');
    var secId = null;
    if (seleccionado) {
      var sec = seleccionado.closest('[data-seccion]');
      if (sec) secId = Number(sec.getAttribute('data-seccion'));
    }
    if (!secId && data[0]) secId = data[0].seccion_id;
    var bloque = null;
    data.forEach(function (b) {
      if (b.seccion_id === secId) bloque = b;
    });
    cuerpo.textContent = '';
    if (!bloque) return;
    (bloque.mensajes || []).forEach(function (m) {
      var edit = shell.querySelector('.eki-mb__row-edit[data-paso-edit="' + m.id + '"]');
      var texto = m.texto || '';
      if (edit) {
        var area = edit.querySelector('[name$="_contenido"]');
        if (area) texto = area.value.trim();
      }
      if (texto) {
        var burbuja = document.createElement('p');
        burbuja.className = 'eki-mb-burbuja';
        burbuja.textContent = texto;
        cuerpo.appendChild(burbuja);
      }
      if (m.tiene_archivo) {
        var arch = document.createElement('p');
        arch.className = 'eki-mb-burbuja';
        arch.textContent = 'Archivo';
        cuerpo.appendChild(arch);
      }
      if (m.omite_archivo) {
        var aviso = document.createElement('p');
        aviso.className = 'eki-mb-burbuja eki-mb-burbuja--aviso';
        aviso.textContent = m.motivo || 'Se envía solo el texto.';
        cuerpo.appendChild(aviso);
      }
    });
    var listo = document.createElement('p');
    listo.className = 'eki-mb-burbuja eki-mb-burbuja--boton';
    listo.textContent = 'Continuemos';
    cuerpo.appendChild(listo);
  }

  function initRecepcion(shell) {
    if (!shell.classList.contains('eki-mb-shell--v2')) return;
    pintarRecepcion(shell);
    shell.addEventListener('input', function () { pintarRecepcion(shell); });
    shell.addEventListener('click', function () {
      window.setTimeout(function () { pintarRecepcion(shell); }, 0);
    });
  }

  function initProbar(shell) {
    if (!shell.classList.contains('eki-mb-shell--v2')) return;
    var form = document.getElementById('eki-mb-probar');
    var btn = document.getElementById('eki-mb-probar-btn');
    var caja = document.getElementById('eki-mb-probar-q');
    var out = document.getElementById('eki-mb-probar-out');
    if (!form || !btn || !out) return;
    function pintar(data) {
      out.textContent = '';
      if (!data || !data.ok) {
        out.textContent = (data && data.error) || 'No se pudo consultar.';
        return;
      }
      if (data.veredicto) {
        var v = data.veredicto;
        var p = document.createElement('p');
        p.textContent = v.texto || v.veredicto || '';
        out.appendChild(p);
        if (v.mensaje_listo) {
          var m = document.createElement('p');
          m.textContent = v.mensaje_listo;
          out.appendChild(m);
        }
        return;
      }
      (data.resultados || []).forEach(function (persona) {
        var b = document.createElement('button');
        b.type = 'button';
        b.className = 'eki-mb__btn eki-mb__btn--ghost';
        b.textContent = persona.nombre + (persona.organizacion ? ' · ' + persona.organizacion : '');
        b.addEventListener('click', function () {
          consultar('estudiante=' + encodeURIComponent(persona.id));
        });
        out.appendChild(b);
      });
      if (!(data.resultados || []).length) out.textContent = 'No hay coincidencias.';
    }
    function consultar(qs) {
      fetch(form.getAttribute('data-url') + '?' + qs, {
        headers: { Accept: 'application/json' },
        credentials: 'same-origin',
      })
        .then(parseJsonResponse)
        .then(pintar)
        .catch(function () { out.textContent = 'No se pudo consultar.'; });
    }
    btn.addEventListener('click', function () {
      consultar('q=' + encodeURIComponent(caja ? caja.value : ''));
    });
  }

  function initSubida(shell) {
    if (!shell.classList.contains('eki-mb-shell--v2')) return;
    if (!window.EkiMediaUploader) return;
    var lista = document.createElement('div');
    lista.className = 'eki-mu';
    lista.setAttribute('aria-live', 'polite');
    shell.appendChild(lista);
    var topes = datosJson('eki-mb-topes') || {};
    function tipoDe(nombre) {
      var n = (nombre || '').toLowerCase();
      if (/\.(mp4|m4v|mov|webm|3gp)$/.test(n)) return 'video';
      if (/\.(jpg|jpeg|png|webp|gif)$/.test(n)) return 'imagen';
      if (/\.(mp3|ogg|m4a|aac|amr|opus|wav)$/.test(n)) return 'audio';
      if (/\.pdf$/.test(n)) return 'pdf';
      return '';
    }
    var up = window.EkiMediaUploader.crear({
      objetivo: lista,
      ancla: function (trabajo) {
        var id = trabajo.campos && trabajo.campos.paso_id;
        if (!id) return lista;
        return shell.querySelector('[data-paso-edit="' + id + '"]') || lista;
      },
      url: window.location.pathname + window.location.search,
      colaMax: 2,
      validar: function (archivo) {
        var tipo = tipoDe(archivo.name);
        if (!tipo) return 'Ese tipo de archivo no está permitido. Use video, imagen, audio o PDF.';
        var tope = topes[tipo];
        if (tope && archivo.size > tope) {
          return 'El archivo es demasiado grande. El tope para ' + tipo + ' es ' + Math.round(tope / (1024 * 1024)) + ' MB.';
        }
        return '';
      },
      campos: function (trabajo) {
        var campos = Object.assign({}, trabajo.campos || {});
        campos.ajax = '1';
        return campos;
      },
      despues: function (trabajo, xhr) {
        var data = null;
        try {
          data = JSON.parse((xhr && xhr.responseText) || '');
        } catch (err) {
          data = null;
        }
        if (data && data.ok === false) {
          return { apto: false, motivo: data.error || 'No se pudo subir.' };
        }
        if (data && data.ok && !data.async_encode) {
          if (data.media_wa_apto === false) {
            return { apto: false, motivo: 'No es apto para WhatsApp.' };
          }
          if (data.media_wa_apto === true) {
            return { apto: true, motivo: 'Apto para WhatsApp.' };
          }
          return { apto: null, motivo: 'El archivo está listo.' };
        }
        var pasoId = trabajo.campos && trabajo.campos.paso_id;
        var intentos = 0;
        var maxIntentos = 24;
        var esperaMs = 10000;
        function consultar() {
          var body = new URLSearchParams();
          body.set('action', 'encode_status');
          body.set('ajax', '1');
          body.set('csrfmiddlewaretoken', csrfToken());
          return fetch(window.location.pathname + window.location.search, {
            method: 'POST',
            headers: { 'Content-Type': 'application/x-www-form-urlencoded', Accept: 'application/json' },
            credentials: 'same-origin',
            body: body.toString(),
          }).then(parseJsonResponse).then(function (data) {
            applyEncodeRows(shell, data && data.pasos);
            var fila = ((data && data.pasos) || []).filter(function (p) {
              return String(p.id) === String(pasoId);
            })[0];
            if (!fila) return { apto: null, motivo: '' };
            if (fila.status === 'pending' || fila.status === 'running') {
              intentos += 1;
              if (intentos >= maxIntentos) {
                return {
                  pendiente: true,
                  espera: 'Suele tardar 1 a 3 minutos.',
                  motivo: 'Sigue comprimiendo para WhatsApp. Todavía no está listo. Puede cerrar; use Refrescar estado.',
                };
              }
              return new Promise(function (resolve) {
                window.setTimeout(function () { resolve(consultar()); }, esperaMs);
              });
            }
            if (fila.media_wa_apto === false) {
              return { apto: false, motivo: fila.error || 'No es apto para WhatsApp.' };
            }
            if (fila.media_wa_apto === true) {
              return { apto: true, motivo: 'Apto para WhatsApp.' };
            }
            return { apto: null, motivo: fila.error || '' };
          });
        }
        return consultar();
      },
    });
    shell.querySelectorAll('.eki-mb__upload-replace').forEach(function (form) {
      form.addEventListener('submit', function (e) {
        var input = form.querySelector('[name="media_file"]');
        if (!input || !input.files || !input.files[0]) return;
        e.preventDefault();
        var campos = {};
        new FormData(form).forEach(function (valor, clave) {
          if (clave !== 'media_file') campos[clave] = valor;
        });
        var btn = form.querySelector('[type="submit"]');
        if (btn) btn.disabled = true;
        var id = up.encolar(input.files[0], campos);
        input.value = '';
        var editor = form.closest('[data-paso-edit]');
        var pantalla = editor && editor.querySelector('[data-mu-id="' + id + '"]');
        if (pantalla && pantalla.scrollIntoView) pantalla.scrollIntoView({ block: 'nearest' });
        function soltar(ev) {
          if (!ev.detail || ev.detail.id !== id) return;
          if (btn) btn.disabled = false;
          lista.removeEventListener('upload:done', soltar);
          lista.removeEventListener('upload:error', soltar);
          lista.removeEventListener('upload:cancel', soltar);
        }
        lista.addEventListener('upload:done', soltar);
        lista.addEventListener('upload:error', soltar);
        lista.addEventListener('upload:cancel', soltar);
        lista.addEventListener('upload:preparando', soltar);
      });
    });
  }

  function boot() {
    var shell = document.getElementById('eki-mb-shell') || document.querySelector('.eki-mb-shell');
    if (!shell) return;
    initDrag(shell);
    initDirty(shell);
    initCalendarioGlobal(shell);
    initProbLinks(shell);
    initEncodePoll(shell);
    initStepPanel(shell);
    initUploadDraftPreserve(shell);
    initDeleteMedia(shell);
    initPestanas(shell);
    initRecepcion(shell);
    initProbar(shell);
    initSubida(shell);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
