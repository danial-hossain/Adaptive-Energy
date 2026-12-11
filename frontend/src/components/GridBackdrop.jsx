import React from 'react';

const stars = [
  [88, 85, 1.4], [210, 144, 1], [355, 62, 1.2], [492, 170, 1], [650, 96, 1.3],
  [780, 54, 1], [915, 145, 1.2], [1060, 76, 1.1], [1190, 169, 1], [1455, 92, 1.5],
  [1540, 206, 1], [520, 262, 1], [1020, 235, 1.1], [1390, 280, 1],
];

export default function GridBackdrop({ darkMode }) {
  return (
    <div className={`dusk-scene ${darkMode ? '' : 'dusk-scene-light'}`} aria-hidden="true">
      <svg viewBox="0 0 1600 1000" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="duskSky" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#060f2e" />
            <stop offset="23%" stopColor="#0e2a6e" />
            <stop offset="45%" stopColor="#1f3d92" />
            <stop offset="63%" stopColor="#5b3f8f" />
            <stop offset="81%" stopColor="#c4567a" />
            <stop offset="100%" stopColor="#f08a4b" />
          </linearGradient>
          <radialGradient id="sunsetGlow">
            <stop offset="0%" stopColor="#ffba72" stopOpacity=".55" />
            <stop offset="100%" stopColor="#ffba72" stopOpacity="0" />
          </radialGradient>
          <filter id="wireGlow" x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="5" result="blur" />
            <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
          </filter>
        </defs>
        <rect width="1600" height="1000" fill="url(#duskSky)" />
        <ellipse cx="1060" cy="780" rx="720" ry="410" fill="url(#sunsetGlow)" />
        <g fill="#e7f5ff" opacity=".8">
          {stars.map(([cx, cy, r]) => <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={r} />)}
        </g>
        <g fill="none" stroke="#03061a" strokeWidth="8" strokeLinejoin="round">
          <path d="M170 1000 260 360 350 1000 M206 740h108 M220 640h80 M234 540h52 M244 445h34 M185 820h140 M199 700h122 M214 580h94 M230 470h60 M260 360 190 470h140l-70-110" />
          <path d="M1245 1000 1390 185 1535 1000 M1300 720h180 M1318 610h144 M1336 500h108 M1354 390h72 M1372 280h36 M1270 860h240 M1287 750h206 M1305 640h170 M1322 530h136 M1340 420h102 M1357 310h68 M1390 185 1285 320h210l-105-135" strokeWidth="13" />
          <path d="M1295 695 1484 620 M1484 695 1295 620 M1315 585 1460 515 M1460 585 1315 515 M1335 475 1440 405 M1440 475 1335 405 M1352 365 1428 298 M1428 365 1352 298" strokeWidth="5" />
        </g>
        <g fill="none" stroke="#03061a" strokeWidth="5">
          <path d="M0 315h200l60 45h-60 M350 345h910l80-55h260" />
          <path d="M0 388h190l70 35h-65 M350 398h900l80-40h270" />
          <path d="M0 470h205l55 25h-55 M350 462h900l80-25h270" />
        </g>
        <g fill="none" stroke="#3ee8ff" strokeLinecap="round" filter="url(#wireGlow)">
          <path d="M0 322 C190 308 205 340 350 352 S650 378 850 350 1150 312 1320 335 1490 355 1600 310" strokeWidth="2.4" opacity=".88" />
          <path d="M0 394 C180 380 205 410 350 405 S690 430 885 399 1165 380 1340 398 1500 414 1600 375" strokeWidth="1.8" opacity=".72" />
          <path d="M0 474 C205 458 215 488 350 470 S690 494 900 468 1165 455 1345 472 1500 485 1600 448" strokeWidth="1.5" opacity=".62" />
        </g>
        <path d="M0 800h1600v200H0z" fill="#03061a" opacity=".82" />
        <g fill="#03061a">
          <path d="M0 813v-72h58v72h23v-110h61v110h24v-84h76v84h35v-128h57v128h22v-60h85v60h32v-104h66v104h21v-77h92v77h27v-119h70v119h28v-65h66v65h28v-108h63v108h25v-81h86v81h24v-125h72v125h28v-69h73v69h26v-106h59v106h36v-83h81v83h32v-119h70v119h23v-55h91v55h34v-99h68v99h22v-71h72v71h34v-111h77v111h23v-90h78v90h36v-126h65v126h30v-74h73v74h27v-113h69v113h28v-68h88v68h38v-133h73v133h24v-73h90v73h32v-100h80v100h26v-131h88v131h20v187H0z" />
          <path d="M0 849c52-40 100-38 145 0 36-54 98-59 138 0 46-65 118-63 156 0 39-48 103-45 134 0 50-70 126-75 172 0 42-49 105-44 133 0 42-61 111-65 154 0 46-70 115-68 153 0 34-48 93-47 129 0 48-72 121-70 167 0v151H0z" />
        </g>
        <rect width="1600" height="1000" fill="#03061a" opacity=".18" />
      </svg>
    </div>
  );
}
