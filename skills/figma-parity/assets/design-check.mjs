#!/usr/bin/env node
// Figma 정합 검사: design/screens.json 의 화면마다
//   1) 기준 PNG(design/figma/<name>.png, FIGMA_TOKEN 있으면 Figma REST 로 갱신)
//   2) 시뮬레이터 캡처(Maestro takeScreenshot → design/actual/<name>.png)
//   3) 같은 크기로 맞춘 뒤 odiff 비교 → 일치율
//   4) design/report/index.html (기준 | 구현 | diff)
//   5) scroll 이 있는 긴 화면은 끝까지 밀며 찍어 이어 붙인 전체 길이도 Figma 프레임 전체와 비교 (<name>:전체)
// 일치율이 화면 임계값 미만이면 실패.
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync, copyFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const cfg = JSON.parse(readFileSync(path.join(root, 'design/screens.json'), 'utf8'));
const env = { ...process.env, PATH: `${process.env.HOME}/.maestro/bin:${process.env.HOME}/.local/bin:${process.env.PATH}` };
const dirs = ['figma', 'actual', 'report'].map((d) => path.join(root, 'design', d));
dirs.forEach((d) => mkdirSync(d, { recursive: true }));
const [figmaDir, actualDir, reportDir] = dirs;

const sh = (cmd, args, opts = {}) => execFileSync(cmd, args, { cwd: root, env, stdio: 'pipe', ...opts }).toString();

// 훅 환경에선 PATH 첫 python3 이 PIL·numpy 없는 /usr/bin 일 수 있다 — 둘 다 있는 것을 고른다 (모든 python 호출은 이걸 쓴다)
const python = [process.env.PYTHON, 'python3', '/opt/homebrew/bin/python3', '/usr/local/bin/python3'].filter(Boolean).find((p) => {
  try {
    execFileSync(p, ['-c', 'import PIL, numpy'], { env, stdio: 'ignore' });
    return true;
  } catch {
    return false;
  }
});
if (!python) throw new Error('PIL·numpy 있는 python3 없음 — pip install pillow numpy');

async function refreshFigma() {
  const token = process.env.FIGMA_TOKEN;
  if (!token) return console.log('FIGMA_TOKEN 없음 — 커밋된 design/figma/*.png 기준 사용');
  const ids = cfg.screens.filter((s) => s.node).map((s) => s.node).join(',');
  const res = await fetch(`https://api.figma.com/v1/images/${cfg.fileKey}?ids=${encodeURIComponent(ids)}&scale=1&format=png`, {
    headers: { 'X-Figma-Token': token },
  });
  const body = await res.json();
  if (!res.ok || body.err) return console.warn(`Figma REST 실패(${res.status} ${body.err}) — 커밋된 기준 사용`);
  for (const s of cfg.screens) {
    const url = body.images[s.node];
    if (!url) continue;
    const png = Buffer.from(await (await fetch(url)).arrayBuffer());
    writeFileSync(path.join(figmaDir, `${s.name}.png`), png);
  }
  console.log('Figma 기준 갱신 완료');
}

function size(file) {
  const out = sh('sips', ['-g', 'pixelWidth', '-g', 'pixelHeight', file]);
  return { w: Number(/pixelWidth: (\d+)/.exec(out)[1]), h: Number(/pixelHeight: (\d+)/.exec(out)[1]) };
}

/**
 * 픽스처 모드 앱은 화면 왼쪽 위에 Figma 프레임(360×800pt)을 그대로 그린다.
 * 캡처에서 그 영역(기기 배율 scale)만 잘라 1pt=1px 로 줄여 기준과 같은 좌표로 맞춘다. 마스크 영역은 둘 다 회색으로 칠한다.
 */
function normalize(s, figma, actual) {
  const dir = path.join(reportDir, s.name);
  mkdirSync(dir, { recursive: true });
  const base = path.join(dir, 'figma.png');
  const impl = path.join(dir, 'impl.png');
  copyFileSync(figma, base);
  copyFileSync(actual, impl);
  const fs = size(base);
  const h = Math.min(fs.h, s.crop?.height ?? fs.h, cfg.device.height);
  const w = cfg.device.width;
  const scale = cfg.device.scale;
  // anchor.bottom: 시트처럼 프레임 아래에 붙는 부품 — 기준(부품만)을 프레임 바닥에서 bottom 만큼 위 영역과 비교
  const top = s.anchor ? cfg.device.height - s.anchor.bottom - h : 0;
  const py = `import sys
from PIL import Image
w, h, k, t = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
Image.open(sys.argv[5]).convert('RGB').crop((0, 0, w, h)).save(sys.argv[5])
Image.open(sys.argv[6]).convert('RGB').crop((0, t * k, w * k, (t + h) * k)).resize((w, h), Image.LANCZOS).save(sys.argv[6])`;
  sh(python, ['-c', py, String(w), String(h), String(scale), String(top), base, impl]);
  // devMask: Expo Go 개발 메뉴 버튼처럼 개발 클라이언트만 그리는 부품 — Expo Go 캡처일 때 모든 화면에 덧씌운다
  const mask = [...(s.mask ?? []), ...(expoGo ? cfg.devMask ?? [] : [])];
  if (mask.length) {
    const py = `
import sys
from PIL import Image, ImageDraw
for f in sys.argv[2:]:
    im = Image.open(f).convert('RGBA'); d = ImageDraw.Draw(im)
    for r in __import__('json').loads(sys.argv[1]):
        d.rectangle([r['x'], r['y'], r['x'] + r['w'], r['y'] + r['h']], fill=(128,128,128,255))
    im.save(f)`;
    try {
      sh(python, ['-c', py, JSON.stringify(mask), base, impl]);
    } catch {
      console.warn(`  (${s.name}) PIL 없음 — 마스크 생략`);
    }
  }
  return { base, impl, dir };
}

/** 긴 화면: 화면 flow 뒤에 swipe + takeScreenshot 을 붙인 임시 flow (첫 장은 원래 flow 가 찍는다) */
function scrollFlow(s, dir) {
  const steps = Array.from({ length: s.scroll.swipes ?? 8 }, (_, i) => `- swipe:
    start: 50%,70%
    end: 50%,40%
    duration: 2000
- waitForAnimationToEnd
- takeScreenshot: design/actual/${s.name}-s${i + 1}`).join('\n');
  const file = path.join(dir, `${s.name}-scroll.yaml`);
  writeFileSync(file, `appId: \${APP_ID}\n---\n- runFlow:\n    file: ${path.join(root, s.flow)}\n${steps}\n`);
  return file;
}

/** 이어 붙인 앱 전체 길이 vs Figma 프레임 전체. 높이가 다르면 짧은 쪽을 회색으로 채워 차이로 센다 */
function normalizeFull(s, figma) {
  const shots = readdirSync(actualDir)
    .filter((f) => f.startsWith(`${s.name}-s`) && f.endsWith('.png'))
    .sort((a, b) => Number(/-s(\d+)/.exec(a)[1]) - Number(/-s(\d+)/.exec(b)[1]))
    .map((f) => path.join(actualDir, f));
  const full = path.join(actualDir, `${s.name}-full.png`);
  const { width: w, height: h, scale: k } = cfg.device;
  console.log('  ' + sh(python, [path.join(root, 'scripts/stitch-scroll.py'), full, String(w), String(h), String(k), path.join(actualDir, `${s.name}.png`), ...shots]).trim());
  const dir = path.join(reportDir, `${s.name}-full`);
  mkdirSync(dir, { recursive: true });
  const base = path.join(dir, 'figma.png');
  const impl = path.join(dir, 'impl.png');
  const mask = [...(s.scroll.mask ?? []), ...(expoGo ? cfg.devMask ?? [] : [])];
  const py = `import sys, json
from PIL import Image, ImageDraw
a, b = Image.open(sys.argv[1]).convert('RGB'), Image.open(sys.argv[2]).convert('RGB')
H = max(a.height, b.height)
for im, out in ((a, sys.argv[3]), (b, sys.argv[4])):
    c = Image.new('RGB', (im.width, H), (128, 128, 128)); c.paste(im, (0, 0)); d = ImageDraw.Draw(c)
    for r in json.loads(sys.argv[5]):
        d.rectangle([r['x'], r['y'], r['x'] + r['w'], r['y'] + r['h']], fill=(128, 128, 128))
    c.save(out)
print(a.height, b.height)`;
  const [fh, ih] = sh(python, ['-c', py, figma, full, base, impl, JSON.stringify(mask)]).trim().split(' ').map(Number);
  return { base, impl, dir, fh, ih };
}

function compare(base, impl, diff) {
  let out = '';
  try {
    out = sh('npx', ['odiff', base, impl, diff, '--threshold=0.15', '--antialiasing']);
  } catch (e) {
    out = `${e.stdout ?? ''}${e.stderr ?? ''}`;
  }
  if (/identical/i.test(out)) return 1;
  const m = /([\d.]+)%/.exec(out);
  return m ? 1 - Number(m[1]) / 100 : 0;
}

await refreshFigma();

// ── 게이트: 일치율로는 안 보이는 결함 (실제로 사용자 기기에서 먼저 발견된 것들) ──
let gateFail = 0;
const g = cfg.gates ?? {};
// 1) 에셋: 밝은 배경에서 오려 낸 흰 테두리 · 놓이는 곳과 다른 배경을 품은 불투명 PNG
if (g.assets) {
  try {
    console.log(sh(python, ['scripts/asset-check.py', g.assets, 'design/screens.json']).trim());
  } catch (e) {
    console.error(`✗ 에셋 게이트\n${e.stdout ?? ''}${e.stderr ?? ''}`);
    gateFail++;
  }
}
// 2) 폰트: Expo Go 는 useFonts 로 런타임 등록돼 멀쩡해 보이지만 릴리스 빌드는 빌드 시 임베드해야 한다
if (g.fonts) {
  const app = JSON.parse(readFileSync(g.fonts.appJson, 'utf8'));
  const plugin = (app.expo?.plugins ?? []).find((p) => Array.isArray(p) && p[0] === 'expo-font');
  const embedded = new Set((plugin?.[1]?.fonts ?? []).map((f) => path.basename(f)));
  const missing = readdirSync(g.fonts.dir).filter((f) => /\.(otf|ttf)$/.test(f) && !embedded.has(f));
  if (missing.length) {
    console.error(`✗ 폰트 게이트: 릴리스 빌드에 임베드 안 됨 (expo-font plugin fonts) — ${missing.join(', ')}`);
    gateFail++;
  } else console.log(`폰트 OK (${embedded.size}개 임베드)`);
}
// 4) 노드별 스펙 감사: 일치율이 0.5% 도 안 깎는 radius·알파·그림자·문구 차이는 표로만 잡힌다
//    design/audit/<name>.md — 'Figma 노드 | 속성 | 시안 | 코드 | 판정(✓/✗/의도)' 표. 없거나 ✗ 행이 남으면 실패
if (g.audit) {
  for (const s of cfg.screens) {
    const f = path.join('design/audit', `${s.name}.md`);
    if (!existsSync(f)) {
      console.error(`✗ 감사 게이트: ${f} 없음 — get_design_context 로 노드마다 스펙을 코드와 대조한 표를 남긴다`);
      gateFail++;
      continue;
    }
    const open = readFileSync(f, 'utf8').split('\n').filter((l) => l.startsWith('|') && l.includes('✗'));
    if (open.length) {
      console.error(`✗ 감사 게이트: ${s.name} 미해결 ${open.length}행\n    ${open.slice(0, 5).join('\n    ')}`);
      gateFail++;
    }
  }
}
// 5) 문구: 글자 하나·따옴표 모양 차이는 일치율 98% 를 그대로 둔다 — Figma 텍스트가 소스에 글자 그대로 있는지 본다
//    design/texts/<name>.json (extract-texts.py 로 get_design_context 결과에서 추출) · 동적 값은 화면별 texts.ignore
if (g.texts) {
  try {
    console.log(sh(python, ['scripts/text-check.py', 'design/screens.json', g.texts.dir, ...g.texts.src]).trim());
  } catch (e) {
    console.error(`✗ 문구 게이트\n${e.stdout ?? ''}${e.stderr ?? ''}`);
    gateFail++;
  }
}
// 3) 마스크: 앱이 그리는 UI 를 가리면 그 부분은 영영 대조되지 않는다 — system(키보드 등) 이거나 다른 행에서 대조(covered)돼야 한다
for (const s of cfg.screens) {
  for (const m of s.mask ?? []) {
    const ok = m.kind === 'system' || (m.kind === 'covered' && cfg.screens.some((x) => `${x.name}:전체` === m.coveredBy && x.scroll));
    if (!ok) {
      console.error(`✗ 마스크 게이트: ${s.name} (${m.x},${m.y} ${m.w}×${m.h}) "${m.note}" — kind system / covered(coveredBy 가 실제 비교 행) 아님`);
      gateFail++;
    }
  }
}
const skipCapture = process.argv.includes('--no-capture');
let maestroEnv = [];
// --no-capture 는 직전 캡처를 쓴다 — 로컬 캡처는 Expo Go 가 기본이라 devMask 를 그대로 적용
let expoGo = skipCapture;
if (!skipCapture) {
  // sim-target.sh 가 네이티브 빌드 / Expo Go 중 하나를 띄우고 Maestro -e 인자를 출력한다
  const out = sh('bash', ['-c', 'source scripts/sim-target.sh >&2; printf "%s\\n" "${MAESTRO_ENV[@]}"'], { stdio: ['ignore', 'pipe', 'inherit'] });
  maestroEnv = out.split('\n').filter(Boolean);
  expoGo = maestroEnv.some((a) => a.includes('host.exp.Exponent'));
}

const rows = [];
let failed = 0;
// --width=N : 넓은 기기 폭으로 다시 찍어 정렬만 본다 (Figma 360pt 절대좌표가 넓은 폭에서 쏠리는지)
const widthArg = process.argv.find((a) => a.startsWith('--width='));
const wideW = widthArg ? Number(widthArg.slice(8)) : null;
const frameFile = 'packages/core/src/components/designFrameWidth.json';
if (wideW) {
  writeFileSync(frameFile, `{ "width": ${wideW} }\n`);
  sh('sleep', ['4']); // Fast Refresh 반영 대기
}
// --only a,b : 해당 화면만 (반복 대조용)
const onlyArg = process.argv.find((a) => a.startsWith('--only='));
const only = onlyArg ? onlyArg.slice(7).split(',') : null;
for (const s of cfg.screens.filter((x) => !only || only.includes(x.name))) {
  const figma = path.join(figmaDir, `${s.name}.png`);
  const actual = path.join(actualDir, `${s.name}.png`);
  if (!skipCapture) {
    try {
      // Maestro 2.x 는 takeScreenshot 경로를 테스트 출력 폴더 기준으로 저장한다 → 출력 폴더를 지정해 꺼내 온다
      const out = mkdtempSync(path.join(os.tmpdir(), 'maestro-'));
      for (const f of readdirSync(actualDir).filter((f) => f.startsWith(`${s.name}-s`))) rmSync(path.join(actualDir, f));
      sh('maestro', ['test', `--test-output-dir=${out}`, ...maestroEnv, s.scroll && !wideW ? scrollFlow(s, out) : s.flow]);
      for (const f of sh('find', [out, '-path', '*/takeScreenshot/design/actual/*.png']).split('\n').filter(Boolean)) {
        copyFileSync(f, path.join(actualDir, path.basename(f)));
      }
      rmSync(out, { recursive: true, force: true });
    } catch (e) {
      console.error(`✗ ${s.name}: 캡처 flow 실패\n${e.stdout ?? ''}`);
      failed++;
      continue;
    }
  }
  if (!existsSync(figma) || !existsSync(actual)) {
    console.error(`✗ ${s.name}: 기준(${existsSync(figma)}) / 캡처(${existsSync(actual)}) 없음`);
    failed++;
    continue;
  }
  if (wideW) {
    const h = Math.min(size(figma).h, s.crop?.height ?? cfg.device.height, cfg.device.height);
    const top = s.anchor ? cfg.device.height - s.anchor.bottom - h : 0;
    const res = sh(python, ['scripts/anchor-check.py', figma, actual, String(wideW), String(h), String(cfg.device.scale), String(top), (s.wide?.ignore ?? []).join(',')]).trim();
    const ok = res === 'OK';
    if (!ok) failed++;
    console.log(`${ok ? '✓' : '✗'} ${(s.name + `@${wideW}`).padEnd(14)} 정렬 ${ok ? 'OK' : '\n    ' + res.split('\n').join('\n    ')}`);
    copyFileSync(actual, path.join(actualDir, `${s.name}-w${wideW}.png`));
    continue;
  }
  // 1~2pt 어긋남은 일치율을 0.1% 도 안 깎는다 — 행(글자·요소 띠)마다 이동량을 따로 잰다. ignore: 'y0-y1' (intendedDiffs 로 정한 행)
  const offsets = (d, o) => {
    const res = sh(python, ['scripts/offset-check.py', path.join(d, 'figma.png'), path.join(d, 'impl.png'), String(o?.min ?? 2), (o?.ignore ?? []).join(',')]).trim();
    return res === 'OK' ? '' : '\n    행 어긋남 ' + res.split('\n').join('\n    행 어긋남 ');
  };
  const { base, impl, dir } = normalize(s, figma, actual);
  const score = compare(base, impl, path.join(dir, 'diff.png'));
  const th = s.threshold ?? cfg.defaultThreshold;
  const off = offsets(dir, s.offsets);
  const ok = score >= th && !off;
  if (!ok) failed++;
  console.log(`${ok ? '✓' : '✗'} ${s.name.padEnd(14)} 일치율 ${(score * 100).toFixed(1)}% (기준 ${th * 100}%)${off}`);
  rows.push({ ...s, score, th, ok });
  // 첫 화면 점수만 보고 '다 맞다'고 하지 않도록 긴 화면은 끝까지 비교한다
  if (s.scroll) {
    const f = normalizeFull(s, figma);
    const fs = compare(f.base, f.impl, path.join(f.dir, 'diff.png'));
    const fth = s.scroll.threshold ?? th;
    const gap = f.ih - f.fh;
    // 아래 여백 12pt 가 남아도 일치율은 98% 를 넘는다 — 길이는 따로 판정한다
    const lenOk = Math.abs(gap) <= (s.scroll.lengthTolerance ?? 2);
    const foff = offsets(f.dir, s.scroll.offsets);
    const fok = fs >= fth && lenOk && !foff;
    if (!fok) failed++;
    console.log(`${fok ? '✓' : '✗'} ${(s.name + ':전체').padEnd(14)} 일치율 ${(fs * 100).toFixed(1)}% (기준 ${fth * 100}%) · 길이 앱 ${f.ih} / 시안 ${f.fh}pt${gap ? ` (${gap > 0 ? '+' : ''}${gap})` : ''}${lenOk ? '' : ' ✗ 길이'}${foff}`);
    rows.push({ ...s, name: `${s.name}-full`, score: fs, th: fth, ok: fok });
  }
}

if (wideW) {
  writeFileSync(frameFile, '{ "width": 360 }\n');
  process.exit(failed || gateFail ? 1 : 0);
}

const html = `<!doctype html><meta charset="utf-8"><title>Figma 정합 리포트</title>
<style>body{font-family:-apple-system,sans-serif;background:#f5f5f7;margin:24px}h2{margin:32px 0 8px}
.row{display:flex;gap:12px}figure{margin:0}img{width:300px;border:1px solid #ddd;background:#fff}
.ok{color:#21b04b}.ng{color:#e5484d}</style>
<h1>Figma 정합 리포트</h1><p>의도된 차이: ${cfg.intendedDiffs.join(' / ')}</p>
${rows
  .map(
    (r) => `<h2>${r.name} <small class="${r.ok ? 'ok' : 'ng'}">${(r.score * 100).toFixed(1)}%</small> <small>Figma ${r.node}</small></h2>
<div class="row">${['figma', 'impl', 'diff']
      .map((k) => `<figure><img src="${r.name}/${k}.png"><figcaption>${k}</figcaption></figure>`)
      .join('')}</div>`,
  )
  .join('\n')}`;
writeFileSync(path.join(reportDir, 'index.html'), html);
console.log(`리포트: design/report/index.html`);
process.exit(failed || gateFail ? 1 : 0);
