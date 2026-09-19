"""
Coleta as configurações da máquina: CPU, placa-mãe, BIOS, RAM, discos, GPU e SO.

CPU/RAM/discos básicos vêm do psutil e do módulo platform, que o projeto já usa.
Placa-mãe, BIOS e GPU não têm equivalente em nenhum dos dois — só o WMI expõe
esses dados no Windows —, então essa parte roda via PowerShell (Get-CimInstance)
em vez de trazer uma dependência nova (pywin32/wmi) só para três consultas.

As cinco consultas WMI vão num único script, não uma chamada por classe: cada
processo powershell.exe novo custa ~150-250 ms para subir, e a soma delas
dominaria o tempo total desta função.
"""
from __future__ import annotations

import json
import platform
import subprocess
from dataclasses import dataclass, field

import psutil

_PS_SCRIPT = (
    "@{"
    "cpu=(Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,"
    "NumberOfLogicalProcessors,MaxClockSpeed);"
    "board=(Get-CimInstance Win32_BaseBoard | Select-Object Manufacturer,Product);"
    "bios=(Get-CimInstance Win32_BIOS | Select-Object Manufacturer,SMBIOSBIOSVersion);"
    "gpu=@(Get-CimInstance Win32_VideoController | Select-Object Name,AdapterRAM,"
    "DriverVersion);"
    "disks=@(Get-CimInstance Win32_DiskDrive | Select-Object Model,Size,InterfaceType);"
    "os=(Get-ItemProperty 'HKLM:\\SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion' | "
    "Select-Object ProductName,DisplayVersion,CurrentBuildNumber,UBR,EditionID)"
    "} | ConvertTo-Json -Depth 4 -Compress"
)


@dataclass
class DiscoInfo:
    modelo: str
    tamanho: int          # bytes
    interface: str


@dataclass
class GpuInfo:
    nome: str
    memoria: int           # bytes, 0 se não informado


@dataclass
class SystemInfo:
    # sistema operacional
    so: str = ""                # nome amigável, ex.: "Windows 11 Home Single Language"
    versao_exibicao: str = ""   # ex.: "25H2" — o que a Microsoft chama de "versão"
    edicao: str = ""            # ex.: "CoreSingleLanguage"
    build: str = ""             # ex.: "26200.9457" (build.UBR)
    arquitetura: str = ""       # ex.: "64 bits (x64)"
    hostname: str = ""

    # CPU
    cpu_nome: str = ""
    cpu_nucleos_fisicos: int = 0
    cpu_nucleos_logicos: int = 0
    cpu_freq_mhz: float = 0.0

    # placa-mãe / BIOS
    placa_mae_fabricante: str = ""
    placa_mae_modelo: str = ""
    bios_fabricante: str = ""
    bios_versao: str = ""

    # memória
    ram_total: int = 0     # bytes

    # discos e GPUs
    discos: list[DiscoInfo] = field(default_factory=list)
    gpus: list[GpuInfo] = field(default_factory=list)


def _consultar_wmi() -> dict:
    """
    Roda o script PowerShell combinado e devolve o JSON já decodificado.

    Uma classe WMI ausente ou vazia (VM sem placa de vídeo dedicada, por exemplo)
    não vira exceção — Get-CimInstance simplesmente devolve nada para aquela
    chave, e as funções abaixo já tratam campos vazios/ausentes como "não sei".
    """
    resultado = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", _PS_SCRIPT],
        capture_output=True, text=True, timeout=15,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if resultado.returncode != 0 or not resultado.stdout.strip():
        return {}
    try:
        return json.loads(resultado.stdout)
    except json.JSONDecodeError:
        return {}


def coletar() -> SystemInfo:
    """Reúne as configurações da máquina. Custa ~1-2 s por causa do PowerShell."""
    info = SystemInfo()

    # Fallback via platform: preenche algo mesmo se a leitura do registro (abaixo)
    # falhar. win32_ver()[0] já distingue "10" de "11" — a versão do kernel
    # (10.0.xxxxx) é a mesma para as duas, então platform.version() não serve
    # para isso sozinho.
    release = platform.win32_ver()[0] if hasattr(platform, "win32_ver") else ""
    info.so = f"Windows {release}".strip() if release else platform.system()
    info.build = platform.win32_ver()[1] if hasattr(platform, "win32_ver") else ""
    # bits do interpretador Python, não da CPU — mas em Python de 64 bits (o único
    # caso comum hoje) equivale à arquitetura do SO, que é o que se quer mostrar.
    bits = platform.architecture()[0].replace("bit", " bits")
    info.arquitetura = f"{bits} ({platform.machine()})"
    info.hostname = platform.node()

    info.cpu_nucleos_fisicos = psutil.cpu_count(logical=False) or 0
    info.cpu_nucleos_logicos = psutil.cpu_count(logical=True) or 0
    freq = psutil.cpu_freq()
    if freq:
        info.cpu_freq_mhz = freq.max or freq.current or 0.0
    info.cpu_nome = platform.processor()

    info.ram_total = psutil.virtual_memory().total

    dados = _consultar_wmi()

    os_info = dados.get("os") or {}
    if isinstance(os_info, list):
        os_info = os_info[0] if os_info else {}
    if os_info.get("ProductName"):
        info.so = os_info["ProductName"].strip()
    if os_info.get("DisplayVersion"):
        info.versao_exibicao = os_info["DisplayVersion"].strip()
    if os_info.get("EditionID"):
        info.edicao = os_info["EditionID"].strip()
    if os_info.get("CurrentBuildNumber"):
        ubr = os_info.get("UBR")
        info.build = (
            f"{os_info['CurrentBuildNumber']}.{ubr}" if ubr is not None
            else str(os_info["CurrentBuildNumber"])
        )

    cpu = dados.get("cpu") or {}
    if isinstance(cpu, list):
        cpu = cpu[0] if cpu else {}
    if cpu.get("Name"):
        info.cpu_nome = cpu["Name"].strip()
    if cpu.get("NumberOfCores"):
        info.cpu_nucleos_fisicos = cpu["NumberOfCores"]
    if cpu.get("NumberOfLogicalProcessors"):
        info.cpu_nucleos_logicos = cpu["NumberOfLogicalProcessors"]
    if cpu.get("MaxClockSpeed"):
        info.cpu_freq_mhz = float(cpu["MaxClockSpeed"])

    board = dados.get("board") or {}
    if isinstance(board, list):
        board = board[0] if board else {}
    info.placa_mae_fabricante = (board.get("Manufacturer") or "").strip()
    info.placa_mae_modelo = (board.get("Product") or "").strip()

    bios = dados.get("bios") or {}
    if isinstance(bios, list):
        bios = bios[0] if bios else {}
    info.bios_fabricante = (bios.get("Manufacturer") or "").strip()
    info.bios_versao = (bios.get("SMBIOSBIOSVersion") or "").strip()

    gpus = dados.get("gpu") or []
    if isinstance(gpus, dict):
        gpus = [gpus]
    info.gpus = [
        GpuInfo(nome=(g.get("Name") or "Desconhecida").strip(),
                memoria=g.get("AdapterRAM") or 0)
        for g in gpus if g.get("Name")
    ]

    discos_wmi = dados.get("disks") or []
    if isinstance(discos_wmi, dict):
        discos_wmi = [discos_wmi]
    info.discos = [
        DiscoInfo(modelo=(d.get("Model") or "Desconhecido").strip(),
                  tamanho=d.get("Size") or 0,
                  interface=(d.get("InterfaceType") or "").strip())
        for d in discos_wmi
    ]

    return info
