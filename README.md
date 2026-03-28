# 🔗 Palia-Link AI

**실시간 게임 채팅 번역기** — 화면 캡처 → OCR → LLM 번역 → 사이드바 UI

Palia 인게임 채팅을 실시간으로 한국어로 번역하고, 한국어 입력을 영어로 변환하는 데스크톱 사이드바 앱.

---

## 🚀 빠른 시작

### 1. 필수 소프트웨어

| 구분 | 요구 사항 |
|------|-----------|
| Python | 3.10 이상 |
| Ollama | [ollama.ai](https://ollama.ai) 설치 후 `ollama pull gemma2:9b` |
| OS | macOS 14+ / Ubuntu 22.04+ |

### 2. 설치

```bash
cd /Users/donghyun/project/PLA
chmod +x install.sh
./install.sh
```

### 3. 실행

```bash
source .venv/bin/activate
python main.py
```

---

## 📖 사용법

### 인바운드 번역 (영어 → 한국어)

1. 앱 실행 후 **🎯 Select ROI** 버튼 클릭
2. 게임 채팅 영역을 드래그로 선택
*설정 창에서 상시 가시성(ROI 박스)을 조절할 수 있습니다.*
3. 채팅에 새 메시지가 뜨면 자동으로 번역됨

### 아웃바운드 번역 (한국어 → 영어)

1. 하단 입력창에 한국어 메시지 입력
2. **Enter** 키로 번역
3. 결과를 게임 채팅에 복사-붙여넣기

### ⚙️ 환경 설정 (GUI)

UI 하단의 **Settings** ⚙️ 버튼을 클릭해 앱을 재시작하지 않고도 실시간으로 설정을 적용할 수 있습니다.

---

## ⚙️ 설정 프로필 분리 구조 (`profiles/`)

Palia-Link AI는 기존 단일 `config.json` 구조를 벗어나 다중 **Profile 기반 설정**을 지원합니다. 모든 설정은 UI의 **⚙️ Settings**에서 수정 가능하며, 항목에 맞게 각각의 JSON 파일로 자동 관리됩니다.

* **General Settings (`profiles/General.json`)**
  * `opacity`: 사이드바 투명도
  * `ocr_engine`: 텍스트 추출 엔진 선택 (`tesseract` 또는 `paddleocr`)
  * `ollama_model` / `ollama_host`: 모델 및 엔드포인트 URL
* **Game Profile (`profiles/Palia.json`)**
  * `capture_fps`: 초당 시각 스캔 횟수 (성능 최적화용)
  * `anchor_pixel`: 특정 좌표의 픽셀 색상(RGB)을 검사해 채팅창이 활성화되어 있을 때만 OCR 처리를 하도록 통제하는 **스마트 게이트**

---

## 🏗️ 아키텍처

```text
Screen → [Vision Node] → [OCR Node] → [LLM Client] → [Sidebar UI]
           mss 캡처       Tess/Paddle    Ollama API     PyQt6
         Anchor 게이트    전처리/스캔      용어집 주입      다크 테마
```

### 핵심 모듈

- **`capture/vision_node.py`** — 화면 캡처 + SSIM 기반 변화 감지
- **`ocr/ocr_node.py`** — 이미지 전처리 + PaddleOCR 텍스트 추출
- **`inference/llm_client.py`** — Ollama 비동기 API 클라이언트
- **`inference/glossary.py`** — 팔리아 용어 사전 주입
- **`ui/sidebar.py`** — Always-on-top 반투명 사이드바
- **`core/pipeline.py`** — 파이프라인 오케스트레이터

---

## 📝 용어집 (`glossary.json`)

팔리아 전용 용어 52개 수록. 예시:

| English | 한국어 |
|---------|--------|
| Sernuk | 세르눅 |
| Flow Tree | 유동나무 |
| Palium Ore | 파리움 광석 |
| Kilima Village | 킬리마 마을 |
| Chapaa Chase | 차파 추격전 |

추가 용어는 `glossary.json`에 직접 입력 가능.

---

## 🐛 문제 해결

| 증상 | 해결 |
|------|------|
| 🔴 상태 표시 | Ollama가 실행 중인지 확인: `ollama serve` |
| OCR 인식률 낮음 | ROI를 채팅 텍스트 영역에 더 정확히 맞추기 |
| 번역 지연 | `config.json`에서 `model`을 더 작은 모델로 변경 |
| 한글 폰트 깨짐 | `Noto Sans CJK KR` 폰트 설치 |
