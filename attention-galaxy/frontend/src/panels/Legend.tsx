import { TOPIC_COLORS } from '../galaxy/topicStyle'

/** Bottom-left key: the two particle shapes, topic colours, and the spike marker. */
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
          {TOPIC_COLORS.slice(0, 3).map((c, i) => (
            <circle key={c} cx={(i - 1) * 4.5} cy={i === 1 ? -2.5 : 2} r="2.2" fill={c} />
          ))}
        </svg>
        Dots take their topic’s colour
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
