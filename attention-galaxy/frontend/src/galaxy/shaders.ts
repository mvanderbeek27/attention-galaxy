// GLSL for the three draw calls: particles, cluster glows, ring markers.
// Colours are written as sRGB values straight to the framebuffer.

export const PARTICLE_VERT = /* glsl */ `
#define K 48
uniform float uTime;
uniform float uScale;
uniform float uReduced;
uniform vec3 uClusterPos[K];
uniform vec3 uGateB;
uniform vec3 uGateW;
attribute vec3 aMeta;   // x spawn time (s, < 0 = empty slot), y source (0 bsky, 1 wiki), z cluster
attribute vec3 aJitter;
varying float vAlpha;
varying float vSrc;

const float FLIGHT = 1.6;
const float FADE_TAU = 200.0; // seconds; ~10 min to reach the floor
const float FLOOR = 0.12;

void main() {
  float age = uTime - aMeta.x;
  vSrc = aMeta.y;
  if (aMeta.x < 0.0 || age < 0.0) {
    vAlpha = 0.0;
    gl_PointSize = 0.0;
    gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
    return;
  }
  vec3 target = uClusterPos[int(aMeta.z + 0.5)] + aJitter;
  vec3 gate = aMeta.y < 0.5 ? uGateB : uGateW;
  float t = clamp(age / FLIGHT, 0.0, 1.0);
  float e = t * t * (3.0 - 2.0 * t);
  vec3 p = mix(gate, target, e);
  // Slight arc: bulge sideways and up, scaled by the distance travelled.
  float arc = sin(3.14159265 * e) * length(target - gate) * 0.12;
  p.y += arc;
  p.z += arc * 0.5 * sign(aJitter.x + 0.0001);
  float intro = min(1.0, age / 0.25);
  if (uReduced > 0.5) {
    p = target;
    intro = smoothstep(0.0, FLIGHT, age);
  }
  float settled = max(age - FLIGHT, 0.0);
  float body = FLOOR + (1.0 - FLOOR) * exp(-settled / FADE_TAU);
  float flash = 0.5 * exp(-settled * 1.5);
  vAlpha = intro * (body + flash);

  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  float world = aMeta.y < 0.5 ? 1.7 : 2.4;
  gl_PointSize = clamp(world * uScale / -mv.z, 2.0, 22.0);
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
varying vec3 vColor;
varying float vBoost;
void main() {
  vColor = aColor;
  vBoost = aBoost;
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_PointSize = clamp(aRadius * 2.0 * uScale / -mv.z, 6.0, 240.0);
  gl_Position = projectionMatrix * mv;
}
`

export const GLOW_FRAG = /* glsl */ `
varying vec3 vColor;
varying float vBoost;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  if (d > 1.0) discard;
  float a = exp(-d * d * 4.5) * 0.16 * vBoost;
  gl_FragColor = vec4(vColor, a);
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
