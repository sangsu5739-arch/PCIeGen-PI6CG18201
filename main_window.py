"""
PI6CG18201 클럭 제너레이터 - 메인 윈도우 모듈

4-패널 레이아웃 기반 GUI를 구성합니다:
  상단: FTDI 연결 패널 (시리얼 번호 선택 + 채널 A/B)
  좌측: 엔지니어링 제어 센터 (기능별 테이블)
  우측: 파형 시각화기
  하단: 레지스터 맵 테이블 + I²C 패킷 로그
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from PySide6.QtCore import Qt, QTimer, Signal, Slot, QSettings
from PySide6.QtGui import QFont, QColor, QIcon, QAction
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QGroupBox, QLabel, QPushButton, QComboBox, QCheckBox,
    QSlider, QTableWidget, QTableWidgetItem, QTextEdit,
    QSplitter, QTabWidget, QHeaderView, QStatusBar,
    QFrame, QSizePolicy, QAbstractItemView, QSpinBox,
    QApplication, QMessageBox,
)

from register_map import (
    RegisterMap,
    REGISTER_FIELDS,
    EDITABLE_FIELDS,
    FIELD_BY_NAME,
    TOTAL_BYTES,
    BitField,
    SLAVE_ADDRESS_7BIT_SADR_LOW,
    SLAVE_ADDRESS_7BIT_SADR_HIGH,
)
from hardware_manager import HardwareManager
from clock_visualizer import ClockVisualizer


# ──────────────────────────────────────────────
# 스타일 상수
# ──────────────────────────────────────────────

DARK_STYLESHEET = """
QMainWindow {
    background-color: #1a1c24;
}
QWidget {
    color: #c8cdd8;
    font-family: 'Segoe UI', 'Malgun Gothic', sans-serif;
    font-size: 12px;
}
QGroupBox {
    font-weight: bold;
    font-size: 13px;
    border: 1px solid #3a3f50;
    border-radius: 8px;
    margin-top: 12px;
    padding: 14px 8px 8px 8px;
    background-color: #22242e;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 14px;
    padding: 0 6px;
    color: #88c0ff;
}
QPushButton {
    background-color: #2d3040;
    border: 1px solid #4a506a;
    border-radius: 6px;
    padding: 6px 18px;
    color: #d0d5e0;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #3a3f55;
    border-color: #6a7090;
}
QPushButton:pressed {
    background-color: #444960;
}
QPushButton#connectBtn {
    background-color: #1a5c3a;
    border-color: #2a8c5a;
    color: #c0ffd0;
}
QPushButton#connectBtn:hover {
    background-color: #228548;
}
QPushButton#disconnectBtn {
    background-color: #5c1a2a;
    border-color: #8c2a3a;
    color: #ffc0c8;
}
QPushButton#disconnectBtn:hover {
    background-color: #7a2238;
}
QComboBox {
    background-color: #2d3040;
    border: 1px solid #4a506a;
    border-radius: 5px;
    padding: 4px 10px;
    min-width: 120px;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 6px solid #8090aa;
    margin-right: 6px;
}
QComboBox QAbstractItemView {
    background-color: #2a2d3a;
    border: 1px solid #4a506a;
    selection-background-color: #3a5580;
    color: #d0d5e0;
}
QCheckBox {
    spacing: 6px;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border: 2px solid #4a506a;
    border-radius: 4px;
    background-color: #2d3040;
}
QCheckBox::indicator:checked {
    background-color: #2a8c5a;
    border-color: #3aac6a;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #2d3040;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #5588cc;
    border: 2px solid #6699dd;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 9px;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #2266aa, stop:1 #44aaee);
    border-radius: 3px;
}
QTableWidget {
    background-color: #1e2028;
    alternate-background-color: #242630;
    gridline-color: #3a3f50;
    border: 1px solid #3a3f50;
    border-radius: 6px;
    selection-background-color: #2a4570;
}
QTableWidget::item {
    padding: 3px 6px;
}
QHeaderView::section {
    background-color: #282c38;
    color: #88a0cc;
    border: 1px solid #3a3f50;
    padding: 5px 8px;
    font-weight: bold;
    font-size: 11px;
}
QTextEdit {
    background-color: #1a1c22;
    border: 1px solid #3a3f50;
    border-radius: 6px;
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 11px;
    color: #a0b0c8;
}
QTabWidget::pane {
    border: 1px solid #3a3f50;
    border-radius: 6px;
    background-color: #22242e;
}
QTabBar::tab {
    background-color: #282c38;
    border: 1px solid #3a3f50;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 6px 18px;
    color: #8090aa;
}
QTabBar::tab:selected {
    background-color: #2a3448;
    color: #aaccff;
    border-bottom: 2px solid #5588cc;
}
QStatusBar {
    background-color: #1a1c24;
    border-top: 1px solid #3a3f50;
    color: #7888a0;
    font-size: 11px;
}
QLabel#statusLed {
    font-size: 14px;
}
QSpinBox {
    background-color: #2d3040;
    border: 1px solid #4a506a;
    border-radius: 5px;
    padding: 6px 8px;
    color: #d0d5e0;
}
"""


class MainWindow(QMainWindow):
    """PI6CG18201 엔지니어링 제어 툴 메인 윈도우

    4-패널 레이아웃으로 구성된 GUI:
    - 상단: FTDI 연결 패널
    - 좌측: 엔지니어링 제어 센터
    - 우측: 클럭 파형 시각화기
    - 하단: 레지스터 맵 테이블 + I²C 로그
    """

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("PI6CG18201 Clock Generator Control Tool")
        self.setMinimumSize(1280, 820)
        self.resize(1440, 900)

        # 핵심 객체
        self._reg_map = RegisterMap()
        self._hw_mgr = HardwareManager()
        self._live_mode: bool = False
        self._advanced_mode: bool = False
        self._advanced_hint_labels: list[QLabel] = []
        self._settings = QSettings("PI6CG18201Tool", "MainWindow")

        # UI 구성
        self._init_ui()
        self._connect_signals()
        self._update_visualizer()
        self._refresh_register_table()

        self._mode_status_label = QLabel("")
        self._mode_status_label.setStyleSheet("color: #9bb8e8; font-weight: bold;")
        self.statusBar().addPermanentWidget(self._mode_status_label)
        self._load_ui_settings()
        self._update_mode_status_label()

        # 상태 바
        self.statusBar().showMessage("준비됨 — FTDI 장치를 연결하세요")

    # ══════════════════════════════════════════
    # UI 초기화
    # ══════════════════════════════════════════

    def _init_ui(self) -> None:
        """전체 UI 레이아웃 구성"""
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(6)

        # ── 상단: 연결 패널 ──
        top_panel = self._create_connection_panel()
        main_layout.addWidget(top_panel)

        # ── 중앙 + 하단 Splitter ──
        v_splitter = QSplitter(Qt.Orientation.Vertical)
        v_splitter.setHandleWidth(3)
        self._v_splitter = v_splitter

        # 중앙: 좌측 (제어) + 우측 (시각화)
        h_splitter = QSplitter(Qt.Orientation.Horizontal)
        h_splitter.setHandleWidth(3)
        self._h_splitter = h_splitter

        left_panel = self._create_control_panel()
        right_panel = self._create_visualizer_panel()

        h_splitter.addWidget(left_panel)
        h_splitter.addWidget(right_panel)
        h_splitter.setStretchFactor(0, 2)
        h_splitter.setStretchFactor(1, 3)

        v_splitter.addWidget(h_splitter)

        # 하단: 레지스터 맵 + 로그
        bottom_panel = self._create_bottom_panel()
        v_splitter.addWidget(bottom_panel)
        # 하단(레지스터 맵) 영역을 조금 더 크게
        v_splitter.setStretchFactor(0, 2)
        v_splitter.setStretchFactor(1, 3)

        main_layout.addWidget(v_splitter, 1)

    def _create_connection_panel(self) -> QGroupBox:
        """상단 FTDI 연결 패널 생성"""
        group = QGroupBox("🔌 FTDI 연결")
        layout = QHBoxLayout(group)
        layout.setContentsMargins(12, 8, 12, 8)

        # 상태 LED
        self._status_led = QLabel("🔴")
        self._status_led.setObjectName("statusLed")
        self._status_led.setFixedWidth(24)
        layout.addWidget(self._status_led)

        # 디바이스 선택
        layout.addWidget(QLabel("장치:"))
        self._device_combo = QComboBox()
        self._device_combo.setMinimumWidth(200)
        self._device_combo.setPlaceholderText("FTDI 장치를 스캔하세요")
        layout.addWidget(self._device_combo)

        # 스캔 버튼
        self._scan_btn = QPushButton("🔍 스캔")
        self._scan_btn.setFixedWidth(80)
        self._scan_btn.clicked.connect(self._on_scan_devices)
        layout.addWidget(self._scan_btn)

        # 채널 선택
        layout.addWidget(QLabel("채널:"))
        self._channel_combo = QComboBox()
        self._channel_combo.addItems(["A", "B"])
        self._channel_combo.setFixedWidth(60)
        layout.addWidget(self._channel_combo)

        # 슬레이브 주소(SADR strap)
        layout.addWidget(QLabel("주소:"))
        self._addr_combo = QComboBox()
        self._addr_combo.addItem(
            f"0x{SLAVE_ADDRESS_7BIT_SADR_LOW:02X} (SADR=L)",
            SLAVE_ADDRESS_7BIT_SADR_LOW,
        )
        self._addr_combo.addItem(
            f"0x{SLAVE_ADDRESS_7BIT_SADR_HIGH:02X} (SADR=H)",
            SLAVE_ADDRESS_7BIT_SADR_HIGH,
        )
        self._addr_combo.setCurrentIndex(0)
        self._addr_combo.setFixedWidth(140)
        layout.addWidget(self._addr_combo)

        layout.addSpacing(10)

        # 연결/해제 버튼
        self._connect_btn = QPushButton("▶ 연결")
        self._connect_btn.setObjectName("connectBtn")
        self._connect_btn.setFixedWidth(90)
        self._connect_btn.clicked.connect(self._on_connect)
        layout.addWidget(self._connect_btn)

        self._disconnect_btn = QPushButton("■ 해제")
        self._disconnect_btn.setObjectName("disconnectBtn")
        self._disconnect_btn.setFixedWidth(90)
        self._disconnect_btn.setEnabled(False)
        self._disconnect_btn.clicked.connect(self._on_disconnect)
        layout.addWidget(self._disconnect_btn)

        layout.addStretch()

        # 연결 정보
        self._conn_info_label = QLabel("연결 안됨")
        self._conn_info_label.setStyleSheet("color: #6a7088; font-style: italic;")
        layout.addWidget(self._conn_info_label)

        return group

    def _create_control_panel(self) -> QGroupBox:
        """좌측 엔지니어링 제어 패널 생성 — 기능별 테이블"""
        group = QGroupBox("⚙️ 제어 센터")
        layout = QVBoxLayout(group)
        layout.setSpacing(10)

        mode_row = QHBoxLayout()
        self._advanced_mode_cb = QCheckBox("고급 모드")
        self._advanced_mode_cb.setToolTip("ON: Byte/Bit 매핑 정보를 표시합니다.")
        self._advanced_mode_cb.stateChanged.connect(self._on_advanced_mode_changed)
        mode_row.addWidget(self._advanced_mode_cb)
        mode_row.addStretch()
        layout.addLayout(mode_row)

        # ── 출력 제어 테이블 (OE) ─ Q0(Q0+/Q0-), Q1(Q1+/Q1-) ──
        oe_label = QLabel("▸ 출력 활성화 (Output Enable)")
        oe_label.setStyleSheet("color: #88c0ff; font-weight: bold; font-size: 12px;")
        layout.addWidget(oe_label)

        oe_frame = QFrame()
        oe_layout = QGridLayout(oe_frame)
        oe_layout.setSpacing(8)

        self._oe_checks: list[QCheckBox] = []
        ch_colors = ['#00d2ff', '#ff64b4']
        ch_labels = ['Q0 (Q0+/Q0−)', 'Q1 (Q1+/Q1−)']
        for i in range(2):
            cb = QCheckBox(f" {ch_labels[i]}")
            cb.setChecked(True)  # Q0, Q1 기본 활성화
            cb.setToolTip(
                "출력 채널 활성화/비활성화\n"
                f"(고급: Byte0 bit{1 if i == 0 else 2})"
            )
            cb.setStyleSheet(f"""
                QCheckBox {{ font-size: 13px; font-weight: bold; }}
                QCheckBox::indicator:checked {{ background-color: {ch_colors[i]}; }}
            """)
            cb.stateChanged.connect(self._on_control_changed)
            self._oe_checks.append(cb)
            oe_layout.addWidget(cb, 0, i)

        layout.addWidget(oe_frame)

        self._oe_hint = QLabel("고급: OE_Q0=Byte0[1], OE_Q1=Byte0[2]")
        self._oe_hint.setStyleSheet("color: #7f8aa4; font-size: 11px;")
        self._oe_hint.setVisible(False)
        self._advanced_hint_labels.append(self._oe_hint)
        layout.addWidget(self._oe_hint)

        # ── 진폭 제어 ──
        amp_label = QLabel("▸ 출력 진폭 (Amplitude)")
        amp_label.setStyleSheet("color: #88c0ff; font-weight: bold; font-size: 12px;")
        layout.addWidget(amp_label)

        amp_frame = QFrame()
        amp_layout = QHBoxLayout(amp_frame)
        amp_layout.setContentsMargins(4, 2, 4, 2)

        amp_layout.addWidget(QLabel("출력 전압 레벨"))
        self._amplitude_combo = QComboBox()
        self._amplitude_combo.addItems(["0.6 V", "0.7 V", "0.8 V", "0.9 V"])
        self._amplitude_combo.setCurrentIndex(2)  # 기본 0.8V
        self._amplitude_combo.setToolTip("출력 스윙 전압 설정 (고급: Byte1[1:0])")
        self._amplitude_combo.currentIndexChanged.connect(self._on_control_changed)
        amp_layout.addWidget(self._amplitude_combo)
        amp_layout.addStretch()

        self._amp_indicator = QLabel("● 0.8V")
        self._amp_indicator.setStyleSheet("color: #ffcc44; font-weight: bold; font-size: 14px;")
        amp_layout.addWidget(self._amp_indicator)

        layout.addWidget(amp_frame)

        self._amp_hint = QLabel("고급: AMPLITUDE=Byte1[1:0]")
        self._amp_hint.setStyleSheet("color: #7f8aa4; font-size: 11px;")
        self._amp_hint.setVisible(False)
        self._advanced_hint_labels.append(self._amp_hint)
        layout.addWidget(self._amp_hint)

        # ── 스프레드 스펙트럼 ──
        ss_label = QLabel("▸ 스프레드 스펙트럼 (Spread Spectrum)")
        ss_label.setStyleSheet("color: #88c0ff; font-weight: bold; font-size: 12px;")
        layout.addWidget(ss_label)

        ss_frame = QFrame()
        ss_layout = QHBoxLayout(ss_frame)
        ss_layout.setContentsMargins(4, 2, 4, 2)

        ss_layout.addWidget(QLabel("동작 모드"))
        self._ss_combo = QComboBox()
        self._ss_combo.addItems([
            "자동 (하드웨어 핀 설정 사용)",
            "끄기",
            "약하게 (-0.25%)",
            "강하게 (-0.5%)",
        ])
        self._ss_combo.setToolTip(
            "스프레드 스펙트럼 설정\n"
            "자동: 핀 스트랩값 사용\n"
            "끄기/약하게/강하게: 소프트웨어 제어"
        )
        self._ss_combo.currentIndexChanged.connect(self._on_control_changed)
        ss_layout.addWidget(self._ss_combo)
        ss_layout.addStretch()

        self._ss_readback_badge = QLabel("현재: -")
        self._ss_readback_badge.setStyleSheet(
            "color: #9ac6ff; font-weight: bold; background-color: #26374f; "
            "padding: 2px 8px; border-radius: 8px;"
        )
        self._ss_readback_badge.setVisible(False)
        ss_layout.addWidget(self._ss_readback_badge)

        layout.addWidget(ss_frame)

        self._ss_hint = QLabel("고급: SS_SW_CTRL=Byte1[5], SS_MODE=Byte1[4:3], READBACK=Byte1[7:6]")
        self._ss_hint.setStyleSheet("color: #7f8aa4; font-size: 11px;")
        self._ss_hint.setVisible(False)
        self._advanced_hint_labels.append(self._ss_hint)
        layout.addWidget(self._ss_hint)

        # ── Slew Rate ──
        slew_label = QLabel("▸ Slew Rate 조절")
        slew_label.setStyleSheet("color: #88c0ff; font-weight: bold; font-size: 12px;")
        layout.addWidget(slew_label)

        slew_frame = QFrame()
        slew_grid = QGridLayout(slew_frame)
        slew_grid.setSpacing(6)

        # Coarse
        slew_grid.addWidget(QLabel("출력 엣지 속도 (Q0/Q1):"), 0, 0)
        self._slew_coarse_combo = QComboBox()
        self._slew_coarse_combo.addItems([
            "둘 다 느리게",
            "Q0 빠르게 / Q1 느리게",
            "Q0 느리게 / Q1 빠르게",
            "둘 다 빠르게",
        ])
        self._slew_coarse_combo.setToolTip("Q0/Q1 출력 엣지 속도 (고급: Byte2[2:1])")
        self._slew_coarse_combo.setCurrentIndex(2)
        self._slew_coarse_combo.currentIndexChanged.connect(self._on_control_changed)
        slew_grid.addWidget(self._slew_coarse_combo, 0, 1)

        # Fine
        slew_grid.addWidget(QLabel("기준클럭(REF) 엣지 속도:"), 1, 0)
        self._slew_fine_combo = QComboBox()
        self._slew_fine_combo.addItems(["느림", "보통", "빠름", "매우 빠름"])
        self._slew_fine_combo.setToolTip("REF 출력 엣지 속도 (고급: Byte3[7:6])")
        self._slew_fine_combo.currentIndexChanged.connect(self._on_control_changed)
        slew_grid.addWidget(self._slew_fine_combo, 1, 1)

        # Combined level indicator
        self._slew_indicator = QLabel("▶ Combined: Lv.8/15")
        self._slew_indicator.setStyleSheet("color: #66ccaa; font-weight: bold;")
        slew_grid.addWidget(self._slew_indicator, 2, 0, 1, 2)

        layout.addWidget(slew_frame)

        self._slew_hint = QLabel("고급: SLEW_Q1=Byte2[2], SLEW_Q0=Byte2[1], REF_SLEW=Byte3[7:6]")
        self._slew_hint.setStyleSheet("color: #7f8aa4; font-size: 11px;")
        self._slew_hint.setVisible(False)
        self._advanced_hint_labels.append(self._slew_hint)
        layout.addWidget(self._slew_hint)

        # ── 라이브 모드 ──
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setStyleSheet("color: #3a3f50;")
        layout.addWidget(separator)

        live_frame = QFrame()
        live_layout = QHBoxLayout(live_frame)
        live_layout.setContentsMargins(4, 2, 4, 2)

        self._live_mode_cb = QCheckBox(" 🔴 라이브 모드 (실시간 I²C 전송)")
        self._live_mode_cb.setStyleSheet("""
            QCheckBox { font-weight: bold; color: #ff8888; font-size: 12px; }
            QCheckBox::indicator:checked { background-color: #cc3344; border-color: #ff4455; }
        """)
        self._live_mode_cb.stateChanged.connect(self._on_live_mode_changed)
        live_layout.addWidget(self._live_mode_cb)

        layout.addWidget(live_frame)

        # ── 수동 전송 버튼 ──
        btn_frame = QFrame()
        btn_layout = QHBoxLayout(btn_frame)
        btn_layout.setContentsMargins(4, 2, 4, 2)

        self._write_btn = QPushButton("📤 Write")
        self._write_btn.setFixedWidth(100)
        self._write_btn.clicked.connect(self._on_write_registers)
        btn_layout.addWidget(self._write_btn)

        self._read_btn = QPushButton("📥 Read")
        self._read_btn.setFixedWidth(100)
        self._read_btn.clicked.connect(self._on_read_registers)
        btn_layout.addWidget(self._read_btn)

        btn_layout.addStretch()
        layout.addWidget(btn_frame)

        self._set_advanced_mode(False)
        layout.addStretch()
        return group

    def _create_visualizer_panel(self) -> QGroupBox:
        """우측 파형 시각화 패널 생성"""
        group = QGroupBox("📊 파형 시각화 (Waveform Visualizer)")
        layout = QVBoxLayout(group)
        layout.setContentsMargins(6, 6, 6, 6)

        self._visualizer = ClockVisualizer()
        layout.addWidget(self._visualizer, 1)

        return group

    def _create_bottom_panel(self) -> QTabWidget:
        """하단 레지스터 맵 + I²C 로그 패널 생성"""
        tabs = QTabWidget()

        # ── 탭 1: 레지스터 맵 테이블 ──
        reg_tab = QWidget()
        reg_layout = QVBoxLayout(reg_tab)
        reg_layout.setContentsMargins(6, 6, 6, 6)

        # 레지스터 맵 개요 테이블 (8바이트 × Hex/Bin)
        overview_label = QLabel("▸ 레지스터 맵 (8-Byte Overview)")
        overview_label.setStyleSheet("color: #88c0ff; font-weight: bold; font-size: 12px;")
        reg_layout.addWidget(overview_label)

        self._reg_overview_table = QTableWidget(1, 8)
        self._reg_overview_table.setHorizontalHeaderLabels(
            [f"Byte {i}" for i in range(8)]
        )
        self._reg_overview_table.setVerticalHeaderLabels(["Hex"])
        self._reg_overview_table.verticalHeader().setDefaultSectionSize(30)
        self._reg_overview_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._reg_overview_table.setMaximumHeight(70)
        self._reg_overview_table.setAlternatingRowColors(True)
        self._reg_overview_table.cellChanged.connect(self._on_overview_cell_changed)
        reg_layout.addWidget(self._reg_overview_table)

        # 비트 필드 상세 테이블
        detail_label = QLabel("▸ 비트 필드 상세 (Bit Field Detail)")
        detail_label.setStyleSheet("color: #88c0ff; font-weight: bold; font-size: 12px;")
        detail_header = QHBoxLayout()
        detail_header.addWidget(detail_label)
        detail_header.addStretch()
        self._show_advanced_columns_cb = QCheckBox("Byte/비트 컬럼 표시")
        self._show_advanced_columns_cb.setToolTip(
            "고급 모드일 때 Byte/비트 범위 컬럼을 표시합니다."
        )
        self._show_advanced_columns_cb.setChecked(True)
        self._show_advanced_columns_cb.stateChanged.connect(
            self._on_advanced_columns_changed
        )
        detail_header.addWidget(self._show_advanced_columns_cb)
        reg_layout.addLayout(detail_header)

        self._reg_detail_table = QTableWidget(len(REGISTER_FIELDS), 7)
        self._reg_detail_table.setHorizontalHeaderLabels([
            "필드명", "설명", "Byte", "비트 범위", "값", "Hex", "설정"
        ])
        self._reg_detail_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Interactive
        )
        self._reg_detail_table.horizontalHeader().setStretchLastSection(True)
        self._reg_detail_table.setAlternatingRowColors(True)
        self._reg_detail_table.verticalHeader().setDefaultSectionSize(28)
        self._reg_detail_table.setColumnWidth(0, 120)
        self._reg_detail_table.setColumnWidth(1, 280)
        self._reg_detail_table.setColumnWidth(2, 50)
        self._reg_detail_table.setColumnWidth(3, 80)
        self._reg_detail_table.setColumnWidth(4, 60)
        self._reg_detail_table.setColumnWidth(5, 60)

        # 비트 필드 행 초기화
        for row, bf in enumerate(REGISTER_FIELDS):
            # 필드명
            name_item = QTableWidgetItem(bf.name)
            name_item.setFlags(name_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if bf.read_only:
                name_item.setForeground(QColor(100, 105, 120))
            else:
                name_item.setForeground(QColor(100, 200, 255))
            self._reg_detail_table.setItem(row, 0, name_item)

            # 설명
            desc_item = QTableWidgetItem(bf.description)
            desc_item.setFlags(desc_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._reg_detail_table.setItem(row, 1, desc_item)

            # Byte
            byte_item = QTableWidgetItem(str(bf.byte_index))
            byte_item.setFlags(byte_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            byte_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._reg_detail_table.setItem(row, 2, byte_item)

            # 비트 범위
            range_item = QTableWidgetItem(bf.bit_range_str)
            range_item.setFlags(range_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            range_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._reg_detail_table.setItem(row, 3, range_item)

            # 값 (편집 가능 or 읽기 전용)
            val_item = QTableWidgetItem("0")
            val_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if bf.read_only:
                val_item.setFlags(val_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                val_item.setForeground(QColor(100, 105, 120))
            else:
                val_item.setForeground(QColor(220, 255, 200))
            self._reg_detail_table.setItem(row, 4, val_item)

            # Hex
            hex_item = QTableWidgetItem("0x00")
            hex_item.setFlags(hex_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            hex_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._reg_detail_table.setItem(row, 5, hex_item)

            # 설정 (옵션이 있으면 표시)
            if bf.options:
                opt_text = bf.options.get(0, "—")
                opt_item = QTableWidgetItem(opt_text)
                opt_item.setFlags(opt_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                opt_item.setForeground(QColor(180, 200, 140))
            else:
                opt_item = QTableWidgetItem("—")
                opt_item.setFlags(opt_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                opt_item.setForeground(QColor(80, 85, 100))
            self._reg_detail_table.setItem(row, 6, opt_item)

        self._reg_detail_table.cellChanged.connect(self._on_detail_cell_changed)
        reg_layout.addWidget(self._reg_detail_table, 1)

        tabs.addTab(reg_tab, "📋 레지스터 맵")

        # ── 탭 2: I²C 패킷 로그 ──
        log_tab = QWidget()
        log_layout = QVBoxLayout(log_tab)
        log_layout.setContentsMargins(6, 6, 6, 6)

        log_header = QHBoxLayout()
        log_header.addWidget(QLabel("▸ I²C 패킷 로그"))

        self._clear_log_btn = QPushButton("🗑️ 로그 지우기")
        self._clear_log_btn.setFixedWidth(120)
        self._clear_log_btn.clicked.connect(lambda: self._log_text.clear())
        log_header.addStretch()
        log_header.addWidget(self._clear_log_btn)
        log_layout.addLayout(log_header)

        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setFont(QFont("Consolas", 10))
        log_layout.addWidget(self._log_text, 1)

        tabs.addTab(log_tab, "📝 I²C 로그")

        return tabs

    # ══════════════════════════════════════════
    # 시그널 연결
    # ══════════════════════════════════════════

    def _connect_signals(self) -> None:
        """핵심 객체 간 시그널-슬롯 연결"""
        # RegisterMap 변경 → 테이블/시각화 갱신
        self._reg_map.register_changed.connect(
            lambda bi, nv: self._on_register_changed(bi, nv)
        )
        self._reg_map.full_map_changed.connect(self._on_full_map_changed)

        # HardwareManager 시그널
        self._hw_mgr.device_connected.connect(lambda info: self._on_hw_connected(info))
        self._hw_mgr.device_disconnected.connect(self._on_hw_disconnected)
        self._hw_mgr.comm_error.connect(lambda msg: self._on_hw_error(msg))
        self._hw_mgr.data_sent.connect(lambda msg: self._append_log(msg))
        self._hw_mgr.data_received.connect(lambda msg: self._append_log(msg))
        self._hw_mgr.log_message.connect(lambda msg: self._append_log(msg))

    # ══════════════════════════════════════════
    # FTDI 연결 핸들러
    # ══════════════════════════════════════════

    @Slot()
    def _on_scan_devices(self) -> None:
        """FTDI 장치 스캔"""
        self._device_combo.clear()
        self._append_log("[시스템] FTDI 장치 스캔 중...")

        devices = HardwareManager.scan_devices()
        if not devices:
            self._device_combo.setPlaceholderText("장치를 찾을 수 없음")
            self._append_log("[시스템] FTDI 장치를 찾을 수 없습니다.")
            self.statusBar().showMessage("⚠️ FTDI 장치를 찾을 수 없습니다")
            self._show_scan_dialog(device_count=0, first_serial=None)
            return

        for serial, desc in devices:
            self._device_combo.addItem(f"{serial}  ({desc})", serial)

        self._append_log(f"[시스템] {len(devices)}개 장치 발견")
        self.statusBar().showMessage(f"✅ {len(devices)}개 FTDI 장치 발견")
        self._show_scan_dialog(device_count=len(devices), first_serial=devices[0][0])

    @Slot()
    def _on_connect(self) -> None:
        """FTDI 장치 연결"""
        if self._device_combo.currentIndex() < 0:
            self.statusBar().showMessage("⚠️ 연결할 장치를 선택하세요")
            return

        serial = self._device_combo.currentData()
        channel = self._channel_combo.currentText()
        addr = int(self._addr_combo.currentData())

        self._hw_mgr.set_slave_address(addr)

        success = self._hw_mgr.open_device(serial, channel)
        if success:
            self.statusBar().showMessage(f"✅ 연결됨: {serial} CH-{channel} ADDR=0x{addr:02X}")

    @Slot()
    def _on_disconnect(self) -> None:
        """FTDI 장치 연결 해제"""
        self._hw_mgr.close_device()

    @Slot(str)
    def _on_hw_connected(self, info: str) -> None:
        """연결 성공 시 UI 업데이트"""
        self._status_led.setText("🟢")
        self._conn_info_label.setText(info)
        self._conn_info_label.setStyleSheet("color: #88cc88; font-style: normal;")
        self._connect_btn.setEnabled(False)
        self._disconnect_btn.setEnabled(True)
        self._device_combo.setEnabled(False)
        self._channel_combo.setEnabled(False)
        self._addr_combo.setEnabled(False)
        self._scan_btn.setEnabled(False)
        QApplication.beep()
        self._append_log(f"[이벤트] ✅ FTDI 연결 성공: {info}")
        self._show_connection_dialog(info)

    @Slot()
    def _on_hw_disconnected(self) -> None:
        """연결 해제 시 UI 업데이트"""
        self._status_led.setText("🔴")
        self._conn_info_label.setText("연결 안됨")
        self._conn_info_label.setStyleSheet("color: #6a7088; font-style: italic;")
        self._connect_btn.setEnabled(True)
        self._disconnect_btn.setEnabled(False)
        self._device_combo.setEnabled(True)
        self._channel_combo.setEnabled(True)
        self._addr_combo.setEnabled(True)
        self._scan_btn.setEnabled(True)
        self.statusBar().showMessage("🔴 연결 해제됨")
        self._append_log("[이벤트] FTDI 연결 해제")

    def _show_connection_dialog(self, info: str) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("FTDI 연결")
        box.setIcon(QMessageBox.Icon.Information)
        serial = self._hw_mgr.serial_number or "-"
        box.setText(f"SN {serial} 연결됨")
        box.setInformativeText("FTDI 장치 연결이 완료되었습니다.")
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.setStyleSheet(
            """
            QMessageBox {
                background-color: #f7f9fc;
            }
            QMessageBox QLabel {
                color: #111111;
                font-size: 13px;
            }
            QMessageBox QPushButton {
                min-width: 92px;
                min-height: 30px;
                border-radius: 6px;
                border: 1px solid #6a8cc7;
                background-color: #e9f1ff;
                color: #111111;
                font-weight: 600;
                padding: 4px 10px;
            }
            QMessageBox QPushButton:hover {
                background-color: #dbe9ff;
            }
            """
        )
        box.exec()

    def _show_scan_dialog(self, device_count: int, first_serial: Optional[str]) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("FTDI 스캔")
        box.setIcon(
            QMessageBox.Icon.Information if device_count > 0 else QMessageBox.Icon.Warning
        )
        if device_count > 0:
            box.setText("스캔 완료")
            box.setInformativeText("")
        else:
            box.setText("디바이스 없음")
            box.setInformativeText("스캔 결과 연결 가능한 장치를 찾지 못했습니다.")
        box.setStandardButtons(QMessageBox.StandardButton.Ok)
        box.setStyleSheet(
            """
            QMessageBox {
                background-color: #f7f9fc;
            }
            QMessageBox QLabel {
                color: #111111;
                font-size: 13px;
            }
            QMessageBox QPushButton {
                min-width: 92px;
                min-height: 30px;
                border-radius: 6px;
                border: 1px solid #6a8cc7;
                background-color: #e9f1ff;
                color: #111111;
                font-weight: 600;
                padding: 4px 10px;
            }
            QMessageBox QPushButton:hover {
                background-color: #dbe9ff;
            }
            """
        )
        box.exec()

    @Slot(str)
    def _on_hw_error(self, error_msg: str) -> None:
        """하드웨어 오류 표시"""
        self._status_led.setText("🟡")
        self.statusBar().showMessage(f"⚠️ {error_msg}")
        self._append_log(f"[오류] {error_msg}")

    # ══════════════════════════════════════════
    # 제어 패널 핸들러
    # ══════════════════════════════════════════

    @Slot()
    def _on_control_changed(self) -> None:
        """좌측 제어 패널 값 변경 시 RegisterMap 업데이트"""
        for i, cb in enumerate(self._oe_checks):
            self._reg_map.set_field(f"OE_Q{i}", int(cb.isChecked()), emit=False)

        # Amplitude
        self._reg_map.set_field("AMPLITUDE", self._amplitude_combo.currentIndex(), emit=False)

        # Spread Spectrum
        self._apply_ss_combo_to_regmap(self._ss_combo.currentIndex())

        # Slew Rate
        self._reg_map.slew_rate_coarse = self._slew_coarse_combo.currentIndex()
        self._reg_map.slew_rate_fine = self._slew_fine_combo.currentIndex()

        # UI 인디케이터 업데이트
        amp_v = self._reg_map.amplitude_voltage
        self._amp_indicator.setText(f"● {amp_v:.1f}V")

        combined = self._reg_map.slew_rate_combined
        self._slew_indicator.setText(f"▶ Combined: Lv.{combined}/15")
        self._update_ss_readback_badge()

        # 시그널 수동 발행
        self._reg_map.full_map_changed.emit()

        # 라이브 모드일 때 자동 전송
        if self._live_mode and self._hw_mgr.is_connected:
            self._hw_mgr.write_register(self._reg_map.get_all_bytes())

    @Slot(int)
    def _on_advanced_mode_changed(self, state: int) -> None:
        self._set_advanced_mode(state == Qt.CheckState.Checked.value)
        self._save_ui_settings()

    @Slot(int)
    def _on_advanced_columns_changed(self, _state: int) -> None:
        self._update_detail_advanced_columns()
        self._save_ui_settings()

    def _set_advanced_mode(self, enabled: bool) -> None:
        self._advanced_mode = enabled
        for label in self._advanced_hint_labels:
            label.setVisible(enabled)
        self._update_detail_advanced_columns()
        self._apply_mode_layout()
        self._update_mode_status_label()

    def _update_detail_advanced_columns(self) -> None:
        show_columns = False
        if hasattr(self, "_show_advanced_columns_cb"):
            show_columns = self._show_advanced_columns_cb.isChecked()
        if hasattr(self, "_reg_detail_table"):
            self._reg_detail_table.setColumnHidden(2, not show_columns)  # Byte
            self._reg_detail_table.setColumnHidden(3, not show_columns)  # 비트 범위

    def _update_ss_readback_badge(self) -> None:
        # "자동" 모드일 때만 하드웨어 readback 상태 표시
        is_auto = self._ss_combo.currentIndex() == 0
        self._ss_readback_badge.setVisible(is_auto)
        if not is_auto:
            return
        readback = self._reg_map.get_field("SS_READBACK")
        text_map = {
            0: "SS Off",
            1: "-0.25%",
            3: "-0.5%",
        }
        state_text = text_map.get(readback, f"예약({readback})")
        self._ss_readback_badge.setText(f"현재: {state_text}")

        style_map = {
            0: "color: #d5dbe6; background-color: #3e4655;",
            1: "color: #fff3bf; background-color: #6b5b2d;",
            3: "color: #ffd6d6; background-color: #7a2f3a;",
        }
        base = "font-weight: bold; padding: 2px 8px; border-radius: 8px;"
        self._ss_readback_badge.setStyleSheet(
            base + style_map.get(readback, "color: #c9d7ff; background-color: #374b6b;")
        )

    def _update_mode_status_label(self) -> None:
        if not hasattr(self, "_mode_status_label"):
            return
        mode_text = "고급 모드" if self._advanced_mode else "기본 모드"
        live_text = "LIVE ON" if self._live_mode else "LIVE OFF"
        self._mode_status_label.setText(f"{mode_text} | {live_text}")

    def _apply_mode_layout(self) -> None:
        """모드별로 splitter 크기를 조정해 UI 가독성을 확보"""
        if not hasattr(self, "_h_splitter") or not hasattr(self, "_v_splitter"):
            return

        if self._advanced_mode:
            # 고급 모드: 제어센터/상단 영역을 더 크게
            self._h_splitter.setSizes([540, 860])  # 4:6
            self._v_splitter.setSizes([540, 440])
        else:
            # 기본 모드: 기존 균형값
            self._h_splitter.setSizes([540, 860])  # 4:6
            self._v_splitter.setSizes([440, 620])

    def _load_ui_settings(self) -> None:
        advanced_mode = self._settings.value("ui/advanced_mode", False, type=bool)
        show_adv_cols = self._settings.value("ui/show_advanced_columns", True, type=bool)
        self._advanced_mode_cb.blockSignals(True)
        self._advanced_mode_cb.setChecked(advanced_mode)
        self._advanced_mode_cb.blockSignals(False)
        if hasattr(self, "_show_advanced_columns_cb"):
            self._show_advanced_columns_cb.blockSignals(True)
            self._show_advanced_columns_cb.setChecked(show_adv_cols)
            self._show_advanced_columns_cb.blockSignals(False)
        self._set_advanced_mode(advanced_mode)
        self._update_ss_readback_badge()

    def _save_ui_settings(self) -> None:
        self._settings.setValue("ui/advanced_mode", self._advanced_mode)
        if hasattr(self, "_show_advanced_columns_cb"):
            self._settings.setValue(
                "ui/show_advanced_columns",
                self._show_advanced_columns_cb.isChecked(),
            )

    def _apply_ss_combo_to_regmap(self, index: int) -> None:
        """SS 콤보 선택값을 데이터시트 비트(B1[5], B1[4:3])로 반영"""
        if index == 0:
            # Pin/Strap readback 사용
            self._reg_map.set_field("SS_SW_CTRL", 0, emit=False)
            return

        self._reg_map.set_field("SS_SW_CTRL", 1, emit=False)
        mode_map = {
            1: 0,  # SW: Off
            2: 1,  # SW: -0.25%
            3: 3,  # SW: -0.5%
        }
        self._reg_map.set_field("SS_MODE", mode_map.get(index, 0), emit=False)

    def _get_ss_combo_index_from_regmap(self) -> int:
        """데이터시트 비트(B1[5], B1[4:3])를 SS 콤보 인덱스로 변환"""
        if self._reg_map.get_field("SS_SW_CTRL") == 0:
            return 0

        mode = self._reg_map.get_field("SS_MODE")
        mode_to_index = {
            0: 1,  # SW: Off
            1: 2,  # SW: -0.25%
            3: 3,  # SW: -0.5%
        }
        return mode_to_index.get(mode, 0)

    @Slot(int)
    def _on_live_mode_changed(self, state: int) -> None:
        """라이브 모드 토글"""
        self._live_mode = state == Qt.CheckState.Checked.value
        mode_str = "ON" if self._live_mode else "OFF"
        self._append_log(f"[시스템] 라이브 모드: {mode_str}")
        self.statusBar().showMessage(f"라이브 모드: {mode_str}")
        self._update_mode_status_label()

    @Slot()
    def _on_write_registers(self) -> None:
        """수동 레지스터 쓰기"""
        if not self._hw_mgr.is_connected:
            self.statusBar().showMessage("⚠️ FTDI가 연결되어 있지 않습니다")
            return
        data = self._reg_map.get_all_bytes()
        self._hw_mgr.write_register(data)

    @Slot()
    def _on_read_registers(self) -> None:
        """수동 레지스터 읽기"""
        if not self._hw_mgr.is_connected:
            self.statusBar().showMessage("⚠️ FTDI가 연결되어 있지 않습니다")
            return
        data = self._hw_mgr.read_register()
        if data:
            self._reg_map.set_all_bytes(data)
            self._sync_controls_from_regmap()

    # ══════════════════════════════════════════
    # 레지스터 테이블 핸들러
    # ══════════════════════════════════════════

    @Slot(int, int)
    def _on_register_changed(self, byte_index: int, new_value: int) -> None:
        """레지스터 값 변경 시 테이블 + 시각화 갱신"""
        self._refresh_register_table()
        self._update_visualizer()

    @Slot()
    def _on_full_map_changed(self) -> None:
        """전체 레지스터 맵 변경 시"""
        self._refresh_register_table()
        self._update_visualizer()

    def _refresh_register_table(self) -> None:
        """레지스터 테이블 UI 갱신"""
        # Overview 테이블 업데이트 (시그널 일시 차단)
        self._reg_overview_table.blockSignals(True)
        for col in range(TOTAL_BYTES):
            hex_val = self._reg_map.get_hex_string(col)
            item = self._reg_overview_table.item(0, col)
            if item is None:
                item = QTableWidgetItem(hex_val)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
                self._reg_overview_table.setItem(0, col, item)
            else:
                item.setText(hex_val)
        self._reg_overview_table.blockSignals(False)

        # Detail 테이블 업데이트
        self._reg_detail_table.blockSignals(True)
        for row, bf in enumerate(REGISTER_FIELDS):
            value = self._reg_map.get_field(bf.name)
            byte_val = self._reg_map.get_byte(bf.byte_index)

            # 값
            val_item = self._reg_detail_table.item(row, 4)
            if val_item:
                val_item.setText(str(value))

            # Hex (바이트 전체)
            hex_item = self._reg_detail_table.item(row, 5)
            if hex_item:
                hex_item.setText(f"0x{byte_val:02X}")

            # 설정 옵션 텍스트
            opt_item = self._reg_detail_table.item(row, 6)
            if opt_item and bf.options:
                opt_item.setText(bf.options.get(value, f"Unknown({value})"))
        self._reg_detail_table.blockSignals(False)

    @Slot(int, int)
    def _on_overview_cell_changed(self, row: int, col: int) -> None:
        """Overview 테이블에서 직접 Hex 값 수정 시"""
        item = self._reg_overview_table.item(row, col)
        if item is None:
            return
        text = item.text().strip()
        try:
            if text.startswith("0x") or text.startswith("0X"):
                value = int(text, 16)
            else:
                value = int(text, 16)
            if 0 <= value <= 0xFF:
                self._reg_map.set_byte(col, value)
                self._sync_controls_from_regmap()
        except ValueError:
            # 잘못된 입력 → 복원
            self._refresh_register_table()

    @Slot(int, int)
    def _on_detail_cell_changed(self, row: int, col: int) -> None:
        """Detail 테이블에서 필드 값 직접 수정 시"""
        if col != 4:  # 값 칼럼만 편집 가능
            return
        bf = REGISTER_FIELDS[row]
        if bf.read_only:
            return

        item = self._reg_detail_table.item(row, col)
        if item is None:
            return

        try:
            value = int(item.text().strip())
            max_val = (1 << bf.width) - 1
            if 0 <= value <= max_val:
                self._reg_map.set_field(bf.name, value)
                self._sync_controls_from_regmap()
            else:
                self._refresh_register_table()
        except ValueError:
            self._refresh_register_table()

    # ══════════════════════════════════════════
    # 동기화 유틸리티
    # ══════════════════════════════════════════

    def _sync_controls_from_regmap(self) -> None:
        """RegisterMap 데이터를 기반으로 좌측 컨트롤 패널 동기화"""
        # 시그널 차단하여 무한 루프 방지
        for i, cb in enumerate(self._oe_checks):
            cb.blockSignals(True)
            cb.setChecked(self._reg_map.get_field(f"OE_Q{i}") == 1)
            cb.blockSignals(False)

        self._amplitude_combo.blockSignals(True)
        self._amplitude_combo.setCurrentIndex(self._reg_map.amplitude)
        self._amplitude_combo.blockSignals(False)

        self._ss_combo.blockSignals(True)
        self._ss_combo.setCurrentIndex(self._get_ss_combo_index_from_regmap())
        self._ss_combo.blockSignals(False)

        self._slew_coarse_combo.blockSignals(True)
        self._slew_coarse_combo.setCurrentIndex(self._reg_map.slew_rate_coarse)
        self._slew_coarse_combo.blockSignals(False)

        self._slew_fine_combo.blockSignals(True)
        self._slew_fine_combo.setCurrentIndex(self._reg_map.slew_rate_fine)
        self._slew_fine_combo.blockSignals(False)

        # 인디케이터
        amp_v = self._reg_map.amplitude_voltage
        self._amp_indicator.setText(f"● {amp_v:.1f}V")
        combined = self._reg_map.slew_rate_combined
        self._slew_indicator.setText(f"▶ Combined: Lv.{combined}/15")
        self._update_ss_readback_badge()

        self._update_visualizer()

    def _update_visualizer(self) -> None:
        """파형 시각화기 업데이트"""
        oe_states = [
            self._reg_map.oe_q0,
            self._reg_map.oe_q1,
        ]
        q_slew_bits = [
            self._reg_map.get_field("SLEW_Q0"),
            self._reg_map.get_field("SLEW_Q1"),
        ]
        self._visualizer.update_parameters(
            amplitude_v=self._reg_map.amplitude_voltage,
            slew_rate_level=self._reg_map.slew_rate_combined,
            oe_states=oe_states,
            q_slew_bits=q_slew_bits,
        )

    # ══════════════════════════════════════════
    # 로그
    # ══════════════════════════════════════════

    @Slot(str)
    def _append_log(self, message: str) -> None:
        """로그 항목 추가"""
        # 색상 코딩
        if "[오류]" in message or "오류" in message:
            color = "#ff6666"
        elif "TX ->" in message or "TX →" in message:
            color = "#66ccff"
        elif "RX <-" in message or "RX ←" in message:
            color = "#66ff99"
        elif "[경고]" in message:
            color = "#ffcc44"
        elif "[시스템]" in message:
            color = "#aabbdd"
        else:
            color = "#8899aa"

        html = f'<span style="color:{color};">{message}</span>'
        self._log_text.append(html)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._save_ui_settings()
        super().closeEvent(event)
