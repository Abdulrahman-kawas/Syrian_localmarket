// The name is written in the middle, then the page opens. On the first page once a visit; on every page when loading takes long.
// A press closes it. Without movement (device setting) it never shows. The pen runs under the letters as a mask, so what appears is the real wordmark.
{
  const first = 'first' in document.currentScript.dataset, box = (() => { try { return sessionStorage; } catch { return null; } })(), en = (() => { try { return localStorage.getItem('lang') === 'en'; } catch { return false; } })(), root = document.documentElement;
  // Each stroke: width, start and length in milliseconds, path. Lines run along the middle of the letters.
  const AR = [[330, 0, 480, 'M1345 -800L1350 -400C1345 -180 1270 -60 1170 -45'], [250, 430, 620, 'M1230 -50C1090 -20 1040 -110 1000 -230C960 -330 830 -380 740 -270C680 -190 690 -40 570 -45C440 -50 400 -130 405 -260L420 -520'], [190, 480, 420, 'M1090 -30C960 40 800 -10 690 -80'], [230, 1000, 460, 'M400 -370C220 -350 100 -270 100 -150C105 -10 270 -20 320 -160']];
  const a = (x, at) => [[260, at, 260, `M${x + 1070} -440C${x + 850} -410 ${x + 660} -270 ${x + 670} -110C${x + 720} 20 ${x + 880} -30 ${x + 960} -160`], [240, at + 200, 180, `M${x + 1075} -520L${x + 1050} 40`]];
  const m = (x, at) => [[260, at, 150, `M${x + 1370} -520L${x + 1350} 40`], [250, at + 110, 210, `M${x + 1440} -260C${x + 1500} -440 ${x + 1690} -460 ${x + 1690} -240L${x + 1690} 40`], [260, at + 270, 210, `M${x + 1840} -260C${x + 1890} -440 ${x + 2050} -440 ${x + 2050} -200L${x + 2040} 40`]];
  const LA = [[380, 0, 330, 'M200 -820L200 -60L590 -60'], ...a(0, 280), ...m(0, 580), ...m(994, 960), ...a(2610, 1340)];
  const strokes = en ? LA : AR, end = Math.max(...strokes.map(([, at, d]) => at + d));
  let e = null, started = 0, ready = false, gone = false;
  const shut = () => { if (gone) return; gone = true; if (!e) return; e.classList.add('done'); if (first) { root.classList.add('opening'); setTimeout(() => root.classList.remove('opening'), 1300); } setTimeout(() => e.remove(), 600); };
  const open = () => {
    if (e || gone) return; const sym = document.getElementById(en ? 'mark-la' : 'mark-ar'); if (!sym) return;
    const [letters, stars] = [...sym.children].map((p) => p.getAttribute('d')), v = sym.getAttribute('viewBox').split(' ').map(Number); started = performance.now();
    e = document.createElement('div'); e.className = `intro${en ? ' la' : ''}`; e.setAttribute('aria-hidden', 'true');
    e.innerHTML = `<svg viewBox="${v.join(' ')}"><defs><mask id="pen" maskUnits="userSpaceOnUse" x="${v[0] - 200}" y="${v[1] - 200}" width="${v[2] + 400}" height="${v[3] + 400}">${strokes.map(([w, at, d, p]) => `<path class="pen" pathLength="1" stroke-width="${w}" style="--at:${at}ms;--d:${d}ms" d="${p}"/>`).join('')}</mask></defs><path mask="url(#pen)" fill="currentColor" d="${letters}"/><path class="stars" style="--at:${end - 60}ms" fill="var(--star)" fill-rule="evenodd" d="${stars}"/></svg>`;
    document.body.append(e); e.addEventListener('click', shut); setTimeout(shut, 8000);
  };
  const finish = () => { ready = true; if (e) setTimeout(shut, Math.max(0, started + end + 620 - performance.now())); else gone = true; };
  // Ready means: the page can be used, and on the first page its first photograph is there. The rest may still be on its way.
  const usable = (f) => { if (document.readyState === 'loading') addEventListener('DOMContentLoaded', f, { once: true }); else f(); };
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
    const fresh = first && box && !box.getItem('intro');
    if (fresh) { try { box.setItem('intro', '1'); } catch { /* full */ } open(); } else setTimeout(() => ready || open(), 700);
    usable(() => { if (!first) return finish(); const p = new Image(); p.onload = p.onerror = finish; p.src = document.querySelector('.sight.on image').getAttribute('href'); });
  }
}
