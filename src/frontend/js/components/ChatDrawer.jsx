// ==============================================================================
// Drawer Lateral: Consultor de Auditoría y Normativa
// Disponible de forma contextual en todos los módulos de la plataforma.
// ==============================================================================

window.ChatDrawer = function ChatDrawer({
  open,
  onClose,
  uiContext,
  selectedIncident,
  messages,
  onSendMessage,
  chatInput,
  setChatInput,
  chatLoading,
}) {
  const { useState, useRef, useEffect } = React;
  const [expandedFlows, setExpandedFlows] = useState({});
  const [expandedSqls, setExpandedSqls] = useState({});
  const bottomRef = useRef(null);

  useEffect(() => {
    if (bottomRef.current && open) {
      bottomRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, chatLoading, open]);

  if (!open) return null;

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

  return (
    <div
      role="dialog"
      aria-label="Consultor de auditoría"
      className="fixed inset-y-0 right-0 w-full sm:w-[460px] bg-surface-card border-l border-surface-border z-40 flex flex-col shadow-xl"
    >
      {/* Cabecera */}
      <div className="px-4 py-3.5 border-b border-surface-border bg-surface-sidebar flex items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="font-semibold text-sm text-ink-primary flex items-center gap-2">
            <window.Icon name="MessageSquareText" size={16} className="text-[var(--unsa-primary)]" />
            <span>Consultor de auditoría</span>
          </div>
          <div className="text-xs text-ink-muted">
            Consultas sobre expedientes y marco normativo vigente
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Cerrar panel del consultor"
          className="p-1.5 rounded-md text-ink-muted hover:text-ink-primary hover:bg-surface-elevated cursor-pointer"
        >
          <window.Icon name="X" size={16} />
        </button>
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
            Formula preguntas en lenguaje natural sobre el registro histórico de incidentes (2023–2026),
            planes correctivos vencidos o exigencias legales aplicables al caso abierto.
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start w-full'}`}>
            <div className="text-[11px] text-ink-muted mb-1 px-0.5 flex items-center gap-2">
              <span>{msg.role === 'user' ? 'Tú' : 'Consultor de privacidad'}</span>
              {msg.sql_executed && (
                <span className="text-[11px] px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-900 border border-emerald-200 font-medium">
                  Consulta verificada
                </span>
              )}
            </div>

            <div
              className={`p-3.5 rounded-lg text-xs leading-relaxed ${
                msg.role === 'user'
                  ? 'chat-user-bubble rounded-br-none max-w-[380px]'
                  : 'chat-assistant-bubble rounded-bl-none max-w-[420px] w-full'
              }`}
            >
              {msg.role === 'user' ? (
                <div className="text-white whitespace-pre-wrap font-medium">{msg.content}</div>
              ) : (
                <>
                  <div
                    className="legal-markdown text-ink-primary"
                    dangerouslySetInnerHTML={window.PIMS_API.renderLegalMarkdown(msg.content)}
                  />

                  {msg.sql_executed && (
                    <div className="mt-3 pt-2 border-t border-surface-border">
                      <button
                        type="button"
                        onClick={() => setExpandedSqls((p) => ({ ...p, [i]: !p[i] }))}
                        className="inline-flex items-center gap-1.5 text-[11px] font-medium text-emerald-800 hover:underline cursor-pointer"
                      >
                        <window.Icon name="Database" size={13} />
                        <span>{expandedSqls[i] ? 'Ocultar consulta SQL' : 'Ver consulta SQL de respaldo'}</span>
                        <window.Icon name={expandedSqls[i] ? 'ChevronUp' : 'ChevronDown'} size={13} />
                      </button>
                      {expandedSqls[i] && (
                        <pre className="mt-1.5 p-2.5 rounded-md bg-surface-card border border-surface-border text-[11px] font-mono overflow-x-auto text-ink-primary">
                          {msg.sql_executed}
                        </pre>
                      )}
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

                      {expandedFlows[i] && (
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
                      )}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        ))}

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
