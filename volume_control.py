"""
utils/volume_control.py
"""

import platform
import time

_WINDOWS = platform.system() == "Windows"
_PYCAW_OK = False

if _WINDOWS:
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        _PYCAW_OK = True
    except Exception:
        _PYCAW_OK = False


class SystemVolumeController:

    def __init__(self, normal_pct=100, conversation_pct=30, hold_seconds=3.0):
        self.normal_pct       = max(0, min(100, normal_pct))
        self.conversation_pct = max(0, min(100, conversation_pct))
        self.hold_seconds     = hold_seconds

        self._endpoint         = None
        self._saved_pct        = None
        self._current_pct: int = -1
        self._last_speech_time = 0.0
        self._lowered          = False

        if _PYCAW_OK:
            try:
                devices   = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
                self._endpoint = cast(interface, POINTER(IAudioEndpointVolume))
                self._saved_pct = self._read_pct()
                print(f"[VolumeControl] Ready. Current: {self._saved_pct}%  |  Conversation level: {self.conversation_pct}%")
            except Exception as exc:
                print(f"[VolumeControl] Could not access audio endpoint: {exc}")
        else:
            if _WINDOWS:
                print("[VolumeControl] pycaw not installed - volume control disabled.")
            else:
                print("[VolumeControl] Non-Windows OS - volume control disabled.")

    def update(self, audio_context: str) -> None:
        now = time.time()
        if audio_context == "CONVERSATION":
            self._last_speech_time = now
            if not self._lowered:
                self._set_pct(self.conversation_pct)
                self._lowered = True
        else:
            if self._lowered:
                if (now - self._last_speech_time) >= self.hold_seconds:
                    self._set_pct(self.normal_pct)
                    self._lowered = False

    def set_normal(self):
        self._set_pct(self.normal_pct)
        self._lowered = False

    def set_conversation(self):
        self._set_pct(self.conversation_pct)
        self._lowered = True
        self._last_speech_time = time.time()

    def restore_and_close(self):
        if self._saved_pct is not None:
            self._set_pct(self._saved_pct)
            print(f"[VolumeControl] Volume restored to {self._saved_pct}%.")

    @property
    def is_lowered(self) -> bool:
        return self._lowered

    @property
    def current_pct(self) -> int:
        return self._current_pct

    def _read_pct(self) -> int:
        if self._endpoint is None:
            return self.normal_pct
        try:
            return int(round(self._endpoint.GetMasterVolumeLevelScalar() * 100))
        except Exception:
            return self.normal_pct

    def _set_pct(self, pct: int) -> None:
        pct = max(0, min(100, pct))
        if pct == self._current_pct:
            return
        if self._endpoint is not None:
            try:
                self._endpoint.SetMasterVolumeLevelScalar(pct / 100.0, None)
                self._current_pct = pct
                print(f"[VolumeControl] Volume -> {pct}%")
            except Exception as exc:
                print(f"[VolumeControl] Set failed: {exc}")
        else:
            self._current_pct = pct