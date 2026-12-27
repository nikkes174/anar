// Derived from bilalgursen/liquid-glass controls/glass/runtime.ts
// Upstream commit: eb79ea775ff7f099145a2731c4468dc756337fbf
// The fragment shader is retained from the MIT-licensed source; this adapter supplies one nav-wide texture.
const VERTEX = `#version 300 es
in vec2 aPos;
in vec2 aUv;
out vec2 vUv;
void main() {
  vUv = aUv;
  gl_Position = vec4(aPos, 0.0, 1.0);
}`;

const FRAGMENT = `#version 300 es
precision highp float;
precision highp int;
precision highp sampler2D;

layout( std140 ) uniform Lens {
  vec2 uSize;
  float uUnit;
  vec2 uCenter;
  vec2 uStretch;
  vec2 uHalf;
  float uRadius;
  float uBevel;
  float uRefract;
  vec2 uShift;
  float uMag;
  float uDisp;
  float uBlurC;
  float uBlurE;
  float uBlurShift;
  vec3 uSurface;
  float uTopRefl;
  vec3 uFrostCenter;
  vec3 uFrostEdge;
  float uFrost;
  float uInner;
  vec2 uLightDir;
  float uLightMix;
  float uDevicePx;
  float uRim;
  float uCaustic;
  vec4 uLight;
  float uLensOn;
  float uFgHide;
  float uShSoft;
  float uShOff;
  float uShOp;
};
uniform sampler2D uBack;
uniform sampler2D uFront;

in vec2 vUv;
out vec4 outColor;

vec2 px;
vec2 p;
vec2 st;
vec2 stBack;
vec4 baseTexel;
vec4 base;
vec2 local;
vec2 q;
float dist;
vec2 qH;
float h;
vec2 qHx;
vec2 qHy;
vec3 normal;
float depth;
float edge;
vec2 qDx;
vec2 qDy;
vec2 sdfSlope;
vec2 sdfDir;
vec2 refr;
vec2 origin;
vec2 magnified;
vec2 atG;
vec2 uvG;
float disp;
vec2 atR;
vec2 uvR;
vec2 stR;
float lod;
vec4 texelR;
vec2 uvGreen;
vec2 stG;
vec4 texelG;
vec2 atB;
vec2 uvB;
vec2 stB;
vec4 texelB;
vec3 glass;
float nx;
float up;
float left;
float right;
float down;
float lightCos;
float facing;
vec3 rimCol;
float away;
float lean;
float rimW;
float aa;
float mask;
vec2 stFg;
vec2 stFront;
vec4 fgTexel;
vec4 fg;
vec2 qNear;
vec2 qFar;
float keep;
vec4 col;

void main() {
  px = ( vec2( vUv.x, ( 1.0 - vUv.y ) ) * uSize );
  p = ( px / vec2( uUnit ) );
  st = vec2( vUv.x, vUv.y );
  stBack = st;
  baseTexel = texture( uBack, stBack );
  base = baseTexel;

  // The lens: this pixel from its centre, and how far outside its edge (negative inside)
  local = ( ( p - uCenter ) / uStretch );
  q = ( ( abs( local ) - uHalf ) + vec2( uRadius ) );
  dist = ( ( length( max( q, 0.0 ) ) + min( max( q.x, q.y ), 0.0 ) ) - uRadius );

  // Surface normal from the bevel height field (0 at the rim, 1 across the flat middle)
  qH = ( ( abs( local ) - uHalf ) + vec2( uRadius ) );
  h = sqrt( ( 1.0 - pow( ( 1.0 - pow( clamp( ( ( - ( ( length( max( qH, 0.0 ) ) + min( max( qH.x, qH.y ), 0.0 ) ) - uRadius ) ) / uBevel ), 0.0, 1.0 ), 0.7142857142857143 ) ), 2.0 ) ) );
  qHx = ( ( abs( ( local + vec2( 1.25, 0.0 ) ) ) - uHalf ) + vec2( uRadius ) );
  qHy = ( ( abs( ( local + vec2( 0.0, 1.25 ) ) ) - uHalf ) + vec2( uRadius ) );
  normal = normalize( vec3( ( - ( ( vec2( ( sqrt( ( 1.0 - pow( ( 1.0 - pow( clamp( ( ( - ( ( length( max( qHx, 0.0 ) ) + min( max( qHx.x, qHx.y ), 0.0 ) ) - uRadius ) ) / uBevel ), 0.0, 1.0 ), 0.7142857142857143 ) ), 2.0 ) ) ) - h ), ( sqrt( ( 1.0 - pow( ( 1.0 - pow( clamp( ( ( - ( ( length( max( qHy, 0.0 ) ) + min( max( qHy.x, qHy.y ), 0.0 ) ) - uRadius ) ) / uBevel ), 0.0, 1.0 ), 0.7142857142857143 ) ), 2.0 ) ) ) - h ) ) / vec2( 1.25 ) ) * vec2( 42.0 ) ) ), 1.0 ) );
  depth = clamp( ( 1.0 - h ), 0.0, 1.0 );
  edge = smoothstep( ( uBevel * 0.35 ), 0.0, ( - dist ) );
  qDx = ( ( abs( ( local + vec2( 1.25, 0.0 ) ) ) - uHalf ) + vec2( uRadius ) );
  qDy = ( ( abs( ( local + vec2( 0.0, 1.25 ) ) ) - uHalf ) + vec2( uRadius ) );
  // On the diagonal of a box's flat middle a step to either side leaves the distance as it was:
  // the slope is ( 0, 0 ), and normalize() of that is not a number, which some GPUs draw as a
  // stray pixel. There the glass is flat, so it faces nowhere. Every other pixel is as it was.
  sdfSlope = vec2( ( ( ( length( max( qDx, 0.0 ) ) + min( max( qDx.x, qDx.y ), 0.0 ) ) - uRadius ) - dist ), ( ( ( length( max( qDy, 0.0 ) ) + min( max( qDy.x, qDy.y ), 0.0 ) ) - uRadius ) - dist ) );
  sdfDir = ( dot( sdfSlope, sdfSlope ) > 0.0 ) ? normalize( sdfSlope ) : vec2( 0.0 );

  // Refraction with chromatic dispersion; the layers are read where nothing was drawn as the
  // surface the control sits on
  refr = ( - ( ( sdfDir * vec2( uRefract ) ) * vec2( pow( edge, 1.6 ) ) ) );
  origin = ( uCenter + uShift );
  magnified = ( local * vec2( ( 1.0 / ( ( uMag * h ) + 1.0 ) ) ) );
  atG = ( ( ( origin + magnified ) + refr ) * vec2( uUnit ) );
  uvG = clamp( vec2( ( atG.x / uSize.x ), ( 1.0 - ( atG.y / uSize.y ) ) ), vec2( 0.0005, 0.0005 ), vec2( 0.9995, 0.9995 ) );
  disp = ( uDisp * 0.35 );
  atR = ( ( ( origin + magnified ) + ( refr * vec2( ( disp + 1.0 ) ) ) ) * vec2( uUnit ) );
  uvR = clamp( vec2( ( atR.x / uSize.x ), ( 1.0 - ( atR.y / uSize.y ) ) ), vec2( 0.0005, 0.0005 ), vec2( 0.9995, 0.9995 ) );
  stR = uvR;
  lod = max( ( mix( uBlurC, uBlurE, pow( edge, 1.3 ) ) + uBlurShift ), 0.0 );
  texelR = textureLod( uBack, stR, lod );
  uvGreen = uvG;
  stG = uvGreen;
  texelG = textureLod( uBack, stG, lod );
  atB = ( ( ( origin + magnified ) + ( refr * vec2( ( 1.0 - disp ) ) ) ) * vec2( uUnit ) );
  uvB = clamp( vec2( ( atB.x / uSize.x ), ( 1.0 - ( atB.y / uSize.y ) ) ), vec2( 0.0005, 0.0005 ), vec2( 0.9995, 0.9995 ) );
  stB = uvB;
  texelB = textureLod( uBack, stB, lod );
  glass = vec3( ( texelR.xyz + ( vec3( ( 1.0 - texelR.w ) ) * uSurface ) ).x, ( texelG.xyz + ( vec3( ( 1.0 - texelG.w ) ) * uSurface ) ).y, ( texelB.xyz + ( vec3( ( 1.0 - texelB.w ) ) * uSurface ) ).z );

  // Top reflection
  nx = ( local.x / uHalf.x );
  glass = ( glass * pow( clamp( ( vec3( 1.0 ) - ( vec3( 1.0, 1.0, 0.72 ) * vec3( ( ( ( ( smoothstep( 0.75, -0.05, ( local.y / uHalf.y ) ) * ( ( nx * -0.12 ) + 1.0 ) ) * uTopRefl ) * 0.6 ) + 0.02 ) ) ) ), vec3( 0.0 ), vec3( 1.0 ) ), vec3( 0.45454545454545453 ) ) );

  // Frosted resting state
  glass = mix( glass, mix( uFrostCenter, uFrostEdge, pow( depth, 1.6 ) ), uFrost );

  // Inner shading
  up = clamp( ( - sdfDir.y ), 0.0, 1.0 );
  left = clamp( ( - sdfDir.x ), 0.0, 1.0 );
  right = clamp( sdfDir.x, 0.0, 1.0 );
  down = clamp( sdfDir.y, 0.0, 1.0 );
  glass = ( glass * vec3( pow( clamp( ( 1.0 - ( ( ( smoothstep( ( uBevel * -0.19 ), ( uBevel * -0.024 ), dist ) * ( ( ( up + ( left * 0.6 ) ) + ( right * 0.3 ) ) + ( down * 0.15 ) ) ) * uInner ) * 2.2 ) ), 0.0, 1.0 ), 0.45454545454545453 ) ) );
  glass = ( glass * vec3( pow( clamp( ( 1.0 - ( ( ( smoothstep( ( uBevel * -0.73 ), ( uBevel * -0.13 ), dist ) * left ) * uInner ) * 2.0 ) ), 0.0, 1.0 ), 0.45454545454545453 ) ) );
  glass = ( glass * vec3( pow( clamp( ( 1.0 - ( ( ( exp( ( - pow( abs( ( ( dist + ( uBevel * 0.45 ) ) / ( uBevel * 0.26 ) ) ), 2.0 ) ) ) * ( ( ( ( right * 0.9 ) + ( up * 0.5 ) ) + ( left * 0.4 ) ) + ( down * 0.3 ) ) ) * uInner ) * 1.5 ) ), 0.0, 1.0 ), 0.45454545454545453 ) ) );

  // Rim light + fresnel. With a pointer on the page the rim faces the cursor instead: a bright
  // lit side and a faint cool bounce on the far side, so the highlight drifts a little as the
  // cursor moves. Only lean the fixed studio lighting toward the cursor (0.4): a full swing
  // reads as fake.
  lightCos = dot( sdfDir, uLightDir );
  facing = clamp( lightCos, 0.0, 1.0 );
  rimCol = mix( vec3( 1.0, 1.0, 1.0 ), mix( vec3( 0.82, 0.9, 1.08 ), vec3( 1.2, 0.95, 0.78 ), smoothstep( 0.1, -0.5, nx ) ), ( down * 0.6 ) );
  away = clamp( ( - lightCos ), 0.0, 1.0 );
  lean = ( uLightMix * 0.4 );
  rimCol = mix( rimCol, vec3( 0.12, 0.6, 1.2 ), ( mix( left, away, lean ) * 0.85 ) );
  rimW = max( ( uDevicePx * 1.1 ), 1.0 );
  glass = ( glass + ( rimCol * vec3( ( ( ( smoothstep( ( rimW * 1.6 ), 0.0, abs( ( dist + ( rimW * 1.8 ) ) ) ) * mix( ( ( ( ( pow( right, 2.0 ) * exp( ( - pow( abs( ( local.y / 30.0 ) ), 2.0 ) ) ) ) * 0.9 ) + ( pow( down, 2.0 ) * 0.2 ) ) + ( pow( left, 2.0 ) * 0.55 ) ), ( ( pow( facing, 2.0 ) * 0.9 ) + ( pow( away, 2.0 ) * 0.55 ) ), lean ) ) * uRim ) + ( ( pow( clamp( ( 1.0 - normal.z ), 0.0, 1.0 ), 6.0 ) * mix( right, facing, lean ) ) * 0.02 ) ) ) ) );

  // Caustic
  glass = ( glass + ( vec3( 1.0, 0.92, 0.86 ) * vec3( ( ( smoothstep( 0.72, 0.98, depth ) * down ) * uCaustic ) ) ) );

  // Pointer light (LIGHT in engine.ts): white laid over the glass, strongest under the
  // pointer and falling off evenly to nothing at its radius.
  glass = mix( glass, vec3( 1.0, 1.0, 1.0 ), ( uLight.w * max( ( 1.0 - ( length( ( ( p - uCenter ) - uLight.xy ) ) / max( uLight.z, 0.001 ) ) ), 0.0 ) ) );

  // The edge of the lens, one pixel soft
  aa = max( fwidth( dist ), 0.0001 );
  mask = ( smoothstep( aa, ( - aa ), dist ) * uLensOn );

  // Foreground layer on top (optionally hidden inside the clear lens)
  stFg = vec2( vUv.x, vUv.y );
  stFront = stFg;
  fgTexel = texture( uFront, stFront );
  fg = ( fgTexel * vec4( ( 1.0 - ( ( mask * ( 1.0 - uFrost ) ) * uFgHide ) ) ) );

  // Glass drop shadow (tight + ambient), kept close to the glass and faded at the canvas border
  qNear = ( ( abs( ( local - vec2( 0.0, uShOff ) ) ) - uHalf ) + vec2( uRadius ) );
  qFar = ( ( abs( ( local - vec2( 0.0, ( uShOff * 1.6 ) ) ) ) - uHalf ) + vec2( uRadius ) );
  keep = pow( clamp( ( 1.0 - ( ( clamp( ( ( ( ( ( 1.0 - smoothstep( -6.0, uShSoft, ( ( length( max( qNear, 0.0 ) ) + min( max( qNear.x, qNear.y ), 0.0 ) ) - uRadius ) ) ) * uShOp ) + ( ( 1.0 - smoothstep( -10.0, ( uShSoft * 1.5 ), ( ( length( max( qFar, 0.0 ) ) + min( max( qFar.x, qFar.y ), 0.0 ) ) - uRadius ) ) ) * uShOp ) ) * ( ( smoothstep( -0.1, 0.9, ( local.y / uHalf.y ) ) * 0.92 ) + 0.08 ) ) * smoothstep( -4.0, 14.0, dist ) ), 0.0, 0.85 ) * smoothstep( 0.0, 14.0, min( min( px.x, px.y ), min( ( uSize.x - px.x ), ( uSize.y - px.y ) ) ) ) ) * uLensOn ) ), 0.0, 1.0 ), 0.45454545454545453 );

  // Outside the lens the backdrop under its shadow, inside it the glass, and the foreground over both
  col = ( fg + ( mix( vec4( ( base.xyz * vec3( keep ) ), ( base.w + ( ( 1.0 - base.w ) * ( 1.0 - keep ) ) ) ), vec4( clamp( glass, vec3( 0.0 ), vec3( 1.0 ) ), 1.0 ), mask ) * vec4( ( 1.0 - fg.w ) ) ) );
  float shadowAlpha = clamp(1.0 - keep, 0.0, 1.0);
  vec3 shadowColor = vec3(0.24, 0.12, 0.34);
  vec4 shadowLayer = vec4(shadowColor * shadowAlpha, shadowAlpha);
  vec4 glassLayer = vec4(clamp(glass, vec3(0.0), vec3(1.0)), 1.0);
  outColor = mix(shadowLayer, glassLayer, clamp(mask, 0.0, 1.0));
}`;


const QUAD = new Float32Array([
  -1, 1, 0, 1, -1, -1, 0, 0, 1, 1, 1, 1,
  -1, -1, 0, 0, 1, -1, 1, 0, 1, 1, 1, 1
]);
const UNIFORMS = [
  "uSize", "uUnit", "uCenter", "uStretch", "uHalf", "uRadius", "uBevel",
  "uRefract", "uShift", "uMag", "uDisp", "uBlurC", "uBlurE", "uBlurShift",
  "uSurface", "uTopRefl", "uFrostCenter", "uFrostEdge", "uFrost", "uInner",
  "uLightDir", "uLightMix", "uDevicePx", "uRim", "uCaustic", "uLight",
  "uLensOn", "uFgHide", "uShSoft", "uShOff", "uShOp"
];
const OPTICAL_GUTTER = 24;

function compileShader(gl, type, source) {
  const shader = gl.createShader(type);
  if (!shader) throw new Error("Unable to allocate a WebGL shader");
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    const message = gl.getShaderInfoLog(shader) || "Unknown shader error";
    gl.deleteShader(shader);
    throw new Error(message);
  }
  return shader;
}



// The upstream GLSL above is unchanged. This adapter supplies a viewport-aligned
// texture of the page background and the actual DNA canvases, without copying DOM.
function texture(gl, unit, layer, mipmapped) {
  const result = gl.createTexture();
  if (!result) throw new Error("Unable to allocate glass texture");
  gl.activeTexture(gl.TEXTURE0 + unit);
  gl.bindTexture(gl.TEXTURE_2D, result);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mipmapped ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, layer);
  if (mipmapped) gl.generateMipmap(gl.TEXTURE_2D);
  return result;
}

export function createGlassRenderer(nav) {
  const canvas = nav.querySelector(".liquid-nav__canvas");
  const gl = canvas?.getContext("webgl2", {
    alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false
  });
  if (!gl) return null;

  const resources = [];
  function release() {
    for (const dispose of resources.splice(0).reverse()) dispose();
  }
  try {
    const vertex = compileShader(gl, gl.VERTEX_SHADER, VERTEX);
    resources.push(() => gl.deleteShader(vertex));
    const fragment = compileShader(gl, gl.FRAGMENT_SHADER, FRAGMENT);
    resources.push(() => gl.deleteShader(fragment));
    const program = gl.createProgram();
    if (!program) throw new Error("Unable to allocate glass program");
    resources.push(() => gl.deleteProgram(program));
    gl.attachShader(program, vertex);
    gl.attachShader(program, fragment);
    gl.bindAttribLocation(program, 0, "aPos");
    gl.bindAttribLocation(program, 1, "aUv");
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    const quad = gl.createBuffer();
    const uniforms = gl.createBuffer();
    if (quad) resources.push(() => gl.deleteBuffer(quad));
    if (uniforms) resources.push(() => gl.deleteBuffer(uniforms));
    if (!quad || !uniforms) throw new Error("Unable to allocate glass buffers");
    gl.bindBuffer(gl.ARRAY_BUFFER, quad);
    gl.bufferData(gl.ARRAY_BUFFER, QUAD, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0);
    gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 16, 0);
    gl.enableVertexAttribArray(1);
    gl.vertexAttribPointer(1, 2, gl.FLOAT, false, 16, 8);
    const lensBlock = gl.getUniformBlockIndex(program, "Lens");
    if (lensBlock === gl.INVALID_INDEX) throw new Error("Glass uniform block unavailable");
    gl.uniformBlockBinding(program, lensBlock, 0);
    const indices = gl.getUniformIndices(program, UNIFORMS);
    const offsets = gl.getActiveUniforms(program, indices, gl.UNIFORM_OFFSET);
    const at = Object.fromEntries(UNIFORMS.map((name, index) => [name, offsets[index] / 4]));
    const block = new Float32Array(gl.getActiveUniformBlockParameter(program, lensBlock, gl.UNIFORM_BLOCK_DATA_SIZE) / 4);
    gl.bindBufferBase(gl.UNIFORM_BUFFER, 0, uniforms);
    gl.bufferData(gl.UNIFORM_BUFFER, block.byteLength, gl.DYNAMIC_DRAW);
    gl.uniform1i(gl.getUniformLocation(program, "uBack"), 0);
    gl.uniform1i(gl.getUniformLocation(program, "uFront"), 1);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

    const background = document.createElement("canvas");
    const foreground = document.createElement("canvas");
    const ctx = background.getContext("2d");
    if (!ctx) throw new Error("Unable to allocate glass texture layer");
    foreground.width = foreground.height = 1;
    const back = texture(gl, 0, background, true);
    resources.push(() => gl.deleteTexture(back));
    const front = texture(gl, 1, foreground, false);
    resources.push(() => gl.deleteTexture(front));
    let disposed = false;
    let candidates = [];
    let lastCandidateCheck = 0;
    let lastTexturePaint = 0;
    let textureWidth = 0, textureHeight = 0;
    let live = false;

    function drawBackground(bounds, dpr, now) {
      const width = canvas.width, height = canvas.height;
      if (background.width !== width || background.height !== height) {
        background.width = width;
        background.height = height;
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const w = width / dpr, h = height / dpr;
      // Match the fixed page gradient in viewport coordinates.
      const vw = document.documentElement.clientWidth || innerWidth;
      const vh = window.visualViewport?.height || innerHeight;
      const angle = 145 * Math.PI / 180;
      const dx = Math.sin(angle), dy = -Math.cos(angle);
      const extent = (Math.abs(vw * dx) + Math.abs(vh * dy)) / 2;
      const cx = vw / 2 - bounds.left, cy = vh / 2 - bounds.top;
      const gradient = ctx.createLinearGradient(cx - dx * extent, cy - dy * extent, cx + dx * extent, cy + dy * extent);
      gradient.addColorStop(0, "#28133d");
      gradient.addColorStop(0.58, "#482563");
      gradient.addColorStop(1, "#301649");
      ctx.fillStyle = gradient;
      ctx.fillRect(0, 0, w, h);
      if (now - lastCandidateCheck > 750 || !lastCandidateCheck) {
        candidates = [...document.querySelectorAll("#dna-background-global canvas")].filter(item => {
          const r = item.getBoundingClientRect();
          return r.right >= bounds.left - 28 && r.left <= bounds.right + 28 &&
            r.bottom >= bounds.top - 28 && r.top <= bounds.bottom + 28;
        });
        lastCandidateCheck = now || 1;
      }
      for (const item of candidates) {
        if (item.width < 2 || item.height < 2) continue;
        const r = item.getBoundingClientRect();
        if (r.right < bounds.left || r.left > bounds.right || r.bottom < bounds.top || r.top > bounds.bottom) continue;
        ctx.globalAlpha = Number(getComputedStyle(item).opacity) || 0;
        ctx.drawImage(item, r.left - bounds.left, r.top - bounds.top, r.width, r.height);
      }
      ctx.globalAlpha = 1;
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, back);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, background);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, front);
    }

    function render(lensRect, now, pointer) {
      if (disposed || gl.isContextLost() || !nav.isConnected) return;
      const panel = nav.getBoundingClientRect();
      if (!panel.width || !panel.height) return;
      const popup = nav.querySelector(".miniapp-more-menu:not([hidden])");
      const popupRect = popup?.getBoundingClientRect();
      const gutter = OPTICAL_GUTTER;
      const compact = matchMedia("(max-width: 480px)").matches;
      const rawLeft = Math.min(panel.left, popupRect?.left ?? panel.left) - gutter;
      const rawTop = Math.min(panel.top, popupRect?.top ?? panel.top) - gutter;
      const rawRight = Math.max(panel.right, popupRect?.right ?? panel.right) + gutter;
      const rawBottom = Math.max(panel.bottom, popupRect?.bottom ?? panel.bottom) + gutter;
      // Keep the optical canvas inside the mobile viewport while retaining
      // the same glass coordinates relative to the panel and popup.
      const left = compact ? Math.max(0, rawLeft) : rawLeft;
      const top = compact ? Math.max(0, rawTop) : rawTop;
      const right = compact ? Math.min(document.documentElement.clientWidth || innerWidth, rawRight) : rawRight;
      const bottom = compact ? Math.min(innerHeight, rawBottom) : rawBottom;
      const width = right - left, height = bottom - top;
      const dpr = Math.min(devicePixelRatio || 1, 1.5);
      const pixelWidth = Math.round(width * dpr), pixelHeight = Math.round(height * dpr);
      if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
        canvas.width = pixelWidth;
        canvas.height = pixelHeight;
        lastCandidateCheck = 0;
        lastTexturePaint = 0;
      }
      Object.assign(canvas.style, {
        left: (left - panel.left - (compact ? nav.clientLeft : 0)) + "px",
        top: (top - panel.top - (compact ? nav.clientTop : 0)) + "px",
        width: width + "px", height: height + "px"
      });
      const bounds = { left, top, right, bottom };
      // Animate geometry at display rate while uploading the DNA texture at
      // most 15 times per second. Paused/reduced-motion backgrounds stay still.
      const resized = textureWidth !== pixelWidth || textureHeight !== pixelHeight;
      if (resized || !lastTexturePaint || now - lastTexturePaint >= 67) {
        drawBackground(bounds, dpr, now);
        textureWidth = pixelWidth;
        textureHeight = pixelHeight;
        lastTexturePaint = now;
        live = !!document.querySelector("#dna-background-global canvas") &&
          !matchMedia("(prefers-reduced-motion: reduce)").matches;
      }
      gl.viewport(0, 0, pixelWidth, pixelHeight);
      gl.disable(gl.SCISSOR_TEST);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.enable(gl.SCISSOR_TEST);

      function shape(x, y, w, h, radius, frost, rim, surface, activeLens = false) {
        if (w <= 0 || h <= 0) return;
        const centerX = x + w / 2, centerY = y + h / 2;
        const dx = pointer ? pointer.x - left - centerX : -1;
        const dy = pointer ? pointer.y - top - centerY : -1;
        const distance = Math.hypot(dx, dy) || 1;
        const values = {
          uSize: [pixelWidth, pixelHeight], uUnit: dpr, uCenter: [centerX, centerY],
          uStretch: [1, 1], uHalf: [w / 2, h / 2], uRadius: radius,
          uBevel: Math.max(2, Math.min(16, radius * 0.8)), uRefract: 18, uShift: [0, 0],
          uMag: 0.11, uDisp: 0.035, uBlurC: 0.12, uBlurE: 0.65,
          uBlurShift: Math.log2(Math.max(dpr / 2.27, 1e-3)), uSurface: surface,
          uTopRefl: 0.20, uFrostCenter: activeLens ? [0.94, 0.87, 1.0] : [0.90, 0.82, 1.0],
          uFrostEdge: activeLens ? [0.80, 0.69, 0.94] : [0.67, 0.54, 0.85],
          uFrost: frost, uInner: 0.14, uLightDir: [dx / distance, dy / distance],
          uLightMix: pointer ? 1 : 0, uDevicePx: 1 / dpr, uRim: rim, uCaustic: 0.045,
          uLight: [dx, dy, Math.max(w, h) * 0.65, pointer ? 0.08 : 0],
          uLensOn: 1, uFgHide: 0, uShSoft: 10, uShOff: 3, uShOp: 0.10
        };
        for (const [name, value] of Object.entries(values)) {
          if (Array.isArray(value)) block.set(value, at[name]);
          else block[at[name]] = value;
        }
        gl.scissor(
          Math.max(0, Math.floor((x - 20) * dpr)),
          Math.max(0, Math.floor((height - y - h - 20) * dpr)),
          Math.min(pixelWidth, Math.ceil((w + 40) * dpr)),
          Math.min(pixelHeight, Math.ceil((h + 40) * dpr))
        );
        gl.bindBuffer(gl.UNIFORM_BUFFER, uniforms);
        gl.bufferSubData(gl.UNIFORM_BUFFER, 0, block);
        gl.drawArrays(gl.TRIANGLES, 0, 6);
      }
      shape(panel.left - left, panel.top - top, panel.width, panel.height, panel.height / 2, 0.12, 0.85, [0.30, 0.17, 0.43]);
      if (lensRect) {
        shape(panel.left - left + lensRect.x, panel.top - top + lensRect.y,
          lensRect.width, lensRect.height, Math.min(lensRect.width, lensRect.height) / 2 - 1,
          0.76, 1.25, [0.70, 0.55, 0.88], true);
      }
      const sphere = nav.querySelector(".miniapp-nav-item--central .miniapp-nav-icon")?.getBoundingClientRect();
      if (sphere?.width) shape(sphere.left - left, sphere.top - top, sphere.width, sphere.height,
        sphere.width / 2 - 0.5, 0.68, 1.0, [0.68, 0.56, 0.83]);
      if (popupRect?.width) shape(popupRect.left - left, popupRect.top - top, popupRect.width, popupRect.height,
        20, 0.20, 0.85, [0.32, 0.18, 0.46]);
      gl.disable(gl.SCISSOR_TEST);
    }
    return {
      render,
      get live() { return live; },
      destroy() {
        if (disposed) return;
        disposed = true;
        release();
        if (!gl.isContextLost()) gl.getExtension("WEBGL_lose_context")?.loseContext();
      }
    };
  } catch (error) {
    release();
    if (!gl.isContextLost()) gl.getExtension("WEBGL_lose_context")?.loseContext();
    return null;
  }
}
