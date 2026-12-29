// 全部材质都由代码算出，没有任何图片贴图。颜色来自顶点色，格子纹按布料的经纬坐标（米）计算。
import * as THREE from 'three';
const C = THREE.ShaderChunk;
const lights = (from, to) => { const s = C.lights_physical_pars_fragment; if (!s.includes(from)) console.warn('shader patch missed'); return s.replace(from, to); };
const DIFF = 'reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );';
const SPEC = 'reflectedLight.directSpecular += irradiance * BRDF_GGX( directLight.direction, geometryViewDir, geometryNormal, material );';

// 皮肤：红光散得更远，明暗交界处偏暖
function skin(m) {
  m.onBeforeCompile = s => {
    s.fragmentShader = s.fragmentShader.replace('#include <lights_physical_pars_fragment>', lights(DIFF, `
      vec3 wr = vec3( .46, .24, .17 );
      vec3 sss = saturate( ( vec3( dot( geometryNormal, directLight.direction ) ) + wr ) / ( ( 1. + wr ) * ( 1. + wr * .35 ) ) );
      reflectedLight.directDiffuse += sss * directLight.color * BRDF_Lambert( material.diffuseColor );`));
  };
  return m;
}
// 头发和尾巴：沿发丝方向的双层高光
function strand(m, k) {
  m.userData.tint = { value: new THREE.Vector4(0, 0, 0, 0) };          // 换发色：xyz = 目标颜色，w = 1 时启用，保留每根发丝的深浅
  m.onBeforeCompile = s => {
    s.uniforms.uTint = m.userData.tint;
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec3 _dir;\nvarying vec3 vDir;')
      .replace('#include <skinnormal_vertex>', `#include <skinnormal_vertex>
        vec3 dirT = _dir;
        #ifdef USE_SKINNING
          dirT = vec4( skinMatrix * vec4( dirT, 0. ) ).xyz;
        #endif
        vDir = normalize( ( modelViewMatrix * vec4( dirT, 0. ) ).xyz );`);
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vDir;\nuniform vec4 uTint;')
      .replace('#include <color_fragment>', `#include <color_fragment>
        float shadeK = dot( diffuseColor.rgb, vec3( .3333 ) ) / .0112;
        diffuseColor.rgb = mix( diffuseColor.rgb, uTint.xyz * clamp( pow( shadeK, .55 ), .22, 1.45 ), uTint.w );`)
      .replace('#include <lights_physical_pars_fragment>', lights(DIFF, `
        float wl = saturate( ( dot( geometryNormal, directLight.direction ) + .35 ) / 1.35 );
        reflectedLight.directDiffuse += wl * directLight.color * BRDF_Lambert( material.diffuseColor ) * ${k.diff.toFixed(2)};`).replace(SPEC, `
        vec3 hv = normalize( directLight.direction + geometryViewDir );
        vec3 t1 = normalize( vDir + geometryNormal * .10 ), t2 = normalize( vDir - geometryNormal * .16 );
        float h1 = dot( t1, hv ), h2 = dot( t2, hv );
        float s1 = pow( max( 0., 1. - h1 * h1 ), ${k.p1.toFixed(1)} ), s2 = pow( max( 0., 1. - h2 * h2 ), ${k.p2.toFixed(1)} );
        float lit = saturate( dot( geometryNormal, directLight.direction ) * 1.2 + .15 );
        reflectedLight.directSpecular += lit * directLight.color * ( vec3( 1., .93, .87 ) * s1 * ${k.a1.toFixed(3)} + ( material.diffuseColor * 2.2 + .012 ) * s2 * ${k.a2.toFixed(3)} );`));
  };
  return m;
}
// 格子布：经线和纬线各按同一套条纹上色，再按斜纹交织
function plaid(m) {
  m.onBeforeCompile = s => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vCloth;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvCloth = uv;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
      varying vec2 vCloth;
      float bandAt( float x, float a, float b, float w ) { return smoothstep( a - w, a + w, x ) - smoothstep( b - w, b + w, x ); }
      float yarn( float u ) {              // 1 = 白线，0 = 黑线；一个循环 7.6 厘米
        float p = u / .076, w = clamp( fwidth( p ), .004, .12 ); float x = fract( p );
        float dark = bandAt( x, .0, .49, w );
        float fine = bandAt( x, .115, .14, w ) + bandAt( x, .235, .265, w ) + bandAt( x, .36, .385, w );
        float thin = bandAt( x, .60, .635, w ) + bandAt( x, .865, .90, w );
        return clamp( 1. - dark + fine * .85 - thin * .8, 0., 1. );
      }`).replace('#include <color_fragment>', `#include <color_fragment>
        float warp = yarn( vCloth.x ), weft = yarn( vCloth.y + .02 );
        float tw = fract( ( vCloth.x + vCloth.y ) / .00152 ), fade = 1. - smoothstep( .25, .9, fwidth( ( vCloth.x + vCloth.y ) / .00152 ) );
        float pick = mix( .5, smoothstep( .35, .65, abs( tw * 2. - 1. ) ), fade * .8 );
        float v = mix( warp, weft, pick );
        diffuseColor.rgb *= mix( vec3( .0085, .0082, .0095 ), vec3( .80, .775, .755 ), pow( v, 1.35 ) );`);
  };
  return m;
}
// 丝袜：正对镜头处透肤色，侧面更黑，脚尖加厚
function sheer(m) {
  m.onBeforeCompile = s => {
    s.fragmentShader = s.fragmentShader.replace('#include <color_fragment>', '#include <color_fragment>\nfloat toe = saturate( ( 1. - vColor.g ) / .6 );\ndiffuseColor.rgb = vec3( .0075, .0066, .0070 );')
      .replace('#include <opaque_fragment>', `float edge = 1. - saturate( dot( normal, normalize( vViewPosition ) ) );
        diffuseColor.a = clamp( mix( .60, .97, pow( edge, 1.25 ) ) + toe * .22, 0., .98 );
        #include <opaque_fragment>`);
  };
  return m;
}
export function buildMaterial(name, base) {
  const std = o => new THREE.MeshStandardMaterial({ vertexColors: true, color: base, metalness: 0, ...o }), D = THREE.DoubleSide;
  switch (name) {
    case 'skin': return skin(new THREE.MeshPhysicalMaterial({ vertexColors: true, color: base, roughness: .50, specularIntensity: .55, envMapIntensity: .8 }));
    case 'caruncle': return std({ roughness: .35 });
    case 'eyes': return std({ roughness: .30, envMapIntensity: .7 });
    case 'cornea': return new THREE.MeshPhysicalMaterial({ color: 0x000000, roughness: .03, specularIntensity: 1, envMapIntensity: .8, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false });
    case 'lash': case 'brow': return std({ roughness: .8, side: D, envMapIntensity: .3 });
    case 'shirt': return plaid(new THREE.MeshPhysicalMaterial({ color: 0xffffff, roughness: .86, specularIntensity: .35, side: D }));
    case 'buttons': return std({ roughness: .28 });
    case 'skirt': return new THREE.MeshPhysicalMaterial({ color: 0x141316, roughness: .70, specularIntensity: .6, sheen: .6, sheenRoughness: .45, sheenColor: 0x4a464e, side: D });
    case 'shorts': return std({ color: 0x08080a, vertexColors: false, roughness: .9, side: D });
    case 'stocking': return sheer(std({ color: 0xffffff, roughness: .55, transparent: true, envMapIntensity: .5 }));
    case 'band': return std({ color: 0x0b0a0b, vertexColors: false, roughness: .7 });
    case 'cap': return std({ roughness: .9, envMapIntensity: .15 });
    case 'hair': case 'bangs': return strand(std({ roughness: .62, envMapIntensity: .34, side: D }), { diff: .95, p1: 120, a1: .026, p2: 24, a2: .34 });
    case 'tail': return strand(std({ roughness: .8, envMapIntensity: .35, side: D }), { diff: 1.0, p1: 40, a1: .016, p2: 12, a2: .5 });
    default: return std({ roughness: .7 });
  }
}
