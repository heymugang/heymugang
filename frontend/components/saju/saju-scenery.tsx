// 사주방 배경 장식(산·달·매화·정자·낙관). 모두 직접 그린 단순한 SVG 이며 장식용이라 보조기기에서는 숨깁니다.

/** 겹겹이 이어지는 먼 산 실루엣 */
export function Mountains({ className = "", tone = "night" }: { className?: string; tone?: "night" | "ivory" }) {
  const colors =
    tone === "ivory" ? ["#d9c9ad", "#cbb796", "#bda785"] : ["#2a2148", "#231b3e", "#1c1533"];
  return (
    <svg aria-hidden="true" viewBox="0 0 1200 220" preserveAspectRatio="none" className={`pointer-events-none ${className}`}>
      <path d="M0 150 C120 90 200 110 280 70 C360 30 430 90 520 80 C610 70 660 20 760 40 C860 60 930 110 1020 90 C1100 72 1160 80 1200 70 V220 H0Z" fill={colors[0]} opacity="0.8" />
      <path d="M0 180 C90 140 170 150 250 120 C330 92 400 140 500 130 C600 120 680 90 780 110 C880 130 960 160 1060 140 C1130 126 1170 132 1200 128 V220 H0Z" fill={colors[1]} opacity="0.9" />
      <path d="M0 205 C140 180 260 190 380 172 C500 156 600 186 720 180 C840 174 960 196 1080 186 C1140 182 1180 186 1200 184 V220 H0Z" fill={colors[2]} />
    </svg>
  );
}

/** 초승달과 은은한 빛 */
export function Crescent({ className = "" }: { className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 64 64" className={`pointer-events-none ${className}`}>
      <defs>
        <radialGradient id="saju-moon-glow">
          <stop offset="0%" stopColor="#f3d98f" stopOpacity="0.45" />
          <stop offset="100%" stopColor="#f3d98f" stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle cx="32" cy="32" r="30" fill="url(#saju-moon-glow)" />
      <path d="M40 14a18 18 0 1 0 8 30 15 15 0 1 1-8-30z" fill="#f0cf7a" />
    </svg>
  );
}

/** 매화 가지(flip 이면 좌우 반전) */
export function PlumBranch({ className = "", flip = false }: { className?: string; flip?: boolean }) {
  const blossoms = [
    [46, 38, 6],
    [74, 22, 5],
    [98, 46, 6.5],
    [128, 30, 5],
    [150, 58, 5.5],
    [62, 64, 4.5],
    [118, 72, 4],
  ];
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 180 100"
      className={`pointer-events-none ${flip ? "-scale-x-100" : ""} ${className}`}
    >
      <path d="M0 90 C30 70 50 60 80 48 C110 36 140 40 178 20" stroke="#4a3550" strokeWidth="3" fill="none" strokeLinecap="round" />
      <path d="M80 48 C92 60 110 66 126 74 M60 58 C66 50 70 36 74 24 M112 40 C122 34 128 28 130 22" stroke="#4a3550" strokeWidth="2" fill="none" strokeLinecap="round" />
      {blossoms.map(([cx, cy, r]) => (
        <g key={`${cx}-${cy}`}>
          {[0, 72, 144, 216, 288].map((angle) => (
            <circle
              key={angle}
              cx={cx + Math.cos((angle * Math.PI) / 180) * r * 0.75}
              cy={cy + Math.sin((angle * Math.PI) / 180) * r * 0.75}
              r={r * 0.62}
              fill="#f3c6d3"
              opacity="0.9"
            />
          ))}
          <circle cx={cx} cy={cy} r={r * 0.32} fill="#e3a25a" />
        </g>
      ))}
    </svg>
  );
}

/** 멀리 보이는 정자 실루엣 */
export function Pavilion({ className = "" }: { className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 120 70" className={`pointer-events-none ${className}`}>
      <path d="M8 30 Q60 6 112 30 L100 30 Q60 16 20 30Z" fill="#2c2346" />
      <path d="M22 30h76v4H22z" fill="#2c2346" />
      <path d="M28 34h4v26h-4zM58 34h4v26h-4zM88 34h4v26h-4z" fill="#2c2346" />
      <path d="M34 40h22v10H34zM64 40h22v10H64z" fill="#f0cf7a" opacity="0.55" />
      <path d="M14 60h92v6H14z" fill="#2c2346" />
    </svg>
  );
}

/** 붉은 낙관(도장) */
export function SealStamp({ className = "" }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-flex rotate-[-6deg] items-center gap-1 rounded-md border-2 border-[#a8403a]/80 px-2 py-1 text-xs font-bold tracking-widest text-[#a8403a]/90 [font-family:'Noto_Serif_KR','Nanum_Myeongjo','Batang',serif] ${className}`}
    >
      만수도령
    </span>
  );
}

/** 매듭 장식(사주팔자 제목 아이콘) */
export function KnotIcon({ className = "size-7" }: { className?: string }) {
  return (
    <svg aria-hidden="true" viewBox="0 0 32 32" className={className} fill="none" stroke="currentColor" strokeWidth="1.4">
      <path d="M16 2v5" />
      <rect x="10" y="7" width="12" height="12" rx="2" transform="rotate(45 16 13)" />
      <rect x="13" y="10" width="6" height="6" rx="1" transform="rotate(45 16 13)" />
      <path d="M16 21v3M13 24h6M14 24l-1 6M18 24l1 6M16 24v6" />
    </svg>
  );
}
