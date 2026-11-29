// ==============================================================================
// Modales de Registro de Incidente (3 pasos) y Cambio de Estado
// ==============================================================================

window.IncidentCreateModal = function IncidentCreateModal({
  open,
  onClose,
  users,
  assets,
  controls,
  prefillData,
  prefillMeta,
  onCreated,
  showToast,
}) {
  const { useState, useEffect } = React;
  const today = new Date().toISOString().slice(0, 10);

  const initialForm = {
    title: '',
    description: '',
    incident_date: today,
    detection_date: today,
    asset_id: '',
    compromised_system: '',
    affected_url: '',
    involves_personal_data: true,
    incident_type: 'BF',
    severity: 'A',
    impact: 'A',
    iso27701_control_id: 'A.3.12',
    num_affected_subjects: 0,
    consequences_summary: '',
    assigned_to_id: '',
    initial_action_type: 'C',
    initial_action_description: '',
    initial_mc_action: '',
    source_finding_id: null,
    regla_codigo: '',
    multa_estimada_uit: 0,
    precedente_anpd: '',
    reported_by: '',
    create_mc_draft: true,
  };

  const [step, setStep] = useState(1);
  const [form, setForm] = useState(initialForm);
  const [ctrlSearch, setCtrlSearch] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setStep(1);
      const merged = { ...initialForm, ...(prefillData || {}) };
      merged.asset_id = merged.asset_id ? String(merged.asset_id) : '';
      merged.assigned_to_id = merged.assigned_to_id ? String(merged.assigned_to_id) : '';
      setForm(merged);
      setCtrlSearch('');
    }
  }, [open, prefillData]);

  if (!open) return null;

  const filteredControls = (controls || []).filter((c) => {
    if (!ctrlSearch.trim()) return true;
    const q = ctrlSearch.toLowerCase();
    return c.id.toLowerCase().includes(q) || (c.title || '').toLowerCase().includes(q);
  });

  const handleTogglePii = (val) => {
    setForm((prev) => ({
      ...prev,
      involves_personal_data: val,
      incident_type: val ? (prev.incident_type === 'IT' ? 'BF' : prev.incident_type) : 'IT',
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (step < 3) {
      setStep((s) => Math.min(3, s + 1));
      return;
    }
    if (!form.title.trim()) {
      showToast('El título del incidente es obligatorio.', 'error');
      setStep(1);
      return;
    }
    setSaving(true);
    try {
      const payload = {
        ...form,
        asset_id: form.asset_id ? parseInt(form.asset_id, 10) : null,
        assigned_to_id: form.assigned_to_id ? parseInt(form.assigned_to_id, 10) : null,
        num_affected_subjects: parseInt(form.num_affected_subjects || 0, 10),
        multa_estimada_uit: form.multa_estimada_uit ? parseFloat(form.multa_estimada_uit) : 0.0,
        source_finding_id: form.source_finding_id ? parseInt(form.source_finding_id, 10) : null,
        regla_codigo: form.regla_codigo || null,
        reported_by: form.reported_by || null,
      };
      const res = await window.PIMS_API.apiFetch('/api/incidents', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      if (res.ok) {
        const data = await res.json();
        showToast(data.mensaje || 'Incidente registrado correctamente.', 'success');
        onCreated && onCreated(data.incident);
        onClose();
      } else {
        const err = await res.json().catch(() => ({}));
        showToast(err.detail || 'Error al registrar incidente.', 'error');
      }
    } catch {
      showToast('Error de red al crear incidente.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const stepLabels = [
    { id: 1, title: 'Datos generales' },
    { id: 2, title: 'Impacto y privacidad' },
    { id: 3, title: 'Responsable y acciones' },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ backgroundColor: 'var(--modal-overlay)' }}>
      <div
        role="dialog"
        aria-label="Registrar incidente de seguridad"
        className="bg-surface-card border border-surface-border rounded-xl max-w-2xl w-full shadow-xl overflow-hidden flex flex-col max-h-[90vh] anim-modal"
      >
        {/* Cabecera */}
        <div className="px-5 py-3.5 border-b border-surface-border bg-surface-sidebar flex items-center justify-between gap-3">
          <div>
            <h3 className="font-semibold text-sm text-ink-primary">
              Registrar incidente de seguridad o brecha
            </h3>
            <div className="text-xs text-ink-muted">
              Paso {step} de 3 · {stepLabels[step - 1].title}
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Cerrar ventana"
            className="p-1.5 rounded-md text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer"
          >
            <window.Icon name="X" size={16} />
          </button>
        </div>

        {/* Pestañas de pasos */}
        <div className="grid grid-cols-3 border-b border-surface-border bg-surface-ground text-xs">
          {stepLabels.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => setStep(s.id)}
              className={`py-2.5 px-3 text-left border-b-2 transition-colors cursor-pointer ${
                step === s.id
                  ? 'border-[var(--unsa-primary)] text-ink-primary font-semibold bg-surface-card'
                  : 'border-transparent text-ink-muted hover:text-ink-primary'
              }`}
            >
              {s.title}
            </button>
          ))}
        </div>

        {prefillMeta && (
          <div className="px-5 py-3 bg-emerald-50 border-b border-emerald-200 text-emerald-950 text-xs space-y-1.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 font-semibold text-emerald-900">
                <window.Icon name="Sparkles" size={14} className="text-emerald-700" />
                <span>
                  {prefillMeta.aiEnriched ? 'Autocompletado asistido por IA' : 'Datos prellenados desde archivo'} · {prefillMeta.sourceFile}
                </span>
              </span>
              <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 border border-emerald-300 text-[11px] font-medium">
                Pendiente de confirmar
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-emerald-900/90">
              <span>Clasificación: <strong>{form.incident_type || 'BF'}</strong></span>
              <span>· Control: <strong className="font-mono">{form.iso27701_control_id || 'A.3.12'}</strong></span>
              <span>· Afectados: <strong className="tabular-nums">{form.num_affected_subjects ?? 0}</strong></span>
            </div>
            <div className="text-emerald-800">
              Revisa los 3 pasos del formulario y pulsa <strong>«Confirmar y registrar»</strong> al final para guardar el expediente.
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit} className="flex-1 overflow-y-auto p-5 space-y-4 text-xs">
          {step === 1 && (
            <>
              <div>
                <label className="block font-medium text-ink-primary mb-1.5">Título del incidente *</label>
                <input
                  type="text"
                  required
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  placeholder="Ej. Exposición temporal de actas académicas en portal docente"
                  className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                />
              </div>
              <div>
                <label className="block font-medium text-ink-primary mb-1.5">Descripción de los hechos</label>
                <textarea
                  rows={3}
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  placeholder="Detalle el vector de detección, alcance preliminar y circunstancias..."
                  className="w-full p-3 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-ink-primary mb-1.5">Fecha del incidente</label>
                  <input
                    type="date"
                    value={form.incident_date}
                    onChange={(e) => setForm({ ...form, incident_date: e.target.value })}
                    className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card text-ink-primary tabular-nums"
                  />
                </div>
                <div>
                  <label className="block font-medium text-ink-primary mb-1.5">Fecha de detección</label>
                  <input
                    type="date"
                    value={form.detection_date}
                    onChange={(e) => setForm({ ...form, detection_date: e.target.value })}
                    className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card text-ink-primary tabular-nums"
                  />
                </div>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block font-medium text-ink-primary mb-1.5">Activo institucional afectado</label>
                  <select
                    value={form.asset_id}
                    onChange={(e) => setForm({ ...form, asset_id: e.target.value })}
                    className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                  >
                    <option value="">Seleccionar activo (opcional)</option>
                    {(assets || []).map((a) => (
                      <option key={a.id} value={a.id}>[{a.code}] {a.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-ink-primary mb-1.5">Sistema o tabla comprometida</label>
                  <input
                    type="text"
                    value={form.compromised_system || ''}
                    onChange={(e) => setForm({ ...form, compromised_system: e.target.value })}
                    placeholder="Ej. Portal Docente / tabla postulantes"
                    className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                  />
                </div>
              </div>
              <div>
                <label className="block font-medium text-ink-primary mb-1.5">URL o servicio expuesto (opcional)</label>
                <input
                  type="text"
                  value={form.affected_url || ''}
                  onChange={(e) => setForm({ ...form, affected_url: e.target.value })}
                  placeholder="https://..."
                  className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                />
              </div>
            </>
          )}

          {step === 2 && (
            <>
              <div className="p-3.5 rounded-lg bg-surface-ground border border-surface-border flex items-center justify-between gap-3">
                <div>
                  <div className="font-medium text-ink-primary">¿Involucra datos personales?</div>
                  <div className="text-xs text-ink-muted">Diferencia las brechas de privacidad de los incidentes meramente técnicos.</div>
                </div>
                <label className="inline-flex items-center gap-2 cursor-pointer font-medium text-ink-primary shrink-0">
                  <input
                    type="checkbox"
                    checked={form.involves_personal_data}
                    onChange={(e) => handleTogglePii(e.target.checked)}
                    className="w-4 h-4 accent-[var(--unsa-primary)]"
                  />
                  <span>{form.involves_personal_data ? 'Sí, afecta PII' : 'No, incidente técnico'}</span>
                </label>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block font-medium text-ink-primary mb-1.5">Clasificación</label>
                  <select
                    value={form.incident_type}
                    onChange={(e) => setForm({ ...form, incident_type: e.target.value })}
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                  >
                    <option value="BF">Confidencialidad (BF)</option>
                    <option value="BI">Integridad (BI)</option>
                    <option value="BD">Disponibilidad (BD)</option>
                    <option value="PI">Principios de privacidad (PI)</option>
                    <option value="IT">Incidente técnico (IT)</option>
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-ink-primary mb-1.5">Severidad</label>
                  <select
                    value={form.severity}
                    onChange={(e) => setForm({ ...form, severity: e.target.value, impact: e.target.value })}
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                  >
                    <option value="C">Crítico</option>
                    <option value="A">Alto</option>
                    <option value="M">Medio</option>
                    <option value="B">Bajo</option>
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-ink-primary mb-1.5">Personas afectadas</label>
                  <input
                    type="number"
                    min="0"
                    value={form.num_affected_subjects}
                    onChange={(e) => setForm({ ...form, num_affected_subjects: e.target.value })}
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-ink-primary tabular-nums"
                  />
                </div>
              </div>

              <div>
                <label className="block font-medium text-ink-primary mb-1.5">Control de privacidad asociado (ISO 27701)</label>
                <input
                  type="text"
                  value={ctrlSearch}
                  onChange={(e) => setCtrlSearch(e.target.value)}
                  placeholder="Filtrar por código (ej. A.3.26) o nombre..."
                  className="w-full h-8 px-2.5 mb-1.5 rounded-md border border-surface-control bg-surface-card text-ink-primary text-xs"
                />
                <select
                  value={form.iso27701_control_id}
                  onChange={(e) => setForm({ ...form, iso27701_control_id: e.target.value })}
                  className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                >
                  {filteredControls.map((c) => (
                    <option key={c.id} value={c.id}>{c.id}: {c.title}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-medium text-ink-primary mb-1.5">Consecuencias observadas</label>
                <textarea
                  rows={2}
                  value={form.consequences_summary}
                  onChange={(e) => setForm({ ...form, consequences_summary: e.target.value })}
                  placeholder="Impacto sobre los titulares y operaciones institucionales..."
                  className="w-full p-2.5 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                />
              </div>
            </>
          )}

          {step === 3 && (
            <>
              <div>
                <label className="block font-medium text-ink-primary mb-1.5">Responsable asignado</label>
                <select
                  value={form.assigned_to_id}
                  onChange={(e) => setForm({ ...form, assigned_to_id: e.target.value })}
                  className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                >
                  <option value="">Asignar por defecto al DPO</option>
                  {(users || []).map((u) => (
                    <option key={u.id} value={u.id}>{u.full_name} ({u.position || u.area})</option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block font-medium text-ink-primary mb-1.5">Tipo de acción inicial</label>
                  <select
                    value={form.initial_action_type}
                    onChange={(e) => setForm({ ...form, initial_action_type: e.target.value })}
                    className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                  >
                    <option value="C">Contención</option>
                    <option value="R">Remediación</option>
                    <option value="M">Mitigación</option>
                  </select>
                </div>
                <div className="sm:col-span-2">
                  <label className="block font-medium text-ink-primary mb-1.5">Acción inmediata aplicada (opcional)</label>
                  <input
                    type="text"
                    value={form.initial_action_description}
                    onChange={(e) => setForm({ ...form, initial_action_description: e.target.value })}
                    placeholder="Ej. Bloqueo de endpoint y rotación de credenciales"
                    className="w-full h-9 px-3 rounded-md border border-surface-control bg-surface-card text-ink-primary"
                  />
                </div>
              </div>

              <label className="p-3.5 rounded-lg bg-surface-ground border border-surface-border flex items-center gap-2.5 cursor-pointer text-ink-primary">
                <input
                  type="checkbox"
                  checked={form.create_mc_draft}
                  onChange={(e) => setForm({ ...form, create_mc_draft: e.target.checked })}
                  className="w-4 h-4 accent-[var(--unsa-primary)]"
                />
                <span>Crear automáticamente un borrador de plan correctivo asociado</span>
              </label>
            </>
          )}

          {/* Pie de botones */}
          <div className="pt-3 border-t border-surface-border flex items-center justify-between gap-2">
            <div>
              {step > 1 && (
                <button
                  type="button"
                  onClick={() => setStep(step - 1)}
                  className="btn-secondary btn-sm"
                >
                  <window.Icon name="ChevronLeft" size={14} />
                  <span>Anterior</span>
                </button>
              )}
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setForm(initialForm);
                  setCtrlSearch('');
                  setStep(1);
                }}
                className="btn-secondary btn-sm"
              >
                <window.Icon name="Eraser" size={13} />
                <span>Limpiar</span>
              </button>
              <button type="button" onClick={onClose} className="btn-secondary btn-sm">
                Cancelar
              </button>
              {step < 3 ? (
                <button
                  key="btn-next"
                  type="button"
                  onClick={(e) => {
                    e.preventDefault();
                    setStep((s) => Math.min(3, s + 1));
                  }}
                  className="btn-primary btn-sm"
                >
                  <span>Siguiente</span>
                  <window.Icon name="ChevronRight" size={14} />
                </button>
              ) : (
                <button
                  key="btn-submit"
                  type="submit"
                  disabled={saving}
                  className="btn-primary btn-sm"
                >
                  <window.Icon name="Check" size={14} />
                  <span>{saving ? 'Guardando...' : (prefillMeta ? 'Confirmar y registrar' : 'Registrar incidente')}</span>
                </button>
              )}
            </div>
          </div>
        </form>
      </div>
    </div>
  );
};

window.StatusReasonModal = function StatusReasonModal({ modalState, onClose, onConfirm }) {
  const { useState, useEffect } = React;
  const [reason, setReason] = useState('');

  useEffect(() => {
    setReason('');
  }, [modalState?.open, modalState?.targetStatus]);

  if (!modalState?.open) return null;

  const isReopen = modalState.isReopen;
  const statusLabels = { I: 'En investigación', E: 'En mitigación', C: 'Cerrado' };
  const targetLabel = statusLabels[modalState.targetStatus] || modalState.targetStatus;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ backgroundColor: 'var(--modal-overlay)' }}>
      <div
        role="dialog"
        aria-label="Confirmar cambio de estado"
        className="bg-surface-card border border-surface-border rounded-xl max-w-md w-full p-5 space-y-4 shadow-xl anim-modal"
      >
        <div className="flex items-center justify-between gap-2">
          <div className="font-semibold text-sm text-ink-primary">
            {isReopen ? 'Reabrir expediente cerrado' : 'Confirmar cambio de estado'}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Cerrar confirmación"
            className="p-1 rounded-md text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer"
          >
            <window.Icon name="X" size={15} />
          </button>
        </div>
        <p className="text-xs text-ink-secondary leading-relaxed">
          {isReopen
            ? `Está por reabrir el expediente ${modalState.incidentCode} hacia "${targetLabel}". Indique el motivo para dejar constancia en el historial:`
            : `¿Confirma cambiar el estado de ${modalState.incidentCode} a "${targetLabel}"?`}
        </p>
        <textarea
          rows={3}
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder={isReopen ? 'Motivo obligatorio de reapertura...' : 'Observación opcional para el historial...'}
          className="w-full p-3 rounded-md border border-surface-control bg-surface-card text-xs text-ink-primary"
        />
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onClose} className="btn-secondary btn-sm">
            Cancelar
          </button>
          <button
            type="button"
            disabled={isReopen && !reason.trim()}
            onClick={() => onConfirm(reason)}
            className="btn-primary btn-sm"
          >
            Confirmar cambio
          </button>
        </div>
      </div>
    </div>
  );
};
