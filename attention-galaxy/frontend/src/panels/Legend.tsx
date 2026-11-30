/** Bottom-left key to the two particle shapes and the two marker rings. */
export function Legend() {
  return (
    <div className="legend" aria-label="Legend">
      <div className="legend-row">
        <svg width="14" height="14" viewBox="-7 -7 14 14" aria-hidden="true">
          <circle r="4.5" fill="#4aa3ff" />
        </svg>
        Bluesky post
      </div>
      <div className="legend-row">
        <svg width="14" height="14" viewBox="-7 -7 14 14" aria-hidden="true">
          <path d="M0 -5.5 L5.5 0 L0 5.5 L-5.5 0 Z" fill="#f5b041" />
        </svg>
        Wikipedia edit
      </div>
      <div className="legend-row">
        <svg width="14" height="14" viewBox="-7 -7 14 14" aria-hidden="true">
          <circle r="4.5" fill="none" stroke="#fff" strokeWidth="1.2" />
          <path d="M0 -7 V-5 M0 7 V5 M-7 0 H-5 M7 0 H5" stroke="#fff" strokeWidth="1.2" />
        </svg>
        Spiking topic
      </div>
    </div>
  )
}
