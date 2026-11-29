// ==============================================================================
// Drawer Lateral Redimensionable: Consultor de Auditoría y Normativa
// Transición suave (slide + expo-out), tablas con scroll, copia rápida y acciones
// ==============================================================================

window.ChatDrawer = function ChatDrawer({
  open,
  onClose,
  uiContext,
  selectedIncident,
  incidents,
  messages,
  onSendMessage,
  chatInput,
  setChatInput,
  chatLoading,
  onNavigateModule,
  onOpenIncidentById,
  onOpenTemplates,
  showToast,
}) {
  const { useState, useRef, useEffect, useCallback } = React;
  const [expandedFlows, setExpandedFlows] = useState({});
  const [expandedSqls, setExpandedSqls] = useState({});
  const [copiedId, setCopiedId] = useState(null);
  const [isMobile, setIsMobile] = useState(() => window.innerWidth < 640);
  const [drawerWidth, setDrawerWidth] = useState(() => {
    const saved = parseInt(localStorage.getItem('pims_chat_width') || '480', 10);
    return Number.isFinite(saved) ? Math.max(380, Math.min(920, saved)) : 480;
  });
  const [resizing, setResizing] = useState(false);

  const bottomRef = useRef(null);
  const dragStartRef = useRef(null);

  useEffect(() => {
    const onResizeWin = () => setIsMobile(window.innerWidth < 640);
    window.addEventListener('resize', onResizeWin);
    return () => window.removeEventListener('resize', onResizeWin);
  }, []);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose && onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  useEffect(() => {
    if (bottomRef.current && open) {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, chatLoading, open]);

  // Redimensionado por arrastre desde el borde izquierdo
  const handleStartResize = (e) => {
    if (isMobile) return;
    e.preventDefault();
    dragStartRef.current = { x: e.clientX, startW: drawerWidth };
    setResizing(true);
  };

  useEffect(() => {
    if (!resizing) return;
    const onMove = (e) => {
      if (!dragStartRef.current) return;
      const dx = dragStartRef.current.x - e.clientX;
      const maxW = Math.max(480, window.innerWidth - 64);
      const next = Math.max(380, Math.min(maxW, dragStartRef.current.startW + dx));
      setDrawerWidth(next);
    };
    const onUp = () => {
      setResizing(false);
      dragStartRef.current = null;
      localStorage.setItem('pims_chat_width', String(drawerWidth));
    };
    window.addEventListener('pointermove', onMove);
    window.addEventListener('pointerup', onUp);
    return () => {
      window.removeEventListener('pointermove', onMove);
      window.removeEventListener('pointerup', onUp);
    };
  }, [resizing, drawerWidth]);

  useEffect(() => {
    if (!resizing) {
      localStorage.setItem('pims_chat_width', String(drawerWidth));
    }
  }, [drawerWidth, resizing]);

  const toggleWidePreset = () => {
    const maxW = Math.max(540, window.innerWidth - 80);
    setDrawerWidth((prev) => (prev >= 640 ? 480 : Math.min(780, maxW)));
  };

  const handleCopy = useCallback(async (text, key) => {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
    setCopiedId(key);
    showToast && showToast('Contenido copiado al portapapeles.', 'info');
    setTimeout(() => setCopiedId((curr) => (curr === key ? null : curr)), 1800);
  }, [showToast]);

  const buildQuickActions = (msg, prevUserMsg) => {
    const actions = [];
    const seen = new Set();
    const text = `${prevUserMsg?.content || ''}\n${msg.content || ''}\n${msg.sql_executed || ''}`;
    const low = text.toLowerCase();

    const addAction = (act) => {
      if (seen.has(act.key) || actions.length >= 5) return;
      seen.add(act.key);
      actions.push(act);
    };

    // 1. Códigos de incidente mencionados (excluye el expediente que ya está abierto en pantalla)
    const codeMatches = text.match(/INC-UNSA-\d{4}-\d{3}/gi) || [];
    const incidentMap = {};
    (incidents || []).forEach((inc) => {
      if (inc.incident_code) incidentMap[inc.incident_code.toUpperCase()] = inc;
    });
    if (selectedIncident?.incident_code) {
      incidentMap[selectedIncident.incident_code.toUpperCase()] = selectedIncident;
    }

    const activeMod = uiContext?.active_module || 'incidentes';
    const currentCode = selectedIncident?.incident_code ? selectedIncident.incident_code.toUpperCase() : '';

    const uniqueOtherCodes = [];
    codeMatches.forEach((c) => {
      const up = c.toUpperCase();
      const alreadyViewingThis = activeMod === 'incidentes' && up === currentCode;
      if (!alreadyViewingThis && !uniqueOtherCodes.includes(up)) {
        uniqueOtherCodes.push(up);
      }
    });

    uniqueOtherCodes.slice(0, 2).forEach((code) => {
      const found = incidentMap[code];
      if (found) {
        addAction({
          key: `open-${code}`,
          type: 'button',
          icon: 'ExternalLink',
          label: `Ver ${code}`,
          onClick: () => onOpenIncidentById && onOpenIncidentById(found.id),
        });
      }
    });

    // Solo ofrecer descarga directa de expediente si el usuario o respuesta trata de exportar/informe del caso
    if (
      currentCode &&
      selectedIncident?.id &&
      /exportar|descargar|expediente\s+\(?\.?docx|reporte\s+word/i.test(low)
    ) {
      addAction({
        key: `docx-current-${currentCode}`,
        type: 'link',
        icon: 'FileDown',
        label: `Expediente ${currentCode} (.docx)`,
        href: `/api/incidents/${selectedIncident.id}/export-docx`,
      });
    }

    // 2. Documentos ejecutivos y secciones relevantes (omitir navegación redundante a la vista actual)
    if (/revisi[oó]n\s+por\s+la\s+direcci[oó]n|minutas|d35|acta\s+directiv/i.test(low)) {
      addAction({
        key: 'export-d35',
        type: 'link',
        icon: 'FileDown',
        label: 'Acta directiva (.docx)',
        href: '/api/reports/management-review-d35?format=docx',
      });
    }
    if (/medida\s+correctiva|medidas\s+correctivas|plan\s+correctivo|procedimiento\s+correctivo|d34|10\.2/i.test(low)) {
      if (activeMod !== 'medidas') {
        addAction({
          key: 'go-medidas',
          type: 'button',
          icon: 'ClipboardCheck',
          label: 'Ir a Medidas correctivas',
          onClick: () => onNavigateModule && onNavigateModule('medidas'),
        });
      }
      if (/exportar|descargar|procedimiento|word|\.docx/i.test(low)) {
        addAction({
          key: 'export-proc',
          type: 'link',
          icon: 'FileDown',
          label: 'Procedimiento (.docx)',
          href: '/api/reports/corrective-procedure-docx',
        });
      }
    }
    if (/no\s+conformidad|no\s+conformidades|auditor[ií]a\s+interna/i.test(low)) {
      addAction({
        key: 'export-nc',
        type: 'link',
        icon: 'FileDown',
        label: 'Informe de hallazgos (.docx)',
        href: '/api/reports/audit-nonconformities-docx',
      });
    }
    if (/plantilla|formato\s+word|\.docx/i.test(low) && activeMod !== 'controles') {
      addAction({
        key: 'go-templates',
        type: 'button',
        icon: 'BookOpen',
        label: 'Abrir plantillas (.docx)',
        onClick: () => onOpenTemplates && onOpenTemplates(),
      });
    }
    if (/esquema|subir\s+archivo|\.sql|\.pdf|an[aá]lisis\s+documental|inspector/i.test(low) && activeMod !== 'inspector') {
      addAction({
        key: 'go-inspector',
        type: 'button',
        icon: 'FileSearch',
        label: 'Ir a Análisis documental',
        onClick: () => onNavigateModule && onNavigateModule('inspector'),
      });
    }

    return actions;
  };

  const suggestions = [
    '¿Qué incidentes siguen pendientes de cierre entre 2023 y 2025?',
    '¿Qué responsables tienen incidentes críticos aún abiertos?',
    ...(selectedIncident
      ? [`En ${selectedIncident.incident_code}, ¿qué requisitos faltan para poder cerrarlo?`]
      : ['¿Qué exige la norma ISO/IEC 27701 para la gestión de brechas de privacidad?']),
  ];

  const moduleLabels = {
    incidentes: 'Incidentes y brechas',
    medidas: 'Medidas correctivas',
    inspector: 'Análisis documental',
    controles: 'Normativa y plantillas',
    directorios: 'Organización y ajustes',
  };

  const isWide = !isMobile && drawerWidth >= 640;

  return (
    <div
      role="dialog"
      aria-label="Consultor de auditoría"
      aria-hidden={!open}
      style={{ width: isMobile ? '100%' : `${drawerWidth}px` }}
      className={`fixed inset-y-0 right-0 max-w-full bg-surface-card border-l border-surface-border z-40 flex flex-col shadow-xl drawer-panel ${
        open ? 'is-open' : ''
      } ${resizing ? 'is-resizing' : ''}`}
    >
      {/* Borde izquierdo interactivo para redimensionar */}
      {!isMobile && (
        <div
          onPointerDown={handleStartResize}
          className="drawer-resize-handle"
          title="Arrastra para ajustar el ancho del panel"
        />
      )}

      {/* Cabecera */}
      <div className="px-4 py-3.5 border-b border-surface-border bg-surface-sidebar flex items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="font-semibold text-sm text-ink-primary flex items-center gap-2">
            <window.Icon name="MessageSquareText" size={16} className="text-[var(--unsa-primary)]" />
            <span className="truncate">Consultor de auditoría</span>
          </div>
          <div className="text-xs text-ink-muted truncate">
            Consultas sobre expedientes y marco normativo
          </div>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          {!isMobile && (
            <button
              type="button"
              onClick={toggleWidePreset}
              aria-label={isWide ? 'Restaurar ancho estándar' : 'Ampliar panel para tablas'}
              title={isWide ? 'Ancho estándar' : 'Ampliar ancho para ver tablas'}
              className="p-1.5 rounded-md text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer"
            >
              <window.Icon name={isWide ? 'Minimize2' : 'Maximize2'} size={15} />
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            aria-label="Cerrar panel del consultor"
            title="Cerrar (Esc)"
            className="p-1.5 rounded-md text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer"
          >
            <window.Icon name="X" size={16} />
          </button>
        </div>
      </div>

      {/* Contexto activo */}
      <div className="px-4 py-2 bg-surface-ground border-b border-surface-border flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="text-ink-muted">
          Vista: <strong className="font-medium text-ink-primary">{moduleLabels[uiContext?.active_module] || 'General'}</strong>
        </span>
        {selectedIncident && (
          <span className="px-2 py-0.5 rounded-md bg-surface-card border border-surface-border font-mono text-[11px] font-medium text-ink-primary">
            {selectedIncident.incident_code}
          </span>
        )}
      </div>

      {/* Historial de conversación */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 && (
          <div className="p-3.5 rounded-lg bg-surface-ground border border-surface-border text-xs text-ink-secondary leading-relaxed">
            Formula preguntas en lenguaje natural sobre incidentes históricos (2023–2026),
            planes correctivos pendientes o requisitos legales aplicables al caso abierto.
          </div>
        )}

        {messages.map((msg, i) => {
          const prevMsg = i > 0 ? messages[i - 1] : null;
          const quickActions = msg.role === 'assistant' ? buildQuickActions(msg, prevMsg) : [];
          const isMsgCopied = copiedId === `msg-${i}`;
          const isSqlCopied = copiedId === `sql-${i}`;

          return (
            <div key={i} className={`flex flex-col min-w-0 ${msg.role === 'user' ? 'items-end' : 'items-start w-full'}`}>
              <div className="text-[11px] text-ink-muted mb-1 px-0.5 flex items-center gap-2">
                <span>{msg.role === 'user' ? 'Tú' : 'Consultor de privacidad'}</span>
                {msg.sql_executed && (
                  <span className="text-[11px] px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-900 border border-emerald-200 font-medium">
                    Consulta verificada
                  </span>
                )}
              </div>

              <div
                className={`p-3.5 rounded-lg text-xs leading-relaxed min-w-0 ${
                  msg.role === 'user'
                    ? 'chat-user-bubble rounded-br-none max-w-[85%]'
                    : 'chat-assistant-bubble rounded-bl-none w-full max-w-[97%] overflow-hidden'
                }`}
              >
                {msg.role === 'user' ? (
                  <div className="text-white whitespace-pre-wrap font-medium">{msg.content}</div>
                ) : (
                  <>
                    <div
                      className="legal-markdown text-ink-primary min-w-0"
                      dangerouslySetInnerHTML={window.PIMS_API.renderLegalMarkdown(msg.content)}
                    />

                    {/* Acciones rápidas contextuales (navegación y exportación .docx) */}
                    {quickActions.length > 0 && (
                      <div className="mt-3 pt-2.5 border-t border-surface-border flex flex-wrap items-center gap-1.5">
                        {quickActions.map((act) =>
                          act.type === 'link' ? (
                            <a
                              key={act.key}
                              href={act.href}
                              className="inline-flex items-center gap-1.5 h-7 px-2.5 rounded-md border border-surface-control bg-surface-card hover:bg-surface-elevated text-ink-primary text-[11px] font-medium transition-colors"
                            >
                              <window.Icon name={act.icon} size={13} className="text-[var(--unsa-primary)]" />
                              <span>{act.label}</span>
                            </a>
                          ) : (
                            <button
                              key={act.key}
                              type="button"
                              onClick={act.onClick}
                              className="inline-flex items-center gap-1.5 h-7 px-2.5 rounded-md border border-surface-control bg-surface-card hover:bg-surface-elevated text-ink-primary text-[11px] font-medium transition-colors cursor-pointer"
                            >
                              <window.Icon name={act.icon} size={13} className="text-[var(--unsa-primary)]" />
                              <span>{act.label}</span>
                            </button>
                          )
                        )}
                      </div>
                    )}

                    {/* Barra inferior de herramientas de respuesta: Copiar + SQL + Trazabilidad */}
                    <div className="mt-3 pt-2 border-t border-surface-border flex flex-wrap items-center justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => handleCopy(msg.content, `msg-${i}`)}
                        className="inline-flex items-center gap-1 text-[11px] font-medium text-ink-muted hover:text-ink-primary cursor-pointer"
                      >
                        <window.Icon name={isMsgCopied ? 'Check' : 'Copy'} size={13} className={isMsgCopied ? 'text-emerald-700' : ''} />
                        <span>{isMsgCopied ? 'Copiado' : 'Copiar respuesta'}</span>
                      </button>

                      {msg.sql_executed && (
                        <button
                          type="button"
                          onClick={() => setExpandedSqls((p) => ({ ...p, [i]: !p[i] }))}
                          className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-800 hover:underline cursor-pointer"
                        >
                          <window.Icon name="Database" size={13} />
                          <span>{expandedSqls[i] ? 'Ocultar SQL' : 'Ver consulta SQL'}</span>
                          <window.Icon name={expandedSqls[i] ? 'ChevronUp' : 'ChevronDown'} size={13} />
                        </button>
                      )}
                    </div>

                    {msg.sql_executed && (
                      <div className={`accordion-grid ${expandedSqls[i] ? 'is-open' : ''}`}>
                        <div>
                          <div className="mt-2 p-2.5 rounded-md bg-surface-card border border-surface-border space-y-1.5">
                            <div className="flex items-center justify-between">
                              <span className="text-[11px] text-ink-muted font-medium">SQL ejecutado (solo lectura)</span>
                              <button
                                type="button"
                                onClick={() => handleCopy(msg.sql_executed, `sql-${i}`)}
                                className="inline-flex items-center gap-1 text-[11px] text-ink-muted hover:text-ink-primary cursor-pointer"
                              >
                                <window.Icon name={isSqlCopied ? 'Check' : 'Copy'} size={12} />
                                <span>{isSqlCopied ? 'Copiado' : 'Copiar SQL'}</span>
                              </button>
                            </div>
                            <pre className="text-[11px] font-mono overflow-x-auto text-ink-primary">
                              {msg.sql_executed}
                            </pre>
                          </div>
                        </div>
                      </div>
                    )}

                    {msg.trazabilidad && msg.trazabilidad.length > 0 && (
                      <div className="mt-2.5 pt-2 border-t border-surface-border">
                        <button
                          type="button"
                          onClick={() => setExpandedFlows((p) => ({ ...p, [i]: !p[i] }))}
                          className="w-full flex items-center justify-between text-xs px-2.5 py-1.5 rounded-md bg-surface-card hover:bg-surface-elevated text-ink-secondary border border-surface-border cursor-pointer"
                        >
                          <span className="inline-flex items-center gap-1.5 font-medium text-ink-primary">
                            <window.Icon name="GitBranch" size={13} className="text-[var(--unsa-primary)]" />
                            <span>Trazabilidad del análisis ({msg.trazabilidad.length} pasos)</span>
                          </span>
                          <window.Icon name={expandedFlows[i] ? 'ChevronUp' : 'ChevronDown'} size={13} />
                        </button>

                        <div className={`accordion-grid ${expandedFlows[i] ? 'is-open' : ''}`}>
                          <div>
                            <div className="mt-2 p-2.5 rounded-md bg-surface-card border border-surface-border space-y-1.5 text-[11px]">
                              {msg.trazabilidad.map((t, tidx) => {
                                const nombreAgente = t.agente || `Paso ${tidx + 1}`;
                                const isUnsa = nombreAgente.toLowerCase().includes('unsa') || nombreAgente.toLowerCase().includes('a2a');
                                const isConnected = t.estado === 'ok';
                                const tooltipText = t.detalle || t.accion || 'Ejecución completada';

                                let badgeClasses = 'bg-emerald-50 text-emerald-900 border border-emerald-200';
                                if (isUnsa) {
                                  badgeClasses = isConnected
                                    ? 'bg-rose-50 text-rose-900 border border-rose-200'
                                    : 'bg-amber-50 text-amber-900 border border-amber-300';
                                } else if (t.estado !== 'ok') {
                                  badgeClasses = 'bg-amber-50 text-amber-900 border border-amber-300';
                                }

                                return (
                                  <div
                                    key={tidx}
                                    title={tooltipText}
                                    className="flex items-start gap-2 py-1 border-b border-surface-border/60 last:border-b-0"
                                  >
                                    <span className={`px-1.5 py-0.5 rounded text-[11px] font-medium shrink-0 ${badgeClasses}`}>
                                      {nombreAgente}
                                    </span>
                                    <span className="text-ink-secondary leading-snug pt-0.5">
                                      {t.accion || t.detalle}
                                    </span>
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        </div>
                      </div>
                    )}
                  </>
                )}
              </div>
            </div>
          );
        })}

        {chatLoading && (
          <div className="p-3 rounded-lg bg-surface-ground border border-surface-border text-xs text-ink-secondary flex items-center gap-2">
            <span className="w-3.5 h-3.5 border-2 border-[var(--unsa-primary)] border-t-transparent rounded-full animate-spin"></span>
            <span>Consultando registros y marco normativo...</span>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Consultas sugeridas */}
      <div className="px-3.5 py-2.5 border-t border-surface-border bg-surface-ground flex flex-wrap gap-1.5">
        {suggestions.map((sug, idx) => (
          <button
            key={idx}
            type="button"
            onClick={() => onSendMessage(sug)}
            disabled={chatLoading}
            className="px-2.5 py-1 rounded-md bg-surface-card hover:bg-surface-elevated text-ink-secondary hover:text-ink-primary border border-surface-border text-[11px] transition-colors disabled:opacity-50 text-left cursor-pointer"
          >
            {sug}
          </button>
        ))}
      </div>

      {/* Entrada de texto */}
      <div className="p-3 border-t border-surface-border bg-surface-sidebar flex items-center gap-2">
        <input
          type="text"
          value={chatInput}
          disabled={chatLoading}
          onChange={(e) => setChatInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && !chatLoading && onSendMessage()}
          placeholder={chatLoading ? 'Procesando consulta...' : 'Escribe una pregunta sobre incidentes o normativa...'}
          className="flex-1 h-9 bg-surface-card border border-surface-control rounded-md px-3 text-xs text-ink-primary placeholder:text-ink-muted focus:outline-none"
        />
        <button
          type="button"
          onClick={() => onSendMessage()}
          disabled={chatLoading || !chatInput.trim()}
          className="btn-primary px-3.5"
        >
          <window.Icon name="Send" size={14} />
          <span>Enviar</span>
        </button>
      </div>
    </div>
  );
};
