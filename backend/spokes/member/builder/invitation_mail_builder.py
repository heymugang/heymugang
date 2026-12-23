from dataclasses import dataclass
from html import escape

# 초대 메일 본문: ADMIN 은 HEYMUGANG OFFICE 팀원 환영, USER 는 만수 캐릭터의 라벤더·크림색 환영 디자인.
# 메일 앱 호환을 위해 표(table) 레이아웃과 인라인 스타일만 쓰고, 스크립트·외부 글꼴·CSS 파일을 쓰지 않습니다.
# 이미지는 heymugang.com 에서 직접 제공합니다(frontend/public/email/). 이미지를 끈 메일 앱에서도 글과 버튼만으로 이해되게 씁니다.
BUTTON_LABEL = "내 비밀번호 설정하기"
# 답장은 Reply-To(ceo.mansu@heymugang.com)로 받습니다(invitation_mail_repository.py).
REPLY_GUIDE = "궁금한 점이 있으시면 이 메일에 답장해 주세요. CEO 만수가 기다리고 있겠습니다! 🐾"
FONT = "'Apple SD Gothic Neo','Malgun Gothic','Noto Sans KR',Arial,sans-serif"


@dataclass(frozen=True)
class InvitationMail:
    subject: str
    html: str
    text: str


@dataclass(frozen=True)
class MailTheme:
    page: str
    card: str
    ink: str
    muted: str
    accent: str
    accent_ink: str
    soft: str
    line: str


ADMIN_THEME = MailTheme(
    page="#EDEAF5", card="#FFFFFF", ink="#231B3A", muted="#6B6385",
    accent="#4B3A8C", accent_ink="#FFFFFF", soft="#F4F1FB", line="#DCD5EE",
)
USER_THEME = MailTheme(
    page="#EFE8FB", card="#FFF8EC", ink="#3B2F4A", muted="#7A6C86",
    accent="#8E78D6", accent_ink="#FFFFFF", soft="#F6EFFF", line="#E9DDF7",
)


class InvitationMailBuilder:
    """Builder: 역할별 초대 메일(제목·HTML·텍스트)을 만듭니다. 이름·이메일은 모두 HTML 이스케이프합니다."""

    def __init__(self):
        pass

    def build(
        self, *, role: str, real_name: str, email: str, link: str, expires_text: str, site_url: str
    ) -> InvitationMail:
        if role == "admin":
            return self._admin(real_name, email, link, expires_text, site_url)
        return self._user(real_name, email, link, expires_text, site_url)

    # ---------- 공통 조각 ----------

    @staticmethod
    def _button(theme: MailTheme, link: str) -> str:
        href = escape(link, quote=True)
        return (
            '<table role="presentation" cellpadding="0" cellspacing="0" border="0" align="center" style="margin:28px auto 8px;">'
            f'<tr><td align="center" bgcolor="{theme.accent}" style="border-radius:999px;">'
            f'<a href="{href}" target="_blank" rel="noopener noreferrer" '
            f'style="display:inline-block;padding:15px 34px;font-family:{FONT};font-size:16px;font-weight:700;'
            f'color:{theme.accent_ink};text-decoration:none;border-radius:999px;">{BUTTON_LABEL}</a>'
            "</td></tr></table>"
        )

    @staticmethod
    def _notice(theme: MailTheme, email: str, link: str, expires_text: str) -> str:
        return (
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            f'style="margin-top:24px;background:{theme.soft};border:1px solid {theme.line};border-radius:14px;">'
            f'<tr><td style="padding:18px 20px;font-family:{FONT};font-size:13px;line-height:1.7;color:{theme.muted};">'
            f'<strong style="color:{theme.ink};">로그인 계정</strong> {escape(email)}<br>'
            f'<strong style="color:{theme.ink};">링크 유효 기간</strong> {escape(expires_text)}까지, 한 번만 사용할 수 있어요.<br>'
            "새 초대 메일을 받으면 이전 메일의 링크는 더 이상 쓸 수 없어요.<br>"
            "헤이무강은 메일·전화·메신저로 비밀번호를 묻지 않습니다. 이 메일을 다른 사람에게 전달하지 마세요."
            "</td></tr></table>"
            f'<p style="margin:18px 0 0;font-family:{FONT};font-size:12px;line-height:1.6;color:{theme.muted};">'
            "버튼이 열리지 않으면 아래 주소를 브라우저 주소창에 붙여 넣어 주세요.<br>"
            f'<span style="word-break:break-all;color:{theme.ink};">{escape(link)}</span></p>'
        )

    @staticmethod
    def _footer(theme: MailTheme, site_url: str) -> str:
        return (
            f'<tr><td style="padding:22px 32px 30px;font-family:{FONT};font-size:12px;line-height:1.6;'
            f'color:{theme.muted};text-align:center;">'
            "본인이 헤이무강 회원으로 초대받은 적이 없다면 이 메일을 무시해 주세요. 링크를 열지 않으면 아무 일도 일어나지 않습니다.<br>"
            f"{escape(REPLY_GUIDE)}<br>"
            f'<a href="{escape(site_url, quote=True)}" style="color:{theme.muted};">heymugang.com</a>'
            "</td></tr>"
        )

    @staticmethod
    def _page(theme: MailTheme, preheader: str, body_rows: str) -> str:
        return (
            '<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta name="color-scheme" content="light"><meta name="supported-color-schemes" content="light">'
            "<title>HEYMUGANG</title></head>"
            f'<body style="margin:0;padding:0;background:{theme.page};">'
            f'<div style="display:none;max-height:0;overflow:hidden;opacity:0;">{escape(preheader)}</div>'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{theme.page};">'
            '<tr><td align="center" style="padding:32px 12px;">'
            f'<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" '
            f'style="width:100%;max-width:600px;background:{theme.card};border-radius:22px;overflow:hidden;'
            f'border:1px solid {theme.line};">'
            f"{body_rows}"
            "</table></td></tr></table></body></html>"
        )

    @staticmethod
    def _text(greeting: str, intro: str, email: str, link: str, expires_text: str) -> str:
        return (
            f"{greeting}\n\n{intro}\n\n"
            f"{BUTTON_LABEL}: {link}\n\n"
            f"- 로그인 계정: {email}\n"
            f"- 링크 유효 기간: {expires_text}까지, 한 번만 사용할 수 있어요.\n"
            "- 새 초대 메일을 받으면 이전 메일의 링크는 더 이상 쓸 수 없어요.\n"
            "- 헤이무강은 메일·전화·메신저로 비밀번호를 묻지 않습니다.\n\n"
            "본인이 초대받은 적이 없다면 이 메일을 무시해 주세요.\n"
            f"{REPLY_GUIDE}\n"
            "heymugang.com\n"
        )

    # ---------- ADMIN: HEYMUGANG OFFICE 팀원 환영 ----------

    def _admin(self, real_name: str, email: str, link: str, expires_text: str, site_url: str) -> InvitationMail:
        theme = ADMIN_THEME
        name = escape(real_name)
        image = escape(f"{site_url}/email/office-team.jpg", quote=True)
        rows = (
            '<tr><td style="background:#231B3A;padding:22px 32px;">'
            f'<span style="font-family:{FONT};font-size:12px;letter-spacing:3px;font-weight:700;color:#BFB3F0;">HEYMUGANG OFFICE</span>'
            "</td></tr>"
            f'<tr><td style="padding:0;line-height:0;background:#231B3A;"><img src="{image}" width="600" alt="HEYMUGANG OFFICE 팀원들" '
            'style="display:block;width:100%;max-width:600px;height:auto;border:0;"></td></tr>'
            f'<tr><td style="padding:34px 32px 8px;font-family:{FONT};color:{theme.ink};">'
            f'<p style="margin:0 0 6px;font-size:13px;font-weight:700;letter-spacing:1px;color:{theme.accent};">WELCOME TO THE TEAM</p>'
            f'<h1 style="margin:0 0 16px;font-size:24px;line-height:1.4;">{name}님, HEYMUGANG OFFICE 팀원이 되신 것을 환영합니다</h1>'
            f'<p style="margin:0 0 12px;font-size:15px;line-height:1.75;color:{theme.ink};">'
            "헤이무강 운영을 함께할 팀원 계정이 준비되었습니다. 아래 버튼을 눌러 본인만 아는 비밀번호를 정하면 "
            "바로 팀원 전용 OFFICE 와 관리자 대시보드를 이용할 수 있어요.</p>"
            f'<p style="margin:0;font-size:15px;line-height:1.75;color:{theme.ink};">'
            "OFFICE 의 동료들(만수·펭귄·사막여우·고양이)이 자리를 비워 두고 기다리고 있습니다.</p>"
            f"{self._button(theme, link)}"
            f"{self._notice(theme, email, link, expires_text)}"
            "</td></tr>"
            f"{self._footer(theme, site_url)}"
        )
        return InvitationMail(
            subject="[HEYMUGANG OFFICE] 팀원으로 초대합니다 · 비밀번호를 설정해 주세요",
            html=self._page(theme, f"{real_name}님, HEYMUGANG OFFICE 팀원 계정이 준비되었습니다.", rows),
            text=self._text(
                f"{real_name}님, HEYMUGANG OFFICE 팀원이 되신 것을 환영합니다.",
                "헤이무강 운영을 함께할 팀원 계정이 준비되었습니다. 아래 주소에서 본인만 아는 비밀번호를 정해 주세요.",
                email, link, expires_text,
            ),
        )

    # ---------- USER: 만수 캐릭터의 라벤더·크림색 환영 ----------

    def _user(self, real_name: str, email: str, link: str, expires_text: str, site_url: str) -> InvitationMail:
        theme = USER_THEME
        name = escape(real_name)
        image = escape(f"{site_url}/email/mansu-welcome.png", quote=True)
        rows = (
            f'<tr><td align="center" style="padding:34px 32px 0;background:{theme.soft};">'
            f'<p style="margin:0 0 14px;font-family:{FONT};font-size:12px;letter-spacing:3px;font-weight:700;color:{theme.accent};">HEYMUGANG</p>'
            f'<img src="{image}" width="220" alt="책상 앞에서 환하게 웃으며 반겨 주는 만수도령"'
            f'style="display:block;width:220px;max-width:70%;height:auto;border:0;border-radius:18px;margin:0 auto;">'
            "</td></tr>"
            f'<tr><td style="padding:8px 0 0;background:{theme.soft};line-height:0;font-size:0;">'
            f'<div style="height:18px;background:{theme.card};border-radius:22px 22px 0 0;"></div></td></tr>'
            f'<tr><td style="padding:8px 34px 8px;font-family:{FONT};color:{theme.ink};text-align:center;">'
            f'<h1 style="margin:0 0 14px;font-size:24px;line-height:1.45;">{name}님, 어서 오세요!<br>만수가 기다리고 있었어요</h1>'
            f'<p style="margin:0 0 10px;font-size:15px;line-height:1.8;color:{theme.ink};">'
            "헤이무강 회원 계정이 준비되었어요. 아래 버튼을 눌러 나만의 비밀번호를 정하면 "
            "만수도령과 헤이무강의 다양한 서비스를 바로 만날 수 있어요.</p>"
            f'<p style="margin:0;font-size:14px;line-height:1.8;color:{theme.muted};">따뜻한 차 한 잔 준비해 둘게요. 🍵</p>'
            f"{self._button(theme, link)}"
            '<div style="text-align:left;">'
            f"{self._notice(theme, email, link, expires_text)}"
            "</div>"
            "</td></tr>"
            f"{self._footer(theme, site_url)}"
        )
        return InvitationMail(
            subject="[헤이무강] 만수가 기다리고 있어요 · 내 비밀번호를 설정해 주세요",
            html=self._page(theme, f"{real_name}님, 헤이무강 회원 계정이 준비되었어요.", rows),
            text=self._text(
                f"{real_name}님, 어서 오세요! 만수가 기다리고 있었어요.",
                "헤이무강 회원 계정이 준비되었어요. 아래 주소에서 나만의 비밀번호를 정해 주세요.",
                email, link, expires_text,
            ),
        )
