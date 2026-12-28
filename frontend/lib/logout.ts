import { api } from "@/lib/api";
import { leaveOffice, resumePresence } from "@/lib/office-presence";
import { useMessengerStore } from "@/store/messenger-store";

/** 로그아웃: HEYMUGANG OFFICE 자리를 먼저 비우고 세션 쿠키를 지웁니다. 실패하면 오류를 그대로 던집니다. */
export async function logout(): Promise<void> {
  await leaveOffice();
  try {
    await api("/logout", {});
  } catch (err) {
    resumePresence();
    throw err;
  }
  // 팀 메신저 화면 캐시(대화·작성 중 글)를 지웁니다. 다른 탭은 다음 동기화의 401 로 정리됩니다.
  useMessengerStore.getState().reset();
}
