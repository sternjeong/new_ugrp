# 한 기계 배치 (Vast.ai 일본 A4000 기준)

서비스(3mincurri), 운영 콘솔(admin), DB(SQLite), 임베딩·리랭커 워커, LLM 워커를 GPU 기계 한 대에 올리는 방법이다.
기계는 언제든 사라질 수 있다고 보고, **DB만은 매일 기계 밖으로 복사한다**(5단계).

| 구성 | 주소 | systemd |
|---|---|---|
| 서비스 | 127.0.0.1:8200 (Caddy 또는 Cloudflare Tunnel이 https로 연다) | `curri.service` |
| 운영 콘솔 | 127.0.0.1:8300 (같은 방식, 별도 도메인) | `curri-admin.service` |
| 임베딩·리랭커 (GPU) | 서비스에 직접 접속해 작업을 받는다 | `curri-embed.service` |
| LLM 워커 | 같은 방식 (claude CLI 세션 3~6개, 오픈베타는 API) | `curri-llm.service` |
| 백업 | 매일 05:00 KST, 이 기계 30일 + `backup_remote` | `curri-admin-backup.timer` |

## 1. 사용자와 폴더

```bash
sudo useradd -m -d /opt/curri -s /bin/bash curri
sudo -u curri mkdir -p /opt/curri/{app,admin/static,embed,hf}
sudo -u curri git clone https://github.com/sternjeong/new_ugrp.git /opt/curri/app   # final 브랜치
sudo -u curri git -C /opt/curri/app checkout final
```

## 2. 서비스

```bash
cd /opt/curri/app && sudo -u curri mkdir -p .local
# 기존 서버의 DB와 설정을 옮긴다 (oracle-micro에서): curri.sqlite, secret, admin_token, llm_worker_token, worker_token, mail.json, site.json, privacy.json
#   scp oracle-micro:app/.local/{curri.sqlite,secret,admin_token,llm_worker_token,worker_token,mail.json,site.json,privacy.json} .local/
# kaggle_launcher.json은 옮기지 않는다: 임베딩 워커가 이 기계에서 늘 떠 있다.
sudo cp tools/deploy/vast/*.service tools/deploy/vast/*.timer /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now curri
```

## 3. 임베딩·리랭커 워커 (GPU)

```bash
sudo -u curri python3 -m venv /opt/curri/venv
sudo -u curri /opt/curri/venv/bin/pip install torch sentence-transformers transformers numpy
cd /opt/curri/embed
cp /opt/curri/app/tools/embed_worker/worker.py .
cp /opt/curri/app/data/sunwoo/{app_profiles.jsonl,search_chunks.jsonl,search_vectors.npy,intent_exemplars.json} .
# 파인튜닝 리랭커 (현재 배포본 R8 2차): Kaggle 출력의 reranker_ft/ 폴더
kaggle kernels output woochuljeong/ugrp-rd-203-rd -p /tmp/rd && cp -r /tmp/rd/reranker_ft ./reranker_ft
# R13 조정 인코더(1차 점수에 섞음): bge_m3_r13/ 과 tuned_vectors.npy 를 r13/ 에. 조각 수가 search_chunks.jsonl과 다르면 워커가 스스로 끈다
kaggle kernels output woochuljeong/ugrp-r13-28-r13 -p /tmp/r13 && mkdir -p r13 && cp -r /tmp/r13/bge_m3_r13 /tmp/r13/tuned_vectors.npy r13/
echo "{\"base_url\": \"http://127.0.0.1:8200\", \"token\": \"$(cat /opt/curri/app/.local/worker_token)\", \"idle_exit_min\": 0, \"max_run_min\": 0}" > worker_config.json
chmod 600 worker_config.json
sudo systemctl enable --now curri-embed
```

`idle_exit_min`·`max_run_min`을 0으로 두면 워커가 스스로 끝나지 않는다. 콘솔의 상태 화면에 GPU 사용률·메모리가 보인다.

## 4. LLM 워커

클로즈베타(구독): 이 기계에서 `claude` CLI에 로그인한 뒤

```bash
echo "{\"base_url\": \"http://127.0.0.1:8200\", \"token\": \"$(cat /opt/curri/app/.local/llm_worker_token)\"}" > /opt/curri/app/.local/llm_worker.json
sudo systemctl enable --now curri-llm
```

`--workers 3 --max-workers 6`: 평소 세션 3개, 대기 작업이 쌓이면 6개까지 늘었다가 빈 폴링이 세 번 이어지면 줄어든다.
오픈베타(API): `pip install anthropic`, `.local/anthropic.env`에 `ANTHROPIC_API_KEY=...`(권한 600),
`curri-llm.service`의 `--engine claude`를 `--engine api`로 바꾸고 `EnvironmentFile` 줄의 주석을 푼다.

## 5. 운영 콘솔과 백업

```bash
cp /opt/curri/app/tools/admin/admin_server.py /opt/curri/admin/ && cp /opt/curri/app/tools/admin/static/* /opt/curri/admin/static/
cd /opt/curri/admin
echo "{\"main_url\": \"http://127.0.0.1:8200\", \"token\": \"$(cat /opt/curri/app/.local/admin_token)\", \"port\": 8300, \"users\": {}, \"backup_remote\": \"oracle-micro:curri-backups/\"}" > admin.json
chmod 600 admin.json
python3 admin_server.py adduser <관리자이름>
sudo systemctl enable --now curri-admin curri-admin-backup.timer
sudo systemctl start curri-admin-backup   # 한 번 돌려 사본이 기계 밖에 생기는지 확인
```

`backup_remote`는 이 기계의 `curri` 사용자가 비밀번호 없이 `scp`할 수 있는 곳이어야 한다(전용 키를 만들어 그 서버에 등록).
한 기계 배치에서는 콘솔이 서비스에 루프백으로 바로 붙으므로 SSH 터널이 필요 없다.

## 6. 외부 공개

포트를 직접 열기보다 Cloudflare Tunnel(`cloudflared`)로 `3mincurri.<도메인>` → 127.0.0.1:8200,
`admin.<도메인>` → 127.0.0.1:8300을 잇는 것을 권한다(Vast 기계의 공인 포트가 바뀌어도 주소가 유지된다).
콘솔 앞에는 Cloudflare Access(이메일 인증)를 한 겹 더 두는 것이 좋다.

## 7. 옮긴 뒤 바꿀 것

- `curri/privacy.py`의 `hosting`, `hosting_region`(서버 소재지·사업자)과 국외 이전 항목. 처리방침 변경은 시행 7일 전 공지.
- DNS(duckdns 또는 새 도메인)와 `site.json`의 `base_url`.
