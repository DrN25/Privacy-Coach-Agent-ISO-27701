// ==============================================================================
// App Shell — Plataforma de Auditoría y Gestión de Privacidad (UNSA)
// Arquitectura Framed Sheet · Navegación Lateral Estandarizada + Consultor IA
// ==============================================================================

const { useState, useEffect, useCallback, useRef } = React;

const DEFAULT_FILTERS = {
  q: '',
  year: 'ALL',
  status: 'ALL',
  severity: '',
  classification: '',
  control_id: '',
  has_mc: '',
};

function App() {
  const [activeModule, setActiveModule] = useState('incidentes');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const [theme, setTheme] = useState(() => {
    const saved = localStorage.getItem('pims_unsa_theme');
    return saved === 'sillar' ? 'sillar-lacre' : saved || 'sillar-lacre';
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('pims_unsa_theme', theme);
  }, [theme]);

  const [actorId, setActorIdState] = useState(() => window.PIMS_API.getActorId());
  const handleSelectActor = (newId) => {
    const parsed = parseInt(newId, 10);
    setActorIdState(parsed);
    window.PIMS_API.setActorId(parsed);
  };

  // Estado compartido
  const [incidents, setIncidents] = useState([]);
  const [kpis, setKpis] = useState({});
  const [filters, setFilters] = useState(DEFAULT_FILTERS);
  const [selectedIncident, setSelectedIncident] = useState(null);
  const selectedIdRef = useRef(null);
  selectedIdRef.current = selectedIncident?.id || null;
  const [activeTab, setActiveTab] = useState('evaluacion');

  const [users, setUsers] = useState([]);
  const [assets, setAssets] = useState([]);
  const [controls, setControls] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [controlsInitialTab, setControlsInitialTab] = useState('controls');

  // Modales y panel asistente
  const [createModalOpen, setCreateModalOpen] = useState(false);
  const [createModalPrefill, setCreateModalPrefill] = useState({ data: null, meta: null });
  const [inspectorRefreshKey, setInspectorRefreshKey] = useState(0);
  const [chatDrawerOpen, setChatDrawerOpen] = useState(false);
  const [chatMessages, setChatMessages] = useState([]);
  const [chatInput, setChatInput] = useState('');
  const [chatLoading, setChatLoading] = useState(false);

  const [legalModal, setLegalModal] = useState({ open: false, loading: false, tipo: '', data: null });
  const [inspectDocModal, setInspectDocModal] = useState({ open: false, loading: false, data: null });
  const [toast, setToast] = useState({ visible: false, id: 0, message: '', detail: '', type: 'info' });
  const toastTimerRef = useRef(null);

  const showToast = useCallback((message, type = 'info', detail = '') => {
    if (toastTimerRef.current) clearTimeout(toastTimerRef.current);
    const id = Date.now();
    setToast({ visible: true, id, message, detail, type });
    toastTimerRef.current = setTimeout(() => {
      setToast((prev) => (prev.id === id ? { ...prev, visible: false } : prev));
    }, 5200);
  }, []);

  const fetchLegalReference = useCallback(async (tipo, refId) => {
    setLegalModal({ open: true, loading: true, tipo, data: null });
    try {
      const res = await fetch(`/api/legal-reference/${tipo}/${encodeURIComponent(refId)}`);
      if (res.ok) {
        setLegalModal({ open: true, loading: false, tipo, data: await res.json() });
      } else {
        showToast('Referencia normativa no encontrada.', 'error');
        setLegalModal({ open: false, loading: false, tipo: '', data: null });
      }
    } catch {
      setLegalModal({ open: false, loading: false, tipo: '', data: null });
    }
  }, [showToast]);

  useEffect(() => {
    window.fetchLegalRefGlobal = fetchLegalReference;
    window.__triggerLegalRefModal = fetchLegalReference;
    return () => {
      window.fetchLegalRefGlobal = null;
      window.__triggerLegalRefModal = null;
    };
  }, [fetchLegalReference]);

  const loadIncidentDetail = useCallback(async (id) => {
    if (!id) return null;
    try {
      const res = await fetch(`/api/incidents/${id}`, { cache: 'no-store' });
      if (res.ok) {
        const detail = await res.json();
        setSelectedIncident(detail);
        return detail;
      }
      const err = await res.json().catch(() => ({}));
      showToast(err.detail || 'No se pudo cargar el expediente del incidente.', 'error');
    } catch {
      showToast('Error de red al cargar el expediente.', 'error');
    }
    return null;
  }, [showToast]);

  const loadIncidents = useCallback(async (overrideFilters = null) => {
    const f = overrideFilters || filters;
    const params = new URLSearchParams();
    if (f.q) params.set('q', f.q);
    if (f.year && f.year !== 'ALL') params.set('year', f.year);
    if (f.status && f.status !== 'ALL') params.set('status', f.status);
    if (f.severity) params.set('severity', f.severity);
    if (f.classification) params.set('classification', f.classification);
    if (f.control_id) params.set('control_id', f.control_id);
    if (f.has_mc) params.set('has_mc', f.has_mc);

    const res = await fetch(`/api/incidents?${params.toString()}`, { cache: 'no-store' });
    if (res.ok) {
      const data = await res.json();
      const list = data.incidents || [];
      setIncidents(list);
      setKpis(data.kpis || {});
      if (list.length > 0 && !selectedIdRef.current) {
        loadIncidentDetail(list[0].id);
      }
      return list;
    }
    return [];
  }, [filters, loadIncidentDetail]);

  useEffect(() => {
    loadIncidents();
  }, [loadIncidents]);

  const loadCatalogs = useCallback(async () => {
    const [uData, aData, cData, dData] = await Promise.all([
      fetch('/api/users', { cache: 'no-store' }).then((r) => (r.ok ? r.json() : { users: [] })),
      fetch('/api/unsa-assets', { cache: 'no-store' }).then((r) => (r.ok ? r.json() : { assets: [] })),
      fetch('/api/controls/iso27701', { cache: 'no-store' }).then((r) => (r.ok ? r.json() : { controls: [] })),
      fetch('/api/mockups', { cache: 'no-store' }).then((r) => (r.ok ? r.json() : { mockups: [] })),
    ]);
    setUsers(uData.users || []);
    setAssets(aData.assets || []);
    setControls(cData.controls || []);
    setDocuments(dData.mockups || []);
  }, []);

  useEffect(() => {
    loadCatalogs();
  }, [loadCatalogs]);

  const handleInspectDocument = async (archivoIdOrName) => {
    setInspectDocModal({ open: true, loading: true, data: null });
    const res = await fetch(`/api/documents/${encodeURIComponent(archivoIdOrName)}/preview`);
    if (res.ok) {
      setInspectDocModal({ open: true, loading: false, data: await res.json() });
    } else {
      showToast('No se pudo inspeccionar el documento.', 'error');
      setInspectDocModal({ open: false, loading: false, data: null });
    }
  };

  const uiContext = {
    active_module: activeModule,
    selected_incident_id: selectedIncident?.id || null,
    selected_incident_code: selectedIncident?.incident_code || null,
    active_tab: activeModule === 'incidentes' ? activeTab : activeModule,
    active_filters: filters,
  };

  const handleSendChat = async (promptText) => {
    const texto = (promptText || chatInput).trim();
    if (!texto || chatLoading) return;
    setChatMessages((prev) => [...prev, { role: 'user', content: texto }]);
    if (!promptText) setChatInput('');
    setChatLoading(true);

    try {
      const res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          hallazgo_id: 0,
          incident_id: selectedIncident?.id || null,
          ui_context: uiContext,
          mensaje_usuario: texto,
          historial: chatMessages.slice(-6).map((m) => ({ role: m.role, content: m.content })),
        }),
      });
      if (res.ok) {
        const data = await res.json();
        setChatMessages((prev) => [
          ...prev,
          {
            role: 'assistant',
            content: data.mensaje || 'Respuesta generada.',
            sql_executed: data.sql_executed || '',
            trazabilidad: data.trazabilidad || [],
          },
        ]);
      } else {
        const err = await res.json().catch(() => ({}));
        showToast(err.detail || 'Error al consultar asistente.', 'error');
      }
    } catch {
      showToast('Error de red con el asistente.', 'error');
    } finally {
      setChatLoading(false);
    }
  };

  const navItems = [
    { id: 'incidentes', label: 'Incidentes y brechas', icon: 'ShieldAlert', badge: kpis?.abiertos || null },
    { id: 'medidas', label: 'Medidas correctivas', icon: 'ClipboardCheck', badge: kpis?.mc_pendientes || null },
    { id: 'inspector', label: 'Análisis documental', icon: 'FileSearch', badge: null },
    { id: 'controles', label: 'Normativa y plantillas', icon: 'BookOpen', badge: null },
    { id: 'directorios', label: 'Organización y ajustes', icon: 'Building2', badge: null },
  ];

  const themeOptions = [
    { id: 'sillar-lacre', label: 'Estilo 1 · Lacre institucional' },
    { id: 'sillar-cobalto', label: 'Estilo 2 · Cobalto técnico' },
    { id: 'sillar-terracota', label: 'Estilo 3 · Terracota cálido' },
    { id: 'pizarra', label: 'Estilo 4 · Pizarra oscuro' },
  ];

  const handleGoHome = () => {
    setActiveModule('incidentes');
    setActiveTab('evaluacion');
    setFilters(DEFAULT_FILTERS);
    setMobileMenuOpen(false);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-surface-ground text-ink-primary font-sans">
      {/* Navegación Lateral Izquierda */}
      <aside className={`${mobileMenuOpen ? 'fixed inset-0 z-40 flex' : 'hidden lg:flex'} w-full lg:w-[268px] shrink-0 flex-col bg-surface-sidebar px-5 py-4 lg:sticky lg:top-0 lg:h-screen`}>
        {/* Identidad Institucional (clic vuelve al inicio del módulo principal) */}
        <div className="flex items-center justify-between gap-2 pb-4 mb-2 border-b border-surface-border">
          <button
            type="button"
            onClick={handleGoHome}
            title="Volver al inicio (Incidentes y brechas)"
            className="flex items-center gap-2.5 min-w-0 text-left rounded-lg p-1 -m-1 hover:bg-surface-elevated transition-colors cursor-pointer"
          >
            <window.UnsaMark size={30} />
            <div className="min-w-0">
              <div className="font-semibold text-[13.5px] text-ink-primary leading-tight truncate">
                Gestión de Privacidad
              </div>
              <div className="text-xs text-ink-muted leading-tight truncate">
                Auditoría UNSA
              </div>
            </div>
          </button>
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Cerrar menú"
            className="lg:hidden p-1.5 rounded-md text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer"
          >
            <window.Icon name="X" size={16} />
          </button>
        </div>

        {/* Módulos principales */}
        <nav aria-label="Navegación principal" className="flex-1 space-y-1 overflow-y-auto py-1">
          {navItems.map((item) => {
            const active = activeModule === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? 'page' : undefined}
                onClick={() => {
                  setActiveModule(item.id);
                  setMobileMenuOpen(false);
                }}
                className={`w-full h-9 px-3 rounded-lg text-left text-[13px] flex items-center justify-between gap-2 transition-colors cursor-pointer ${active
                  ? 'bg-[var(--active-nav-bg)] text-ink-primary font-semibold'
                  : 'text-ink-secondary hover:bg-surface-elevated hover:text-ink-primary'
                  }`}
              >
                <span className="flex items-center gap-2.5 min-w-0">
                  <window.Icon
                    name={item.icon}
                    size={16}
                    className={active ? 'text-[var(--unsa-primary)]' : 'text-ink-muted'}
                  />
                  <span className="truncate">{item.label}</span>
                </span>
                {item.badge !== null && item.badge > 0 && (
                  <span
                    className={`tabular-nums text-[11px] font-medium px-1.5 py-0.5 rounded-md ${active
                      ? 'bg-surface-card text-ink-primary border border-surface-border'
                      : 'text-ink-muted'
                      }`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            );
          })}

          {/* Acceso al Consultor Normativo */}
          <div className="pt-4 mt-4 border-t border-surface-border">
            <button
              type="button"
              onClick={() => {
                setChatDrawerOpen((o) => !o);
                setMobileMenuOpen(false);
              }}
              aria-expanded={chatDrawerOpen}
              className={`w-full h-9 px-3 rounded-lg border text-[13px] font-medium flex items-center justify-between gap-2 transition-colors cursor-pointer ${chatDrawerOpen
                ? 'border-[var(--unsa-primary)] bg-[var(--active-card-bg)] text-ink-primary font-semibold'
                : 'border-surface-control bg-surface-card hover:bg-surface-elevated text-ink-primary'
                }`}
            >
              <span className="flex items-center gap-2.5 min-w-0">
                <window.Icon name="MessageSquareText" size={16} className="text-[var(--unsa-primary)]" />
                <span className="truncate">Consultor de auditoría</span>
              </span>
              <window.Icon
                name="ChevronRight"
                size={14}
                className={`text-ink-muted transition-transform duration-200 ${chatDrawerOpen ? 'rotate-180 text-[var(--unsa-primary)]' : ''}`}
              />
            </button>
            {selectedIncident && (
              <div className="mt-2 px-1 text-xs text-ink-muted truncate">
                Caso activo:{' '}
                <span className="font-mono text-ink-secondary font-medium">
                  {selectedIncident.incident_code}
                </span>
              </div>
            )}
          </div>
        </nav>

        {/* Apariencia y perfil activo */}
        <div className="pt-4 mt-auto border-t border-surface-border space-y-3">
          <div>
            <label htmlFor="theme-select" className="block text-xs font-medium text-ink-muted mb-1.5">
              Apariencia
            </label>
            <select
              id="theme-select"
              value={theme}
              onChange={(e) => setTheme(e.target.value)}
              className="w-full h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs text-ink-primary"
            >
              {themeOptions.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="actor-select" className="block text-xs font-medium text-ink-muted mb-1.5">
              Auditor en sesión
            </label>
            <select
              id="actor-select"
              value={actorId}
              onChange={(e) => handleSelectActor(e.target.value)}
              className="w-full h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-xs text-ink-primary"
            >
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.full_name} {u.id === 601 ? '(DPO)' : u.id === 604 ? '(CISO)' : ''}
                </option>
              ))}
            </select>
          </div>
        </div>
      </aside>

      {/* Cabecera móvil */}
      <div className="lg:hidden h-12 app-header px-4 flex items-center justify-between gap-3">
        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          aria-label="Abrir menú"
          className="inline-flex items-center gap-2 text-ink-primary text-xs font-medium cursor-pointer"
        >
          <window.Icon name="Menu" size={18} />
          <span>Menú</span>
        </button>
        <button
          type="button"
          onClick={handleGoHome}
          aria-label="Volver al inicio"
          className="flex items-center gap-2 min-w-0 cursor-pointer"
        >
          <window.UnsaMark size={22} />
          <span className="font-semibold text-xs text-ink-primary truncate">Gestión de Privacidad</span>
        </button>
        <button
          type="button"
          onClick={() => setChatDrawerOpen(true)}
          aria-label="Abrir consultor de auditoría"
          className="inline-flex items-center gap-1.5 h-8 px-2.5 rounded-md border border-surface-control bg-surface-card text-ink-primary text-xs font-medium cursor-pointer"
        >
          <window.Icon name="MessageSquareText" size={14} className="text-[var(--unsa-primary)]" />
          <span>Consultor</span>
        </button>
      </div>

      {/* Superficie Principal (Framed Sheet) */}
      <div className="flex-1 min-w-0 p-2 lg:pl-0">
        <main className="bg-surface-card border border-surface-border rounded-2xl min-h-[calc(100vh-1rem)] p-4 sm:p-6">
          {activeModule === 'incidentes' && (
            <window.IncidentsView
              incidents={incidents}
              kpis={kpis}
              filters={filters}
              setFilters={setFilters}
              selectedIncident={selectedIncident}
              onSelectIncident={loadIncidentDetail}
              activeTab={activeTab}
              setActiveTab={setActiveTab}
              users={users}
              assets={assets}
              controls={controls}
              onRefreshList={loadIncidents}
              onRefreshDetail={loadIncidentDetail}
              onOpenCreateModal={() => {
                setCreateModalPrefill({ data: null, meta: null });
                setCreateModalOpen(true);
              }}
              onOpenImportModal={(draft, meta) => {
                setCreateModalPrefill({ data: draft, meta });
                setCreateModalOpen(true);
              }}
              onAskAiAboutCase={(inc) => {
                setSelectedIncident(inc);
                setChatDrawerOpen(true);
              }}
              onOpenLegalModal={fetchLegalReference}
              showToast={showToast}
            />
          )}

          {activeModule === 'medidas' && (
            <window.MedidasCorrectivasView
              incidents={incidents}
              users={users}
              controls={controls}
              onRefreshAll={loadIncidents}
              onOpenIncident={(incId, tab) => {
                loadIncidentDetail(incId);
                setActiveTab(tab || 'mc102');
                setActiveModule('incidentes');
              }}
              showToast={showToast}
            />
          )}

          {activeModule === 'inspector' && (
            <window.InspectorView
              refreshKey={inspectorRefreshKey}
              onOpenPromoteModal={(draft, meta) => {
                setCreateModalPrefill({ data: draft, meta });
                setCreateModalOpen(true);
              }}
              onOpenExistingIncident={async (inc) => {
                setFilters(DEFAULT_FILTERS);
                await loadIncidents(DEFAULT_FILTERS);
                if (inc?.id) {
                  await loadIncidentDetail(inc.id);
                }
                setActiveTab('evaluacion');
                setActiveModule('incidentes');
              }}
              onInspectDocument={handleInspectDocument}
              showToast={showToast}
            />
          )}

          {activeModule === 'controles' && (
            <window.ControlesIsoDocsView
              controls={controls}
              documents={documents}
              initialSubTab={controlsInitialTab}
              onFilterByControl={(cid) => {
                setFilters({ ...DEFAULT_FILTERS, control_id: cid });
                setActiveModule('incidentes');
              }}
              onInspectDocument={handleInspectDocument}
              onOpenLegalModal={fetchLegalReference}
            />
          )}

          {activeModule === 'directorios' && (
            <window.DirectoriosActivosView
              users={users}
              assets={assets}
              showToast={showToast}
              onConfigUpdated={async () => {
                const [list] = await Promise.all([
                  loadIncidents(DEFAULT_FILTERS),
                  loadCatalogs(),
                ]);
                setInspectorRefreshKey((k) => k + 1);
                if (list.length > 0) {
                  await loadIncidentDetail(list[0].id);
                } else {
                  setSelectedIncident(null);
                }
              }}
            />
          )}
        </main>
      </div>

      {/* Consultor Lateral */}
      <window.ChatDrawer
        open={chatDrawerOpen}
        onClose={() => setChatDrawerOpen(false)}
        uiContext={uiContext}
        selectedIncident={selectedIncident}
        incidents={incidents}
        messages={chatMessages}
        onSendMessage={handleSendChat}
        chatInput={chatInput}
        setChatInput={setChatInput}
        chatLoading={chatLoading}
        onNavigateModule={(mod) => {
          if (mod === 'controles') setControlsInitialTab('controls');
          setActiveModule(mod);
        }}
        onOpenIncidentById={async (incId) => {
          setActiveModule('incidentes');
          setActiveTab('evaluacion');
          await loadIncidentDetail(incId);
        }}
        onOpenTemplates={() => {
          setControlsInitialTab('templates');
          setActiveModule('controles');
        }}
        showToast={showToast}
      />

      {/* Modal Creación 3 pasos */}
      <window.IncidentCreateModal
        open={createModalOpen}
        onClose={() => {
          setCreateModalOpen(false);
          setCreateModalPrefill({ data: null, meta: null });
        }}
        users={users}
        assets={assets}
        controls={controls}
        prefillData={createModalPrefill.data}
        prefillMeta={createModalPrefill.meta}
        onCreated={async (inc) => {
          setCreateModalPrefill({ data: null, meta: null });
          setInspectorRefreshKey((k) => k + 1);
          setFilters(DEFAULT_FILTERS);
          await loadIncidents(DEFAULT_FILTERS);
          if (inc?.id) {
            await loadIncidentDetail(inc.id);
          }
          setActiveTab('evaluacion');
          setActiveModule('incidentes');
        }}
        showToast={showToast}
      />

      {/* Modal Referencia Normativa */}
      {legalModal.open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ backgroundColor: 'var(--modal-overlay)' }}>
          <div className="bg-surface-card border border-surface-border rounded-xl max-w-2xl w-full max-h-[82vh] flex flex-col shadow-xl overflow-hidden anim-modal">
            <div className="px-5 py-3.5 border-b border-surface-border bg-surface-sidebar flex items-center justify-between gap-3">
              <div className="font-semibold text-sm text-ink-primary flex items-center gap-2">
                <window.Icon name="Scale" size={16} className="text-[var(--unsa-primary)]" />
                <span>{legalModal.data?.titulo || 'Referencia normativa'}</span>
              </div>
              <button
                type="button"
                aria-label="Cerrar referencia normativa"
                onClick={() => setLegalModal({ open: false, loading: false, tipo: '', data: null })}
                className="p-1.5 rounded-md text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer"
              >
                <window.Icon name="X" size={16} />
              </button>
            </div>
            <div className="p-5 flex-1 overflow-y-auto space-y-3 text-xs leading-relaxed">
              {legalModal.loading ? (
                <div className="text-center text-ink-muted py-6">Cargando referencia normativa...</div>
              ) : (
                <>
                  {legalModal.data?.data?.annex_b_guidance && (
                    <div className="p-3.5 rounded-lg bg-surface-ground border border-surface-border">
                      <div className="text-xs font-semibold text-ink-primary mb-1">
                        Directriz ISO/IEC 27701:2025
                      </div>
                      <p className="text-ink-secondary">{legalModal.data.data.annex_b_guidance}</p>
                    </div>
                  )}
                  <div className="p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-amber-950 whitespace-pre-line">
                    {legalModal.data?.texto_oficial || legalModal.data?.descripcion}
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Modal Inspección Documental */}
      {inspectDocModal.open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ backgroundColor: 'var(--modal-overlay)' }}>
          <div className="bg-surface-card border border-surface-border rounded-xl max-w-3xl w-full max-h-[85vh] flex flex-col shadow-xl overflow-hidden anim-modal">
            <div className="px-5 py-3.5 border-b border-surface-border bg-surface-sidebar flex items-center justify-between gap-3">
              <div className="font-semibold text-sm text-ink-primary flex items-center gap-2 min-w-0">
                <window.Icon name="FileText" size={16} className="text-[var(--unsa-primary)]" />
                <span className="truncate">{inspectDocModal.data?.archivo?.nombre_archivo || 'Detalle documental'}</span>
              </div>
              <button
                type="button"
                aria-label="Cerrar detalle documental"
                onClick={() => setInspectDocModal({ open: false, loading: false, data: null })}
                className="p-1.5 rounded-md text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer"
              >
                <window.Icon name="X" size={16} />
              </button>
            </div>
            <div className="p-5 flex-1 overflow-y-auto space-y-3 text-xs">
              {inspectDocModal.loading ? (
                <div className="text-center text-ink-muted py-6">Cargando contenido extraído...</div>
              ) : (
                <>
                  {inspectDocModal.data?.raw_url && (
                    <a
                      href={inspectDocModal.data.raw_url}
                      target="_blank"
                      rel="noreferrer"
                      className="btn-primary btn-sm"
                    >
                      <window.Icon name="ExternalLink" size={14} />
                      <span>Abrir documento original</span>
                    </a>
                  )}
                  {(inspectDocModal.data?.clausulas || []).map((c, idx) => (
                    <div key={idx} className="p-3 rounded-lg bg-surface-ground border border-surface-border">
                      <div className="font-semibold text-ink-primary">
                        {c.numero_clausula} · {c.titulo_clausula}
                      </div>
                      <p className="text-ink-secondary mt-1">{c.texto_clausula}</p>
                    </div>
                  ))}
                  {(inspectDocModal.data?.columnas_sensibles || []).slice(0, 20).map((col, idx) => (
                    <div key={idx} className="p-2.5 rounded-lg bg-surface-ground border border-surface-border text-xs flex items-center justify-between gap-2">
                      <span className="font-mono font-medium text-ink-primary">
                        {col.nombre_tabla}.{col.nombre_columna}
                      </span>
                      <span className="text-ink-muted">{col.categoria_sensible}</span>
                    </div>
                  ))}
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Notificación Toast adaptada al tema activo */}
      {toast.visible && (
        <div
          key={toast.id}
          role="status"
          aria-live="polite"
          data-toast-type={toast.type}
          className="fixed top-4 right-4 z-50 w-[min(410px,calc(100vw-2rem))] rounded-xl overflow-hidden anim-toast pims-toast"
        >
          <div className="pims-toast-topband w-full" />
          <div className="px-4 py-3 flex items-start gap-3">
            <div className="w-8 h-8 rounded-lg flex items-center justify-center shrink-0 pims-toast-icon">
              <window.Icon
                name={toast.type === 'error' ? 'AlertCircle' : toast.type === 'success' ? 'CheckCircle2' : 'Sparkles'}
                size={16}
              />
            </div>
            <div className="flex-1 min-w-0 text-xs">
              <div className="flex items-center gap-2 mb-0.5">
                <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[11px] font-medium pims-toast-eyebrow">
                  {toast.type === 'error' ? 'Requiere atención' : toast.type === 'success' ? 'Completado' : 'Aviso'}
                </span>
              </div>
              <div className="font-semibold leading-snug text-ink-primary">{toast.message}</div>
              {toast.detail && (
                <div className="text-ink-secondary mt-0.5 leading-snug">{toast.detail}</div>
              )}
            </div>
            <button
              type="button"
              onClick={() => setToast((prev) => ({ ...prev, visible: false }))}
              aria-label="Cerrar notificación"
              className="p-1 -m-1 rounded text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer shrink-0 transition-colors"
            >
              <window.Icon name="X" size={14} />
            </button>
          </div>
          <div className="h-[2.5px] w-full toast-bar-track">
            <div className="h-full w-full toast-bar" />
          </div>
        </div>
      )}
    </div>
  );
}

const root = ReactDOM.createRoot(document.getElementById('root'));
root.render(<App />);
