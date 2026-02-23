"""
PI6CG18201 클럭 제너레이터 엔지니어링 제어 툴

실행 진입점 - PySide6 애플리케이션 부트스트랩
"""

from __future__ import annotations

import sys
import os

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFont
from PySide6.QtCore import Qt

from main_window import MainWindow, DARK_STYLESHEET


def main() -> None:
    """애플리케이션 메인 함수"""
    # High DPI 지원
    os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "1"

    app = QApplication(sys.argv)

    # 다크 테마 적용
    app.setStyleSheet(DARK_STYLESHEET)

    # 기본 폰트 설정
    default_font = QFont("Segoe UI", 10)
    default_font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    app.setFont(default_font)

    # 메인 윈도우 생성 및 표시
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
