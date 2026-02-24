"""
PI6CG18201 클럭 제너레이터 - 하드웨어 매니저 모듈

FT4232H를 ftd2xx + MPSSE 방식으로 제어하여 I2C/SMBus 통신을 수행합니다.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime
from typing import List, Optional, Tuple

from PySide6.QtCore import QObject, Signal

logger = logging.getLogger(__name__)


class HardwareManager(QObject):
    device_connected = Signal(str)
    device_disconnected = Signal()
    comm_error = Signal(str)
    data_sent = Signal(str)
    data_received = Signal(str)
    log_message = Signal(str)

    VALID_SLAVE_ADDRESSES = (0x68, 0x6A)
    DEFAULT_SLAVE_ADDRESS = 0x68

    # ── FTDI ADBUS GPIO 핀맵 (FT4232H Channel A/B Low Byte) ──
    # MPSSE 모드에서 AD0~AD7은 Low Byte GPIO로 매핑됨
    _PIN0_SK  = 1 << 0   # AD0 — SCL (MPSSE clock output)
    _PIN1_DO  = 1 << 1   # AD1 — SDA (MPSSE data out, I2C 양방향 데이터)
    _PIN2_DI  = 1 << 2   # AD2 — SDA input (MPSSE data in, 3-wire 구성 시 사용)
    _PIN3_CS  = 1 << 3   # AD3 — Chip Select (미사용)
    _PIN4_GP0 = 1 << 4   # AD4 — GPIOL0 (미사용)
    _PIN5_GP1 = 1 << 5   # AD5 — GPIOL1 (미사용)
    _PIN6_GP2 = 1 << 6   # AD6 — GPIOL2 (미사용)
    _PIN7_GP3 = 1 << 7   # AD7 — GPIOL3 (미사용)

    # I2C 신호 별칭
    _PIN_SCL = _PIN0_SK   # I2C Clock
    _PIN_SDA = _PIN1_DO   # I2C Data (bidirectional)
    _PIN_SDA_IN = _PIN2_DI  # I2C Data In (3-wire 읽기 전용)

    _PURGE_RXTX = 3

    # ── MPSSE Opcodes ──
    #
    # SET_BITS_LOW (0x80): Low Byte GPIO 출력값/방향 설정
    #   형식: [0x80, Value, Direction]
    #   - Value:     핀별 출력 레벨 (1=High, 0=Low)
    #   - Direction: 핀별 입출력 방향 (1=Output, 0=Input)
    #   I2C에서는 START/STOP 조건 생성 및 SDA 방향 전환에 사용
    #
    # READ_BITS_LOW (0x81): Low Byte GPIO 현재 핀 상태 읽기
    #   형식: [0x81]  →  응답 1바이트 (각 비트 = 핀 레벨)
    #   I2C에서는 버스 상태 확인, 디버깅 용도로 사용 가능
    #
    _MPSSE_SET_BITS_LOW  = 0x80  # GPIO Low Byte 출력 설정
    _MPSSE_READ_BITS_LOW = 0x81  # GPIO Low Byte 입력 읽기
    _MPSSE_SEND_IMMEDIATE = 0x87  # 즉시 USB 응답 전송

    # 시프트 엔진: 데이터 클럭 전송/수신 (하드웨어 자동 클럭 생성)
    _MPSSE_DATA_OUT_BYTES_NEG = 0x11  # Byte 출력, falling edge, MSB first
    _MPSSE_DATA_OUT_BITS_POS  = 0x12  # Bit 출력, rising edge, MSB first
    _MPSSE_DATA_IN_BYTES_POS  = 0x20  # Byte 입력, rising edge, MSB first
    _MPSSE_DATA_IN_BITS_POS   = 0x22  # Bit 입력, rising edge, MSB first

    # ── I2C GPIO 방향 마스크 ──
    # SDA output: SCL=output, SDA=output (direction bits set)
    _I2C_DIR_SDA_OUT = _PIN_SCL | _PIN_SDA  # 0x03
    # SDA input: SCL=output only (SDA tri-state for slave response)
    _I2C_DIR_SDA_IN = _PIN_SCL               # 0x01

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._ft = None
        self._is_connected: bool = False
        self._serial_number: str = ""
        self._channel: str = "A"
        self._slave_address: int = self.DEFAULT_SLAVE_ADDRESS

    @property
    def is_connected(self) -> bool:
        return self._is_connected

    @property
    def serial_number(self) -> str:
        return self._serial_number

    @property
    def slave_address(self) -> int:
        return self._slave_address

    def set_slave_address(self, address: int) -> None:
        if address not in self.VALID_SLAVE_ADDRESSES:
            raise ValueError(
                f"지원하지 않는 PI6CG18201 주소: 0x{address:02X} "
                f"(지원: {', '.join(f'0x{a:02X}' for a in self.VALID_SLAVE_ADDRESSES)})"
            )
        self._slave_address = address
        self._log(f"슬레이브 주소 설정: 0x{self._slave_address:02X}")

    @staticmethod
    def _normalize_serial(serial_raw: str) -> str:
        serial = serial_raw.strip()
        if len(serial) >= 2 and serial[-1] in ("A", "B", "C", "D"):
            return serial[:-1]
        return serial

    @staticmethod
    def scan_devices() -> List[Tuple[str, str]]:
        devices: List[Tuple[str, str]] = []
        try:
            import ftd2xx

            count = ftd2xx.createDeviceInfoList()
            seen = set()
            for i in range(count):
                info = ftd2xx.getDeviceInfoDetail(i)
                serial_raw = info.get("serial", b"")
                desc_raw = info.get("description", b"")
                serial = (
                    serial_raw.decode(errors="ignore")
                    if isinstance(serial_raw, (bytes, bytearray))
                    else str(serial_raw)
                )
                desc = (
                    desc_raw.decode(errors="ignore")
                    if isinstance(desc_raw, (bytes, bytearray))
                    else str(desc_raw)
                )
                base_serial = HardwareManager._normalize_serial(serial)
                if base_serial and base_serial not in seen:
                    seen.add(base_serial)
                    devices.append((base_serial, desc))
        except ImportError:
            logger.warning("ftd2xx 라이브러리가 설치되어 있지 않습니다.")
        except Exception as e:
            logger.error(f"장치 스캔 오류: {e}")
        return devices

    def _find_device_index(self, serial_number: str, channel: str) -> Optional[int]:
        import ftd2xx

        target_base = self._normalize_serial(serial_number)
        target_ch = channel.upper()
        count = ftd2xx.createDeviceInfoList()
        fallback_index: Optional[int] = None

        for i in range(count):
            info = ftd2xx.getDeviceInfoDetail(i)
            serial_raw = info.get("serial", b"")
            desc_raw = info.get("description", b"")
            serial = (
                serial_raw.decode(errors="ignore")
                if isinstance(serial_raw, (bytes, bytearray))
                else str(serial_raw)
            )
            desc = (
                desc_raw.decode(errors="ignore")
                if isinstance(desc_raw, (bytes, bytearray))
                else str(desc_raw)
            )
            base_serial = self._normalize_serial(serial)
            if base_serial != target_base:
                continue

            serial_ch = serial[-1].upper() if serial else ""
            desc_upper = desc.upper()
            if serial_ch == target_ch or desc_upper.endswith(f" {target_ch}"):
                return i

            if fallback_index is None:
                fallback_index = i
        return fallback_index

    def _mpsse_write(self, data: bytes) -> None:
        if self._ft is None:
            raise RuntimeError("FTDI handle이 없습니다.")
        self._ft.write(data)

    def _mpsse_read(self, length: int) -> bytes:
        if self._ft is None:
            raise RuntimeError("FTDI handle이 없습니다.")
        return bytes(self._ft.read(length))

    # ── GPIO 제어 ──

    def _set_lines(self, scl_high: bool, sda_high: bool) -> None:
        """GPIO를 이용해 SCL/SDA 라인 설정 (START/STOP 조건 등에 사용)"""
        if self._ft is None:
            raise RuntimeError("장치가 연결되어 있지 않습니다.")
        value = 0
        if scl_high:
            value |= self._PIN_SCL
        if sda_high:
            value |= self._PIN_SDA
        cmd = bytes([self._MPSSE_SET_BITS_LOW, value & 0xFF, self._I2C_DIR_SDA_OUT])
        self._mpsse_write(cmd)

    def _configure_mpsse(self) -> None:
        if self._ft is None:
            raise RuntimeError("FTDI handle이 없습니다.")

        self._ft.resetDevice()
        self._ft.purge(self._PURGE_RXTX)
        self._ft.setUSBParameters(65536, 65536)
        self._ft.setLatencyTimer(2)
        self._ft.setTimeouts(3000, 3000)

        self._ft.setBitMode(0x00, 0x00)
        time.sleep(0.05)
        self._ft.setBitMode(0x00, 0x02)  # MPSSE
        time.sleep(0.05)
        self._ft.purge(self._PURGE_RXTX)

        # sync
        self._mpsse_write(b"\xAA")
        time.sleep(0.02)
        rxn = self._ft.getQueueStatus()
        if rxn > 0:
            resp = self._mpsse_read(rxn)
            if b"\xFA\xAA" not in resp:
                self._log(f"[경고] MPSSE sync 응답 비정상: {resp.hex(' ')}")
        else:
            self._log("[경고] MPSSE sync 응답 없음 (계속 진행)")

        # 60MHz mode, adaptive off, 3-phase on, loopback off
        self._mpsse_write(bytes([0x8A, 0x97, 0x8C, 0x85]))

        # ~100kHz
        div = 299
        self._mpsse_write(bytes([0x86, div & 0xFF, (div >> 8) & 0xFF]))

        self._set_lines(scl_high=True, sda_high=True)

    def open_device(self, serial_number: str, channel: str = "A") -> bool:
        if self._is_connected:
            self.close_device()

        self._serial_number = serial_number
        self._channel = channel.upper()

        try:
            import ftd2xx

            index = self._find_device_index(serial_number, self._channel)
            if index is None:
                raise RuntimeError(
                    f"대상 장치를 찾을 수 없습니다. SN={serial_number}, CH={self._channel}"
                )

            self._log(
                f"연결 시도: SN={serial_number}, CH={self._channel}, "
                f"ADDR=0x{self._slave_address:02X}, IDX={index}"
            )
            self._ft = ftd2xx.open(index)
            self._configure_mpsse()
            self._is_connected = True

            info = (
                f"연결됨: SN={serial_number}, CH={self._channel}, "
                f"ADDR=0x{self._slave_address:02X}"
            )
            self._log(info)
            self.device_connected.emit(info)
            return True
        except ImportError:
            err = "ftd2xx 라이브러리가 설치되어 있지 않습니다."
            self._log(f"[오류] {err}")
            self.comm_error.emit(err)
            return False
        except Exception as e:
            err = f"연결 실패: {e}"
            self._log(f"[오류] {err}")
            self.comm_error.emit(err)
            try:
                if self._ft is not None:
                    self._ft.close()
            except Exception:
                pass
            self._ft = None
            self._is_connected = False
            return False

    def close_device(self) -> None:
        try:
            if self._ft is not None:
                try:
                    self._set_lines(scl_high=True, sda_high=True)
                except Exception:
                    pass
                self._ft.setBitMode(0x00, 0x00)
                self._ft.close()
        except Exception as e:
            logger.warning(f"연결 해제 중 오류: {e}")
        finally:
            self._ft = None
            self._is_connected = False
            self._serial_number = ""
            self._log("연결 해제됨")
            self.device_disconnected.emit()

    def _i2c_start(self) -> None:
        """I2C START 조건: SDA High→Low while SCL High"""
        buf = bytearray()
        # SDA, SCL 모두 High
        buf.extend([self._MPSSE_SET_BITS_LOW, self._PIN_SCL | self._PIN_SDA, self._I2C_DIR_SDA_OUT])
        # SDA Low while SCL High (START)
        buf.extend([self._MPSSE_SET_BITS_LOW, self._PIN_SCL, self._I2C_DIR_SDA_OUT])
        # SCL Low (준비)
        buf.extend([self._MPSSE_SET_BITS_LOW, 0x00, self._I2C_DIR_SDA_OUT])
        self._mpsse_write(bytes(buf))

    def _i2c_stop(self) -> None:
        """I2C STOP 조건: SDA Low→High while SCL High"""
        buf = bytearray()
        # SDA Low, SCL Low
        for _ in range(4):
            buf.extend([self._MPSSE_SET_BITS_LOW, 0x00, self._I2C_DIR_SDA_OUT])
        # SCL High, SDA Low
        for _ in range(4):
            buf.extend([self._MPSSE_SET_BITS_LOW, self._PIN_SCL, self._I2C_DIR_SDA_OUT])
        # SCL High, SDA High (STOP + idle)
        for _ in range(4):
            buf.extend([self._MPSSE_SET_BITS_LOW, self._PIN_SCL | self._PIN_SDA, self._I2C_DIR_SDA_OUT])
        self._mpsse_write(bytes(buf))

    def _i2c_write_byte(self, value: int) -> bool:
        """1바이트 쓰기 + ACK 읽기 (MPSSE 시프트 엔진)

        CLOCK_DATA_OUT_BYTES_NEG (0x11) 명령으로 8비트를 하드웨어 클럭과 함께 전송.
        이후 SDA를 입력으로 전환하고 CLOCK_DATA_IN_BITS_POS (0x22)로 ACK 1비트를 읽음.
        """
        buf = bytearray()
        # SDA를 output 방향으로 설정
        buf.extend([self._MPSSE_SET_BITS_LOW, 0x00, self._I2C_DIR_SDA_OUT])
        # 8비트 데이터 출력 (falling edge, MSB first, length=0 → 1바이트)
        buf.extend([self._MPSSE_DATA_OUT_BYTES_NEG, 0x00, 0x00, value & 0xFF])
        # SDA를 input으로 전환하여 슬레이브 ACK 읽기 준비
        buf.extend([self._MPSSE_SET_BITS_LOW, 0x00, self._I2C_DIR_SDA_IN])
        # ACK 1비트 읽기 (rising edge, bit count=0 → 1비트)
        buf.extend([self._MPSSE_DATA_IN_BITS_POS, 0x00])
        # 즉시 응답 요청
        buf.append(self._MPSSE_SEND_IMMEDIATE)
        self._mpsse_write(bytes(buf))
        # 응답 읽기: 1바이트 (ACK 비트가 bit0에 위치)
        resp = self._mpsse_read(1)
        ack_bit = resp[0] & 0x01
        return ack_bit == 0  # ACK = SDA Low = 0

    def _i2c_read_byte(self, ack: bool) -> int:
        """1바이트 읽기 + ACK/NACK 쓰기 (MPSSE 시프트 엔진)

        SDA를 input으로 전환 → CLOCK_DATA_IN_BYTES_POS (0x20)로 8비트 읽기 →
        SDA를 output으로 전환 → CLOCK_DATA_OUT_BITS_POS (0x12)로 ACK/NACK 1비트 쓰기.
        """
        buf = bytearray()
        # SDA를 input으로 전환
        buf.extend([self._MPSSE_SET_BITS_LOW, 0x00, self._I2C_DIR_SDA_IN])
        # 8비트 데이터 읽기 (rising edge, MSB first, length=0 → 1바이트)
        buf.extend([self._MPSSE_DATA_IN_BYTES_POS, 0x00, 0x00])
        # SDA를 output으로 전환하여 ACK/NACK 전송
        ack_byte = 0x00 if ack else 0xFF  # ACK=SDA Low, NACK=SDA High
        buf.extend([self._MPSSE_SET_BITS_LOW, self._PIN_SDA if not ack else 0x00, self._I2C_DIR_SDA_OUT])
        # ACK/NACK 1비트 출력 (rising edge, bit count=0 → 1비트)
        buf.extend([self._MPSSE_DATA_OUT_BITS_POS, 0x00, ack_byte])
        # 즉시 응답 요청
        buf.append(self._MPSSE_SEND_IMMEDIATE)
        self._mpsse_write(bytes(buf))
        # 응답 읽기: 1바이트 (읽은 데이터)
        resp = self._mpsse_read(1)
        return resp[0]

    def _i2c_write_transaction(self, payload: bytes) -> None:
        addr_w = (self._slave_address << 1) | 0
        self._i2c_start()
        if not self._i2c_write_byte(addr_w):
            self._i2c_stop()
            raise RuntimeError(f"주소 NACK: 0x{self._slave_address:02X}")
        for b in payload:
            if not self._i2c_write_byte(b):
                self._i2c_stop()
                raise RuntimeError(f"데이터 NACK: 0x{b:02X}")
        self._i2c_stop()

    def _i2c_read_transaction(self, write_prefix: bytes, read_len: int) -> bytes:
        if read_len <= 0:
            return b""

        addr_w = (self._slave_address << 1) | 0
        addr_r = (self._slave_address << 1) | 1

        self._i2c_start()
        if not self._i2c_write_byte(addr_w):
            self._i2c_stop()
            raise RuntimeError(f"주소 NACK(Write): 0x{self._slave_address:02X}")
        for b in write_prefix:
            if not self._i2c_write_byte(b):
                self._i2c_stop()
                raise RuntimeError(f"프리픽스 NACK: 0x{b:02X}")

        self._i2c_start()
        if not self._i2c_write_byte(addr_r):
            self._i2c_stop()
            raise RuntimeError(f"주소 NACK(Read): 0x{self._slave_address:02X}")

        out = bytearray()
        for i in range(read_len):
            out.append(self._i2c_read_byte(ack=(i < read_len - 1)))
        self._i2c_stop()
        return bytes(out)

    def write_bytes(self, data: bytes) -> bool:
        if not self._is_connected or self._ft is None:
            self.comm_error.emit("장치가 연결되어 있지 않습니다.")
            return False
        try:
            self._i2c_write_transaction(bytes(data))
            hex_str = " ".join(f"{b:02X}" for b in data)
            timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            self.data_sent.emit(f"[{timestamp}] TX -> [0x{self._slave_address:02X}] {hex_str}")
            return True
        except Exception as e:
            err = f"I2C 쓰기 오류: {e}"
            self._log(f"[오류] {err}")
            self.comm_error.emit(err)
            self._handle_comm_error()
            return False

    def read_bytes(self, length: int = 8) -> Optional[bytes]:
        if not self._is_connected or self._ft is None:
            self.comm_error.emit("장치가 연결되어 있지 않습니다.")
            return None
        try:
            data = self._i2c_read_transaction(b"", length)
            hex_str = " ".join(f"{b:02X}" for b in data)
            timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            self.data_received.emit(f"[{timestamp}] RX <- [0x{self._slave_address:02X}] {hex_str}")
            return bytes(data)
        except Exception as e:
            err = f"I2C 읽기 오류: {e}"
            self._log(f"[오류] {err}")
            self.comm_error.emit(err)
            self._handle_comm_error()
            return None

    def write_register(self, register_data: bytes, start_byte: int = 0x00) -> bool:
        if not (0 <= start_byte <= 0xFF):
            raise ValueError(f"start_byte 범위 초과: {start_byte}")
        if len(register_data) == 0 or len(register_data) > 0x20:
            raise ValueError(f"SMBus block write 길이 오류: {len(register_data)}")
        payload = bytes([start_byte, len(register_data)]) + bytes(register_data)
        return self.write_bytes(payload)

    def read_register(self, start_byte: int = 0x00, length: int = 8) -> Optional[bytes]:
        if not self._is_connected or self._ft is None:
            self.comm_error.emit("장치가 연결되어 있지 않습니다.")
            return None
        if not (0 <= start_byte <= 0xFF):
            raise ValueError(f"start_byte 범위 초과: {start_byte}")
        if not (1 <= length <= 0x20):
            raise ValueError(f"SMBus block read 길이 오류: {length}")

        try:
            raw = self._i2c_read_transaction(bytes([start_byte]), length + 1)
            if len(raw) < 1:
                raise RuntimeError("SMBus block read 응답이 비어 있습니다.")

            count = raw[0]
            data = raw[1:]
            if count != len(data):
                self._log(
                    f"[경고] SMBus count({count}) != 수신 데이터 길이({len(data)}), "
                    "수신 데이터 길이를 우선 사용합니다."
                )

            hex_raw = " ".join(f"{b:02X}" for b in raw)
            hex_data = " ".join(f"{b:02X}" for b in data)
            timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            self.data_received.emit(
                f"[{timestamp}] RX <- [0x{self._slave_address:02X}] RAW {hex_raw}"
            )
            self.data_received.emit(
                f"[{timestamp}] RX <- [0x{self._slave_address:02X}] DATA {hex_data}"
            )
            return data[:length]
        except Exception as e:
            err = f"SMBus block read 오류: {e}"
            self._log(f"[오류] {err}")
            self.comm_error.emit(err)
            self._handle_comm_error()
            return None

    def _handle_comm_error(self) -> None:
        # Write/Read 오류 시 자동 close/open을 수행하면 UI에 연결/해제 이벤트가 연쇄 발생함.
        # 사용자가 연결 상태를 명확히 인지할 수 있도록 자동 재연결은 비활성화한다.
        self._log("[경고] 통신 오류 감지. 자동 재연결은 수행하지 않습니다.")

    def _log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        full_msg = f"[{timestamp}] {message}"
        logger.info(full_msg)
        self.log_message.emit(full_msg)
