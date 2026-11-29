// ==============================================================================
// Componentes Vectoriales Estandarizados (Lucide Icons + Emblema UNSA)
// ==============================================================================

(function () {
  const ATTR_MAP = {
    'stroke-width': 'strokeWidth',
    'stroke-linecap': 'strokeLinecap',
    'stroke-linejoin': 'strokeLinejoin',
    'fill-rule': 'fillRule',
    'clip-rule': 'clipRule',
    'class': 'className',
  };

  function mapAttrs(attrs) {
    if (!attrs) return {};
    const out = {};
    for (const key in attrs) {
      if (Object.prototype.hasOwnProperty.call(attrs, key)) {
        out[ATTR_MAP[key] || key] = attrs[key];
      }
    }
    return out;
  }

  window.Icon = function Icon({
    name,
    size = 16,
    strokeWidth = 1.65,
    className = '',
    title,
    ...rest
  }) {
    const def = window.lucide && window.lucide.icons ? window.lucide.icons[name] : null;
    if (!def) {
      return React.createElement('span', {
        className: `inline-block shrink-0 ${className}`,
        style: { width: size, height: size },
        'aria-hidden': 'true',
      });
    }

    const childrenDef = Array.isArray(def[2]) ? def[2] : [];
    const baseAttrs = mapAttrs(def[1]);
    const svgProps = Object.assign({}, baseAttrs, rest, {
      width: size,
      height: size,
      strokeWidth,
      className: `inline-block shrink-0 ${className}`.trim(),
      'aria-hidden': rest['aria-label'] ? undefined : 'true',
    });

    const childNodes = childrenDef.map((item, idx) =>
      React.createElement(item[0], Object.assign({ key: idx }, mapAttrs(item[1])))
    );
    if (title) {
      childNodes.unshift(React.createElement('title', { key: 't' }, title));
    }
    return React.createElement('svg', svgProps, childNodes);
  };

  window.UnsaMark = function UnsaMark({ size = 28 }) {
    return (
      <svg
        width={size}
        height={size}
        viewBox="0 0 28 28"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="shrink-0"
        aria-hidden="true"
      >
        <rect
          x="1"
          y="1"
          width="26"
          height="26"
          rx="7"
          fill="var(--unsa-primary)"
        />
        <path
          d="M14 6.5L20 9.1V14.2C20 17.9 17.4 20.9 14 22C10.6 20.9 8 17.9 8 14.2V9.1L14 6.5Z"
          stroke="#ffffff"
          strokeWidth="1.6"
          strokeLinejoin="round"
        />
        <path
          d="M11.5 14.2L13.3 16L16.8 12.2"
          stroke="#ffffff"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    );
  };
})();
