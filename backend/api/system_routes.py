import platform
import logging

from fastapi import APIRouter

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/resources")
async def system_resources():
    """硬件与运行环境诊断（边缘计算部署自检用）"""
    info: dict = {
        "platform": {
            "os": platform.system(),
            "os_version": platform.release(),
            "machine": platform.machine(),
            "python": platform.python_version(),
        },
        "cpu": {"percent": None, "cores": None},
        "memory": {"used_gb": None, "total_gb": None},
        "disk": {"free_gb": None},
        "gpu": {"available": False, "name": None, "device": None},
        "capabilities": {},
    }

    # psutil（可选）
    try:
        import psutil  # type: ignore

        vm = psutil.virtual_memory()
        info["cpu"]["percent"] = psutil.cpu_percent(interval=0.1)
        info["cpu"]["cores"] = psutil.cpu_count(logical=True)
        info["memory"]["used_gb"] = round((vm.total - vm.available) / 1024**3, 2)
        info["memory"]["total_gb"] = round(vm.total / 1024**3, 2)
        info["disk"]["free_gb"] = round(psutil.disk_usage(".").free / 1024**3, 2)
    except ImportError:
        pass
    except Exception as e:
        logger.debug(f"psutil读取失败: {e}")

    # GPU
    device = "cpu"
    try:
        import torch  # type: ignore

        if torch.cuda.is_available():
            info["gpu"] = {"available": True, "name": torch.cuda.get_device_name(0), "device": "cuda"}
            info["gpu"]["vram_total_gb"] = round(torch.cuda.get_device_properties(0).total_memory / 1024**3, 2)
            device = "cuda"
        elif getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            info["gpu"] = {"available": True, "name": "Apple Silicon (MPS)", "device": "mps"}
            device = "mps"
    except ImportError:
        pass
    except Exception as e:
        logger.debug(f"torch读取失败: {e}")

    # 本地模型能力
    from services.voxcpm_service import VOXCPM_AVAILABLE

    info["capabilities"] = {
        "voxcpm_voice_clone": VOXCPM_AVAILABLE,
        "livekit_realtime": _livekit_ok(),
        "local_torch_models": info["gpu"]["available"],
    }
    info["gpu"]["device"] = device
    return info


def _livekit_ok() -> bool:
    try:
        import livekit  # type: ignore  # noqa: F401

        return True
    except ImportError:
        return False
