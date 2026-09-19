"""Thread para coletar as configurações da máquina sem travar a UI.

A consulta WMI via PowerShell (ver sysinfo.py) custa ~1-2 s para subir o
processo e responder — na thread da UI isso congelaria a janela ao abrir a aba.
"""
from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal

from sysinfo import SystemInfo, coletar


class SysInfoWorker(QThread):
    """Coleta as configurações da máquina em segundo plano."""

    concluido = pyqtSignal(object)   # SystemInfo

    def run(self) -> None:
        try:
            info = coletar()
        except Exception:
            info = SystemInfo()
        self.concluido.emit(info)
