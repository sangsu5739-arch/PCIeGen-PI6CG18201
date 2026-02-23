# CLAUDE.md

이 파일은 이 저장소에서 작업할 때 Claude Code(claude.ai/code)에게 안내를 제공합니다.

## 프로젝트 개요

**PI6CG18201** 100 MHz HCSL 클락 제너레이터(차동 출력 2채널)를 위한 엔지니어링 제어 툴입니다. MPSSE 모드를 사용하는 FTDI FT4232H USB 어댑터를 통해 I2C/SMBus 100kHz로 통신합니다.

## 애플리케이션 실행

```bash
pip install -r requirements.txt
python main.py
```

통신 기능을 사용하려면 FTDI 드라이버(Windows의 `ftd2xx` DLL)와 실제 FT4232H + PI6CG18201 하드웨어가 필요합니다. 하드웨어 없이도 GUI는 실행 및 동작합니다.

## 아키텍처

PySide6 시그널로 계층 간 연결되는 4모듈 레이어 구조:

```
MainWindow (main_window.py)
├── HardwareManager (hardware_manager.py)  — FTDI/I2C 통신, 상위로 시그널 발행
├── RegisterMap (register_map.py)          — 8바이트 레지스터 모델, register_changed / full_map_changed 발행
└── ClockVisualizer (clock_visualizer.py)  — QPainter 파형 위젯, update_parameters()로 호출
```

**데이터 흐름:**
- 사용자 입력 → `_on_control_changed()` → `RegisterMap.set_field()` → 시그널 → 테이블 갱신 + 비주얼라이저 업데이트
- 라이브 모드 ON → `HardwareManager.write_register()` → I2C TX → 칩 전송
- 하드웨어 읽기 → `HardwareManager.read_register()` → `RegisterMap.set_all_bytes()` → `_sync_controls_from_regmap()`으로 UI 동기화

## 주요 파일

| 파일 | 역할 |
|------|------|
| [main.py](main.py) | 진입점; 다크 테마, HiDPI 설정 후 `MainWindow` 실행 |
| [main_window.py](main_window.py) | 전체 UI 로직 (~1300줄); 4패널 레이아웃 (연결, 제어, 비주얼라이저, 레지스터 테이블 + I2C 로그) |
| [hardware_manager.py](hardware_manager.py) | FTDI MPSSE를 통한 비트뱅 I2C; SMBus 블록 읽기/쓰기; 자동 재연결 없음 |
| [register_map.py](register_map.py) | 데이터시트 DS39996 Rev 6-2 기반 `BitField` 데이터클래스 정의; 총 8바이트 |
| [clock_visualizer.py](clock_visualizer.py) | 차동 파형 렌더링; 슬루율이 엣지 폭에 영향 (slow=16px, fast=4px) |
| [_test_signal.py](_test_signal.py) | `HardwareManager` 시그널 점검 및 테스트용 개발 유틸리티 |

## 레지스터 맵 (PI6CG18201)

8바이트(Byte 0–7). 주요 쓰기 가능 필드:
- **Byte 0:** `OE_Q0` [bit 1], `OE_Q1` [bit 2]
- **Byte 1:** `AMPLITUDE` [1:0] (0=0.6V … 3=0.9V), `SS_MODE` [4:3], `SS_SW_CTRL` [5]
- **Byte 2:** `SLEW_Q0` [bit 1], `SLEW_Q1` [bit 2]
- **Byte 3:** `REF_SLEW` [7:6], `REF_OE` [bit 4], `REF_PDSTATE` [bit 5]
- **Bytes 4–6:** 예약 / Device ID (읽기 전용)
- **Byte 7:** `BYTE_COUNT` [4:0]

슬레이브 주소: `0x68` (SADR 핀 Low) 또는 `0x6A` (SADR 핀 High).

## I2C 하드웨어 세부사항

- 인터페이스: FT4232H 채널 A 또는 B, MPSSE 모드
- 클락: ~100kHz (60MHz MPSSE 클락에서 분주비 299)
- SCL = AD0, SDA = AD1
- 버퍼: RX/TX 각 65536바이트; 레이턴시 타이머: 2ms
- 프로토콜: SMBus Block Write / Block Read

## UI 설정 저장

`QSettings("PI6CG18201Tool", "MainWindow")`를 통해 저장:
- `ui/advanced_mode` — 상세 테이블의 바이트/비트 힌트 컬럼 표시 전환
- `ui/show_advanced_columns` — 레지스터 상세 테이블의 컬럼 가시성 제어
