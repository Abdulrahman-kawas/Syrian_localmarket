// Source drawings for the build. `node scripts/build-assets.mjs` turns them into the files under assets/.
// Nothing here is shipped in the app bundle.

// Motifs: one 64x64 seamless tile per governorate, one colour. Paths inside class="cut" are knocked out.
export const motif={
 damascus:`<path d="M32 2C48 14 62 20 62 32S48 50 32 62C16 50 2 44 2 32S16 14 32 2Z"/><path d="M32 16c4 6 11 9 11 16s-7 10-11 16c-4-6-11-9-11-16s7-10 11-16ZM32 25v14M0 0c6 5 10 9 12 14M64 0c-6 5-10 9-12 14M0 64c6-5 10-9 12-14M64 64c-6-5-10-9-12-14"/>`,
 rif_dimashq:`<g><path d="M32 32C24 24 25 12 32 10c7 2 8 14 0 22Z"/><path d="M32 32C24 24 25 12 32 10c7 2 8 14 0 22Z" transform="rotate(72 32 32)"/><path d="M32 32C24 24 25 12 32 10c7 2 8 14 0 22Z" transform="rotate(144 32 32)"/><path d="M32 32C24 24 25 12 32 10c7 2 8 14 0 22Z" transform="rotate(216 32 32)"/><path d="M32 32C24 24 25 12 32 10c7 2 8 14 0 22Z" transform="rotate(288 32 32)"/></g><circle cx="32" cy="32" r="3.5" fill="currentColor"/><path d="M0 0c7 2 10 6 10 13M64 0c-7 2-10 6-10 13M0 64c7-2 10-6 10-13M64 64c-7-2-10-6-10-13"/>`,
 aleppo:`<g fill="currentColor" stroke="none"><rect x="2" y="3" width="28" height="13"/><rect x="34" y="3" width="28" height="13"/><rect x="-14" y="19" width="28" height="13"/><rect x="18" y="19" width="28" height="13"/><rect x="50" y="19" width="28" height="13"/><rect x="2" y="35" width="28" height="13"/><rect x="34" y="35" width="28" height="13"/><rect x="-14" y="51" width="28" height="13"/><rect x="18" y="51" width="28" height="13"/><rect x="50" y="51" width="28" height="13"/></g><g data-cut="1"><path d="M10 9.500h12M42 9.500h12M26 25.500h12M10 41.500h12M42 41.500h12M26 57.500h12"/></g>`,
 homs:`<path d="M6 64V30a26 26 0 0 1 52 0V64M14 64V31a18 18 0 0 1 36 0V64M0 34h14M50 34h14M0 64h18M46 64h18M32 4v8M12 14l6 5M52 14l-6 5M0 0h64"/>`,
 hama:`<circle cx="32" cy="32" r="25"/><circle cx="32" cy="32" r="18"/><circle cx="32" cy="32" r="4" fill="currentColor"/><path d="M32 28V2M32 36v26M28 32H2M36 32h26M29.200 29.200 10.800 10.800M34.800 34.800l18.400 18.400M34.800 29.200l18.400-18.400M29.200 34.800 10.800 53.200"/><path d="M39 2.500l3-1M51.500 8.500l3 1M58 20l3 2M58 44l3-2M51.500 55.500l3-1M39 61.500l3 1M25 2.500l-3-1M12.500 8.500l-3 1M6 20l-3 2M6 44l-3-2M12.500 55.500l-3-1M25 61.500l-3 1"/>`,
 latakia:`<g fill="currentColor" stroke="none"><path d="M4 4h16l-6 9v19h-4V13Z"/><path d="M25 4h16l-6 9v19h-4V13Z"/><path d="M62 12v16l-9-6H42v-4h11Z"/><path d="M4 38l12 9-12 9 3-9Z"/><path d="M60 38v16l-9-6H24v-4h27Z" /><path d="M46 4l12 0-6 8Z"/></g>`,
 tartus:`<path d="M4 40h56c-3 12-12 17-28 17S7 52 4 40ZM12 41l5 14M22 41l3 16M32 41v16M42 41l-3 16M52 41l-5 14M32 40V4M32 6C46 12 54 22 56 34H32M28 12C20 18 14 26 12 34h16M0 62c5-4 11-4 16 0s11 4 16 0 11-4 16 0 11 4 16 0"/>`,
 idlib:`<path d="M6 62C16 40 36 20 60 4"/><g fill="currentColor" stroke="none"><path d="M18 42C8 42 4 34 3 26c9 0 15 6 15 16ZM30 28C21 27 17 19 17 11c9 1 14 8 13 17ZM23 36c2 10 10 13 18 13 0-9-8-14-18-13ZM36 22c2 9 10 12 18 11-1-9-8-13-18-11ZM45 14c-7-3-9-9-8-14 7 2 10 7 8 14Z"/><circle cx="47" cy="55" r="5.500"/><circle cx="59" cy="46" r="4"/></g>`,
 raqqa:`<g fill="currentColor" stroke="none"><path d="M9 4h14v5l-2 3c7 3 9 8 9 14 0 8-5 13-7 18v4H9v-4C7 39 2 34 2 26 2 20 4 15 11 12L9 9Z"/><path d="M41 36h14v5l-2 3c7 3 9 8 9 14v6H34v-6c0-6 2-11 9-14l-2-3ZM34 0h28c0 4-4 8-7 12v4H41v-4c-3-4-7-8-7-12Z"/><path d="M48 18l5 6-5 6-5-6ZM16 52l5 6-5 6-5-6Z"/></g><g data-cut="1"><path d="M4 21h24M4 33h24M7 27l3-4 3 4 3-4 3 4 3-4 3 4M36 53h24M39 61l3-4 3 4 3-4 3 4 3-4 3 4"/></g>`,
 deir_ez_zor:`<path d="M0 44h64M0 48h64M10 8v50M14 8v50M50 8v50M54 8v50M8 8h8M48 8h8M8 24h8M48 24h8"/><path d="M0 34C4 28 8 18 12 10c8 22 14 28 20 28s12-6 20-28c4 8 8 18 12 24"/><path d="M20 26v18M26 35v9M32 38v6M38 35v9M44 26v18M4 28v16M60 28v16M0 60c5-3 11-3 16 0M48 60c5-3 11-3 16 0M20 61c4-2 8-2 12 0s8 2 12 0"/>`,
 hasakah:`<g fill="currentColor" stroke="none">${[0,1,2,3,4].map(i=>`<path d="M31 ${14+i*9}C22 ${12+i*9} 17 ${6+i*9} 17 ${-1+i*9}c9 1 14 7 14 15ZM33 ${14+i*9}c9-2 14-8 14-15-9 1-14 7-14 15Z"/>`).join('')}</g><path d="M32 12v52M32 2v6M8 0v20M56 0v20M4 8l4 6 4-6M52 8l4 6 4-6M8 34v30M56 34v30M4 42l4 6 4-6M52 42l4 6 4-6M4 54l4 6 4-6M52 54l4 6 4-6"/>`,
 daraa:`<path d="M2 58a30 30 0 0 1 60 0M9 58a23 23 0 0 1 46 0M16 58a16 16 0 0 1 32 0M23 58a9 9 0 0 1 18 0M0 58h64M32 28v21M10.800 36.800l14.800 14.800M53.200 36.800 38.400 51.600"/><path d="M4 4v14h8V9a3 3 0 0 1 0 0M4 4h56v14M18 18V9h8v9M38 18V9h8v9M52 18V9M0 22h64M12 9V4M26 9V4M38 9V4M52 9V4"/>`,
 suwayda:`<circle cx="32" cy="32" r="30"/><circle cx="32" cy="32" r="21"/><circle cx="32" cy="32" r="12"/><circle cx="32" cy="32" r="4"/><g fill="currentColor" stroke="none">${[0,30,60,90,120,150,180,210,240,270,300,330].map(a=>`<path d="M32 3l4.200 8h-8.400Z" transform="rotate(${a} 32 32)"/>`).join('')}${[0,60,120,180,240,300].map(a=>`<path d="M32 20l3.500-7h-7Z" transform="rotate(${a} 32 32)"/>`).join('')}</g>`,
 quneitra:`<path d="M32 2 58 17v30L32 62 6 47V17ZM58 17l6-3M58 47l6 3M6 17l-6-3M6 47l-6 3"/><g fill="currentColor" stroke="none"><circle cx="32" cy="22" r="7.500"/><circle cx="24" cy="34" r="7.500"/><circle cx="40" cy="34" r="7.500"/><path d="M31 32h2.500c0 8 1 12 4 17h-3.500c-2-4-3-9-3-17Z"/></g>`
};

// deterministic noise
const R=s=>()=>(s=(s*16807)%2147483647)/2147483647;
const dots=(n,seed,cx,cy,rad,r,c)=>{const q=R(seed);let o='';for(let i=0;i<n;i++){const a=q()*6.283,d=Math.sqrt(q())*rad;o+=`<circle cx="${(cx+Math.cos(a)*d).toFixed(1)}" cy="${(cy+Math.sin(a)*d).toFixed(1)}" r="${(r*(.6+q()*.7)).toFixed(1)}" fill="${c}"/>`}return o};

// Food drawings, 120x120 on a transparent ground: one subject, few flat colours. Nothing symmetrical inside a
// round plate, and never two marks above one: people see a face in it.
const plate = (inside) => `<circle cx="60" cy="60" r="48" fill="#F7F9F7"/><circle cx="60" cy="60" r="39" fill="${inside}"/>`;
const at = (list, draw) => list.map(([x, y, a = 0]) => `<g transform="translate(${x} ${y}) rotate(${a})">${draw}</g>`).join('');
/** Grains of rice and lentil: seeded, never touching, and never where `free` says something else lies. */
const grains = (count, seed, radius, gap, free, draw) => {
  const next = R(seed);
  const placed = [];
  for (let i = 0; i < 4000 && placed.length < count; i++) {
    const x = 60 + (next() * 2 - 1) * radius;
    const y = 60 + (next() * 2 - 1) * radius;
    const clear = placed.every(([a, b]) => Math.hypot(a - x, b - y) > gap);
    if (Math.hypot(x - 60, y - 60) < radius && clear && free(x, y)) placed.push([x, y, Math.round(next() * 180)]);
  }
  return placed.map(([x, y, a], i) => at([[x.toFixed(1), y.toFixed(1), a]], draw(i))).join('');
};
const strands = (list, fill, width) =>
  at(list, `<path d="M-12 2c5-7 10-7 14-3 3 3 7 3 10-2" fill="none" stroke="${fill}" stroke-width="${width}" stroke-linecap="round"/>`);
const leaf = (fill) => `<path d="M0 0c4-8 12-10 19-8-2 8-10 12-19 8Z" fill="${fill}"/>`;

const fish = `<path d="M18 60c10-19 26-27 43-26 15 1 25 9 32 19l13-12c2 12 2 26 0 38L93 67c-7 10-17 18-32 19-17 1-33-7-43-26Z" fill="#5F8DA8"/><path d="M18 60c10 19 26 27 43 26 15-1 25-9 32-19-20 6-52 6-75-7Z" fill="#DCE6E8"/><circle cx="34" cy="55" r="4" fill="#1D2528"/><path d="M50 38c7 13 7 30 0 45M64 38c6 13 6 28 0 43" fill="none" stroke="#C4482E" stroke-width="4.500" stroke-linecap="round"/>`;
const loaf = (x, y, r) => `<circle cx="${x}" cy="${y}" r="${r}" fill="#D9A766"/><circle cx="${x}" cy="${y - 2}" r="${r - 4}" fill="#F1D5A2"/>`;
const char = (list) => at(list, '<ellipse rx="6" ry="4" fill="#B57740"/>');

// Keyed by the API's category slug: the picture of an offer that has no photo.
export const category = {
  bread: loaf(70, 48, 38) + loaf(50, 68, 40) + char([[30, 60, 30], [44, 46, -20], [70, 80, 15], [38, 92, 40]]) + at([[62, 58, 25], [50, 74, -15], [26, 80, 70]], '<ellipse rx="3.500" ry="2.500" fill="#CFA068"/>'),
  vegetables: `<circle cx="60" cy="66" r="40" fill="#C8432F"/><path d="M30 56a34 34 0 0 1 16-21" fill="none" stroke="#E37C66" stroke-width="5" stroke-linecap="round"/><path d="M60 36l-6 14-17-5 9 13-11 9 17 0 8 14 8-14 17 0-11-9 9-13-17 5Z" fill="#4E7A35"/><path d="M60 46V20" stroke="#4E7A35" stroke-width="6"/>`,
  fruit: `<circle cx="60" cy="62" r="42" fill="#E58A2C"/><circle cx="60" cy="62" r="35" fill="#FBE7C0"/>` + at([0, 60, 120, 180, 240, 300].map((a) => [60, 62, a]), '<path d="M0-4L12-26a30 30 0 0 0-24 0Z" fill="#F2A94B"/>') + `<g transform="translate(84 28) rotate(-24) scale(1.300)">${leaf('#5C8A3C')}</g>`,
  cooked: plate('#C39A62') + grains(46, 4711, 35, 7.500, (x, y) => Math.hypot(x - 73, y - 47) > 15, (i) => (i % 5 < 3 ? '<rect x="-3.500" y="-1.500" width="7" height="3" rx="1.500" fill="#F0DDB4"/>' : '<ellipse rx="3" ry="2.600" fill="#6B4323"/>')) + strands([[70, 52, -8], [76, 44, 62], [66, 43, 35], [80, 52, -52], [73, 38, -20]], '#8A4A1C', 3.500) + strands([[74, 49, 24], [69, 46, -58], [79, 42, 5]], '#4A2A15', 3),
  sweets: plate('#EFE6D6') + at([[60, 38], [60, 82], [38, 60], [82, 60]], '<path d="M0-17L17 0 0 17-17 0Z" fill="#D9963F"/><path d="M0-9L9 0 0 9-9 0Z" fill="#7F9F4B"/>') + `<circle cx="60" cy="60" r="4" fill="#7F9F4B"/>`,
  dairy_eggs: `<circle cx="60" cy="62" r="47" fill="#B9683D"/><circle cx="60" cy="62" r="39" fill="#FBF9F1"/><path d="M60 62a6 6 0 1 1 7-6 14 14 0 1 1-20-6 24 24 0 1 1-4 32" fill="none" stroke="#C6AE3A" stroke-width="5" stroke-linecap="round"/><g transform="translate(66 78) scale(1.100)">${leaf('#4E7A35')}</g>`,
  meat: `<path d="M74 22c18 2 27 16 23 33-4 18-22 28-38 27-8 0-13 3-18 9l-9-9c6-5 9-10 9-18 0-22 14-44 33-42Z" fill="#B4642C"/><path d="M80 34c8 4 10 12 8 20" fill="none" stroke="#DD9A5C" stroke-width="6" stroke-linecap="round"/><path d="M42 80l-14 13a8 8 0 1 0-8 9 8 8 0 1 0 14 1 8 8 0 0 0 1-3l14-12Z" fill="#F7F1E3"/>`,
  fish: fish,
  pantry: `<rect x="34" y="18" width="52" height="14" fill="#4C585C"/><path d="M30 32h60l4 10v56l-6 6H32l-6-6V42Z" fill="#DCE6E8"/><path d="M26 50h68v48l-6 6H32l-6-6Z" fill="#C9772F"/><rect x="40" y="62" width="40" height="28" fill="#F7F1E3"/><path d="M60 67v18M52 71l8 6 8-6M52 79l8 6 8-6" fill="none" stroke="#C9772F" stroke-width="3.500"/>`,
  packaged: `<path d="M28 26h64v72H28Z" fill="#C8432F"/><path d="M28 26h64v10H28ZM28 88h64v10H28Z" fill="#B7C1C2"/><circle cx="60" cy="62" r="18" fill="#F7F1E3"/><circle cx="60" cy="64" r="10" fill="#C8432F"/><path d="M52 55h16" stroke="#4E7A35" stroke-width="5"/>`,
  frozen: `<path d="M26 24l5-6h58l5 6v72l-5 6H31l-5-6Z" fill="#4D87B0"/><path d="M26 24l5-6h58l5 6v8H26Z" fill="#2F5F85"/><g stroke="#F2F7F8" stroke-width="5" fill="none"><path d="M60 42v48M39 54l42 24M81 54L39 78M53 45l7 6 7-6M53 87l7-6 7 6"/></g>`,
  drinks: `<path d="M34 34h52l-7 68H41Z" fill="#E6EEEE"/><path d="M36 50h48l-5 48H41Z" fill="#A8375A"/><path d="M64 60L76 10h14" fill="none" stroke="#4E7A35" stroke-width="5"/><path d="M46 60h14v14H46ZM58 76h13v13H58Z" fill="#CF7590"/>`,
  snacks: `<path d="M24 58h72l-10 44H34Z" fill="#2F6C8F"/><path d="M24 58h72l-2 9H26Z" fill="#F2C35B"/>` + at([[38, 50, 20], [52, 44, -30], [66, 48, 60], [80, 50, -10], [58, 32, 10], [72, 36, 40], [45, 34, 80]], '<ellipse rx="10" ry="6.500" fill="#D8B27A"/><path d="M-8 0h16" stroke="#7A9A4A" stroke-width="3"/>'),
  mixed_box: `<path d="M34 60L52 16l14 5-12 39Z" fill="#E0A860"/><circle cx="76" cy="46" r="17" fill="#C8432F"/><path d="M76 30l4-9M44 40l8 3M48 30l8 3" stroke="#8A5A33" stroke-width="4"/><path d="M18 58h84v42H18Z" fill="#C08A4E"/><path d="M18 58h84v8H18ZM18 78h84v5H18Z" fill="#8A5A33"/>`,
  other_food: `<path d="M20 78a40 40 0 0 1 80 0Z" fill="#7F9298"/><path d="M34 70a27 27 0 0 1 17-20" fill="none" stroke="#C6D0D1" stroke-width="5" stroke-linecap="round"/><circle cx="60" cy="33" r="6" fill="#4C585C"/><path d="M12 80h96v5l-8 9H20l-8-9Z" fill="#F7F9F7"/>`,
};

// One signature dish per governorate, keyed like the motifs: the picker and the empty states.
export const dish = {
  damascus: plate('#F3E7CB') + at([[38, 52, 15], [52, 40, 70], [46, 68, -35], [64, 52, 130]], '<path d="M-12 8L0-12 12 8Z" fill="#D9963F"/>') + `<path d="M62 84c8-3 6-12 15-14s7-12 14-13" fill="none" stroke="#B5432A" stroke-width="5" stroke-linecap="round"/>` + at([[74, 44, 20], [82, 54, 80], [56, 80, 140], [72, 60, 50]], '<path d="M-4 0c3-4 7-4 9-3-1 4-5 6-9 3Z" fill="#4E7A35"/>'),
  rif_dimashq: `<circle cx="70" cy="50" r="34" fill="#F0A14A"/><path d="M76 17c9 18 8 42-7 66" fill="none" stroke="#CC7428" stroke-width="4"/><circle cx="46" cy="76" r="30" fill="#CC7428"/><circle cx="46" cy="76" r="25" fill="#F7C27C"/><ellipse cx="46" cy="76" rx="12" ry="14" fill="#7A4524"/><g transform="translate(74 20) scale(1.400)">${leaf('#5C8A3C')}</g>`,
  aleppo: plate('#7A1F33') + at([[42, 50], [58, 40], [52, 63], [70, 56], [44, 78]], '<circle r="11" fill="#8A5230"/>') + at([[78, 40], [86, 54], [68, 78], [80, 70], [60, 86]], '<circle r="6" fill="#D23A5C"/>'),
  homs: plate('#F3EAD8') + at([[40, 48, 20], [58, 38, -10], [78, 46, 40], [50, 60, 60], [70, 62, 15], [40, 74, -20], [58, 80, 10], [78, 78, -35]], '<rect x="-11" y="-5" width="22" height="10" rx="5" fill="#E08FA4"/>') + at([[48, 50, -30], [68, 44, 30], [60, 60, -60], [84, 60, 80], [36, 62, 90], [50, 74, 30], [68, 74, -15]], '<rect x="-9" y="-4" width="18" height="8" rx="4" fill="#E9C27A"/>'),
  hama: plate('#E3D8BE') + `<circle cx="60" cy="60" r="29" fill="#B8402A"/>` + at([[52, 52], [66, 50], [72, 64], [58, 66], [48, 68]], '<circle r="6" fill="#74412A"/>') + at([[60, 42], [76, 54], [64, 78]], '<ellipse rx="5" ry="3" fill="#F3DDB0"/>'),
  latakia: fish,
  tartus: plate('#B98246') + grains(26, 97, 35, 9, (x, y) => Math.abs((y - 56) + (x - 56) * 0.35) > 17, () => '<rect x="-4" y="-1.500" width="8" height="3" rx="1.500" fill="#E6C48C"/>') + `<g transform="translate(57 57) rotate(-20)"><path d="M-30 1c9-13 24-17 38-13 9 2 16 7 22 13-6 5-13 9-22 11-14 3-29 0-38-11Z" fill="#F7F1E3"/><path d="M-6-13c5 8 5 17 0 26M8-12c5 8 5 16 0 24" fill="none" stroke="#DDC6A0" stroke-width="3"/></g>` + strands([[80, 72, 10], [74, 80, -30], [84, 66, 60]], '#5C3216', 3.500),
  idlib: plate('#EFE6D6') + at([[46, 46, -18], [70, 42, 26], [44, 74, 40], [72, 68, 8]], '<path d="M-15 11L0-15 15 11Z" fill="#D9963F"/><path d="M-7 6L0-6 7 6Z" fill="#7F9F4B"/>') + at([[60, 88, 30], [88, 60, 70], [58, 58, 10]], '<ellipse rx="4" ry="2.500" fill="#7F9F4B"/>'),
  raqqa: plate('#D9A45C') + [31, 22, 13].map((r) => `<circle cx="60" cy="60" r="${r}" fill="#EFCB8C" stroke="#B07A38" stroke-width="3"/>`).join('') + `<path d="M60 60V26M60 60l29 17M60 60L31 77" stroke="#B07A38" stroke-width="3"/>`,
  deir_ez_zor: plate('#B8402A') + at([[44, 44, 40], [66, 40, -20], [82, 56, 70], [56, 60, 10], [74, 76, -50], [46, 78, 80]], '<path d="M-14 0C-8-7 6-6 15 0 6 6-8 7-14 0Z" fill="#6E9A45"/><circle cx="-13" r="4" fill="#47702E"/>'),
  hasakah: plate('#EFE6D6') + at([[60, 40], [41, 71], [79, 71]], '<circle r="18" fill="#C98B43"/><path d="M0 0a4 4 0 1 1 4-4 9 9 0 1 1-13 8" fill="none" stroke="#6E3E1C" stroke-width="4.500" stroke-linecap="round"/>'),
  daraa: plate('#C99A55') + grains(30, 31, 36, 8, (x, y) => Math.hypot(x - 52, y - 54) > 20, () => '<rect x="-4" y="-1.500" width="8" height="3" rx="1.500" fill="#F3E2BC"/>') + `<path d="M32 56c-1-14 10-22 22-21 13 1 20 9 19 21-1 11-10 18-21 17-11 0-19-7-20-17Z" fill="#FBF7EA"/>` + at([[46, 48, -25], [58, 56, 15], [45, 62, 40], [59, 43, 60]], '<ellipse rx="9" ry="6.500" fill="#8A5230"/>') + at([[78, 74, 20], [84, 62, 80], [68, 82, 140]], '<path d="M-5 0c3-5 8-5 11-4-1 5-6 8-11 4Z" fill="#4E7A35"/>'),
  suwayda: `<circle cx="60" cy="60" r="48" fill="#B98246"/><circle cx="60" cy="60" r="42" fill="#F0D79B"/><path d="M24 74L72 22M34 88L92 34M52 97L98 58" fill="none" stroke="#D3A55C" stroke-width="5" stroke-linecap="round"/>` + grains(15, 53, 36, 14, () => true, () => '<path d="M-5 0c3-4 8-4 10-3-1 4-6 6-10 3Z" fill="#7F9F4B"/>'),
  quneitra: at([[60, 60], [60, 27], [60, 93], [31.5, 43.5], [88.5, 43.5], [31.5, 76.5], [88.5, 76.5]], '<path d="M-17 0L-8.500-14.700h17L17 0 8.500 14.700h-17Z" fill="#E9A92F" stroke="#F8DE97" stroke-width="4"/>') + `<path d="M60 70c-7 9-9 13-9 18a9 9 0 0 0 18 0c0-5-2-9-9-18Z" fill="#B06A12"/>`,
};

// Match pictures: one per first digit 1..9. 48x48, two flat colours max, chosen to be tellable apart without reading.
export const pic={
 1:`<path d="M24 6v36" stroke="#7D5600" stroke-width="3"/><g fill="#D9A62E">${[0,1,2,3].map(i=>`<path d="M23 ${20+i*7}c-8-1-12-6-12-12 8 1 12 6 12 12ZM25 ${20+i*7}c8-1 12-6 12-12-8 1-12 6-12 12Z"/>`).join('')}<path d="M24 14c-5-4-5-8 0-12 5 4 5 8 0 12Z"/></g>`,
 2:`<g transform="rotate(-24 24 25)"><ellipse cx="24" cy="26" rx="22" ry="13" fill="#C98438"/><ellipse cx="24" cy="24" rx="20.500" ry="11.500" fill="#EBC07E"/><path d="M12 28c1-5 3-8 6-10M21 30c1-6 3-9 6-12M30 29c1-4 3-7 5-9" stroke="#B26C28" stroke-width="3" stroke-linecap="round" fill="none"/></g>`,
 3:`<path d="M3 24c9-14 26-14 34-2l8-8c-2 7-2 13 0 20l-8-8C29 38 12 38 3 24Z" fill="#3D7F9C"/><circle cx="12" cy="21.500" r="2.400" fill="#fff"/><path d="M20 16c3 5 3 11 0 16" stroke="#fff" stroke-width="2.400" fill="none"/>`,
 4:`<circle cx="24" cy="28" r="16" fill="#C53A2A"/><path d="M24 14l3 5 6-1-4 5 2 5-7-3-7 3 2-5-4-5 6 1ZM24 15V6" fill="#4D7431" stroke="#4D7431" stroke-width="2"/>`,
 5:`<path d="M24 11c-7 1-9 7-12 12-3 4-5 7-5 11 0 8 8 11 17 11s17-3 17-11c0-4-2-7-5-11-3-5-5-11-12-12Z" fill="#6A3A78"/><path d="M14 30c0 5 2 8 6 10" fill="none" stroke="#9A6BAA" stroke-width="2.600" stroke-linecap="round"/><path d="M15 13c2-6 16-6 18 0-3 4-6 1-9 4-3-3-6 0-9-4ZM24 9V3" fill="#4D7431" stroke="#4D7431" stroke-width="2.500"/>`,
 6:`<circle cx="17" cy="34" r="8" fill="#A31F3F"/><circle cx="33" cy="31" r="8" fill="#C22F52"/><path d="M17 27C18 16 24 9 33 5c1 8 1 14 0 19" fill="none" stroke="#4D7431" stroke-width="3"/><path d="M33 5c-8-3-13 0-16 5 7 3 13 1 16-5Z" fill="#6C9440"/>`,
 7:`<path d="M6 22h36c0 12-7 19-18 19S6 34 6 22Z" fill="#2F6E8F"/><ellipse cx="24" cy="22" rx="18" ry="5" fill="#F5F0DF"/><path d="M17 14c-3-3 3-5 0-9M25 14c-3-3 3-5 0-9M33 14c-3-3 3-5 0-9" stroke="#8A979B" stroke-width="2.600" fill="none"/>`,
 8:`<path d="M8 44C14 28 24 14 42 5" stroke="#5A6A20" stroke-width="3" fill="none"/><path d="M18 27C8 27 5 19 5 13c9 0 13 6 13 14ZM28 17c-6-3-8-9-6-14 6 3 8 8 6 14ZM22 25c4 7 12 8 18 6-3-7-10-9-18-6Z" fill="#7E9430"/><ellipse cx="33" cy="38" rx="6.500" ry="7.500" fill="#3F4A16"/>`,
 9:`<path d="M20 5h8v6l4 4v26H16V15l4-4Z" fill="#E9EEEC" stroke="#5C6B70" stroke-width="2.500"/><path d="M17.500 24h13v15.500h-13Z" fill="#fff"/><path d="M19 5h10" stroke="#36489A" stroke-width="5"/>`
};
