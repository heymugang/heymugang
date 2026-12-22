import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV === "development";
// lib/api.ts 와 같은 백엔드 주소만 호출할 수 있습니다.
const apiSource = process.env.NEXT_PUBLIC_API_URL?.trim().replace(/\/+$/, "") || "http://*:8080";
// CCTV 지도(Folium)가 쓰는 CDN. 지도는 sandbox iframe(srcdoc)이라 이 페이지의 CSP 를 물려받습니다.
const mapCdns = "https://cdn.jsdelivr.net https://cdnjs.cloudflare.com https://code.jquery.com";

// Next.js 가 넣는 인라인 스크립트 때문에 'unsafe-inline' 이 필요합니다(nonce 방식은 모든 페이지를 동적으로 렌더링해야 함).
const contentSecurityPolicy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""} ${mapCdns}`,
  `style-src 'self' 'unsafe-inline' ${mapCdns}`,
  `font-src 'self' data: ${mapCdns}`,
  `img-src 'self' data: blob: ${mapCdns}`,
  `connect-src 'self' ${apiSource}${isDev ? " ws: wss:" : ""}`,
  "frame-src 'self'",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: contentSecurityPolicy },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

const nextConfig: NextConfig = {
  headers: async () => [{ source: "/:path*", headers: securityHeaders }],
  // Keep mount effects (e.g. POST /visit) firing once in dev so visit counts stay accurate.
  reactStrictMode: false,
};

export default nextConfig;
