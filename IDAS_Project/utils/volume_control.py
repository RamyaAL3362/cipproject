"""
utils/volume_control.py
"""

import platform
import subprocess
import time

_WINDOWS = platform.system() == "Windows"

_PYCAW_OK = False
_pycaw_endpoint = None

if _WINDOWS:
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        _devices   = AudioUtilities.GetSpeakers()
        _interface = _devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        _pycaw_endpoint = cast(_interface, POINTER(IAudioEndpointVolume))
        _PYCAW_OK  = True
    except Exception:
        _PYCAW_OK  = False
        _pycaw_endpoint = None

_PS_TYPE_DEF = r"""
Add-Type -TypeDefinition @"
using System.Runtime.InteropServices;
[Guid("5CDF2C82-841E-4546-9722-0CF74078229A"),
 InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IAudioEndpointVolume {
    int _VtblGap1_6();
    int SetMasterVolumeLevelScalar(float fLevel, System.Guid pguidEventContext);
    int _VtblGap2_1();
    int GetMasterVolumeLevelScalar(out float pfLevel);
}
[Guid("D666063F-1587-4E43-81F1-B948E807363F"),
 InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDevice {
    int Activate([MarshalAs(UnmanagedType.LPStruct)] System.Guid iid,
                 int dwClsCtx,
                 System.IntPtr pActivationParams,
                 [MarshalAs(UnmanagedType.IUnknown)] out object ppInterface);
}
[Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"),
 InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
interface IMMDeviceEnumerator {
    int EnumAudioEndpoints(int dataFlow, int dwStateMask, out System.IntPtr ppDevices);
    int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice ppEndpoint);
}
[ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
class MMDeviceEnumeratorComObject {}
public class IdasAudio {
    static IAudioEndpointVolume Vol() {
        var en = new MMDeviceEnumeratorComObject() as IMMDeviceEnumerator;
        IMMDevice dev = null;
        en.GetDefaultAudioEndpoint(0, 1, out dev);
        object epv = null;
        dev.Activate(typeof(IAudioEndpointVolume).GUID, 23, System.IntPtr.Zero, out epv);
        return epv as IAudioEndpointVolume;
    }
    public static void SetVolume(float level) {
        Vol().SetMasterVolumeLevelScalar(level, System.Guid.Empty);
    }
    public static float GetVolume() {
        float v = -1; Vol().GetMasterVolumeLevelScalar(out v); return v;
    }
}
"@ -ErrorAction SilentlyContinue
"""

def _ps_set_volume(pct):
    if not _WINDOWS:
        return False
    scalar = max(0.0, min(1.0, pct / 100.0))
    script = _PS_TYPE_DEF + f"\n[IdasAudio]::SetVolume({scalar}f)"
    try:
        result = subprocess.run(
            ["powershell", "-NonInteractive", "-NoProfile",
             "-WindowStyle", "Hidden", "-Command", script],
            capture_output=True, timeout=3,
        )
        return result.returncode == 0
    except Exception:
        return False

def _ps_get_volume():
    if not _WINDOWS:
        return -1
    script = _PS_TYPE_DEF + "\n[IdasAudio]::GetVolume()"
    try:
        result = subprocess.run(
            ["powershell", "-NonInteractive", "-NoProfile",
             "-WindowStyle", "Hidden", "-Command", script],
            capture_output=True, timeout=3, text=True,
        )
        return int(round(float(result.stdout.strip()) * 100))
    except Exception:
        return -1


class SystemVolumeController:

    def __init__(self, normal_pct=100, conversation_pct=30, hold_seconds=3.0):
        self.normal_pct       = max(0, min(100, normal_pct))
        self.conversation_pct = max(0, min(100, conversation_pct))
        self.hold_seconds     = hold_seconds

        self._current_pct      = -1
        self._saved_pct        = -1
        self._last_speech_time = 0.0
        self._lowered          = False

        if _PYCAW_OK:
            self._backend = "pycaw"
            self._saved_pct = self._read_pct()
            print(f"[VolumeControl] pycaw backend ready. Current: {self._saved_pct}%  Conversation level: {self.conversation_pct}%")
        elif _WINDOWS:
            test = _ps_get_volume()
            if test >= 0:
                self._backend     = "powershell"
                self._saved_pct   = test
                self._current_pct = test
                print(f"[VolumeControl] PowerShell backend ready. Current: {self._saved_pct}%  Conversation level: {self.conversation_pct}%")
            else:
                self._backend = "none"
                print("[VolumeControl] WARNING: volume control unavailable. Run:  pip install pycaw comtypes")
        else:
            self._backend = "none"
            print("[VolumeControl] Non-Windows — volume control disabled.")

    def update(self, audio_context):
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

    def restore_and_close(self):
        if self._saved_pct >= 0:
            self._set_pct(self._saved_pct)
            print(f"[VolumeControl] Volume restored to {self._saved_pct}%.")

    @property
    def is_lowered(self):
        return self._lowered

    @property
    def current_pct(self):
        return self._current_pct

    def _read_pct(self):
        if self._backend == "pycaw" and _pycaw_endpoint is not None:
            try:
                return int(round(_pycaw_endpoint.GetMasterVolumeLevelScalar() * 100))
            except Exception:
                pass
        if self._backend == "powershell":
            return _ps_get_volume()
        return self.normal_pct

    def _set_pct(self, pct):
        pct = max(0, min(100, pct))
        if pct == self._current_pct:
            return
        success = False

        if self._backend == "pycaw" and _pycaw_endpoint is not None:
            try:
                _pycaw_endpoint.SetMasterVolumeLevelScalar(pct / 100.0, None)
                success = True
            except Exception as exc:
                print(f"[VolumeControl] pycaw error: {exc}")

        elif self._backend == "powershell":
            success = _ps_set_volume(pct)

        if success or self._backend == "none":
            self._current_pct = pct
            if success:
                label = "LOWERED" if pct < self.normal_pct else "RESTORED"
                print(f"[VolumeControl] Volume -> {pct}%  [{label}]")