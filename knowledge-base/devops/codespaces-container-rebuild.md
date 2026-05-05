# Codespaces Container Rebuild 후 복구 가이드

## 핵심 원칙: 무엇이 살아남고 무엇이 사라지는가

Codespaces는 두 가지 저장 영역을 사용한다.

| 영역 | 경로 | Rebuild 시 |
|---|---|---|
| 워크스페이스 볼륨 | `/workspaces/` | **유지됨** |
| 컨테이너 파일시스템 | `/home/codespace/` (`~`) | **초기화됨** |

소스 코드, `.env`, `data/` 등 `/workspaces/` 하위는 전부 살아남는다.
인증 토큰, 패키지 등 `~` 하위는 전부 사라진다.

> **주의**: stop/start 사이클에서는 홈 디렉토리가 유지된다. Rebuild에서만 초기화된다.

---

## devcontainer.json 라이프사이클 훅

```json
{
  "postCreateCommand": "...",   // 컨테이너 최초 생성 시 1회 실행
  "postStartCommand": "...",    // 컨테이너 시작마다 실행 (rebuild 포함)
  "postAttachCommand": "..."    // VS Code가 붙은 직후 실행 (extension 초기화 이후)
}
```

실행 순서 (Rebuild 기준):
1. 컨테이너 생성 → `postCreateCommand` 실행
2. 컨테이너 시작 → `postStartCommand` 실행
3. VS Code 연결 + Extension 활성화 → `postAttachCommand` 실행

---

## Continue config.yaml이 초기화되는 진짜 원인

`~/.continue/config.yaml`은 `~/` 아래 있으므로 Rebuild 시 사라진다. 하지만 단순히 파일이 사라지는 것 외에 **타이밍 문제**가 더 심각하다.

### 심링크 방식의 실패 시나리오

기존 `postCreateCommand`에서 `ln -sf`로 심링크를 만들어도 모델이 안 보이는 이유:

1. `postCreateCommand` → 심링크 생성 (`~/.continue/config.yaml` → 프로젝트 config)
2. VS Code 연결 → Continue extension 활성화
3. **Continue가 자체 "managed config" 초기화** → 심링크를 56바이트짜리 기본 파일로 덮어씀
   ```yaml
   name: Local Config
   version: 1.0.0
   schema: v1
   models: []
   ```

결과: 심링크가 사라지고, 빈 config만 남아 모델이 안 보임.

### 해결: postAttachCommand로 덮어쓰기

Continue가 기본 config를 쓴 *이후*에 `postAttachCommand`로 다시 덮어쓴다.
Continue는 config 파일 변경을 watch하고 있어서 덮어쓰면 자동으로 리로드한다.

현재 `devcontainer.json` 구조:
```json
{
  "postCreateCommand": "python3 -m venv .venv && .venv/bin/pip install -r requirements.txt",
  "postStartCommand": "mkdir -p ~/.continue && cp /workspaces/2026-UGRP/.devcontainer/continue-config.yaml ~/.continue/config.yaml",
  "postAttachCommand": "cp /workspaces/2026-UGRP/.devcontainer/continue-config.yaml ~/.continue/config.yaml"
}
```

- `postStartCommand`: Extension 활성화 전 선점 복사 (1차 방어)
- `postAttachCommand`: Extension이 덮어쓴 경우 재복사 (2차 방어)
- `cp` 사용 이유: 심링크는 Continue에 의해 일반 파일로 교체될 수 있음

---

## Claude Code 재인증이 필요한 이유

인증 토큰은 `~/.claude/`에 저장된다. Rebuild 시 홈 디렉토리가 초기화되므로 토큰이 사라진다.
`.vscode/mcp.json`은 `/workspaces/`에 있어서 살아남지만, 인증이 없으면 MCP 연결도 안 된다.

---

## 전체 복구 순서 (Rebuild 후 체크리스트)

Rebuild 완료 후 아래 순서대로 진행한다:

1. **대기**: `postAttachCommand`가 실행될 때까지 기다린다 (VS Code 연결 후 수 초)
   - Continue 모델 목록이 자동으로 나타나는지 확인
   - 안 나타나면: `Ctrl+Shift+P` → `Developer: Reload Window`
2. **Claude Code 재인증**:
   ```bash
   claude
   # 브라우저에서 OAuth 인증 완료
   ```
3. **MCP 연결 확인**: Claude Code 내 `/mcp` 명령으로 서버 연결 상태 확인

---

## 요약 표

| 항목 | 자동 복구 | 수동 작업 |
|---|---|---|
| 소스 코드 (`/workspaces/`) | ✅ 유지 | — |
| `.env` 파일 | ✅ 유지 | — |
| Python `.venv` | ✅ postCreateCommand | — |
| `~/.continue/config.yaml` | ✅ postAttachCommand (자동 덮어쓰기) | — |
| Continue 모델 표시 | ✅ (postAttachCommand 후 자동 리로드) | 안 되면 Reload Window |
| Claude Code 인증 | ❌ | `claude` 실행 후 OAuth |
| MCP 서버 연결 | ❌ | Claude Code 재인증 후 자동 |
