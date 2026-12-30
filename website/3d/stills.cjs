// node 3d/stills.cjs   writes stills/food_*.png with a clear ground. Needs Playwright.
const { chromium } = require('playwright'), path = require('path');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--allow-file-access-from-files'] });
  const p = await b.newPage({ viewport: { width: 640, height: 640 } });
  p.on('pageerror', (e) => { console.error(e.message); process.exitCode = 1; });
  await p.goto('file://' + path.join(__dirname, 'stills.html'));
  for (const n of ['sweets', 'bread', 'labneh', 'tomatoes', 'cans', 'meat', 'mujaddara', 'okra', 'sheep', 'wrap', 'carton', 'sack', ...[1, 2, 3, 4, 5, 6, 7, 8, 9].map((i) => 'charm' + i)]) {
    await p.evaluate((x) => shoot(x), n);
    await p.screenshot({ path: path.join(process.argv[2] || path.join(__dirname, 'stills'), `food_${n}.png`), omitBackground: true });
  }
  await b.close();
})();
