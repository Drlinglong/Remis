// North up. Schematic historical shores, not today's reclaimed waterfront.
// Reference: https://commons.wikimedia.org/wiki/File:Byzantine_Constantinople.pdf
// Keep both shores of the Golden Horn and the tip at Sarayburnu in register.
const europe = `M-1200 -900H1270L1175 -270 1115 -188 1120 -133 1080 -87
  Q1062 -46 1022 -32L1010 12 993 26 1012 52 1005 75
  Q1001 91 978 98L959 119 948 151 950 169 929 191 908 200
  Q895 213 908 233L919 249 907 274 875 298 868 319
  Q848 329 842 353L826 371 823 387 805 405 787 411
  Q770 414 759 405L738 399 719 386 708 373 688 357
  Q672 342 661 323L643 308 626 309 617 300 598 306
  Q593 311 609 318L626 322 640 332 653 355 674 376
  L688 385 706 406 726 417 750 425 770 429 786 437 813 441
  Q827 444 822 457L812 472 807 483 795 491 776 499
  L762 497 754 503 739 506 729 501 714 505 706 515
  L684 521 674 529 652 535 631 549 612 558 594 561
  Q566 569 554 590L529 610 514 608 488 617 455 605
  Q423 599 402 618L364 653 349 676 318 690 290 715
  L240 757 187 724 155 710 80 740 -1200 880Z`

const asia = `M2400 -900H1420L1278 -225 1212 -119 1170 -74
  Q1132 -47 1108 -19L1079 23 1062 34 1067 67 1051 94
  Q1046 115 1021 132L1013 152 991 174 977 196
  Q955 207 963 224L973 254 955 285 951 303 936 326
  L915 339 906 364 919 384 912 405 929 422 924 439
  Q918 461 938 476L943 504 955 525 950 539 964 551
  L974 571 952 578 947 598 961 608 981 601
  Q994 584 1001 603L1009 621 1043 646 1060 639 1074 661
  L1107 687 1125 706 1163 716 1224 784 2400 1110Z`

const shore = europe + asia
const walls = 'M683 382L679 389 668 393 665 410 655 427 652 444 645 453 641 473 634 488 632 506 624 526 630 549'

function City() {
  return (
    <g className="atlas-city" stroke="#70472c" fill="none" strokeLinejoin="round">
      <path d={walls} strokeWidth="4" />
      <path d={walls} stroke="#f9e4b7" strokeWidth="2" strokeDasharray="2 3" />
      <path d="M683 382L708 409 748 427 785 439 816 444 817 456 804 481 775 495 739 502 714 501 685 517 630 549" />
      <path d="M630 540L685 483 727 471 779 473 795 484M685 483L655 427M735 471L720 433 679 395M780 473L786 441" strokeWidth="1.6" />
      {[[631,540], [655,427], [685,483], [727,471], [779,473], [788,411]].map(([x,y]) =>
        <rect key={x} x={x-3} y={y-3} width="6" height="6" fill="#f8e7bd" strokeWidth="2" />)}
      <g strokeWidth="1.5" fill="#fff0cf" transform="translate(797 466)">
        <path d="M-15 4V-5H-10V-10H10V-5H15V4ZM-10-10Q0-26 10-10ZM0-18V-23M-3-21H3"/>
        <path d="M-10 4V-5H10V4M-3 4V0A3 3 0 0 1 3 0V4M-6-10V-7M0-10V-7M6-10V-7"/>
      </g>
    </g>
  )
}

function Rose() {
  return (
    <g transform="translate(599 117)" stroke="#354c50" fill="none">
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
      <rect x="-1200" y="-900" width="3600" height="2600" fill="#a4c7c5"/>
      <rect x="-1200" y="-900" width="3600" height="2600" fill="url(#waves)"/>
      <g transform="translate(-16 60)">
        {[19,14,9,5].map(w =>
          <use key={w} href="#coast" strokeLinejoin="round" strokeWidth={w} stroke="#557776" fill="#a4c7c5" opacity=".46"/>
        )}
        <use href="#coast" fill="#efd7a9" stroke="#455755" strokeWidth="1.8"/>
        <g clipPath="url(#land)">
          <path d="M-1200 -900H2400V1200H1120L988 540 911 345 715 330 596 470 560 700H-1200Z" fill="url(#peaks)" opacity=".34"/>
          <path d="M598 309Q565 293 561 256T515 210M603 308Q555 308 525 276T444 250" stroke="#447381" strokeWidth="2" fill="none"/>
        </g>
        <rect x="-1200" y="-900" width="3600" height="2600" fill="url(#latitudes)" opacity=".44"/>
        <g opacity=".4"><Rose /></g>
        <City />
        <g fill="#583e26" fontFamily="Georgia, serif" fontStyle="italic" fontSize="16" letterSpacing="2">
          <text x="720" y="561" textAnchor="middle" transform="rotate(-12 720 561)">Constantinopolis</text>
          <text x="766" y="387" textAnchor="middle" fontSize="13">Galata</text>
          <text x="520" y="625" fill="#294b55" letterSpacing="5">Propontis</text>
        </g>
        <path className="voyage" d="M365 799Q605 703 825 546C890 490 867 406 878 354S966 277 935 228Q928 212 978 158T1042 48" stroke="#70472c" strokeWidth="1.7" strokeDasharray="7 6" fill="none"/>
      </g>
      <rect x="-340" y="-420" width="2200" height="1930" filter="url(#paper-grain)" opacity=".28" style={{mixBlendMode:'multiply'}}/>
    </svg>
  )
}
