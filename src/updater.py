import json
import os
import re
import ssl
import subprocess
import tempfile
import urllib.request
from paths import ytdlp_exe_path

GITHUB_RELEASES_API = "https://api.github.com/repos/yisukm24/dlp-yisk/releases/latest"
LOCAL_VERSION = "1.0.1"
INSTALLER_FILENAME = "dlp_yisk_setup.exe"
INSTALLER_SILENT_ARGS = ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]


def _create_ssl_context() -> ssl.SSLContext:
    return ssl.create_default_context()


def _parse_version(version_str: str) -> tuple[tuple[int, ...], int, str]:
    cleaned = str(version_str or "").strip().lstrip("vV")
    core_and_pre = cleaned.split("+", 1)[0]
    if "-" in core_and_pre:
        core_part, pre_part = core_and_pre.split("-", 1)
        is_stable = 0
    else:
        core_part, pre_part = core_and_pre, ""
        is_stable = 1

    nums = tuple(int(n) for n in re.findall(r"\d+", core_part))
    if not nums:
        nums = (0,)
    return nums, is_stable, pre_part.lower()


def _is_newer_version(remote_version: str, current_version: str) -> bool:
    r_nums, r_stable, r_pre = _parse_version(remote_version)
    c_nums, c_stable, c_pre = _parse_version(current_version)
    max_len = max(len(r_nums), len(c_nums))
    r_padded = r_nums + (0,) * (max_len - len(r_nums))
    c_padded = c_nums + (0,) * (max_len - len(c_nums))
    return (r_padded, r_stable, r_pre) > (c_padded, c_stable, c_pre)


def update_ytdlp_binary(log_callback, cancel_event=None, process_callback=None) -> int:
    if cancel_event is not None and cancel_event.is_set():
        return -1

    cmd = [ytdlp_exe_path, "-U"]
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        startupinfo=startupinfo,
        errors='replace',
        shell=False
    )
    if process_callback:
        process_callback(process)

    try:
        while True:
            if cancel_event is not None and cancel_event.is_set():
                from downloader import terminate_process_tree
                terminate_process_tree(process)
                break

            line = process.stdout.readline()
            if not line and process.poll() is not None:
                break
            if line and log_callback:
                log_callback(line.strip())

        process.wait()
        return process.returncode
    finally:
        if process_callback:
            process_callback(None)
        if process.stdout is not None:
            try:
                process.stdout.close()
            except Exception:
                pass


def check_latest_release(current_version: str = LOCAL_VERSION) -> tuple[bool, str, str]:
    ssl_context = _create_ssl_context()
    req = urllib.request.Request(
        GITHUB_RELEASES_API,
        headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    )
    with urllib.request.urlopen(req, timeout=10, context=ssl_context) as response:
        info_release = json.loads(response.read().decode('utf-8'))

    remote_version = info_release.get("tag_name", current_version).strip().lstrip('vV')
    installer_url = ""
    assets = info_release.get("assets", [])
    if isinstance(assets, list):
        for asset in assets:
            name = asset.get("name", "").lower()
            if name == INSTALLER_FILENAME:
                installer_url = asset.get("browser_download_url", "")
                break
        if not installer_url:
            for asset in assets:
                name = asset.get("name", "").lower()
                if name.endswith(".exe"):
                    installer_url = asset.get("browser_download_url", "")
                    break

    has_update = False
    if installer_url:
        has_update = _is_newer_version(remote_version, current_version)

    return has_update, remote_version, installer_url


def download_and_run_updater(installer_url: str) -> None:
    setup_path = os.path.join(tempfile.gettempdir(), INSTALLER_FILENAME)
    ssl_context = _create_ssl_context()
    req_installer = urllib.request.Request(
        installer_url,
        headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    )
    with urllib.request.urlopen(req_installer, timeout=30, context=ssl_context) as response, open(setup_path, 'wb') as out_file:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            out_file.write(chunk)

    if not os.path.exists(setup_path) or os.path.getsize(setup_path) == 0:
        raise RuntimeError("Downloaded installer is empty or missing.")

    subprocess.Popen(
        [setup_path, *INSTALLER_SILENT_ARGS],
        shell=False,
        close_fds=True,
    )
