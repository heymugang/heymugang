"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { PIXEL_PANEL } from "@/components/cctv-charts";

type Config = {
  enabled: boolean;
  stations: string[];
};

type GeocodingResult = {
  station: string;
  address: string | null;
  latitude: number | null;
  longitude: number | null;
  district: string;
  expected_district: string;
  matches: boolean;
  singleton_reused: boolean;
};

export function CctvGeocoding() {
  const [config, setConfig] = useState<Config | null>(null);
  const [station, setStation] = useState("강남");
  const [result, setResult] = useState<GeocodingResult | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Config>("/cctv/geocoding")
      .then(setConfig)
      .catch(() => setError("실습 설정을 불러오지 못했습니다."));
  }, []);

  async function lookup() {
    setPending(true);
    setError("");
    setResult(null);

    try {
      const data = await api<GeocodingResult>(
        "/cctv/geocoding",
        { station }
      );
      setResult(data);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "조회 실패");
    } finally {
      setPending(false);
    }
  }

  return (
    <section className={`grid gap-4 p-4 ${PIXEL_PANEL}`}>
      <h3 className="font-bold">Geocoding API 실습</h3>

      <p className="text-sm text-muted-foreground">
        경찰서 주소 및 좌표 조회 · Singleton 패턴 검증
      </p>

      <div className="flex flex-wrap items-end gap-3">
        <label className="grid gap-2 text-sm">
          경찰서 선택
          <select
            value={station}
            disabled={pending || !config?.enabled}
            onChange={(event) => {
              setStation(event.target.value);
              setResult(null);
            }}
            className="h-9 border-2 bg-background px-3"
          >
            {(config?.stations ?? []).map((name) => (
              <option key={name} value={name}>
                서울{name}경찰서
              </option>
            ))}
          </select>
        </label>

        <Button
          disabled={pending || !config?.enabled}
          onClick={lookup}
          className="rounded-none"
        >
          {pending ? "조회 중..." : "주소 및 좌표 조회"}
        </Button>
      </div>

      {config && !config.enabled && (
        <p className="text-sm text-muted-foreground">
          무료 데모 키를 사용하는 로컬 실습 전용 기능입니다.
        </p>
      )}

      {error && (
        <p role="alert" className="text-sm text-destructive">{error}</p>
      )}

      {result && (
        <div className="grid gap-3 text-sm">
          <div className="grid gap-2 border-2 border-violet-400 p-4">
            <p>주소 후보: {result.address}</p>
            <p>위도: {result.latitude}</p>
            <p>경도: {result.longitude}</p>
            <p>추출 자치구: {result.district}</p>
            <p translate="no" className="text-xs font-normal whitespace-nowrap">
              Google Maps
            </p>
          </div>
          <div className="grid gap-2 border p-4">
            <p>기존 매핑: {result.expected_district}</p>
            <p>자치구 비교: {result.matches ? "일치" : "불일치"}</p>
            <p>싱글톤 확인: {result.singleton_reused ? "동일 객체" : "다른 객체"}</p>
            <p className="text-xs text-muted-foreground">
              실제 경찰서 주소는 별도로 확인해야 하며, 분석 원본은 변경하지 않습니다.
            </p>
          </div>
        </div>
      )}
    </section>
  );
}
