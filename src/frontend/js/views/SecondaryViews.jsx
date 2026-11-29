// ==============================================================================
// Módulos Secundarios:
// 2. Medidas Correctivas y Reportes
// 3. Análisis Documental y Esquemas
// 4. Normativa, Documentos y Plantillas
// 5. Organización, Activos y Configuración
// ==============================================================================

const TEMPLATE_DISPLAY_TITLES = {
  expediente_incidente: 'Ficha de reporte de incidente o brecha',
  d34_medida_correctiva: 'Formato de medida correctiva',
  d35_minutas_direccion: 'Acta de revisión por la dirección',
  procedimiento_mc: 'Procedimiento de medidas correctivas',
  informe_auditoria_nc: 'Informe de auditoría interna y no conformidades',
};

window.MedidasCorrectivasView = function MedidasCorrectivasView({
  onOpenIncident,
  incidents,
  users,
  controls,
  onRefreshAll,
  showToast,
}) {
  const { useState, useEffect, useRef } = React;
  const { MC_STATUS_MAP, apiFetch } = window.PIMS_API;
  const [items, setItems] = useState([]);
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [d35Modal, setD35Modal] = useState({ open: false, markdown: '' });
  const [mcModal, setMcModal] = useState({ open: false, saving: false, data: null });
  const importD34Ref = useRef(null);

  const loadMc = async () => {
    const qs = statusFilter !== 'ALL' ? `?status=${encodeURIComponent(statusFilter)}` : '';
    const res = await fetch(`/api/corrective-actions${qs}`, { cache: 'no-store' });
    if (res.ok) {
      const data = await res.json();
      setItems(data.corrective_actions || []);
    }
  };

  useEffect(() => {
    loadMc();
  }, [statusFilter]);

  const handleOpenD35 = async () => {
    const res = await fetch('/api/reports/management-review-d35');
    if (res.ok) {
      const data = await res.json();
      setD35Modal({ open: true, markdown: data.markdown || '' });
    } else {
      showToast('No se pudo generar el acta de revisión.', 'error');
    }
  };

  const openNewMcModal = () => {
    setMcModal({
      open: true,
      saving: false,
      data: {
        id: null,
        incident_id: '',
        source_type: 'AUDITORIA_INTERNA',
        iso27701_control_id: 'A.3.12',
        status: 'ABIERTA',
        due_date: '',
        action_required: true,
        nonconformity_desc: '',
        root_cause: '',
        action_to_implement: '',
        responsible_name: '',
        approved_by_name: '',
      },
    });
  };

  const handleImportD34 = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch('/api/corrective-actions/import-docx', { method: 'POST', body: fd });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.draft) {
        setMcModal({
          open: true,
          saving: false,
          sourceMeta: {
            filename: file.name,
            matchedCode: data.matched_incident ? data.matched_incident.incident_code : null,
          },
          data: {
            ...data.draft,
            id: null,
            incident_id: data.matched_incident ? String(data.matched_incident.id) : '',
          },
        });
        showToast(
          'Formato Word interpretado',
          'success',
          data.matched_incident
            ? `Se vinculó con ${data.matched_incident.incident_code}. Revisa y guarda la medida.`
            : 'Se preparó como medida independiente. Revisa y guarda.'
        );
      } else {
        showToast(data.detail || 'No se pudo interpretar el archivo Word.', 'error');
      }
    } catch {
      showToast('Error de red al importar el formato.', 'error');
    } finally {
      e.target.value = '';
    }
  };

  const handleSaveMcModal = async (e) => {
    e.preventDefault();
    if (!mcModal.data) return;
    setMcModal((p) => ({ ...p, saving: true }));
    try {
      const payload = {
        ...mcModal.data,
        incident_id: mcModal.data.incident_id ? parseInt(mcModal.data.incident_id, 10) : null,
      };
      const isUpdate = Boolean(mcModal.data.id);
      const url = isUpdate ? `/api/corrective-actions/${mcModal.data.id}` : '/api/corrective-actions';
      const method = isUpdate ? 'PUT' : 'POST';
      const res = await apiFetch(url, { method, body: JSON.stringify(payload) });
      const resData = await res.json().catch(() => ({}));
      if (res.ok) {
        showToast(resData.mensaje || 'Medida correctiva guardada.', 'success');
        setMcModal({ open: false, saving: false, data: null });
        await loadMc();
        onRefreshAll && onRefreshAll();
      } else {
        showToast(resData.detail || 'Error al guardar la medida correctiva.', 'error');
      }
    } finally {
      setMcModal((p) => (p.open ? { ...p, saving: false } : p));
    }
  };

  const sourceLabel = (src) => {
    const map = {
      AUDITORIA_INTERNA: 'Auditoría interna',
      REVISION_DIRECCION: 'Revisión directiva',
      IMPORTACION_D34: 'Formato importado',
      MANUAL: 'Registro directo',
      INCIDENTE: 'Incidente vinculado',
    };
    return map[src] || 'Registro independiente';
  };

  return (
    <div className="space-y-5">
      {/* Cabecera */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.015em] text-ink-primary leading-tight">
            Medidas correctivas y reportes
          </h1>
          <p className="text-xs text-ink-muted mt-1">
            Seguimiento de acciones correctivas, actas de revisión directiva e informes consolidados
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input ref={importD34Ref} type="file" className="hidden" accept=".docx" onChange={handleImportD34} />
          <button type="button" onClick={() => importD34Ref.current?.click()} className="btn-secondary">
            <window.Icon name="FileUp" size={15} />
            <span>Importar formato (.docx)</span>
          </button>
          <button type="button" onClick={openNewMcModal} className="btn-primary">
            <window.Icon name="Plus" size={15} />
            <span>Nueva medida correctiva</span>
          </button>
        </div>
      </div>

      {/* Documentos ejecutivos generables */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="p-3.5 rounded-lg border border-surface-border bg-surface-ground flex items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="text-[13px] font-semibold text-ink-primary">Acta de revisión directiva</div>
            <div className="text-xs text-ink-muted">Resumen ejecutivo e indicadores anuales</div>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <button type="button" onClick={handleOpenD35} className="btn-secondary btn-sm" title="Vista previa en pantalla">
              <window.Icon name="Eye" size={14} />
              <span>Ver</span>
            </button>
            <a href="/api/reports/management-review-d35?format=docx" className="btn-secondary btn-sm">
              <window.Icon name="Download" size={14} />
              <span>.docx</span>
            </a>
          </div>
        </div>

        <div className="p-3.5 rounded-lg border border-surface-border bg-surface-ground flex items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="text-[13px] font-semibold text-ink-primary">Procedimiento correctivo</div>
            <div className="text-xs text-ink-muted">Flujo institucional con métricas vivas</div>
          </div>
          <a href="/api/reports/corrective-procedure-docx" className="btn-secondary btn-sm shrink-0">
            <window.Icon name="Download" size={14} />
            <span>.docx</span>
          </a>
        </div>

        <div className="p-3.5 rounded-lg border border-surface-border bg-surface-ground flex items-center justify-between gap-3">
          <div className="min-w-0">
            <div className="text-[13px] font-semibold text-ink-primary">Informe de no conformidades</div>
            <div className="text-xs text-ink-muted">Hallazgos con referencias correctivas</div>
          </div>
          <a href="/api/reports/audit-nonconformities-docx" className="btn-secondary btn-sm shrink-0">
            <window.Icon name="Download" size={14} />
            <span>.docx</span>
          </a>
        </div>
      </div>

      {/* Filtros por estado */}
      <div className="flex flex-wrap items-center gap-1.5 text-xs">
        {['ALL', 'ABIERTA', 'EN_PROGRESO', 'IMPLEMENTADA', 'VERIFICADA'].map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`h-8 px-3 rounded-md border font-medium transition-colors cursor-pointer ${
              statusFilter === st
                ? 'bg-[var(--unsa-primary)] text-white border-[var(--unsa-primary)]'
                : 'bg-surface-card text-ink-secondary border-surface-control hover:text-ink-primary'
            }`}
          >
            {st === 'ALL' ? 'Todas' : (MC_STATUS_MAP[st]?.label || st)}
          </button>
        ))}
      </div>

      {/* Tabla consolidada */}
      <div className="bg-surface-card border border-surface-border rounded-lg overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-surface-border text-xs text-ink-muted">
            <tr>
              <th className="py-3 px-3.5 font-medium">Código</th>
              <th className="py-3 px-3.5 font-medium">Origen y control</th>
              <th className="py-3 px-3.5 font-medium">Acción a implementar</th>
              <th className="py-3 px-3.5 font-medium">Responsable</th>
              <th className="py-3 px-3.5 font-medium text-right">Fecha límite</th>
              <th className="py-3 px-3.5 font-medium">Estado</th>
              <th className="py-3 px-3.5 font-medium text-right">Acciones</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-surface-border">
            {items.length === 0 ? (
              <tr>
                <td colSpan={7} className="p-6 text-center text-ink-muted">
                  No hay medidas correctivas registradas en este estado.
                </td>
              </tr>
            ) : (
              items.map((mc) => {
                const st = MC_STATUS_MAP[mc.status] || MC_STATUS_MAP.ABIERTA;
                return (
                  <tr key={mc.id} className="hover:bg-surface-ground transition-colors">
                    <td className="py-3 px-3.5 font-mono font-medium text-ink-primary whitespace-nowrap">
                      {mc.mc_code}
                    </td>
                    <td className="py-3 px-3.5">
                      <div className="text-xs font-medium text-ink-primary flex flex-wrap items-center gap-1.5">
                        {mc.incident_code ? (
                          <span className="font-mono">{mc.incident_code}</span>
                        ) : (
                          <span className="px-1.5 py-0.5 rounded bg-amber-50 text-amber-900 border border-amber-200 text-[11px] font-medium">
                            {sourceLabel(mc.source_type)}
                          </span>
                        )}
                        <span className="font-mono text-ink-muted">({mc.iso27701_control_id || 'A.3.12'})</span>
                      </div>
                      <div className="text-ink-secondary line-clamp-1 max-w-xs mt-0.5">
                        {mc.incident_title || mc.nonconformity_desc}
                      </div>
                    </td>
                    <td className="py-3 px-3.5 text-ink-secondary max-w-sm">
                      <div className="line-clamp-2">{mc.action_to_implement || 'Por definir'}</div>
                    </td>
                    <td className="py-3 px-3.5 text-ink-primary whitespace-nowrap">{mc.responsible_name || 'Sin asignar'}</td>
                    <td className="py-3 px-3.5 text-right font-mono tabular-nums whitespace-nowrap text-ink-secondary">
                      {mc.due_date || '-'}
                    </td>
                    <td className="py-3 px-3.5">
                      <span className={`px-2 py-0.5 rounded border text-[11px] font-medium ${st.cls}`}>
                        {st.label}
                      </span>
                    </td>
                    <td className="py-3 px-3.5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => {
                            if (mc.incident_id) {
                              onOpenIncident(mc.incident_id, 'mc102');
                            } else {
                              setMcModal({ open: true, saving: false, data: { ...mc, incident_id: '' } });
                            }
                          }}
                          className="btn-secondary btn-sm"
                        >
                          <window.Icon name="Pencil" size={13} />
                          <span>Editar</span>
                        </button>
                        <a href={`/api/corrective-actions/${mc.id}/export-docx`} className="btn-secondary btn-sm">
                          <window.Icon name="Download" size={13} />
                          <span>.docx</span>
                        </a>
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Modal Creación / Edición MC */}
      {mcModal.open && mcModal.data && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ backgroundColor: 'var(--modal-overlay)' }}>
          <form
            onSubmit={handleSaveMcModal}
            className="bg-surface-card border border-surface-border rounded-xl max-w-2xl w-full max-h-[90vh] flex flex-col shadow-xl overflow-hidden text-xs anim-modal"
          >
            <div className="px-5 py-3.5 border-b border-surface-border bg-surface-sidebar flex items-center justify-between gap-2">
              <div className="font-semibold text-sm text-ink-primary">
                {mcModal.data.id ? `Editar medida ${mcModal.data.mc_code}` : 'Nueva medida correctiva'}
              </div>
              <button
                type="button"
                aria-label="Cerrar ventana"
                onClick={() => setMcModal({ open: false, saving: false, data: null })}
                className="p-1.5 rounded-md text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer"
              >
                <window.Icon name="X" size={16} />
              </button>
            </div>
            <div className="p-5 flex-1 overflow-y-auto space-y-3.5">
              {mcModal.sourceMeta && (
                <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-950 text-xs space-y-0.5">
                  <div className="font-semibold flex items-center gap-1.5 text-emerald-900">
                    <window.Icon name="FileCheck2" size={14} className="text-emerald-700" />
                    <span>Importado desde «{mcModal.sourceMeta.filename}»</span>
                  </div>
                  <div className="text-emerald-800">
                    {mcModal.sourceMeta.matchedCode
                      ? `Coincidencia detectada con el expediente ${mcModal.sourceMeta.matchedCode}. Revisa los campos cargados y pulsa «Guardar medida».`
                      : 'Cargado como medida independiente (sin incidente asociado). Revisa los campos y pulsa «Guardar medida».'}
                  </div>
                </div>
              )}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-ink-primary mb-1">Incidente asociado (opcional)</label>
                  <select
                    value={mcModal.data.incident_id || ''}
                    onChange={(e) => setMcModal((p) => ({ ...p, data: { ...p.data, incident_id: e.target.value } }))}
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                  >
                    <option value="">Sin incidente previo (auditoría u otra fuente)</option>
                    {(incidents || []).map((inc) => (
                      <option key={inc.id} value={inc.id}>{inc.incident_code}: {inc.title.slice(0, 48)}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-ink-primary mb-1">Origen de la no conformidad</label>
                  <select
                    value={mcModal.data.source_type || 'AUDITORIA_INTERNA'}
                    onChange={(e) => setMcModal((p) => ({ ...p, data: { ...p.data, source_type: e.target.value } }))}
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                  >
                    <option value="AUDITORIA_INTERNA">Auditoría interna</option>
                    <option value="REVISION_DIRECCION">Revisión por la dirección</option>
                    <option value="IMPORTACION_D34">Importación de formato (.docx)</option>
                    <option value="MANUAL">Registro directo</option>
                    <option value="INCIDENTE">Incidente de seguridad</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block font-medium text-ink-primary mb-1">Control ISO 27701</label>
                  <select
                    value={mcModal.data.iso27701_control_id || 'A.3.12'}
                    onChange={(e) => setMcModal((p) => ({ ...p, data: { ...p.data, iso27701_control_id: e.target.value } }))}
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                  >
                    {(controls || []).map((c) => (
                      <option key={c.id} value={c.id}>{c.id}: {c.title}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-ink-primary mb-1">Estado</label>
                  <select
                    value={mcModal.data.status || 'ABIERTA'}
                    onChange={(e) => setMcModal((p) => ({ ...p, data: { ...p.data, status: e.target.value } }))}
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                  >
                    {Object.keys(MC_STATUS_MAP).map((k) => (
                      <option key={k} value={k}>{MC_STATUS_MAP[k].label}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-ink-primary mb-1">Fecha límite</label>
                  <input
                    type="date"
                    value={mcModal.data.due_date || ''}
                    onChange={(e) => setMcModal((p) => ({ ...p, data: { ...p.data, due_date: e.target.value } }))}
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs tabular-nums"
                  />
                </div>
              </div>

              <div>
                <label className="block font-medium text-ink-primary mb-1">Descripción de la no conformidad *</label>
                <textarea
                  rows={2}
                  required
                  value={mcModal.data.nonconformity_desc || ''}
                  onChange={(e) => setMcModal((p) => ({ ...p, data: { ...p.data, nonconformity_desc: e.target.value } }))}
                  className="w-full p-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                />
              </div>
              <div>
                <label className="block font-medium text-ink-primary mb-1">Análisis de causa raíz</label>
                <textarea
                  rows={2}
                  value={mcModal.data.root_cause || ''}
                  onChange={(e) => setMcModal((p) => ({ ...p, data: { ...p.data, root_cause: e.target.value } }))}
                  className="w-full p-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                />
              </div>
              <div>
                <label className="block font-medium text-ink-primary mb-1">Medida correctiva a implementar</label>
                <textarea
                  rows={2}
                  value={mcModal.data.action_to_implement || ''}
                  onChange={(e) => setMcModal((p) => ({ ...p, data: { ...p.data, action_to_implement: e.target.value } }))}
                  className="w-full p-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-ink-primary mb-1">Responsable de ejecución</label>
                  <input
                    type="text"
                    value={mcModal.data.responsible_name || ''}
                    onChange={(e) => setMcModal((p) => ({ ...p, data: { ...p.data, responsible_name: e.target.value } }))}
                    placeholder={(users && users[0]?.full_name) || 'Responsable UNSA'}
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                  />
                </div>
                <div>
                  <label className="block font-medium text-ink-primary mb-1">Aprobado por</label>
                  <input
                    type="text"
                    value={mcModal.data.approved_by_name || ''}
                    onChange={(e) => setMcModal((p) => ({ ...p, data: { ...p.data, approved_by_name: e.target.value } }))}
                    placeholder="Oficial de Protección de Datos"
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                  />
                </div>
              </div>
            </div>
            <div className="px-5 py-3 border-t border-surface-border bg-surface-sidebar flex justify-between gap-2">
              <div>
                {!mcModal.data.id && (
                  <button
                    type="button"
                    onClick={() =>
                      setMcModal((p) => ({
                        ...p,
                        data: {
                          ...p.data,
                          incident_id: '',
                          due_date: '',
                          nonconformity_desc: '',
                          root_cause: '',
                          action_to_implement: '',
                          responsible_name: '',
                          approved_by_name: '',
                        },
                      }))
                    }
                    className="btn-secondary btn-sm"
                  >
                    <window.Icon name="Eraser" size={13} />
                    <span>Limpiar</span>
                  </button>
                )}
              </div>
              <div className="flex items-center gap-2">
                <button type="button" onClick={() => setMcModal({ open: false, saving: false, data: null })} className="btn-secondary btn-sm">
                  Cancelar
                </button>
                <button type="submit" disabled={mcModal.saving} className="btn-primary btn-sm">
                  <window.Icon name="Save" size={14} />
                  <span>{mcModal.saving ? 'Guardando...' : 'Guardar medida'}</span>
                </button>
              </div>
            </div>
          </form>
        </div>
      )}

      {/* Modal Vista Previa Acta Directiva */}
      {d35Modal.open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ backgroundColor: 'var(--modal-overlay)' }}>
          <div className="bg-surface-card border border-surface-border rounded-xl max-w-3xl w-full max-h-[85vh] flex flex-col shadow-xl overflow-hidden anim-modal">
            <div className="px-5 py-3.5 border-b border-surface-border bg-surface-sidebar flex items-center justify-between gap-2">
              <div className="font-semibold text-sm text-ink-primary">
                Acta de revisión por la dirección
              </div>
              <button
                type="button"
                aria-label="Cerrar vista previa"
                onClick={() => setD35Modal({ open: false, markdown: '' })}
                className="p-1.5 rounded-md text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer"
              >
                <window.Icon name="X" size={16} />
              </button>
            </div>
            <div
              className="p-5 flex-1 overflow-y-auto legal-markdown"
              dangerouslySetInnerHTML={window.PIMS_API.renderLegalMarkdown(d35Modal.markdown)}
            />
            <div className="px-5 py-3 border-t border-surface-border bg-surface-sidebar flex justify-end gap-2">
              <a href="/api/reports/management-review-d35?format=markdown" className="btn-secondary btn-sm">
                <window.Icon name="FileText" size={14} />
                <span>Descargar .md</span>
              </a>
              <a href="/api/reports/management-review-d35?format=docx" className="btn-primary btn-sm">
                <window.Icon name="Download" size={14} />
                <span>Descargar .docx</span>
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

window.InspectorView = function InspectorView({
  onOpenPromoteModal,
  onOpenExistingIncident,
  onInspectDocument,
  refreshKey,
  showToast,
}) {
  const { useState, useEffect, useRef } = React;
  const { apiFetch } = window.PIMS_API;
  const [dbView, setDbView] = useState({ archivos: [], hallazgos: [], resumen_impacto: {} });
  const [busy, setBusy] = useState(false);
  const [aiBusy, setAiBusy] = useState(false);
  const [autoAiAfterUpload, setAutoAiAfterUpload] = useState(false);
  const [aiSummary, setAiSummary] = useState(null);
  const [actionBanner, setActionBanner] = useState(null);
  const [busyLabel, setBusyLabel] = useState('');
  const [draftingId, setDraftingId] = useState(null);
  const fileRef = useRef(null);

  const loadView = async () => {
    const res = await fetch('/api/database-view', { cache: 'no-store' });
    if (res.ok) {
      const data = await res.json();
      setDbView(data);
      return data;
    }
    return null;
  };

  useEffect(() => {
    loadView();
  }, [refreshKey]);

  const handleResetInspector = async () => {
    setBusy(true);
    setBusyLabel('Limpiando archivos y hallazgos temporales de la bandeja...');
    try {
      const res = await apiFetch('/api/reset', { method: 'POST' });
      if (res.ok) {
        setAiSummary(null);
        setActionBanner(null);
        showToast('Bandeja limpiada', 'info', 'Lista para analizar un nuevo documento o esquema.');
        await loadView();
      }
    } finally {
      setBusy(false);
      setBusyLabel('');
    }
  };

  const handleRunAiInspector = async (archivoId = null) => {
    setAiBusy(true);
    setBusyLabel('Consultando al asistente documental contra los 78 controles ISO 27701...');
    try {
      const qs = archivoId ? `?archivo_id=${encodeURIComponent(archivoId)}` : '';
      const res = await apiFetch(`/api/inspector/ai-analyze${qs}`, { method: 'POST' });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        setAiSummary(data);
        setActionBanner({
          title: `Análisis IA completado (${data.hallazgos_nuevos || 0} hallazgos nuevos)`,
          detail: 'Revisa los hallazgos en la lista inferior y usa «Registrar como incidente» para abrir el formulario prellenado.',
          showAiCta: false,
        });
        showToast(
          'Análisis documental IA completado',
          data.ai_executed ? 'success' : 'info',
          `${data.hallazgos_nuevos || 0} hallazgos adicionales detectados.`
        );
        await loadView();
      } else {
        showToast(data.detail || 'Error al ejecutar análisis asistido.', 'error');
      }
    } catch {
      showToast('Error de red durante el análisis.', 'error');
    } finally {
      setAiBusy(false);
      setBusyLabel('');
    }
  };

  const handleLoadMockups = async () => {
    setBusy(true);
    setBusyLabel('Indexando y auditando el corpus documental institucional...');
    try {
      const res = await apiFetch('/api/load-mockups', { method: 'POST' });
      const data = await res.json();
      if (res.ok) {
        const updated = await loadView();
        const totalH = updated?.hallazgos?.length || 0;
        setActionBanner({
          title: 'Corpus institucional procesado',
          detail: `Se indexaron ${updated?.archivos?.length || 0} documentos y se detectaron ${totalH} hallazgos normativos listos para revisar o promover a incidente.`,
          showAiCta: true,
        });
        showToast('Corpus institucional auditado', 'success', `${totalH} hallazgos disponibles en la bandeja.`);
      }
    } finally {
      setBusy(false);
      setBusyLabel('');
    }
  };

  const handleUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setBusyLabel(`Extrayendo texto y evaluando reglas sobre '${file.name}'...`);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch('/api/upload', { method: 'POST', body: fd });
      const data = await res.json();
      if (res.ok) {
        await apiFetch('/api/reanalyze', { method: 'POST' });
        const updated = await loadView();
        const matchingH = (updated?.hallazgos || []).filter((h) => h.origen_archivo === file.name).length;
        setActionBanner({
          title: `Archivo '${file.name}' procesado correctamente`,
          detail: `Detectados ${matchingH} hallazgos directos en este documento. ${
            autoAiAfterUpload
              ? 'Ejecutando análisis profundo con IA...'
              : 'Puedes ejecutar «Analizar con IA» para detectar brechas adicionales o promover un hallazgo a incidente.'
          }`,
          showAiCta: !autoAiAfterUpload,
        });
        showToast(
          `Archivo '${file.name}' procesado`,
          'success',
          `${matchingH} hallazgos detectados. Revisa la lista inferior.`
        );
        if (autoAiAfterUpload && data.archivo_id) {
          await handleRunAiInspector(data.archivo_id);
        }
      } else {
        showToast(data.detail || 'Formato no soportado.', 'error');
      }
    } catch {
      showToast('Error de red al subir el archivo.', 'error');
    } finally {
      setBusy(false);
      setBusyLabel('');
      e.target.value = '';
    }
  };

  const handlePromote = async (h) => {
    setDraftingId(h.id);
    try {
      const res = await apiFetch(`/api/incidents/draft-from-finding/${h.id}`, { method: 'POST' });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast(data.detail || 'Error al generar borrador.', 'error');
        return;
      }
      if (data.already_exists && data.incident) {
        showToast(data.mensaje || `Abriendo ${data.incident.incident_code}.`, 'info');
        onOpenExistingIncident && onOpenExistingIncident(data.incident);
        return;
      }
      if (data.draft) {
        showToast(
          'Borrador de expediente preparado',
          'success',
          `Se prellenaron los 3 pasos desde el hallazgo ${h.codigo_regla || ''}. Revisa y confirma para registrarlo.`.trim()
        );
        onOpenPromoteModal && onOpenPromoteModal(data.draft, {
          findingId: h.id,
          ruleCode: h.codigo_regla,
          aiEnriched: Boolean(data.ai_enriched),
          sourceFile: h.origen_archivo,
        });
      }
    } catch {
      showToast('Error de red al preparar borrador del incidente.', 'error');
    } finally {
      setDraftingId(null);
    }
  };

  const originBadge = (codigo) => {
    const c = String(codigo || '');
    if (c.startsWith('IA-')) {
      return <span className="px-2 py-0.5 rounded bg-sky-50 text-sky-900 border border-sky-200 text-[11px] font-medium">Análisis IA · {c}</span>;
    }
    if (c === 'AUD-NC') {
      return <span className="px-2 py-0.5 rounded bg-amber-50 text-amber-900 border border-amber-200 text-[11px] font-medium">Informe auditoría</span>;
    }
    return <span className="px-2 py-0.5 rounded bg-rose-50 text-rose-900 border border-rose-200 text-[11px] font-medium">Regla normativa · {c}</span>;
  };

  return (
    <div className="space-y-5">
      {/* Cabecera */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.015em] text-ink-primary leading-tight">
            Análisis documental y esquemas
          </h1>
          <p className="text-xs text-ink-muted mt-1">
            Sube esquemas SQL, documentos PDF, archivos Word o políticas para identificar brechas de privacidad
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input ref={fileRef} type="file" className="hidden" accept=".sql,.pdf,.docx,.md,.txt" onChange={handleUpload} />
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            disabled={busy || aiBusy}
            className="btn-primary"
          >
            <window.Icon name="Upload" size={15} />
            <span>{busy ? 'Procesando...' : 'Subir archivo'}</span>
          </button>
          <button
            type="button"
            onClick={() => handleRunAiInspector(null)}
            disabled={busy || aiBusy || !(dbView.archivos?.length > 0)}
            className="btn-secondary border-[var(--unsa-primary)] text-[var(--unsa-primary)]"
          >
            <window.Icon name="Sparkles" size={15} />
            <span>{aiBusy ? 'Analizando...' : 'Analizar con IA'}</span>
          </button>
          <button
            type="button"
            onClick={handleLoadMockups}
            disabled={busy || aiBusy}
            className="btn-secondary"
          >
            <window.Icon name="FolderSearch" size={15} />
            <span>Auditar corpus UNSA</span>
          </button>
          {(dbView.archivos?.length > 0 || dbView.hallazgos?.length > 0) && (
            <button
              type="button"
              onClick={handleResetInspector}
              disabled={busy || aiBusy}
              className="btn-secondary text-ink-secondary"
            >
              <window.Icon name="Trash2" size={14} />
              <span>Limpiar</span>
            </button>
          )}
        </div>
      </div>

      {/* Preferencia de escaneo */}
      <div className="px-3.5 py-2.5 rounded-lg bg-surface-ground border border-surface-border flex flex-wrap items-center justify-between gap-2 text-xs">
        <label className="inline-flex items-center gap-2 cursor-pointer text-ink-primary">
          <input
            type="checkbox"
            checked={autoAiAfterUpload}
            onChange={(e) => setAutoAiAfterUpload(e.target.checked)}
            className="w-4 h-4 accent-[var(--unsa-primary)]"
          />
          <span>Analizar automáticamente con IA al subir un archivo nuevo</span>
        </label>
        <span className="text-ink-muted">Formatos admitidos: SQL, PDF, Word (.docx), MD y TXT</span>
      </div>

      {(busy || aiBusy) && busyLabel && (
        <div className="p-3.5 rounded-lg bg-surface-card border border-[var(--unsa-primary)] text-xs flex items-center gap-3 anim-settle">
          <span className="w-4 h-4 border-2 border-[var(--unsa-primary)] border-t-transparent rounded-full animate-spin shrink-0"></span>
          <span className="font-medium text-ink-primary">{busyLabel}</span>
        </div>
      )}

      {actionBanner && !(busy || aiBusy) && (
        <div className="p-3.5 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-950 text-xs flex flex-wrap items-center justify-between gap-3 anim-settle">
          <div className="flex items-start gap-2.5 min-w-0 flex-1">
            <window.Icon name="CheckCircle2" size={16} className="text-emerald-700 mt-0.5 shrink-0" />
            <div>
              <div className="font-semibold text-emerald-900">{actionBanner.title}</div>
              <div className="text-emerald-800 mt-0.5 leading-snug">{actionBanner.detail}</div>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {actionBanner.showAiCta && (dbView.archivos?.length > 0) && (
              <button
                type="button"
                onClick={() => handleRunAiInspector(null)}
                className="btn-secondary btn-sm border-emerald-300 text-emerald-900 bg-white"
              >
                <window.Icon name="Sparkles" size={13} />
                <span>Ejecutar análisis IA</span>
              </button>
            )}
            <button
              type="button"
              onClick={() => setActionBanner(null)}
              aria-label="Cerrar resumen"
              className="p-1 rounded text-emerald-800 hover:bg-emerald-100 cursor-pointer"
            >
              <window.Icon name="X" size={14} />
            </button>
          </div>
        </div>
      )}

      {aiSummary && (
        <div className="p-3.5 rounded-lg bg-surface-ground border border-surface-border text-xs space-y-1 anim-settle">
          <div className="font-semibold text-ink-primary flex items-center gap-2">
            <window.Icon name="Sparkles" size={14} className="text-[var(--unsa-primary)]" />
            <span>Diagnóstico documental · Tipo identificado: {aiSummary.tipo_documento} ({aiSummary.hallazgos_nuevos} nuevos hallazgos)</span>
          </div>
          <div className="text-ink-secondary">{aiSummary.resumen_ejecutivo}</div>
        </div>
      )}

      {/* Hallazgos detectados */}
      <section className="bg-surface-card border border-surface-border rounded-lg overflow-hidden">
        <div className="px-4 py-3 border-b border-surface-border bg-surface-sidebar flex items-center justify-between gap-2">
          <h2 className="text-[14px] font-semibold text-ink-primary">
            Hallazgos identificados ({dbView.hallazgos?.length || 0})
          </h2>
          <span className="text-xs text-ink-muted tabular-nums">
            Archivos analizados: {dbView.archivos?.length || 0}
          </span>
        </div>
        <div className="divide-y divide-surface-border">
          {(dbView.hallazgos || []).length === 0 ? (
            <div className="p-8 text-center text-xs text-ink-muted">
              No hay hallazgos activos en la bandeja. Sube un archivo o ejecuta "Auditar corpus UNSA".
            </div>
          ) : (
            dbView.hallazgos.map((h) => {
              const promotedId = h.promoted_incident_id;
              const promotedCode = h.promoted_incident_code;
              const isDrafting = draftingId === h.id;
              return (
                <div key={h.id} className="p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
                  <div className="space-y-1 max-w-2xl">
                    <div className="flex flex-wrap items-center gap-2">
                      {originBadge(h.codigo_regla)}
                      <span className="px-2 py-0.5 rounded bg-surface-ground border border-surface-border font-mono text-[11px] text-ink-primary">
                        {h.control_iso27701}
                      </span>
                      <span className="text-ink-muted">{h.nivel_riesgo} · {h.origen_archivo}</span>
                    </div>
                    <div className="font-semibold text-[13px] text-ink-primary">{h.titulo}</div>
                    <div className="text-ink-secondary leading-relaxed">{h.descripcion}</div>
                  </div>
                  <div className="shrink-0">
                    {promotedId ? (
                      <button
                        type="button"
                        onClick={() => onOpenExistingIncident && onOpenExistingIncident({ id: promotedId, incident_code: promotedCode })}
                        className="btn-secondary btn-sm text-emerald-800 border-emerald-300 bg-emerald-50"
                      >
                        <window.Icon name="ArrowUpRight" size={14} />
                        <span>Ver {promotedCode}</span>
                      </button>
                    ) : (
                      <button
                        type="button"
                        disabled={draftingId !== null}
                        onClick={() => handlePromote(h)}
                        className="btn-primary btn-sm"
                      >
                        <window.Icon name="FilePlus2" size={14} />
                        <span>{isDrafting ? 'Preparando...' : 'Registrar como incidente'}</span>
                      </button>
                    )}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </section>

      {/* Archivos indexados */}
      {(dbView.archivos || []).length > 0 && (
        <section className="bg-surface-card border border-surface-border rounded-lg overflow-hidden">
          <div className="px-4 py-3 border-b border-surface-border bg-surface-sidebar">
            <h2 className="text-[14px] font-semibold text-ink-primary">Archivos procesados</h2>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:gap-px bg-surface-border">
            {dbView.archivos.map((a) => (
              <div key={a.id} className="p-3.5 bg-surface-card flex items-center justify-between gap-3 text-xs">
                <div className="min-w-0">
                  <div className="font-mono font-medium text-ink-primary truncate">{a.nombre_archivo}</div>
                  <div className="text-xs text-ink-muted tabular-nums">{a.tipo_archivo} · {a.fecha_carga}</div>
                </div>
                <button
                  type="button"
                  onClick={() => onInspectDocument(a.id)}
                  className="btn-secondary btn-sm shrink-0"
                >
                  <window.Icon name="Eye" size={13} />
                  <span>Inspeccionar</span>
                </button>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
};

window.ControlesIsoDocsView = function ControlesIsoDocsView({
  controls,
  documents,
  initialSubTab,
  onFilterByControl,
  onInspectDocument,
  onOpenLegalModal,
}) {
  const { useState, useEffect } = React;
  const [subTab, setSubTab] = useState(initialSubTab || 'controls');
  const [tableFilter, setTableFilter] = useState('ALL');
  const [q, setQ] = useState('');
  const [templates, setTemplates] = useState([]);

  useEffect(() => {
    if (initialSubTab) {
      setSubTab(initialSubTab);
    }
  }, [initialSubTab]);

  useEffect(() => {
    fetch('/api/templates/pims')
      .then((r) => (r.ok ? r.json() : { templates: [] }))
      .then((d) => setTemplates(d.templates || []))
      .catch(() => setTemplates([]));
  }, []);

  const filteredControls = (controls || []).filter((c) => {
    if (tableFilter !== 'ALL' && c.table !== tableFilter) return false;
    if (!q.trim()) return true;
    const ql = q.toLowerCase();
    return c.id.toLowerCase().includes(ql) || (c.title || '').toLowerCase().includes(ql) || (c.annex_b_guidance || '').toLowerCase().includes(ql);
  });

  const filteredDocs = (documents || []).filter((d) => {
    if (!q.trim()) return true;
    const ql = q.toLowerCase();
    return (d.nombre || '').toLowerCase().includes(ql) || (d.descripcion || '').toLowerCase().includes(ql);
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-[22px] font-semibold tracking-[-0.015em] text-ink-primary leading-tight">
          Normativa, documentos y plantillas
        </h1>
        <p className="text-xs text-ink-muted mt-1">
          Catálogo de 78 controles ISO/IEC 27701:2025, corpus documental institucional y formatos oficiales en Word
        </p>
      </div>

      {/* Pestañas subrayadas */}
      <div className="flex overflow-x-auto border-b border-surface-border gap-6 text-[13px]">
        {[
          { id: 'controls', label: `Controles ISO 27701 (${controls?.length || 78})` },
          { id: 'docs', label: `Documentos institucionales (${documents?.length || 0})` },
          { id: 'templates', label: `Plantillas oficiales .docx (${templates.length})` },
        ].map((tb) => (
          <button
            key={tb.id}
            type="button"
            onClick={() => setSubTab(tb.id)}
            className={`py-2.5 whitespace-nowrap border-b-2 transition-colors cursor-pointer ${
              subTab === tb.id
                ? 'border-[var(--unsa-primary)] text-ink-primary font-semibold'
                : 'border-transparent text-ink-muted hover:text-ink-primary'
            }`}
          >
            {tb.label}
          </button>
        ))}
      </div>

      {subTab !== 'templates' && (
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="relative flex-1 min-w-[220px]">
            <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-muted pointer-events-none">
              <window.Icon name="Search" size={14} />
            </span>
            <input
              type="text"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Buscar por código (ej. A.3.12), título o guía..."
              className="w-full h-8 pl-8 pr-3 rounded-md border border-surface-control bg-surface-card text-xs"
            />
          </div>
          {subTab === 'controls' && (
            <div className="flex gap-1">
              {['ALL', 'A.1', 'A.2', 'A.3'].map((tb) => (
                <button
                  key={tb}
                  type="button"
                  onClick={() => setTableFilter(tb)}
                  className={`h-8 px-3 rounded-md border font-medium transition-colors cursor-pointer ${
                    tableFilter === tb
                      ? 'bg-[var(--unsa-primary)] text-white border-[var(--unsa-primary)]'
                      : 'bg-surface-card text-ink-secondary border-surface-control hover:text-ink-primary'
                  }`}
                >
                  {tb === 'ALL' ? 'Todos (78)' : tb}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {subTab === 'templates' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
          {templates.map((tpl) => {
            const displayTitle = TEMPLATE_DISPLAY_TITLES[tpl.id] || tpl.title;
            return (
              <div key={tpl.id} className="p-4 rounded-lg bg-surface-card border border-surface-border flex flex-col justify-between gap-3.5 text-xs">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="px-2 py-0.5 rounded bg-surface-ground border border-surface-border font-medium text-[11px] text-ink-primary">
                      {tpl.clause}
                    </span>
                    {tpl.supports_import && (
                      <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-900 border border-emerald-200 text-[11px] font-medium">
                        Admite importación
                      </span>
                    )}
                  </div>
                  <h2 className="font-semibold text-sm text-ink-primary">{displayTitle}</h2>
                  <p className="text-ink-secondary leading-relaxed">{tpl.description}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-surface-border">
                  <a href={`/api/templates/pims/${tpl.id}/blank`} className="btn-secondary btn-sm">
                    <window.Icon name="FileDown" size={14} />
                    <span>Plantilla en blanco (.docx)</span>
                  </a>
                  {tpl.supports_export_live && tpl.live_url && (
                    <a href={tpl.live_url} className="btn-primary btn-sm">
                      <window.Icon name="FileCheck2" size={14} />
                      <span>Generar con datos actuales</span>
                    </a>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      ) : subTab === 'controls' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {filteredControls.map((c) => (
            <div key={c.id} className="p-4 rounded-lg bg-surface-card border border-surface-border flex flex-col justify-between gap-2.5 text-xs">
              <div>
                <div className="flex items-center justify-between gap-2 mb-1.5">
                  <span className="font-mono font-semibold text-ink-primary">{c.id} · {c.table}</span>
                  <div className="flex items-center gap-1.5">
                    {c.incidents_count > 0 && (
                      <button
                        type="button"
                        onClick={() => onFilterByControl(c.id)}
                        className="px-2 py-0.5 rounded bg-rose-50 text-rose-900 border border-rose-200 text-[11px] font-medium cursor-pointer"
                      >
                        {c.incidents_count} incidente{c.incidents_count > 1 ? 's' : ''}
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => onOpenLegalModal('iso27701', c.id)}
                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded border border-surface-control bg-surface-ground hover:bg-surface-elevated text-[11px] font-medium cursor-pointer"
                    >
                      <window.Icon name="Scale" size={12} className="text-[var(--unsa-primary)]" />
                      <span>Equivalencia legal</span>
                    </button>
                  </div>
                </div>
                <div className="font-semibold text-sm text-ink-primary">{c.title}</div>
                <div className="text-xs text-ink-muted mb-1.5">{c.role} · Pág. {c.pdf_page || 'ISO 27701'}</div>
                {c.annex_b_guidance && (
                  <div className="text-ink-secondary leading-relaxed">{c.annex_b_guidance}</div>
                )}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {filteredDocs.map((d, idx) => (
            <div key={idx} className="p-3.5 rounded-lg bg-surface-card border border-surface-border flex items-center justify-between gap-3 text-xs">
              <div className="min-w-0">
                <div className="font-mono font-medium text-ink-primary truncate">{d.nombre}</div>
                <div className="text-ink-secondary line-clamp-1 mt-0.5">{d.descripcion}</div>
              </div>
              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="button"
                  onClick={() => onInspectDocument(d.id || d.nombre)}
                  className="btn-secondary btn-sm"
                >
                  <window.Icon name="Eye" size={13} />
                  <span>Cláusulas</span>
                </button>
                <a href={d.raw_url} target="_blank" rel="noreferrer" className="btn-primary btn-sm">
                  <window.Icon name="ExternalLink" size={13} />
                  <span>Abrir</span>
                </a>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

window.DirectoriosActivosView = function DirectoriosActivosView({
  users,
  assets,
  showToast,
  onConfigUpdated,
}) {
  const { useState, useEffect } = React;
  const { apiFetch } = window.PIMS_API;
  const [subTab, setSubTab] = useState('users');
  const [recipients, setRecipients] = useState([]);
  const [newRec, setNewRec] = useState({ email: '', label: '' });
  const [cfg, setCfg] = useState(null);
  const [dbInfo, setDbInfo] = useState(null);
  const [dbBusy, setDbBusy] = useState(false);

  const loadAux = async () => {
    const [rRes, cRes, dRes] = await Promise.all([
      fetch('/api/recipients?include_inactive=true'),
      fetch('/api/config'),
      fetch('/api/db/info'),
    ]);
    if (rRes.ok) setRecipients((await rRes.json()).recipients || []);
    if (cRes.ok) setCfg((await cRes.json()).config || null);
    if (dRes.ok) setDbInfo(await dRes.json());
  };

  useEffect(() => {
    loadAux();
  }, []);

  const handleAddRecipient = async (e) => {
    e.preventDefault();
    if (!newRec.email.trim()) return;
    const res = await apiFetch('/api/recipients', {
      method: 'POST',
      body: JSON.stringify(newRec),
    });
    if (res.ok) {
      setNewRec({ email: '', label: '' });
      showToast('Destinatario agregado.', 'success');
      loadAux();
    }
  };

  const handleToggleRecipient = async (rec) => {
    const res = await apiFetch(`/api/recipients/${rec.id}`, {
      method: 'PATCH',
      body: JSON.stringify({ is_active: !rec.is_active }),
    });
    if (res.ok) loadAux();
  };

  const handleSaveConfig = async (e) => {
    e.preventDefault();
    const res = await apiFetch('/api/config', {
      method: 'PUT',
      body: JSON.stringify({
        org_name: cfg.org_name,
        org_ruc: cfg.org_ruc,
        legal_rep_name: cfg.legal_rep_name,
        dpo_name: cfg.dpo_name,
        dpo_email: cfg.dpo_email,
        uit_value_pen: parseFloat(cfg.uit_value_pen || 5150),
      }),
    });
    if (res.ok) {
      showToast('Configuración institucional guardada.', 'success');
      onConfigUpdated && onConfigUpdated();
    }
  };

  const handleDbAction = async (endpoint) => {
    setDbBusy(true);
    try {
      const res = await apiFetch(endpoint, { method: 'POST' });
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        setDbInfo(data.info || null);
        showToast(data.mensaje || 'Operación completada.', 'success');
        onConfigUpdated && onConfigUpdated();
      } else {
        showToast(data.detail || 'No se pudo completar la operación.', 'error');
      }
    } finally {
      setDbBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-[22px] font-semibold tracking-[-0.015em] text-ink-primary leading-tight">
          Organización, activos y configuración
        </h1>
        <p className="text-xs text-ink-muted mt-1">
          Directorio de responsables ({users?.length || 0}), activos institucionales ({assets?.length || 0}) y parámetros del sistema
        </p>
      </div>

      {/* Pestañas subrayadas */}
      <div className="flex overflow-x-auto border-b border-surface-border gap-6 text-[13px]">
        {[
          { id: 'users', label: `Responsables (${users?.length || 0})` },
          { id: 'assets', label: `Activos de información (${assets?.length || 0})` },
          { id: 'recipients', label: `Destinatarios de alerta (${recipients.length})` },
          { id: 'config', label: 'Configuración institucional' },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setSubTab(t.id)}
            className={`py-2.5 whitespace-nowrap border-b-2 transition-colors cursor-pointer ${
              subTab === t.id
                ? 'border-[var(--unsa-primary)] text-ink-primary font-semibold'
                : 'border-transparent text-ink-muted hover:text-ink-primary'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {subTab === 'users' && (
        <div className="bg-surface-card border border-surface-border rounded-lg overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-surface-border text-xs text-ink-muted">
              <tr>
                <th className="py-3 px-3.5 font-medium">ID</th>
                <th className="py-3 px-3.5 font-medium">Nombre completo</th>
                <th className="py-3 px-3.5 font-medium">Cargo o rol</th>
                <th className="py-3 px-3.5 font-medium">Unidad orgánica</th>
                <th className="py-3 px-3.5 font-medium">Correo</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-surface-border">
              {(users || []).map((u) => (
                <tr key={u.id} className="hover:bg-surface-ground">
                  <td className="py-3 px-3.5 font-mono tabular-nums text-ink-muted">{u.id}</td>
                  <td className="py-3 px-3.5 font-medium text-ink-primary">{u.full_name}</td>
                  <td className="py-3 px-3.5 text-ink-secondary">{u.position || 'Personal UNSA'}</td>
                  <td className="py-3 px-3.5 text-ink-secondary">{u.area || 'UNSA'}</td>
                  <td className="py-3 px-3.5 font-mono text-ink-muted">{u.email}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {subTab === 'assets' && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {(assets || []).map((a) => (
            <div key={a.id} className="p-4 rounded-lg bg-surface-card border border-surface-border text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-mono font-medium text-ink-primary">{a.code}</span>
                <span className="px-2 py-0.5 rounded bg-surface-ground border border-surface-border text-[11px] font-medium text-ink-secondary">
                  {a.classification}
                </span>
              </div>
              <h2 className="font-semibold text-sm text-ink-primary">{a.name}</h2>
              <div className="text-ink-secondary">{a.description}</div>
              <div className="text-xs text-ink-muted pt-1">
                Custodio: {a.custodians} · Retención: {a.retention_period}
              </div>
            </div>
          ))}
        </div>
      )}

      {subTab === 'recipients' && (
        <div className="space-y-3">
          <form onSubmit={handleAddRecipient} className="p-3.5 rounded-lg bg-surface-card border border-surface-border flex flex-wrap gap-2 text-xs">
            <input
              type="email"
              required
              value={newRec.email}
              onChange={(e) => setNewRec({ ...newRec, email: e.target.value })}
              placeholder="correo@unsa.edu.pe"
              className="h-9 px-3 rounded-md border border-surface-control bg-surface-card"
            />
            <input
              type="text"
              required
              value={newRec.label}
              onChange={(e) => setNewRec({ ...newRec, label: e.target.value })}
              placeholder="Cargo o unidad destinataria"
              className="flex-1 min-w-[200px] h-9 px-3 rounded-md border border-surface-control bg-surface-card"
            />
            <button type="submit" className="btn-primary">
              <window.Icon name="Plus" size={14} />
              <span>Agregar destinatario</span>
            </button>
          </form>

          <div className="bg-surface-card border border-surface-border rounded-lg divide-y divide-surface-border text-xs">
            {recipients.map((r) => (
              <div key={r.id} className="px-4 py-3 flex items-center justify-between gap-2">
                <div>
                  <div className="font-medium text-ink-primary">{r.label}</div>
                  <div className="font-mono text-ink-muted">{r.email}</div>
                </div>
                <button
                  type="button"
                  onClick={() => handleToggleRecipient(r)}
                  className={`h-7 px-2.5 rounded-md border text-[11px] font-medium cursor-pointer ${
                    r.is_active ? 'bg-emerald-50 text-emerald-900 border-emerald-200' : 'bg-surface-ground text-ink-muted border-surface-border'
                  }`}
                >
                  {r.is_active ? 'Activo' : 'Inactivo'}
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === 'config' && cfg && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 items-start">
          <form onSubmit={handleSaveConfig} className="p-5 rounded-lg bg-surface-card border border-surface-border space-y-3.5 text-xs">
            <h2 className="font-semibold text-sm text-ink-primary">Parámetros institucionales y DPO</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block font-medium text-ink-primary mb-1">Entidad u organización</label>
                <input
                  type="text"
                  value={cfg.org_name || ''}
                  onChange={(e) => setCfg({ ...cfg, org_name: e.target.value })}
                  className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card"
                />
              </div>
              <div>
                <label className="block font-medium text-ink-primary mb-1">RUC</label>
                <input
                  type="text"
                  value={cfg.org_ruc || ''}
                  onChange={(e) => setCfg({ ...cfg, org_ruc: e.target.value })}
                  className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card tabular-nums"
                />
              </div>
              <div>
                <label className="block font-medium text-ink-primary mb-1">Representante legal</label>
                <input
                  type="text"
                  value={cfg.legal_rep_name || ''}
                  onChange={(e) => setCfg({ ...cfg, legal_rep_name: e.target.value })}
                  className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card"
                />
              </div>
              <div>
                <label className="block font-medium text-ink-primary mb-1">Oficial de Protección de Datos</label>
                <input
                  type="text"
                  value={cfg.dpo_name || ''}
                  onChange={(e) => setCfg({ ...cfg, dpo_name: e.target.value })}
                  className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card"
                />
              </div>
              <div>
                <label className="block font-medium text-ink-primary mb-1">Correo del DPO</label>
                <input
                  type="email"
                  value={cfg.dpo_email || ''}
                  onChange={(e) => setCfg({ ...cfg, dpo_email: e.target.value })}
                  className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card"
                />
              </div>
              <div>
                <label className="block font-medium text-ink-primary mb-1">UIT de referencia (S/)</label>
                <input
                  type="number"
                  value={cfg.uit_value_pen || 5150}
                  onChange={(e) => setCfg({ ...cfg, uit_value_pen: e.target.value })}
                  className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card tabular-nums"
                />
              </div>
            </div>
            <div className="flex justify-end pt-1">
              <button type="submit" className="btn-primary">
                <window.Icon name="Save" size={14} />
                <span>Guardar configuración</span>
              </button>
            </div>
          </form>

          {/* Respaldos de Base de Datos */}
          <div className="p-5 rounded-lg bg-surface-card border border-surface-border space-y-3.5 text-xs">
            <div>
              <h2 className="font-semibold text-sm text-ink-primary">
                Respaldos y restauración de demostración
              </h2>
              <p className="text-ink-secondary mt-1">
                Guarda un punto de restauración antes de realizar pruebas o restablece los datos iniciales de demostración.
              </p>
            </div>

            {dbInfo && (
              <div className="p-3.5 rounded-lg bg-surface-ground border border-surface-border space-y-1.5">
                <div className="truncate text-ink-secondary" title={dbInfo.db_path}>
                  <span className="font-medium text-ink-primary">Archivo activo:</span>{' '}
                  <span className="font-mono">{dbInfo.db_path}</span>
                </div>
                <div className="text-ink-secondary tabular-nums">
                  <span className="font-medium text-ink-primary">Registros:</span>{' '}
                  {dbInfo.incidents_count} incidentes · {dbInfo.corrective_actions_count} medidas correctivas · {dbInfo.actions_count} acciones ({dbInfo.db_size_kb} KB)
                </div>
                <div>
                  <span className="font-medium text-ink-primary">Último respaldo:</span>{' '}
                  {dbInfo.has_checkpoint ? (
                    <span className="text-emerald-700 font-medium tabular-nums">Guardado el {dbInfo.checkpoint_updated_at}</span>
                  ) : (
                    <span className="text-ink-muted">Sin respaldo guardado todavía</span>
                  )}
                </div>
              </div>
            )}

            <div className="flex flex-wrap gap-2 pt-1">
              <button
                type="button"
                disabled={dbBusy}
                onClick={() => handleDbAction('/api/db/checkpoint')}
                className="btn-primary btn-sm"
              >
                <window.Icon name="Save" size={14} />
                <span>Guardar respaldo actual</span>
              </button>
              <button
                type="button"
                disabled={dbBusy || !dbInfo?.has_checkpoint}
                onClick={() => handleDbAction('/api/db/restore-checkpoint')}
                className="btn-secondary btn-sm"
              >
                <window.Icon name="RotateCcw" size={14} />
                <span>Restaurar respaldo</span>
              </button>
              <button
                type="button"
                disabled={dbBusy}
                onClick={() => handleDbAction('/api/db/reset-demo-seed')}
                className="btn-secondary btn-sm border-amber-300 bg-amber-50 text-amber-950 hover:bg-amber-100"
              >
                <window.Icon name="RefreshCw" size={14} />
                <span>Restablecer datos iniciales</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
