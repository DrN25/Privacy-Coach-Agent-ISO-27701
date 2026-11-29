// ==============================================================================
// Módulo 1: Incidentes de Seguridad y Brechas de Privacidad
// Lista maestra, expediente de evaluación, acciones, plan correctivo y evidencias
// ==============================================================================

window.IncidentsView = function IncidentsView({
  incidents,
  kpis,
  filters,
  setFilters,
  selectedIncident,
  onSelectIncident,
  activeTab,
  setActiveTab,
  users,
  assets,
  controls,
  onRefreshList,
  onRefreshDetail,
  onOpenCreateModal,
  onOpenImportModal,
  onAskAiAboutCase,
  onOpenLegalModal,
  showToast,
}) {
  const { useState, useEffect, useRef } = React;
  const { STATUS_MAP, SEVERITY_MAP, TYPE_MAP, MC_STATUS_MAP, apiFetch } = window.PIMS_API;

  const [evalForm, setEvalForm] = useState({});
  const [savingEval, setSavingEval] = useState(false);

  const [newAction, setNewAction] = useState({ action_type: 'C', responsible: '', description: '', evidence: '' });
  const [addingAction, setAddingAction] = useState(false);

  const [mcForm, setMcForm] = useState({});
  const [savingMc, setSavingMc] = useState(false);
  const [aiDraftingMc, setAiDraftingMc] = useState(false);
  const [importingDoc, setImportingDoc] = useState(false);
  const [mcNotice, setMcNotice] = useState(null);
  const [mcHighlight, setMcHighlight] = useState(false);
  const mcHighlightTimerRef = useRef(null);

  const flashMcFields = () => {
    if (mcHighlightTimerRef.current) clearTimeout(mcHighlightTimerRef.current);
    setMcHighlight(true);
    mcHighlightTimerRef.current = setTimeout(() => setMcHighlight(false), 2100);
  };

  const [statusModal, setStatusModal] = useState({ open: false, targetStatus: '', isReopen: false, incidentCode: '' });
  const [uploadingAtt, setUploadingAtt] = useState(false);
  const attInputRef = useRef(null);
  const importIncRef = useRef(null);
  const importD34Ref = useRef(null);
  const detailPanelRef = useRef(null);

  const buildEvalState = (inc) => ({
    involves_personal_data: Boolean(inc?.involves_personal_data),
    incident_type: inc?.incident_type || 'BF',
    severity: inc?.severity || 'M',
    impact: inc?.impact || 'M',
    iso27701_control_id: inc?.iso27701_control_id || 'A.3.12',
    num_affected_subjects: inc?.num_affected_subjects || 0,
    consequences_summary: inc?.consequences_summary || '',
    data_recovered_status: inc?.data_recovered_status || 'NO_APLICA',
    data_recovered_detail: inc?.data_recovered_detail || '',
    anpd_notified: Boolean(inc?.anpd_notified),
    anpd_notified_at: inc?.anpd_notified_at || '',
    anpd_official_ref: inc?.anpd_official_ref || '',
    anpd_delay_justification: inc?.anpd_delay_justification || '',
    subjects_notified: Boolean(inc?.subjects_notified),
    subjects_notified_at: inc?.subjects_notified_at || '',
    subjects_notice_channel: inc?.subjects_notice_channel || '',
  });

  const buildMcState = (inc) => {
    const mc = inc?.corrective_action || {};
    return {
      mc_code: mc.mc_code || '',
      nonconformity_desc: mc.nonconformity_desc || '',
      identified_on: mc.identified_on || inc?.detection_date || '',
      identified_by_name: mc.identified_by_name || inc?.reported_by || '',
      identified_signature: mc.identified_signature || '',
      root_cause: mc.root_cause || '',
      similar_mc_ref: mc.similar_mc_ref || '',
      action_required: mc.action_required === undefined ? true : Boolean(mc.action_required),
      action_to_implement: mc.action_to_implement || '',
      notify_who: mc.notify_who || '',
      approved_by_name: mc.approved_by_name || '',
      due_date: mc.due_date || '',
      responsible_name: mc.responsible_name || inc?.assigned_to || '',
      implemented_on: mc.implemented_on || '',
      implemented_signature: mc.implemented_signature || '',
      effectiveness_reviewed_on: mc.effectiveness_reviewed_on || '',
      effectiveness_signature: mc.effectiveness_signature || '',
      doc_changes_required: mc.doc_changes_required || '',
      doc_changes_signature: mc.doc_changes_signature || '',
      status: mc.status || 'ABIERTA',
    };
  };

  useEffect(() => {
    if (selectedIncident) {
      setEvalForm(buildEvalState(selectedIncident));
      setMcForm(buildMcState(selectedIncident));
      setMcNotice(null);
      setMcHighlight(false);
    }
  }, [selectedIncident?.id, selectedIncident?.updated_at, selectedIncident?.corrective_action?.updated_at]);

  const handleAssignUser = async (userId) => {
    if (!selectedIncident || !userId) return;
    try {
      const res = await apiFetch(`/api/incidents/${selectedIncident.id}/assign`, {
        method: 'PATCH',
        body: JSON.stringify({ assigned_to_id: parseInt(userId, 10) }),
      });
      const data = await res.json();
      if (res.ok) {
        showToast(data.mensaje || 'Responsable asignado.', 'success');
        onRefreshDetail(selectedIncident.id);
        onRefreshList();
      } else {
        showToast(data.detail || 'Error al asignar responsable.', 'error');
      }
    } catch {
      showToast('Error al asignar responsable.', 'error');
    }
  };

  const requestStatusChange = (targetStatus) => {
    if (!selectedIncident || selectedIncident.status === targetStatus) return;
    const isReopen = selectedIncident.status === 'C' && (targetStatus === 'I' || targetStatus === 'E');
    if (isReopen || targetStatus === 'C') {
      setStatusModal({
        open: true,
        targetStatus,
        isReopen,
        incidentCode: selectedIncident.incident_code,
      });
    } else {
      executeStatusChange(targetStatus, '');
    }
  };

  const executeStatusChange = async (targetStatus, reason) => {
    try {
      const res = await apiFetch(`/api/incidents/${selectedIncident.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: targetStatus, reason }),
      });
      const data = await res.json();
      if (res.ok) {
        showToast(data.mensaje || 'Estado actualizado.', 'success');
        setStatusModal({ open: false, targetStatus: '', isReopen: false, incidentCode: '' });
        onRefreshDetail(selectedIncident.id);
        onRefreshList();
      } else {
        showToast(data.detail || 'No se pudo cambiar el estado.', 'error');
      }
    } catch {
      showToast('Error al cambiar el estado.', 'error');
    }
  };

  const handleSaveEvaluation = async (e) => {
    e.preventDefault();
    setSavingEval(true);
    try {
      const res = await apiFetch(`/api/incidents/${selectedIncident.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          ...evalForm,
          num_affected_subjects: parseInt(evalForm.num_affected_subjects || 0, 10),
        }),
      });
      if (res.ok) {
        showToast('Evaluación de impacto guardada.', 'success');
        onRefreshDetail(selectedIncident.id);
        onRefreshList();
      } else {
        const data = await res.json().catch(() => ({}));
        showToast(data.detail || 'Error al guardar evaluación.', 'error');
      }
    } finally {
      setSavingEval(false);
    }
  };

  const handleAddAction = async (e) => {
    e.preventDefault();
    if (!newAction.description.trim()) return;
    setAddingAction(true);
    try {
      const res = await apiFetch(`/api/incidents/${selectedIncident.id}/actions`, {
        method: 'POST',
        body: JSON.stringify(newAction),
      });
      if (res.ok) {
        showToast('Acción registrada en el expediente.', 'success');
        setNewAction({ action_type: 'C', responsible: '', description: '', evidence: '' });
        onRefreshDetail(selectedIncident.id);
        onRefreshList();
      }
    } finally {
      setAddingAction(false);
    }
  };

  const handleSaveMc = async (e) => {
    e.preventDefault();
    setSavingMc(true);
    try {
      const res = await apiFetch(`/api/incidents/${selectedIncident.id}/corrective-action`, {
        method: 'PUT',
        body: JSON.stringify(mcForm),
      });
      const data = await res.json();
      if (res.ok) {
        setMcNotice(null);
        showToast(
          data.mensaje || 'Plan correctivo guardado',
          'success',
          'Los cambios quedaron registrados en el expediente.'
        );
        onRefreshDetail(selectedIncident.id);
        onRefreshList();
      } else {
        showToast(data.detail || 'Error al guardar el plan correctivo.', 'error');
      }
    } finally {
      setSavingMc(false);
    }
  };

  const handleAiDraftMc = async () => {
    setAiDraftingMc(true);
    try {
      const res = await apiFetch(`/api/incidents/${selectedIncident.id}/corrective-action/ai-draft`, {
        method: 'POST',
      });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.draft) {
        setMcForm((prev) => ({ ...prev, ...data.draft }));
        setMcNotice({
          source: 'Borrador asistido por IA',
          detail:
            'Se autocompletaron descripción, causa raíz, medida correctiva, partes a informar y cambios documentales. Revisa los campos resaltados y pulsa «Guardar plan correctivo».',
        });
        flashMcFields();
        showToast(
          'Borrador IA aplicado al plan',
          'success',
          'Aún no está guardado: revisa los campos resaltados y pulsa «Guardar plan correctivo».'
        );
      } else {
        showToast('No se pudo generar el borrador IA', 'error', data.detail || 'Intenta nuevamente o completa los campos manualmente.');
      }
    } catch {
      showToast('Error de red al generar borrador IA', 'error', 'Verifica que el servidor responda e intenta nuevamente.');
    } finally {
      setAiDraftingMc(false);
    }
  };

  const handleUploadAttachment = async (e) => {
    const file = e.target.files?.[0];
    if (!file || !selectedIncident) return;
    setUploadingAtt(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await apiFetch(`/api/incidents/${selectedIncident.id}/attachments`, {
        method: 'POST',
        body: fd,
      });
      if (res.ok) {
        showToast(`Evidencia '${file.name}' adjuntada.`, 'success');
        onRefreshDetail(selectedIncident.id);
      } else {
        showToast('Error al subir evidencia.', 'error');
      }
    } finally {
      setUploadingAtt(false);
      e.target.value = '';
    }
  };

  const handleImportIncidentDocx = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImportingDoc(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch('/api/incidents/import-docx', { method: 'POST', body: fd });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.draft) {
        showToast(
          'Ficha Word interpretada',
          'success',
          `Se prellenaron los 3 pasos desde '${data.filename || file.name}'. Revisa y confirma para crear el expediente.`
        );
        onOpenImportModal && onOpenImportModal(data.draft, {
          findingId: null,
          ruleCode: 'Word (.docx)',
          aiEnriched: Boolean(data.ai_enriched),
          sourceFile: data.filename || file.name,
        });
      } else {
        showToast(data.detail || 'No se pudo importar el archivo Word.', 'error');
      }
    } catch {
      showToast('Error de red al importar reporte .docx.', 'error');
    } finally {
      setImportingDoc(false);
      e.target.value = '';
    }
  };

  const handleImportD34InTab = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await fetch('/api/corrective-actions/import-docx', { method: 'POST', body: fd });
      const data = await res.json().catch(() => ({}));
      if (res.ok && data.draft) {
        const d = data.draft;
        setMcForm((prev) => ({
          ...prev,
          ...d,
          mc_code: prev.mc_code || d.mc_code || '',
        }));
        setMcNotice({
          source: `Importado desde '${file.name}'`,
          detail:
            'Los campos del formulario Word ya se cargaron en pantalla. Revisa los valores resaltados y pulsa «Guardar plan correctivo» para confirmarlos.',
        });
        flashMcFields();
        showToast(
          'Formato Word importado en el borrador',
          'success',
          'Revisa los campos resaltados y pulsa «Guardar plan correctivo».'
        );
      } else {
        showToast(data.detail || 'Formato no reconocido.', 'error');
      }
    } catch {
      showToast('Error de red al importar el formato.', 'error');
    } finally {
      e.target.value = '';
    }
  };

  const tabs = [
    { id: 'evaluacion', label: 'Evaluación de impacto' },
    { id: 'acciones', label: `Acciones (${selectedIncident?.actions?.length || 0})` },
    { id: 'mc102', label: 'Plan correctivo' },
    { id: 'evidencias', label: `Evidencias e historial (${selectedIncident?.attachments?.length || 0})` },
  ];

  const hasFilters = Boolean(
    filters.q ||
    filters.year !== 'ALL' ||
    filters.status !== 'ALL' ||
    filters.severity ||
    filters.classification ||
    filters.control_id ||
    filters.has_mc
  );

  return (
    <div className="space-y-5">
      {/* Cabecera de pantalla */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[22px] font-semibold tracking-[-0.015em] text-ink-primary leading-tight">
            Incidentes y brechas de seguridad
          </h1>
          <p className="text-xs text-ink-muted mt-1">
            Registro, evaluación de privacidad y seguimiento institucional (2023–2026)
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input ref={importIncRef} type="file" className="hidden" accept=".docx" onChange={handleImportIncidentDocx} />
          <button
            type="button"
            disabled={importingDoc}
            onClick={() => importIncRef.current?.click()}
            className="btn-secondary"
          >
            <window.Icon name="FileUp" size={15} />
            <span>{importingDoc ? 'Leyendo documento...' : 'Importar ficha (.docx)'}</span>
          </button>
          <button type="button" onClick={onOpenCreateModal} className="btn-primary">
            <window.Icon name="Plus" size={15} />
            <span>Registrar incidente</span>
          </button>
        </div>
      </div>

      {/* Tira única interactiva de métricas con acentos semánticos */}
      <div className="bg-surface-card border border-surface-border rounded-lg kpi-strip overflow-hidden">
        <button
          type="button"
          onClick={() =>
            setFilters((prev) =>
              prev.status === 'OPEN' && !prev.severity
                ? { ...prev, status: 'ALL' }
                : { ...prev, status: 'OPEN', severity: '', classification: '', has_mc: '' }
            )
          }
          title="Filtrar incidentes abiertos"
          className={`kpi-cell kpi-cell-open px-4 py-3.5 text-left transition-colors cursor-pointer ${
            filters.status === 'OPEN' && !filters.severity ? 'ring-1 ring-inset ring-sky-400' : ''
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-secondary">
              <window.Icon name="ShieldAlert" size={14} className="kpi-num-open" />
              <span>Incidentes abiertos</span>
            </span>
            <span className="px-1.5 py-0.5 rounded bg-sky-100 text-sky-900 text-[11px] font-medium whitespace-nowrap shrink-0">
              Activos
            </span>
          </div>
          <div className="text-[26px] font-semibold kpi-num-open tabular-nums mt-1.5 leading-none">
            {kpis?.abiertos ?? 0}
          </div>
          <div className="text-xs text-ink-muted mt-1.5 tabular-nums">
            Investigación: {kpis?.en_investigacion ?? 0} · Mitigación: {kpis?.en_mitigacion ?? 0} · Cerrados: {kpis?.cerrados ?? 0}
          </div>
        </button>

        <button
          type="button"
          onClick={() =>
            setFilters((prev) =>
              prev.severity === 'C' && prev.status === 'OPEN'
                ? { ...prev, severity: '', status: 'ALL' }
                : { ...prev, severity: 'C', status: 'OPEN', classification: '', has_mc: '' }
            )
          }
          title="Filtrar incidentes críticos abiertos"
          className={`kpi-cell kpi-cell-alert px-4 py-3.5 text-left transition-colors cursor-pointer ${
            filters.severity === 'C' ? 'ring-1 ring-inset ring-rose-400' : ''
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-secondary">
              <window.Icon name="AlertTriangle" size={14} className="kpi-num-alert" />
              <span>Críticos sin cierre</span>
            </span>
            <span className="px-1.5 py-0.5 rounded bg-rose-100 text-rose-900 text-[11px] font-medium whitespace-nowrap shrink-0">
              Prioridad
            </span>
          </div>
          <div className="text-[26px] font-semibold kpi-num-alert tabular-nums mt-1.5 leading-none">
            {kpis?.criticos_abiertos ?? 0}
          </div>
          <div className="text-xs text-ink-muted mt-1.5">
            Severidad crítica abiertos
          </div>
        </button>

        <button
          type="button"
          onClick={() =>
            setFilters((prev) =>
              prev.classification === 'PII_BREACH'
                ? { ...prev, classification: '' }
                : { ...prev, classification: 'PII_BREACH', status: 'ALL', severity: '', has_mc: '' }
            )
          }
          title="Filtrar brechas con datos personales"
          className={`kpi-cell kpi-cell-ok px-4 py-3.5 text-left transition-colors cursor-pointer ${
            filters.classification === 'PII_BREACH' ? 'ring-1 ring-inset ring-emerald-400' : ''
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-secondary">
              <window.Icon name="ShieldCheck" size={14} className="kpi-num-ok" />
              <span>Brechas de privacidad</span>
            </span>
            <span className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-900 text-[11px] font-medium whitespace-nowrap shrink-0">
              PII / IT
            </span>
          </div>
          <div className="text-[26px] font-semibold text-ink-primary tabular-nums mt-1.5 leading-none">
            <span className="kpi-num-ok">{kpis?.brechas_pii ?? 0}</span>
            <span className="text-sm font-normal text-ink-muted ml-1">/ {kpis?.incidentes_tecnicos ?? 0} técnicos</span>
          </div>
          <div className="text-xs text-ink-muted mt-1.5">
            Con afectación de datos personales
          </div>
        </button>

        <button
          type="button"
          onClick={() =>
            setFilters((prev) =>
              prev.has_mc === 'WITH_MC'
                ? { ...prev, has_mc: '' }
                : { ...prev, has_mc: 'WITH_MC', status: 'ALL', severity: '', classification: '' }
            )
          }
          title="Filtrar incidentes con plan correctivo"
          className={`kpi-cell kpi-cell-warn px-4 py-3.5 text-left transition-colors cursor-pointer ${
            filters.has_mc === 'WITH_MC' ? 'ring-1 ring-inset ring-amber-400' : ''
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-secondary">
              <window.Icon name="ClipboardCheck" size={14} className="kpi-num-warn" />
              <span>Planes correctivos</span>
            </span>
            <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 text-[11px] font-medium tabular-nums whitespace-nowrap shrink-0">
              {kpis?.mc_vencidas ?? 0} vencidos
            </span>
          </div>
          <div className="text-[26px] font-semibold kpi-num-warn tabular-nums mt-1.5 leading-none">
            {kpis?.mc_pendientes ?? 0}
          </div>
          <div className="text-xs text-ink-muted mt-1.5 tabular-nums">
            Planes pendientes de verificación
          </div>
        </button>
      </div>

      {/* Barra de filtros */}
      <div className="p-2.5 rounded-lg bg-surface-ground border border-surface-border flex flex-wrap items-center gap-2">
        <div className="relative flex-1 min-w-[200px]">
          <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-ink-muted pointer-events-none">
            <window.Icon name="Search" size={14} />
          </span>
          <input
            type="text"
            value={filters.q}
            onChange={(e) => setFilters({ ...filters, q: e.target.value })}
            placeholder="Buscar código, título, sistema o responsable..."
            className="w-full h-8 pl-8 pr-3 rounded-md border border-surface-control bg-surface-card text-xs text-ink-primary placeholder:text-ink-muted"
          />
        </div>
        <select
          value={filters.year}
          onChange={(e) => setFilters({ ...filters, year: e.target.value })}
          className="h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs text-ink-primary tabular-nums"
        >
          <option value="ALL">Año: Todos</option>
          <option value="2026">2026</option>
          <option value="2025">2025</option>
          <option value="2024">2024</option>
          <option value="2023">2023</option>
        </select>
        <select
          value={filters.status}
          onChange={(e) => setFilters({ ...filters, status: e.target.value })}
          className="h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs text-ink-primary"
        >
          <option value="ALL">Estado: Todos</option>
          <option value="OPEN">Abiertos</option>
          <option value="I">En investigación (I)</option>
          <option value="E">En mitigación (E)</option>
          <option value="C">Cerrado (C)</option>
        </select>
        <select
          value={filters.severity}
          onChange={(e) => setFilters({ ...filters, severity: e.target.value })}
          className="h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs text-ink-primary"
        >
          <option value="">Severidad: Todas</option>
          <option value="C">Crítico</option>
          <option value="A">Alto</option>
          <option value="M">Medio</option>
          <option value="B">Bajo</option>
        </select>
        <select
          value={filters.classification}
          onChange={(e) => setFilters({ ...filters, classification: e.target.value })}
          className="h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs text-ink-primary"
        >
          <option value="">Clasificación: Todas</option>
          <option value="PII_BREACH">Brecha de datos (BF/BI/BD)</option>
          <option value="PI">Principios de privacidad (PI)</option>
          <option value="TECH">Técnico sin PII (IT)</option>
        </select>
        <select
          value={filters.has_mc || ''}
          onChange={(e) => setFilters({ ...filters, has_mc: e.target.value })}
          className="h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs text-ink-primary"
        >
          <option value="">Plan correctivo: Todos</option>
          <option value="WITH_MC">Con plan correctivo</option>
          <option value="WITHOUT_MC">Sin plan correctivo</option>
        </select>
        {hasFilters && (
          <button
            type="button"
            onClick={() => setFilters({ q: '', year: 'ALL', status: 'ALL', severity: '', classification: '', control_id: '', has_mc: '' })}
            className="btn-secondary btn-sm text-ink-secondary"
          >
            <window.Icon name="X" size={13} />
            <span>Limpiar</span>
          </button>
        )}
      </div>

      {/* Distribución Maestra-Detalle con altura sincronizada */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        {/* Lista Maestra (Izquierda — iguala dinámicamente la altura del panel de detalle en escritorio) */}
        <section className="lg:col-span-4 relative border border-surface-border rounded-lg bg-surface-card overflow-hidden max-h-[420px] lg:max-h-none lg:min-h-[680px]">
          <div className="flex flex-col h-full lg:absolute lg:inset-0">
            <div className="px-3.5 py-2.5 border-b border-surface-border bg-surface-sidebar flex items-center justify-between gap-2 shrink-0">
              <h2 className="text-[13px] font-semibold text-ink-primary">
                Expedientes ({incidents.length})
              </h2>
              <span className="text-xs text-ink-muted">Orden cronológico</span>
            </div>

            <div className="flex-1 overflow-y-auto divide-y divide-surface-border min-h-0">
              {incidents.length === 0 ? (
                <div className="p-6 text-center text-xs text-ink-muted">
                  No hay incidentes que coincidan con los filtros aplicados.
                </div>
              ) : (
                incidents.map((inc) => {
                  const active = selectedIncident?.id === inc.id;
                  const st = STATUS_MAP[inc.status] || STATUS_MAP.I;
                  const sv = SEVERITY_MAP[inc.severity] || SEVERITY_MAP.M;
                  return (
                    <button
                      key={inc.id}
                      type="button"
                      onClick={() => {
                        onSelectIncident(inc.id);
                        if (window.innerWidth < 1024) {
                          detailPanelRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
                        }
                      }}
                      className={`w-full text-left px-3.5 py-3 transition-colors cursor-pointer ${
                        active
                          ? 'bg-[var(--active-card-bg)]'
                          : 'bg-surface-card hover:bg-surface-ground'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <span className="font-mono text-xs font-medium text-ink-primary">
                          {inc.incident_code}
                        </span>
                        <div className="flex items-center gap-1 shrink-0">
                          <span className={`px-1.5 py-0.5 rounded border text-[11px] font-medium ${sv.cls}`}>
                            {sv.label}
                          </span>
                          <span className={`px-1.5 py-0.5 rounded border text-[11px] font-medium ${st.cls}`}>
                            {st.short}
                          </span>
                        </div>
                      </div>
                      <div className="text-[13px] font-medium text-ink-primary line-clamp-2 leading-snug mb-1.5">
                        {inc.title}
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-ink-muted">
                        <span className="inline-flex items-center gap-1.5">
                          <span
                            className={`w-1.5 h-1.5 rounded-full ${
                              inc.involves_personal_data ? 'bg-rose-600' : 'bg-slate-400'
                            }`}
                          />
                          <span>{inc.involves_personal_data ? 'Datos personales' : 'Técnico'}</span>
                          {inc.mc_code && <span className="text-ink-secondary">· Plan</span>}
                        </span>
                        <span className="truncate max-w-[140px]">{inc.assigned_to || 'Sin asignar'}</span>
                      </div>
                    </button>
                  );
                })
              )}
            </div>
          </div>
        </section>

        {/* Expediente Detalle (Derecha) */}
        <section
          ref={detailPanelRef}
          className="lg:col-span-8 bg-surface-card border border-surface-border rounded-lg overflow-hidden flex flex-col lg:min-h-[680px]"
        >
          {!selectedIncident ? (
            <div className="flex-1 flex flex-col items-center justify-center p-10 text-center text-xs text-ink-muted gap-2">
              <window.Icon name="FileText" size={22} className="text-ink-muted" />
              <span>Selecciona un expediente de la lista para revisar su detalle.</span>
            </div>
          ) : (
            <div className="flex-1 flex flex-col">
              {/* Cabecera del Expediente */}
              <div className="p-4 sm:px-5 border-b border-surface-border bg-surface-sidebar space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2 mb-1.5">
                      <span className="font-mono text-xs font-medium text-ink-primary">
                        {selectedIncident.incident_code}
                      </span>
                      <button
                        type="button"
                        onClick={() => onOpenLegalModal('iso27701', selectedIncident.iso27701_control_id)}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-surface-card hover:bg-surface-elevated text-ink-primary border border-surface-control text-[11px] font-medium cursor-pointer"
                        title="Consultar detalle normativo del control"
                      >
                        <window.Icon name="Scale" size={12} className="text-[var(--unsa-primary)]" />
                        <span className="font-mono">{selectedIncident.iso27701_control_id}</span>
                      </button>
                      <span className={`px-2 py-0.5 rounded border text-[11px] font-medium ${(TYPE_MAP[selectedIncident.incident_type] || TYPE_MAP.BF).cls}`}>
                        {(TYPE_MAP[selectedIncident.incident_type] || TYPE_MAP.BF).label}
                      </span>
                    </div>
                    <h2 className="text-base font-semibold text-ink-primary leading-snug">
                      {selectedIncident.title}
                    </h2>
                    <div className="text-xs text-ink-muted mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 tabular-nums">
                      <span>Detección: {selectedIncident.detection_date}</span>
                      <span>· Activo: {selectedIncident.compromised_system || 'No especificado'}</span>
                      {selectedIncident.resolved_date && (
                        <span>· Cierre: {selectedIncident.resolved_date}</span>
                      )}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2 shrink-0">
                    <button
                      type="button"
                      onClick={() => onAskAiAboutCase(selectedIncident, activeTab)}
                      className="btn-primary btn-sm"
                    >
                      <window.Icon name="MessageSquareText" size={14} />
                      <span>Consultar al asistente</span>
                    </button>
                    <a
                      href={`/api/incidents/${selectedIncident.id}/export-docx`}
                      className="btn-secondary btn-sm"
                    >
                      <window.Icon name="FileDown" size={14} />
                      <span>Expediente (.docx)</span>
                    </a>
                    <a
                      href={`/api/incidents/${selectedIncident.id}/export-dictamen`}
                      target="_blank"
                      rel="noreferrer"
                      className="btn-secondary btn-sm"
                      title="Ver ficha en texto plano"
                    >
                      <window.Icon name="FileText" size={14} />
                      <span>.txt</span>
                    </a>
                  </div>
                </div>

                {/* Asignación y Cambio de Estado */}
                <div className="flex flex-wrap items-center justify-between gap-3 pt-2.5 border-t border-surface-border text-xs">
                  <div className="flex items-center gap-2">
                    <label htmlFor="assign-user" className="text-xs text-ink-muted">Responsable:</label>
                    <select
                      id="assign-user"
                      value={(users.find((u) => selectedIncident.assigned_to && (u.full_name === selectedIncident.assigned_to || selectedIncident.assigned_to.includes(u.full_name)))?.id) || ''}
                      onChange={(e) => handleAssignUser(e.target.value)}
                      className="h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs text-ink-primary"
                    >
                      <option value="">{selectedIncident.assigned_to || 'Seleccionar...'}</option>
                      {users.map((u) => (
                        <option key={u.id} value={u.id}>{u.full_name} ({u.area})</option>
                      ))}
                    </select>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-xs text-ink-muted mr-1">Estado:</span>
                    {['I', 'E', 'C'].map((stKey) => {
                      const active = selectedIncident.status === stKey;
                      return (
                        <button
                          key={stKey}
                          type="button"
                          onClick={() => requestStatusChange(stKey)}
                          className={`h-7 px-2.5 rounded-md border text-xs font-medium cursor-pointer transition-colors ${
                            active
                              ? 'bg-[var(--unsa-primary)] text-white border-[var(--unsa-primary)] font-semibold'
                              : 'bg-surface-card text-ink-secondary border-surface-control hover:text-ink-primary'
                          }`}
                        >
                          {STATUS_MAP[stKey].label} ({stKey})
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Avance del ciclo de vida */}
                <div className="flex flex-wrap items-center gap-1.5 pt-2 border-t border-surface-border text-xs">
                  {[
                    { label: 'Registro', done: true },
                    { label: 'Evaluación', done: Boolean(selectedIncident.iso27701_control_id) },
                    { label: `Acciones (${selectedIncident.actions?.length || 0})`, done: (selectedIncident.actions?.length || 0) > 0 },
                    { label: 'Plan correctivo', done: Boolean(selectedIncident.corrective_action) },
                    { label: 'Cierre', done: selectedIncident.status === 'C' },
                  ].map((stItem, idx) => (
                    <span
                      key={idx}
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[11px] font-medium ${
                        stItem.done
                          ? 'bg-emerald-50 text-emerald-900 border-emerald-200'
                          : 'bg-surface-card text-ink-muted border-surface-border'
                      }`}
                    >
                      <window.Icon
                        name={stItem.done ? 'CheckCircle2' : 'Circle'}
                        size={12}
                        className={stItem.done ? 'text-emerald-700' : 'text-ink-muted'}
                      />
                      <span>{stItem.label}</span>
                    </span>
                  ))}
                </div>
              </div>

              {/* Pestañas del Expediente */}
              <div className="flex overflow-x-auto border-b border-surface-border bg-surface-card px-4 sm:px-5 gap-6 text-[13px]">
                {tabs.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setActiveTab(t.id)}
                    className={`py-2.5 whitespace-nowrap border-b-2 transition-colors cursor-pointer ${
                      activeTab === t.id
                        ? 'border-[var(--unsa-primary)] text-ink-primary font-semibold'
                        : 'border-transparent text-ink-muted hover:text-ink-primary'
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              {/* Contenido por Pestaña */}
              <div key={`${selectedIncident.id}-${activeTab}`} className="p-4 sm:p-5 text-xs flex-1 overflow-y-auto anim-settle">
                {activeTab === 'evaluacion' && (
                  <form onSubmit={handleSaveEvaluation} className="space-y-4">
                    <div className="p-3.5 rounded-lg bg-surface-ground border border-surface-border text-ink-secondary leading-relaxed">
                      <div className="font-semibold text-ink-primary mb-1">Descripción de los hechos</div>
                      <div>{selectedIncident.description}</div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">¿Afecta datos personales?</label>
                        <select
                          value={evalForm.involves_personal_data ? '1' : '0'}
                          onChange={(e) => setEvalForm({ ...evalForm, involves_personal_data: e.target.value === '1' })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        >
                          <option value="1">Sí, involucra PII</option>
                          <option value="0">No, incidente técnico</option>
                        </select>
                      </div>
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Clasificación</label>
                        <select
                          value={evalForm.incident_type || 'BF'}
                          onChange={(e) => setEvalForm({ ...evalForm, incident_type: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        >
                          <option value="BF">Confidencialidad (BF)</option>
                          <option value="BI">Integridad (BI)</option>
                          <option value="BD">Disponibilidad (BD)</option>
                          <option value="PI">Principios de privacidad (PI)</option>
                          <option value="IT">Incidente técnico (IT)</option>
                        </select>
                      </div>
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Severidad</label>
                        <select
                          value={evalForm.severity || 'M'}
                          onChange={(e) => setEvalForm({ ...evalForm, severity: e.target.value, impact: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        >
                          <option value="C">Crítico</option>
                          <option value="A">Alto</option>
                          <option value="M">Medio</option>
                          <option value="B">Bajo</option>
                        </select>
                      </div>
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Personas afectadas</label>
                        <input
                          type="number"
                          min="0"
                          value={evalForm.num_affected_subjects ?? 0}
                          onChange={(e) => setEvalForm({ ...evalForm, num_affected_subjects: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs tabular-nums"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Control ISO/IEC 27701</label>
                        <select
                          value={evalForm.iso27701_control_id || 'A.3.12'}
                          onChange={(e) => setEvalForm({ ...evalForm, iso27701_control_id: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        >
                          {controls.map((c) => (
                            <option key={c.id} value={c.id}>{c.id}: {c.title}</option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Estado de recuperación de datos</label>
                        <select
                          value={evalForm.data_recovered_status || 'NO_APLICA'}
                          onChange={(e) => setEvalForm({ ...evalForm, data_recovered_status: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        >
                          <option value="RECUPERADO_TOTAL">Recuperado totalmente</option>
                          <option value="RECUPERADO_PARCIAL">Recuperado parcialmente</option>
                          <option value="NO_RECUPERADO">No recuperado / Expuesto</option>
                          <option value="NO_APLICA">No aplica</option>
                        </select>
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Consecuencias identificadas</label>
                        <textarea
                          rows={2}
                          value={evalForm.consequences_summary || ''}
                          onChange={(e) => setEvalForm({ ...evalForm, consequences_summary: e.target.value })}
                          className="w-full p-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        />
                      </div>
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Detalle de recuperación y contención</label>
                        <textarea
                          rows={2}
                          value={evalForm.data_recovered_detail || ''}
                          onChange={(e) => setEvalForm({ ...evalForm, data_recovered_detail: e.target.value })}
                          className="w-full p-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        />
                      </div>
                    </div>

                    {/* Registro de comunicaciones */}
                    <div className="p-3.5 rounded-lg bg-surface-ground border border-surface-border space-y-3">
                      <div className="font-semibold text-xs text-ink-primary">
                        Registro documental de notificaciones
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
                        <label className="flex items-center gap-2 cursor-pointer h-8">
                          <input
                            type="checkbox"
                            checked={Boolean(evalForm.anpd_notified)}
                            onChange={(e) => setEvalForm({ ...evalForm, anpd_notified: e.target.checked })}
                            className="w-4 h-4 accent-[var(--unsa-primary)]"
                          />
                          <span>Autoridad notificada (ANPD)</span>
                        </label>
                        <div>
                          <label className="block text-xs text-ink-muted mb-1">Fecha y hora de oficio</label>
                          <input
                            type="text"
                            value={evalForm.anpd_notified_at || ''}
                            onChange={(e) => setEvalForm({ ...evalForm, anpd_notified_at: e.target.value })}
                            placeholder="YYYY-MM-DD HH:MM"
                            className="w-full h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs tabular-nums"
                          />
                        </div>
                        <div>
                          <label className="block text-xs text-ink-muted mb-1">Nro. de oficio o expediente</label>
                          <input
                            type="text"
                            value={evalForm.anpd_official_ref || ''}
                            onChange={(e) => setEvalForm({ ...evalForm, anpd_official_ref: e.target.value })}
                            placeholder="Oficio N° ..."
                            className="w-full h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                          />
                        </div>
                      </div>
                      <div>
                        <label className="block text-xs text-ink-muted mb-1">Observación o sustento de comunicación</label>
                        <input
                          type="text"
                          value={evalForm.anpd_delay_justification || ''}
                          onChange={(e) => setEvalForm({ ...evalForm, anpd_delay_justification: e.target.value })}
                          placeholder="Motivo de demora o nota de no aplicabilidad..."
                          className="w-full h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        />
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end pt-2 border-t border-surface-border">
                        <label className="flex items-center gap-2 cursor-pointer h-8">
                          <input
                            type="checkbox"
                            checked={Boolean(evalForm.subjects_notified)}
                            onChange={(e) => setEvalForm({ ...evalForm, subjects_notified: e.target.checked })}
                            className="w-4 h-4 accent-[var(--unsa-primary)]"
                          />
                          <span>Titulares comunicados</span>
                        </label>
                        <div>
                          <label className="block text-xs text-ink-muted mb-1">Fecha de aviso a titulares</label>
                          <input
                            type="text"
                            value={evalForm.subjects_notified_at || ''}
                            onChange={(e) => setEvalForm({ ...evalForm, subjects_notified_at: e.target.value })}
                            className="w-full h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs tabular-nums"
                          />
                        </div>
                        <div>
                          <label className="block text-xs text-ink-muted mb-1">Canal utilizado</label>
                          <input
                            type="text"
                            value={evalForm.subjects_notice_channel || ''}
                            onChange={(e) => setEvalForm({ ...evalForm, subjects_notice_channel: e.target.value })}
                            placeholder="Correo, comunicado oficial..."
                            className="w-full h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                          />
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          setEvalForm(buildEvalState(selectedIncident));
                          showToast('Cambios descartados en evaluación.', 'info');
                        }}
                        className="btn-secondary"
                      >
                        <window.Icon name="RotateCcw" size={14} />
                        <span>Descartar cambios</span>
                      </button>
                      <button type="submit" disabled={savingEval} className="btn-primary">
                        <window.Icon name="Save" size={14} />
                        <span>{savingEval ? 'Guardando...' : 'Guardar evaluación'}</span>
                      </button>
                    </div>
                  </form>
                )}

                {activeTab === 'acciones' && (
                  <div className="space-y-4">
                    <div className="space-y-2">
                      {(selectedIncident.actions || []).length === 0 ? (
                        <div className="p-4 rounded-lg bg-amber-50 border border-amber-200 text-amber-950 text-xs">
                          No hay acciones registradas todavía. Agrega al menos una acción de contención, remediación o mitigación antes de cerrar el expediente.
                        </div>
                      ) : (
                        selectedIncident.actions.map((a) => (
                          <div key={a.id} className="p-3.5 rounded-lg border border-surface-border bg-surface-ground">
                            <div className="flex flex-wrap items-center justify-between gap-2 text-xs mb-1">
                              <span className="px-2 py-0.5 rounded bg-surface-card border border-surface-border font-medium text-ink-primary">
                                {a.action_type === 'C' ? 'Contención' : a.action_type === 'R' ? 'Remediación' : 'Mitigación'}
                              </span>
                              <span className="text-ink-muted tabular-nums">{a.action_date} · {a.responsible}</span>
                            </div>
                            <div className="text-ink-primary leading-relaxed">{a.description}</div>
                            {a.evidence && <div className="text-xs text-ink-muted mt-1">Evidencia: {a.evidence}</div>}
                          </div>
                        ))
                      )}
                    </div>

                    <form onSubmit={handleAddAction} className="p-4 rounded-lg border border-surface-border bg-surface-card space-y-3">
                      <div className="font-semibold text-sm text-ink-primary">Registrar nueva acción</div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <select
                          value={newAction.action_type}
                          onChange={(e) => setNewAction({ ...newAction, action_type: e.target.value })}
                          className="h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        >
                          <option value="C">Contención</option>
                          <option value="R">Remediación técnica o legal</option>
                          <option value="M">Mitigación organizativa</option>
                        </select>
                        <input
                          type="text"
                          value={newAction.responsible}
                          onChange={(e) => setNewAction({ ...newAction, responsible: e.target.value })}
                          placeholder="Responsable (opcional, toma auditor activo)"
                          className="h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        />
                      </div>
                      <textarea
                        rows={2}
                        required
                        value={newAction.description}
                        onChange={(e) => setNewAction({ ...newAction, description: e.target.value })}
                        placeholder="Descripción de la medida aplicada..."
                        className="w-full p-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                      />
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <input
                          type="text"
                          value={newAction.evidence}
                          onChange={(e) => setNewAction({ ...newAction, evidence: e.target.value })}
                          placeholder="Referencia o evidencia (ticket, commit, oficio)"
                          className="flex-1 min-w-[200px] h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        />
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => setNewAction({ action_type: 'C', responsible: '', description: '', evidence: '' })}
                            className="btn-secondary"
                          >
                            <window.Icon name="Eraser" size={14} />
                            <span>Limpiar</span>
                          </button>
                          <button type="submit" disabled={addingAction} className="btn-primary">
                            <window.Icon name="Plus" size={14} />
                            <span>{addingAction ? 'Agregando...' : 'Agregar acción'}</span>
                          </button>
                        </div>
                      </div>
                    </form>

                    {(selectedIncident.security_logs || []).length > 0 && (
                      <div className="space-y-2 pt-3 border-t border-surface-border">
                        <div className="font-semibold text-xs text-ink-primary">
                          Eventos técnicos asociados al activo
                        </div>
                        {selectedIncident.security_logs.map((log) => (
                          <div key={log.id} className="p-2.5 rounded-md bg-surface-ground border border-surface-border text-xs flex flex-wrap justify-between gap-2">
                            <span><strong>{log.action}</strong> · {log.module} ({log.username})</span>
                            <span className="font-mono text-ink-muted tabular-nums">{log.ip_address} · {log.created_at}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {activeTab === 'mc102' && (
                  <form onSubmit={handleSaveMc} className="space-y-3.5">
                    <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-surface-border">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-sm text-ink-primary">
                          Plan de medida correctiva
                        </span>
                        <span className="font-mono text-xs text-ink-muted">
                          {mcForm.mc_code || 'Nuevo borrador'}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <input ref={importD34Ref} type="file" className="hidden" accept=".docx" onChange={handleImportD34InTab} />
                        <button
                          type="button"
                          onClick={() => importD34Ref.current?.click()}
                          className="btn-secondary btn-sm"
                        >
                          <window.Icon name="FileUp" size={14} />
                          <span>Importar formato (.docx)</span>
                        </button>
                        <button
                          type="button"
                          onClick={handleAiDraftMc}
                          disabled={aiDraftingMc}
                          className="btn-secondary btn-sm"
                        >
                          <window.Icon name="Sparkles" size={14} className="text-[var(--unsa-primary)]" />
                          <span>{aiDraftingMc ? 'Generando...' : 'Borrador IA'}</span>
                        </button>
                        <a
                          href={`/api/incidents/${selectedIncident.id}/corrective-action/export-docx`}
                          className="btn-secondary btn-sm"
                        >
                          <window.Icon name="FileDown" size={14} />
                          <span>Descargar (.docx)</span>
                        </a>
                      </div>
                    </div>

                    {aiDraftingMc && (
                      <div className="p-3 rounded-lg bg-surface-ground border border-surface-border text-ink-primary text-xs flex items-center gap-2.5 anim-settle">
                        <window.Icon name="Loader2" size={15} className="animate-spin text-[var(--unsa-primary)] shrink-0" />
                        <div className="space-y-0.5">
                          <div className="font-semibold">Generando borrador asistido por IA…</div>
                          <div className="text-ink-secondary leading-snug">
                            Analizando el incidente y su control aplicable para proponer causa raíz y remediación (puede tomar 15–45 s).
                          </div>
                        </div>
                      </div>
                    )}

                    {!aiDraftingMc && mcNotice && (
                      <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-emerald-950 text-xs flex items-start justify-between gap-3 anim-settle">
                        <div className="flex items-start gap-2 min-w-0">
                          <window.Icon name="Sparkles" size={15} className="text-emerald-700 mt-0.5 shrink-0" />
                          <div className="space-y-0.5">
                            <div className="font-semibold text-emerald-900">{mcNotice.source}</div>
                            <div className="text-emerald-800 leading-snug">{mcNotice.detail}</div>
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => setMcNotice(null)}
                          aria-label="Ocultar aviso"
                          className="p-1 rounded text-emerald-800 hover:bg-emerald-100 cursor-pointer shrink-0"
                        >
                          <window.Icon name="X" size={14} />
                        </button>
                      </div>
                    )}

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Estado del plan</label>
                        <select
                          value={mcForm.status || 'ABIERTA'}
                          onChange={(e) => setMcForm({ ...mcForm, status: e.target.value })}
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
                          value={mcForm.due_date || ''}
                          onChange={(e) => setMcForm({ ...mcForm, due_date: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs tabular-nums"
                        />
                      </div>
                      <div className="flex items-end pb-2">
                        <label className="flex items-center gap-2 cursor-pointer font-medium text-ink-primary">
                          <input
                            type="checkbox"
                            checked={Boolean(mcForm.action_required)}
                            onChange={(e) => setMcForm({ ...mcForm, action_required: e.target.checked })}
                            className="w-4 h-4 accent-[var(--unsa-primary)]"
                          />
                          <span>Requiere acción correctiva</span>
                        </label>
                      </div>
                    </div>

                    <div>
                      <label className="block font-medium text-ink-primary mb-1">Descripción de la no conformidad</label>
                      <textarea
                        rows={2}
                        value={mcForm.nonconformity_desc || ''}
                        onChange={(e) => setMcForm({ ...mcForm, nonconformity_desc: e.target.value })}
                        className={`w-full p-2.5 rounded-md border border-surface-control bg-surface-card text-xs ${mcHighlight ? 'field-autofilled' : ''}`}
                      />
                    </div>
                    <div>
                      <label className="block font-medium text-ink-primary mb-1">Análisis de causa raíz</label>
                      <textarea
                        rows={2}
                        value={mcForm.root_cause || ''}
                        onChange={(e) => setMcForm({ ...mcForm, root_cause: e.target.value })}
                        className={`w-full p-2.5 rounded-md border border-surface-control bg-surface-card text-xs ${mcHighlight ? 'field-autofilled' : ''}`}
                      />
                    </div>
                    <div>
                      <label className="block font-medium text-ink-primary mb-1">Medida correctiva a implementar</label>
                      <textarea
                        rows={3}
                        value={mcForm.action_to_implement || ''}
                        onChange={(e) => setMcForm({ ...mcForm, action_to_implement: e.target.value })}
                        className={`w-full p-2.5 rounded-md border border-surface-control bg-surface-card text-xs ${mcHighlight ? 'field-autofilled' : ''}`}
                      />
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Responsable</label>
                        <input
                          type="text"
                          value={mcForm.responsible_name || ''}
                          onChange={(e) => setMcForm({ ...mcForm, responsible_name: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        />
                      </div>
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Aprobado por</label>
                        <input
                          type="text"
                          value={mcForm.approved_by_name || ''}
                          onChange={(e) => setMcForm({ ...mcForm, approved_by_name: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        />
                      </div>
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Partes a informar</label>
                        <input
                          type="text"
                          value={mcForm.notify_who || ''}
                          onChange={(e) => setMcForm({ ...mcForm, notify_who: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        />
                      </div>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Fecha de implementación</label>
                        <input
                          type="date"
                          value={mcForm.implemented_on || ''}
                          onChange={(e) => setMcForm({ ...mcForm, implemented_on: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs tabular-nums"
                        />
                      </div>
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Revisión de eficacia</label>
                        <input
                          type="date"
                          value={mcForm.effectiveness_reviewed_on || ''}
                          onChange={(e) => setMcForm({ ...mcForm, effectiveness_reviewed_on: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs tabular-nums"
                        />
                      </div>
                      <div>
                        <label className="block font-medium text-ink-primary mb-1">Cambios documentales requeridos</label>
                        <input
                          type="text"
                          value={mcForm.doc_changes_required || ''}
                          onChange={(e) => setMcForm({ ...mcForm, doc_changes_required: e.target.value })}
                          className="w-full h-9 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs"
                        />
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
                      <button
                        type="button"
                        onClick={() => {
                          setMcForm((prev) => ({
                            ...prev,
                            nonconformity_desc: '',
                            root_cause: '',
                            action_to_implement: '',
                            responsible_name: '',
                            approved_by_name: '',
                            notify_who: '',
                            due_date: '',
                            implemented_on: '',
                            effectiveness_reviewed_on: '',
                            doc_changes_required: '',
                          }));
                          showToast('Campos del plan vaciados.', 'info');
                        }}
                        className="btn-secondary"
                      >
                        <window.Icon name="Eraser" size={14} />
                        <span>Limpiar campos</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setMcForm(buildMcState(selectedIncident));
                          showToast('Valores restaurados desde el último guardado.', 'info');
                        }}
                        className="btn-secondary"
                      >
                        <window.Icon name="RotateCcw" size={14} />
                        <span>Restaurar</span>
                      </button>
                      <button type="submit" disabled={savingMc} className="btn-primary">
                        <window.Icon name="Save" size={14} />
                        <span>{savingMc ? 'Guardando...' : 'Guardar plan correctivo'}</span>
                      </button>
                    </div>
                  </form>
                )}

                {activeTab === 'evidencias' && (
                  <div className="space-y-4">
                    <div className="flex items-center justify-between gap-2">
                      <div className="font-semibold text-sm text-ink-primary">Evidencias adjuntas</div>
                      <div>
                        <input ref={attInputRef} type="file" className="hidden" onChange={handleUploadAttachment} />
                        <button
                          type="button"
                          onClick={() => attInputRef.current?.click()}
                          disabled={uploadingAtt}
                          className="btn-primary btn-sm"
                        >
                          <window.Icon name="Paperclip" size={14} />
                          <span>{uploadingAtt ? 'Subiendo...' : 'Adjuntar evidencia'}</span>
                        </button>
                      </div>
                    </div>

                    {(selectedIncident.attachments || []).length === 0 ? (
                      <div className="p-4 rounded-lg border border-dashed border-surface-control text-center text-xs text-ink-muted">
                        No se han adjuntado archivos de evidencia a este expediente.
                      </div>
                    ) : (
                      <div className="border border-surface-border rounded-lg divide-y divide-surface-border">
                        {selectedIncident.attachments.map((att) => (
                          <div key={att.id} className="px-3.5 py-2.5 flex items-center justify-between gap-2 bg-surface-card">
                            <div className="min-w-0">
                              <div className="font-mono font-medium text-ink-primary truncate">{att.file_name}</div>
                              <div className="text-xs text-ink-muted tabular-nums">Subido el {att.uploaded_at}</div>
                            </div>
                            <a href={`/api/attachments/${att.id}/download`} className="btn-secondary btn-sm shrink-0">
                              <window.Icon name="Download" size={13} />
                              <span>Descargar</span>
                            </a>
                          </div>
                        ))}
                      </div>
                    )}

                    <div className="pt-3 border-t border-surface-border space-y-2.5">
                      <div className="font-semibold text-sm text-ink-primary">Historial de cambios del expediente</div>
                      <div className="border border-surface-border rounded-lg divide-y divide-surface-border bg-surface-ground">
                        {(selectedIncident.historial || []).map((h) => (
                          <div key={h.id} className="p-3 text-xs">
                            <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                              <span className="inline-flex items-center gap-1.5 font-medium text-ink-primary">
                                <span className="w-1.5 h-1.5 rounded-full bg-[var(--unsa-primary)]" />
                                <span>{h.event_type} · {h.actor}</span>
                              </span>
                              <span className="text-ink-muted tabular-nums">{h.changed_at}</span>
                            </div>
                            <div className="text-ink-secondary pl-3">{h.description}</div>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </section>
      </div>

      <window.StatusReasonModal
        modalState={statusModal}
        onClose={() => setStatusModal({ open: false, targetStatus: '', isReopen: false, incidentCode: '' })}
        onConfirm={(reason) => executeStatusChange(statusModal.targetStatus, reason)}
      />
    </div>
  );
};
