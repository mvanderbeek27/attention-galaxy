// GLSL for the three draw calls: particles, cluster glows, ring markers.
// Colours are written as sRGB values straight to the framebuffer.
import { TOPIC_COLORS } from './topicStyle'

const NT = TOPIC_COLORS.length

export const PARTICLE_VERT = /* glsl */ `
#define K 64 // must equal K_MAX in net/types.ts
uniform float uTime;
uniform float uScale;
uniform float uReduced;
uniform vec3 uClusterPos[K];
uniform vec2 uSlot[K]; // x slot alpha, y "since": dots spawned earlier belong to a previous topic
uniform vec3 uGateB;
uniform vec3 uGateW;
// Trail passes redraw in-flight topic dots a little in the past (uLag seconds), smaller
// and fainter (uTrail = alpha factor; 0 on the main pass).
uniform float uLag;
uniform float uTrail;
uniform vec3 uTopicColor[${NT}]; // TOPIC_COLORS as raw display values
attribute vec3 aMeta;   // x spawn time (s, < -1e8 = empty slot), y source (0 bsky, 1 wiki), z slot (< 0 = unassigned dust)
attribute vec3 aJitter; // topic dot: offset around the cluster. dust: x extra distance along the flight, y z scatter
varying float vAlpha;
varying float vSrc;
varying vec3 vTint;

const float FLIGHT = 1.6;
const vec3 BLUESKY = vec3(0.290, 0.639, 1.0); // #4aa3ff
const vec3 WIKIPEDIA = vec3(0.961, 0.690, 0.255); // #f5b041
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
  float age = uTime - aMeta.x - uLag;
  vSrc = aMeta.y;
  bool trail = uTrail > 0.0;
  bool dust = aMeta.z < -0.5;
  // Trails: topic dots only, only while flying, never with reduced motion.
  if (aMeta.x < -1e8 || age < 0.0 || (trail && (dust || age > FLIGHT || uReduced > 0.5))) {
    hide();
    return;
  }
  vec3 gate = aMeta.y < 0.5 ? uGateB : uGateW;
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
  // Dots fly in their source colour and take their topic's colour as they land.
  vTint = aMeta.y < 0.5 ? BLUESKY : WIKIPEDIA;
  if (!dust) vTint = mix(vTint, uTopicColor[int(mod(aMeta.z + 0.5, ${NT}.0))], smoothstep(0.6, 1.0, t));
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
  vec4 mv = modelViewMatrix * vec4(p, 1.0);
  // Depth cue: far dots dim a little so the galaxy reads as a volume, not a flat sheet.
  alpha *= mix(1.0, 0.55, smoothstep(260.0, 720.0, -mv.z));
  if (trail) {
    alpha *= uTrail;
    world *= 0.8;
  }
  vAlpha = alpha;
  gl_PointSize = clamp(world * uScale / -mv.z, dust ? 1.5 : 2.0, 22.0);
  gl_Position = projectionMatrix * mv;
}
`

export const PARTICLE_FRAG = /* glsl */ `
// Sprites baked in Blender (assets/sprites.blend, public/star-sprites.png): R body, G hot core. Left cell Bluesky's round
// star with faint diffraction spikes, right cell Wikipedia's diamond with a diagonal glint.
uniform sampler2D uSprite;
varying float vAlpha;
varying float vSrc;
varying vec3 vTint;
void main() {
  // Inset a little so bilinear taps never reach the neighbouring cell.
  vec2 pc = clamp(gl_PointCoord, 0.02, 0.98);
  vec2 uv = vec2((pc.x + step(0.5, vSrc)) * 0.5, 1.0 - pc.y);
  vec2 s = texture2D(uSprite, uv).rg;
  // The white-hot core is what the bloom picks up.
  vec3 col = mix(vTint, vec3(1.0), s.g * 0.7);
  gl_FragColor = vec4(col, max(s.r, s.g) * vAlpha);
}
`

export const GLOW_VERT = /* glsl */ `
uniform float uScale;
attribute float aRadius;  // world units
attribute vec3 aColor;
attribute float aBoost;
attribute float aAlpha;   // slot alpha (fades with the topic)
attribute float aBirth;   // shader-clock time the topic was born, for the one-shot ring
attribute vec2 aShape;    // x galaxy sprite cell 0..3, y fixed angle (radians)
attribute float aSpin;
varying vec3 vColor;
varying float vBoost;
varying float vAlpha;
varying float vBirth;
varying vec2 vCell;
varying vec2 vRot;
varying vec2 vRotCore;
const float CORE_LEAD = 0.45;
void main() {
  vColor = aColor;
  vCell = vec2(mod(aShape.x, 2.0), 1.0 - floor(aShape.x / 2.0)) * 0.5; // uv origin of the cell
  float arms = aShape.y + aSpin;
  float core = arms + CORE_LEAD * sin(aSpin);
  vRot = vec2(cos(arms), sin(arms));
  vRotCore = vec2(cos(core), sin(core));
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
varying vec2 vCell;
varying vec2 vRot;
varying vec2 vRotCore;
uniform sampler2D uGalaxy;
void main() {
  vec2 c = gl_PointCoord - 0.5;
  float d = length(c) * 2.0;
  if (d > 1.0) discard;
  // The topic's galaxy (sprite baked in Blender: R body, G nucleus and knots, B dust lanes), turned by its angle.
  // Sprite content stays inside the inscribed circle, so rotation never reaches the cell's corners.
  vec2 flipped = vec2(c.x, -c.y);
  vec2 cArms = mat2(vRot.x, vRot.y, -vRot.y, vRot.x) * flipped;
  vec2 cCore = mat2(vRotCore.x, vRotCore.y, -vRotCore.y, vRotCore.x) * flipped;
  vec2 g = texture2D(uGalaxy, vCell + (cArms + 0.5) * 0.5).rb;
  float core = texture2D(uGalaxy, vCell + (cCore + 0.5) * 0.5).g;
  float lane = g.y;
  // A faint wide haze under the galaxy keeps small topics visible from afar.
  float a = (g.x * (1.0 - 0.6 * lane) * 0.30 + core * (1.0 - 0.4 * lane) * 0.14 + exp(-d * d * 4.5) * 0.05) * vBoost;
  // Birth: one soft ring expanding once over 2.5 s. Skipped for reduced motion.
  float age = uTime - vBirth;
  float ring = 0.0;
  if (uReduced < 0.5 && age >= 0.0 && age < 2.5) {
    float p = age / 2.5;
    ring = smoothstep(0.09, 0.0, abs(d - (0.2 + 0.75 * p))) * (1.0 - p) * 0.3;
  }
  vec3 col = mix(vColor, vec3(1.0), core * 0.5);
  gl_FragColor = vec4(mix(col, vec3(1.0), min(1.0, ring * 3.0)), (a + ring) * vAlpha);
}
`

// Backdrop stars: fixed pixel size per star, a slight colour spread, and a slow twinkle.
export const STAR_VERT = /* glsl */ `
uniform float uTime;
uniform float uReduced;
attribute vec3 aStar; // x size px, y twinkle phase, z warmth 0 (blue-white) .. 1 (warm)
varying float vAlpha;
varying float vWarm;
void main() {
  float tw = uReduced > 0.5 ? 1.0 : 0.82 + 0.18 * sin(uTime * (0.6 + fract(aStar.y) * 0.9) + aStar.y * 6.2831);
  vAlpha = (0.35 + 0.3 * smoothstep(1.0, 2.6, aStar.x)) * tw;
  vWarm = aStar.z;
  gl_PointSize = aStar.x;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`

export const STAR_FRAG = /* glsl */ `
varying float vAlpha;
varying float vWarm;
void main() {
  float d = length(gl_PointCoord - 0.5) * 2.0;
  if (d > 1.0) discard;
  float a = 1.0 - smoothstep(0.2, 1.0, d);
  vec3 col = mix(vec3(0.70, 0.78, 1.0), vec3(1.0, 0.86, 0.72), vWarm);
  gl_FragColor = vec4(col, a * vAlpha);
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

export const GATE_VERT = /* glsl */ `
uniform float uScale;
uniform float uWorldSize;
attribute float aKind;
varying float vKind;
void main() {
  vKind = aKind;
  vec4 mv = modelViewMatrix * vec4(position, 1.0);
  gl_PointSize = clamp(uWorldSize * uScale / -mv.z, 6.0, 256.0);
  gl_Position = projectionMatrix * mv;
}
`

export const GATE_FRAG = /* glsl */ `
uniform sampler2D uSheet;
uniform float uTime;
uniform float uReduced;
uniform vec2 uDrive;
varying float vKind;
const float FRAMES = 16.0;
const vec3 BLUESKY = vec3(0.290, 0.639, 1.0);
const vec3 WIKIPEDIA = vec3(0.961, 0.690, 0.255);
vec3 sheetFrame(float f, vec2 pc) {
  vec2 cell = vec2(mod(f, 4.0) + step(0.5, vKind) * 4.0, floor(f / 4.0));
  return texture2D(uSheet, vec2((cell.x + pc.x) / 8.0, 1.0 - (cell.y + pc.y) / 4.0)).rgb;
}
void main() {
  vec2 pc = clamp(gl_PointCoord, 0.02, 0.98);
  float period = vKind < 0.5 ? 5.0 : 9.0;
  float t = uReduced > 0.5 ? 0.0 : fract(uTime / period) * FRAMES;
  float f0 = floor(t);
  vec3 s = mix(sheetFrame(f0, pc), sheetFrame(mod(f0 + 1.0, FRAMES), pc), t - f0);
  float drive = vKind < 0.5 ? uDrive.x : uDrive.y;
  vec3 tint = vKind < 0.5 ? BLUESKY : WIKIPEDIA;
  float glow = s.r * (0.5 + 0.5 * drive) + s.g * (0.1 + 0.9 * drive);
  float flare = s.b * (0.25 + 0.75 * drive);
  vec3 col = mix(tint, vec3(1.0), min(1.0, flare * 0.7 + s.r * 0.2));
  float a = min(1.0, glow + flare * 0.55) * (0.4 + 0.6 * drive);
  if (a <= 0.003) discard;
  gl_FragColor = vec4(col, a);
}
`

// Nebula backdrop: an equirectangular image looked up by view direction.
export const BACKDROP_VERT = /* glsl */ `
varying vec3 vDir;
void main() {
  vec4 wp = modelMatrix * vec4(position, 1.0);
  vDir = wp.xyz - cameraPosition;
  gl_Position = projectionMatrix * viewMatrix * wp;
}
`

export const BACKDROP_FRAG = /* glsl */ `
uniform sampler2D uMap;
uniform sampler2D uFlow;
uniform float uGain;
uniform vec3 uBase;
uniform float uTime;
uniform float uReduced;
varying vec3 vDir;
const float PI = 3.141592653589793;
const float CYCLE_SECONDS = 40.0;
const vec2 FLOW_REACH = vec2(0.014, 0.028);
void main() {
  vec3 d = normalize(vDir);
  vec2 uv = vec2(atan(d.z, d.x) / (2.0 * PI) + 0.5, asin(clamp(d.y, -1.0, 1.0)) / PI + 0.5);
  vec2 flow = texture2D(uFlow, uv).rg * 2.0 - 1.0;
  float poleFade = 1.0 - smoothstep(0.6, 0.95, abs(d.y));
  vec2 reach = flow * FLOW_REACH * poleFade * (1.0 - uReduced);
  float cycle = uTime / CYCLE_SECONDS;
  float phaseA = fract(cycle);
  float phaseB = fract(cycle + 0.5);
  float weightA = 1.0 - abs(1.0 - 2.0 * phaseA);
  vec3 a = texture2D(uMap, uv + reach * (phaseA - 0.5)).rgb;
  vec3 b = texture2D(uMap, uv + reach * (phaseB - 0.5)).rgb;
  gl_FragColor = vec4(uBase + mix(b, a, weightA) * uGain, 1.0);
}
`
