import { api, ApiError } from "@/lib/api";
import { revokeMessenger } from "@/lib/messenger-actions";
import type { MessengerBootstrap, MessengerSync } from "@/lib/messenger-types";
import { useMessengerStore } from "@/store/messenger-store";

// 메신저 동기화 엔진(실시간 대신 적응형 폴링, Vercel Hobby 사용량 절약).
// - 브라우저마다 리더 탭 하나만 서버에 묻습니다(Web Locks). 결과는 BroadcastChannel 로 다른 탭에 나눠 줍니다.
// - 간격: 어느 탭이든 메신저 창이 열려 보이면 3초, 창이 닫혀 있고 탭이 보이면 15초, 모든 탭이 숨겨지면 멈춤.
// - 숨겨졌던 탭이 다시 보이면 바로 한 번 동기화합니다. 오류가 나면 1→2→4…최대 30초로 늦춥니다.
// - 401·403(로그아웃·권한 해제)이면 즉시 멈추고 화면 캐시를 지웁니다.

const CHANNEL = "heymugang-messenger";
const LOCK = "heymugang-messenger-leader";
const MAX_BACKOFF_SECONDS = 30;
const TAB_STATE_SECONDS = 10;
const TAB_STALE_MS = 30_000;

type TabState = { open: boolean; visible: boolean; at: number };
type Envelope =
  | { type: "state"; tab: string; open: boolean; visible: boolean }
  | { type: "sync"; data: MessengerSync }
  | { type: "reset" }
  | { type: "revoked" }
  | { type: "poke" }
  | { type: "bye"; tab: string };

const store = () => useMessengerStore.getState();

function isAuthError(err: unknown): boolean {
  return err instanceof ApiError && (err.status === 401 || err.status === 403);
}

export class MessengerEngine {
  private readonly tab = crypto.randomUUID();
  private channel: BroadcastChannel | null = null;
  private leader = false;
  private stopped = false;
  private timer: number | undefined;
  private stateTimer: number | undefined;
  private releaseLock: (() => void) | null = null;
  private readonly abort = new AbortController();
  private readonly tabs = new Map<string, TabState>();
  private backoff = 0;
  private syncing = false;
  private lastSyncAt = 0;
  private lastPresenceAt = 0;
  private unsubscribe: (() => void) | null = null;

  start(): void {
    if (typeof BroadcastChannel !== "undefined") {
      this.channel = new BroadcastChannel(CHANNEL);
      this.channel.onmessage = (event: MessageEvent<Envelope>) => this.receive(event.data);
    }
    document.addEventListener("visibilitychange", this.onVisibility);
    window.addEventListener("online", this.onOnline);
    this.unsubscribe = useMessengerStore.subscribe((state, previous) => {
      if (state.open !== previous.open) this.publishState();
    });
    this.stateTimer = window.setInterval(() => this.publishState(), TAB_STATE_SECONDS * 1000);
    this.publishState();
    void this.bootstrap();
    this.electLeader();
  }

  stop(): void {
    this.stopped = true;
    this.leader = false;
    window.clearTimeout(this.timer);
    window.clearInterval(this.stateTimer);
    document.removeEventListener("visibilitychange", this.onVisibility);
    window.removeEventListener("online", this.onOnline);
    this.unsubscribe?.();
    this.post({ type: "bye", tab: this.tab });
    this.abort.abort();
    this.releaseLock?.();
    this.channel?.close();
    this.channel = null;
  }

  private electLeader(): void {
    // Web Locks·BroadcastChannel 이 없는 브라우저는 탭마다 스스로 동기화합니다.
    if (!this.channel || typeof navigator === "undefined" || !navigator.locks) {
      this.becomeLeader();
      return;
    }
    navigator.locks
      .request(LOCK, { signal: this.abort.signal }, () => {
        if (this.stopped) return undefined;
        this.becomeLeader();
        return new Promise<void>((resolve) => {
          this.releaseLock = resolve;
        });
      })
      .catch(() => {});
  }

  private becomeLeader(): void {
    this.leader = true;
    this.schedule(0);
  }

  private onVisibility = () => {
    this.publishState();
    if (document.visibilityState !== "visible") return;
    if (this.leader) this.schedule(0);
    else this.post({ type: "poke" });
  };

  private onOnline = () => {
    this.backoff = 0;
    if (this.leader) this.schedule(0);
  };

  private post(message: Envelope): void {
    try {
      this.channel?.postMessage(message);
    } catch {
      // 탭이 닫히는 중이면 무시합니다.
    }
  }

  private publishState(): void {
    const own = { open: store().open, visible: document.visibilityState === "visible" };
    this.tabs.set(this.tab, { ...own, at: Date.now() });
    this.post({ type: "state", tab: this.tab, ...own });
    if (this.leader) this.reschedule();
  }

  private receive(message: Envelope): void {
    if (this.stopped) return;
    switch (message.type) {
      case "state":
        this.tabs.set(message.tab, { open: message.open, visible: message.visible, at: Date.now() });
        if (this.leader) this.reschedule();
        break;
      case "bye":
        this.tabs.delete(message.tab);
        break;
      case "sync":
        if (!this.leader) store().applySync(message.data);
        break;
      case "reset":
        void this.bootstrap();
        break;
      case "revoked":
        this.stopped = true;
        revokeMessenger();
        break;
      case "poke":
        if (this.leader) this.schedule(0);
        break;
    }
  }

  /** 지금 필요한 간격(초). null 이면 멈춤 */
  private interval(): number | null {
    const now = Date.now();
    const { polling } = store();
    let visible = false;
    for (const [tab, state] of this.tabs) {
      if (tab !== this.tab && now - state.at > TAB_STALE_MS) {
        this.tabs.delete(tab);
        continue;
      }
      if (!state.visible) continue;
      if (state.open) return polling.open_seconds;
      visible = true;
    }
    return visible ? polling.idle_seconds : null;
  }

  private reschedule(): void {
    if (this.syncing) return;
    const seconds = this.interval();
    if (seconds === null) {
      window.clearTimeout(this.timer);
      return;
    }
    const wait = Math.max(0, this.lastSyncAt + Math.max(seconds, this.backoff) * 1000 - Date.now());
    this.schedule(wait);
  }

  private schedule(delayMs: number): void {
    window.clearTimeout(this.timer);
    if (this.stopped || !this.leader) return;
    this.timer = window.setTimeout(() => void this.tick(), delayMs);
  }

  private async bootstrap(): Promise<void> {
    if (this.stopped) return;
    if (store().status !== "ready") store().setStatus("loading");
    try {
      const data = await api<MessengerBootstrap>("/messenger/bootstrap");
      if (this.stopped) return;
      store().applyBootstrap(data);
      this.lastPresenceAt = Date.now();
      if (this.leader) this.schedule(0);
    } catch (err) {
      if (isAuthError(err)) return this.revoke();
      store().setStatus("error");
      this.backoff = Math.min(MAX_BACKOFF_SECONDS, Math.max(1, this.backoff * 2));
      window.setTimeout(() => void this.bootstrap(), this.backoff * 1000);
    }
  }

  private revoke(): void {
    this.stopped = true;
    window.clearTimeout(this.timer);
    this.post({ type: "revoked" });
    revokeMessenger();
  }

  private async tick(): Promise<void> {
    if (this.stopped || !this.leader || this.syncing || store().status !== "ready") return;
    this.syncing = true;
    let again = false;
    try {
      const { cursor, polling } = store();
      const presence = Date.now() - this.lastPresenceAt >= polling.members_refresh_seconds * 1000;
      const data = await api<MessengerSync>(`/messenger/sync?cursor=${cursor}${presence ? "&presence=true" : ""}`);
      if (this.stopped) return;
      if (presence) this.lastPresenceAt = Date.now();
      if (data.reset) {
        // 서버 기록이 정리되어 이어 받을 수 없으면 모든 탭이 처음부터 다시 받습니다.
        this.post({ type: "reset" });
        await this.bootstrap();
      } else {
        store().applySync(data);
        this.post({ type: "sync", data });
        again = data.has_more;
      }
      this.backoff = 0;
    } catch (err) {
      if (isAuthError(err)) return this.revoke();
      this.backoff = Math.min(MAX_BACKOFF_SECONDS, Math.max(1, this.backoff * 2));
    } finally {
      this.syncing = false;
      this.lastSyncAt = Date.now();
    }
    if (again) this.schedule(0);
    else this.reschedule();
  }
}
