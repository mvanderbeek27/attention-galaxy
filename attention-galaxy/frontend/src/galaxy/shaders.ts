// GLSL for the three draw calls: particles, cluster glows, ring markers.
// Colours are written as sRGB values straight to the framebuffer.

export const PARTICLE_VERT = /* glsl */ `
#define K 64 // must equal K_MAX in net/types.ts
uniform float uTime;
uniform float uScale;
uniform float uReduced;
uniform vec3 uClusterPos[K];
uniform vec2 uSlot[K]; // x slot alpha, y "since": dots spawned earlier belong to a previous topic
uniform vec3 uGateB;
uniform vec3 uGateW;
attribute vec3 aMeta;   // x spawn time (s, < 0 = empty slot), y source (0 bsky, 1 wiki), z slot (< 0 = unassigned dust)
attribute vec3 aJitter; // topic dot: offset around the cluster. dust: x extra distance along the flight, y z scatter
varying float vAlpha;
varying float vSrc;

const float FLIGHT = 1.6;
const float FADE_TAU = 200.0; // seconds; ~10 min to reach the floor
const float FLOOR = 0.12;
const float DUST_FLIGHT = 1.2;
const float DUST_LIFE = 20.0;  // seconds until dust is gone
const float DUST_ALPHA = 0.3;  // dimmer than topic dots so the haze never competes with topics

void hide() {
  vAlpha = 0.0;
  gl_PointSize = 0.0;
  gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
}

void main() {
  float age = uTime - aMeta.x;
  vSrc = aMeta.y;
  if (aMeta.x < 0.0 || age < 0.0) {
    hide();
    return;
  }
  vec3 gate = aMeta.y < 0.5 ? uGateB : uGateW;
  bool dust = aMeta.z < -0.5;
  vec3 target;
  float slotAlpha = 1.0;
  if (dust) {
    if (age > DUST_LIFE) {
      hide();
      return;
    }
    // A short hop from the gate toward the galaxy centre, widely scattered.
    vec3 inward = vec3(aMeta.y < 0.5 ? 1.0 : -1.0, 0.0, 0.0);
    target = gate + inward * aJitter.x + vec3(0.0, aJitter.y, aJitter.z);
  } else {
    int slot = int(aMeta.z + 0.5);
    vec2 s = uSlot[slot];
    slotAlpha = s.x;
    if (slotAlpha < 0.004 || aMeta.x < s.y) {
      hide();
      return;
    }
    target = uClusterPos[slot] + aJitter;
  }
  float flight = dust ? DUST_FLIGHT : FLIGHT;
  float t = clamp(age / flight, 0.0, 1.0);
  float e = t * t * (3.0 - 2.0 * t);
  vec3 p = mix(gate, target, e);
  // Slight arc: bulge sideways and up, scaled by the distance travelled.
  float arc = sin(3.14159265 * e) * length(target - gate) * (dust ? 0.06 : 0.12);
  p.y += arc;
  p.z += arc * 0.5 * sign((dust ? aJitter.y : aJitter.x) + 0.0001);
  float intro = min(1.0, age / 0.25);
  if (uReduced > 0.5) {
    p = target;
    intro = smoothstep(0.0, flight, age);
  }
  float alpha;
  float world;
  if (dust) {
    // Linear fade to nothing over DUST_LIFE; no arrival flash.
    alpha = intro * DUST_ALPHA * (1.0 - age / DUST_LIFE);
    world = aMeta.y < 0.5 ? 0.9 : 1.3;
  } else {
    float settled = max(age - FLIGHT, 0.0);
    float body = FLOOR + (1.0 - FLOOR) * exp(-settled / FADE_TAU);
    float flash = 0.5 * exp(-settled * 1.5);
    alpha = intro * (body + flash) * slotAlpha;
    world = aMeta.y < 0.5 ? 1.7 : 2.4;
  }
  vAlpha = alpha;

  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  gl_PointSize = clamp(world * uScale / -mv.z, dust ? 1.5 : 2.0, 22.0);
  gl_Position = projectionMatrix * mv;
}
`

export const PARTICLE_FRAG = /* glsl */ `
varying float vAlpha;
varying float vSrc;
void main() {
  vec2 c = gl_PointCoord - 0.5;
  float a;
  vec3 col;
  if (vSrc < 0.5) {
    // Bluesky: soft round dot, #4aa3ff
    float d = length(c) * 2.0;
    a = 1.0 - smoothstep(0.0, 1.0, d);
    a *= a;
    col = vec3(0.290, 0.639, 1.0);
  } else {
    // Wikipedia: small hard-edged diamond, #f5b041
    float d = abs(c.x) + abs(c.y);
    a = 1.0 - smoothstep(0.40, 0.5, d);
    col = vec3(0.961, 0.690, 0.255);
  }
  gl_FragColor = vec4(col, a * vAlpha);
}
`

export const GLOW_VERT = /* glsl */ `
uniform float uScale;
attribute float aRadius;  // world units
attribute vec3 aColor;
attribute float aBoost;
attribute float aAlpha;   // slot alpha (fades with the topic)
attribute float aBirth;   // shader-clock time the topic was born, for the one-shot ring
varying vec3 vColor;
varying float vBoost;
varying float vAlpha;
varying float vBirth;
void main() {
  vColor = aColor;
  vBoost = aBoost;
  vAlpha = aAlpha;
  vBirth = aBirth;
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_PointSize = aAlpha < 0.004 ? 0.0 : clamp(aRadius * 2.0 * uScale / -mv.z, 6.0, 240.0);
  gl_Position = projectionMatrix * mv;
}
`

export const GLOW_FRAG = /* glsl */ `
uniform float uTime;
uniform float uReduced;
varying vec3 vColor;
varying float vBoost;
varying float vAlpha;
varying float vBirth;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  if (d > 1.0) discard;
  float a = exp(-d * d * 4.5) * 0.16 * vBoost;
  // Birth: one soft ring expanding once over 2.5 s. Skipped for reduced motion.
  float age = uTime - vBirth;
  float ring = 0.0;
  if (uReduced < 0.5 && age >= 0.0 && age < 2.5) {
    float p = age / 2.5;
    ring = smoothstep(0.09, 0.0, abs(d - (0.2 + 0.75 * p))) * (1.0 - p) * 0.3;
  }
  gl_FragColor = vec4(mix(vColor, vec3(1.0), min(1.0, ring * 3.0)), (a + ring) * vAlpha);
}
`

// Ring markers. uMode: 0 selection ring, 1 spike pulse, 2 round gate, 3 diamond gate.
export const MARKER_VERT = /* glsl */ `
uniform float uScale;
uniform float uWorldSize;
uniform float uMinPx;
void main() {
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_PointSize = clamp(uWorldSize * uScale / -mv.z, uMinPx, 400.0);
  gl_Position = projectionMatrix * mv;
}
`

export const MARKER_FRAG = /* glsl */ `
uniform float uMode;
uniform float uPhase;   // 0..1 pulse phase (held at 0.9 for reduced motion)
uniform vec3 uColor;
void main() {
  vec2 c = (gl_PointCoord - 0.5) * 2.0; // -1..1
  float r = length(c);
  float a = 0.0;
  if (uMode < 0.5) {
    // Selection: thin solid ring.
    a = smoothstep(0.80, 0.84, r) * (1.0 - smoothstep(0.90, 0.94, r));
  } else if (uMode < 1.5) {
    // Spike: expanding ring + four fixed ticks pointing outward.
    float rr = 0.35 + 0.55 * uPhase;
    float ring = smoothstep(0.05, 0.0, abs(r - rr));
    a = ring * (1.0 - uPhase);
    float tick = step(0.86, r) * step(r, 1.0) * step(min(abs(c.x), abs(c.y)), 0.04);
    a = max(a, tick);
  } else if (uMode < 2.5) {
    // Round gate: ring plus centre dot.
    float ring = smoothstep(0.62, 0.66, r) * (1.0 - smoothstep(0.74, 0.78, r));
    float dot = 1.0 - smoothstep(0.12, 0.2, r);
    a = max(ring, dot);
  } else {
    // Diamond gate: diamond outline plus small centre diamond.
    float d = abs(c.x) + abs(c.y);
    float ring = smoothstep(0.64, 0.68, d) * (1.0 - smoothstep(0.78, 0.82, d));
    float dot = 1.0 - smoothstep(0.16, 0.24, d);
    a = max(ring, dot);
  }
  if (a <= 0.003) discard;
  gl_FragColor = vec4(uColor, a);
}
`
