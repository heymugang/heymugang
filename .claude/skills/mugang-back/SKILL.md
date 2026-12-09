---
name: mugang-back
description: "백엔드 서버 실행 명령어"
disable-model-invocation: true
---


```
cd backend
conda init powershell
& "$(conda info --base)\shell\condabin\conda-hook.ps1"
conda activate venv
conda env list
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8080 --reload
```

## 필수 규칙 (MUST)

- 반드시 heymugang 프로젝트의 backend 디렉터리에서 실행해야 합니다.
- PowerShell 환경에서 실행해야 합니다.
- Conda 초기화 여부를 확인하고 필요한 경우에만 초기화해야 합니다.
- 반드시 venv 가상환경을 활성화해야 합니다.
- 가상환경이 정상적으로 활성화되었는지 확인해야 합니다.
- requirements.txt를 기준으로 필요한 라이브러리를 설치해야 합니다.
- 서버 실행 전 8080 포트의 사용 여부를 확인해야 합니다.
- 백엔드 서버가 이미 정상적으로 실행 중이라면 중복 실행하지 않아야 합니다.
- 다른 프로세스가 포트를 사용 중이라면 사용자에게 알려야 합니다.
- 호스트는 127.0.0.1, 포트는 8080으로 설정해야 합니다.
- 개발 중 코드 변경사항이 자동으로 반영되도록 --reload 옵션을 사용해야 합니다.
- 명령어 실행 중 오류가 발생하면 실행을 중단하고 원인을 분석해야 합니다.
- 사용자의 승인 없이 기존 소스 코드나 환경설정 파일을 변경하지 않아야 합니다.
- 서버가 정상적으로 실행되었는지 확인하고 실행 결과와 접속 주소를 사용자에게 알려야 합니다.
