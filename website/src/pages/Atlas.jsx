// An invented portolan chart. Subdivide each shore at fixed offsets so the
// coast, its tidal contours and its printed outline always register together.
function coast(points) {
  let seed = 417
  const jitter = () => ((seed = (seed * 16807) % 2147483647) / 2147483647 - 0.5)
  function segment([x, y], [u, v], depth) {
    if (!depth || Math.hypot(u - x, v - y) < 3) return Math.round(u) + ' ' + Math.round(v) + ' '
    const offset = jitter() * 0.49
    const mid = [(u + x) / 2 - (v - y) * offset, (v + y) / 2 + (u - x) * offset]
    return segment([x, y], mid, depth - 1) + segment(mid, [u, v], depth - 1)
  }
  return 'M' + points[0].join(' ') + ' ' + points.slice(1).map((p, i) => segment(points[i], p, 6)).join('') + 'Z'
}

const shore = [
  [[350,-50],[570,50],[642,28],[733,66],[678,107],[701,150],[790,136],[842,201],[800,288],[884,309],[958,245],[986,135],[1065,99],[1040,61],[1118,37],[1202,98],[1320,79],[1409,180],[1530,130],[1660,163],[1700,-60]],
  [[1660,244],[1501,281],[1474,379],[1430,410],[1408,486],[1336,488],[1276,552],[1293,601],[1215,639],[1126,603],[1074,674],[925,664],[844,748],[1650,790]],
  [[-110,484],[103,533],[174,589],[283,551],[303,593],[440,631],[403,671],[547,700],[681,668],[775,708],[797,793],[-100,772]],
  [[585,508],[631,472],[694,510],[670,569],[647,554],[620,593],[561,594],[598,557]],
  [[491,606],[535,558],[530,608],[515,619]],
  [[828,67],[853,87],[834,135],[808,106]],
  [[1304,116],[1359,110],[1364,152],[1323,143]],
].map(coast).join(' ')

function Rose() {
  return (
    <g transform="translate(679 336)" stroke="#354c50" fill="none">
      {[142,148,172,278,286].map(r => <circle key={r} r={r} />)}
      <circle r="160" strokeWidth="14" strokeDasharray="1 4.585"/>
      {Array.from({length: 16}, (_, i) =>
        <g key={i} transform={`rotate(${i * 22.5})`}>
          <path d="M0 0V-1000" opacity=".6"/>
          <g transform={`scale(${i % 2 ? 0.48 : i % 4 ? 0.72 : 1})`}>
            <path d="M-20-20 0-234 20-20 0 0Z" fill="#f6e8c8"/>
            <path d="M0 0V-234L20-20Z" fill={i % 4 ? '#334a4e' : '#ab432c'}/>
          </g>
        </g>
      )}
    </g>
  )
}

export function Atlas() {
  return (
    <svg className="atlas" aria-hidden="true" viewBox="0 0 1520 700" preserveAspectRatio="xMidYMid slice">
      <defs>
        <pattern id="latitudes" width="76" height="76" patternUnits="userSpaceOnUse">
          <path d="M0 76V0H76" stroke="#415d62" strokeWidth="1" fill="none" opacity=".55"/>
          <path d="M38 0v5M0 38h5" stroke="#415d62"/>
        </pattern>
        <pattern id="waves" width="42" height="16" patternUnits="userSpaceOnUse">
          <path d="M0 4h12m5 0h4m3 8h12" stroke="#35565c" opacity=".2" strokeWidth=".8"/>
        </pattern>
        <pattern id="peaks" width="145" height="78" patternUnits="userSpaceOnUse" stroke="#695238" strokeWidth="1" fill="none">
          <path d="m8 53 13-12 12-21 7 9 6-2 13 16 8-5 5 8 8 4m-38-16 5-10 8 6 4-2 14 14M22 46l11-26-4 18 5-6-8 15m4-1 6-10-2 10m4 1 1-9 5 7m40 23 11-13 4 1 7-12 6 8 3-1 12 14m-32-3 11-18-5 17 6-8-2 9M71 14l12-8 13 8m30 18 8-4 6 5"/>
        </pattern>
        <path id="coast" d={shore}/>
        <clipPath id="land"><use href="#coast"/></clipPath>
        <filter id="paper-grain">
          <feTurbulence type="fractalNoise" baseFrequency=".66" numOctaves="3" stitchTiles="stitch"/>
          <feColorMatrix type="saturate" values="0"/>
        </filter>
      </defs>
      <rect width="100%" height="100%" fill="#a4c7c5"/>
      <rect width="100%" height="100%" fill="url(#waves)"/>
      {[32,23,16,10,5].map(w =>
        <use key={w} href="#coast" strokeLinejoin="round" strokeWidth={w} stroke="#557776" fill="#a4c7c5" opacity=".46"/>
      )}
      <use href="#coast" fill="#efd7a9" stroke="#455755" strokeWidth="2"/>
      <g clipPath="url(#land)">
        <path fill="#c6bf8b" d="M1270 0l110 102-20 75 200 32V0ZM515 700l-60-38-10-80-490-120v258Z"/>
        <path fill="#df9771" opacity=".65" d="M1350 730q-44-155 104-224l90-170v420ZM730 0l40 160 400-190Z"/>
        <path d="M1370 700q-44-155 104-224l90-170M1270 0l110 102-20 75M515 700l-60-38-10-80" fill="none" stroke="#794a38" strokeWidth="2" strokeDasharray="8 3 2 3"/>
        <path d="M1500 670q-50-43-77-40t-21-61q-8-36-93-34M1178 0q46 88 84 40t52 74M18 587q134 48 193 26t135-60" stroke="#447381" strokeWidth="2" fill="none"/>
        <rect width="100%" height="100%" fill="url(#peaks)" opacity=".52"/>
      </g>
      <rect width="100%" height="100%" fill="url(#latitudes)" opacity=".5"/>
      <g opacity=".47"><Rose /></g>
      <g fill="#803f2e" fontFamily="Georgia, serif" fontStyle="italic" fontSize="18" letterSpacing="4">
        <text x="1230" y="638" transform="rotate(-12 1230 638)">Constantinopolis</text>
        <text x="1110" y="59">THRACIA</text>
        <text x="524" y="643" fill="#294b55" transform="rotate(-10 524 643)">Mare Aegaeum</text>
      </g>
      <g fill="none" stroke="#953c28" strokeWidth="2">
        <path className="voyage" d="M299 593C466 535 444 665 647 554S622 193 790 136Q956 39 1202 98" strokeDasharray="7 6"/>
        {[[299,593],[647,554],[790,136],[1202,98]].map(([x,y]) =>
          <g key={x}><circle cx={x} cy={y} r="8" fill="#f7eccd"/><circle cx={x} cy={y} r="3" fill="#933b28"/></g>)}
      </g>
      <rect width="100%" height="100%" filter="url(#paper-grain)" opacity=".28" style={{mixBlendMode:'multiply'}}/>
    </svg>
  )
}
