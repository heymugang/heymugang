import { OfficeIllustration } from "@/components/office-illustration";
import { pixelFont } from "@/lib/pixel-font";

/** 팀 페이지의 HEYMUGANG OFFICE: 동물 캐릭터 4마리와 황동 명패 */
export function TeamOffice() {
  return (
    <section aria-labelledby="team-office-title" className="w-full">
      <div className="mb-4 flex items-center gap-3">
        <span aria-hidden="true" className="h-6 w-1.5 bg-violet-500" />
        <h2
          id="team-office-title"
          className={`${pixelFont.className} text-sm tracking-tight text-violet-700 sm:text-base dark:text-violet-200`}
        >
          HEYMUGANG OFFICE
        </h2>
        <span aria-hidden="true" className="h-px flex-1 bg-violet-500/30" />
      </div>
      <OfficeIllustration />
    </section>
  );
}
