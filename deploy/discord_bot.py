#!/usr/bin/env python3
"""Run the local Fusion deployment Discord bot."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import secrets
import subprocess
import tempfile
from pathlib import Path
from urllib.error import URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

import discord
from discord import app_commands

# launchd starts agents with PATH=/usr/bin:/bin:/usr/sbin:/sbin, so docker/ngrok are not found.
os.environ["PATH"] = os.pathsep.join(
    [os.environ.get("PATH", ""), "/usr/local/bin", "/opt/homebrew/bin", str(Path.home() / ".docker/bin")]
)

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
DEPLOY_SCRIPT = ROOT / "deploy" / "fusion-deploy.sh"
COMPOSE_PROJECT = "merge-simpson"
TUNNEL_API = "http://127.0.0.1:4040/api/tunnels"
log = logging.getLogger("fusion-bot")
URL_PATTERN = re.compile(r"Swagger: (https://\S+/docs)")


def load_env_file() -> dict[str, str]:
    values = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text().splitlines():
            if line and not line.lstrip().startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                values[key] = value
    return values


def write_api_key(api_key: str) -> None:
    lines = ENV_FILE.read_text().splitlines() if ENV_FILE.exists() else []
    replaced = False
    for index, line in enumerate(lines):
        if line.partition("=")[0] == "FUSION_API_KEY":
            lines[index] = f"FUSION_API_KEY={api_key}"
            replaced = True
            break
    if not replaced:
        lines.insert(0, f"FUSION_API_KEY={api_key}")
    content = "\n".join(lines) + "\n"
    fd, temporary_name = tempfile.mkstemp(prefix=".fusion-env-", dir=ROOT)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w") as temporary:
            temporary.write(content)
        os.replace(temporary_name, ENV_FILE)
    except BaseException:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def clear_api_key() -> None:
    write_api_key("")


def fusion_port() -> int:
    port = int(load_env_file().get("FUSION_HTTP_PORT", "8080"))
    if not 1 <= port <= 65535:
        raise ValueError("FUSION_HTTP_PORT must be between 1 and 65535")
    return port


def tunnel_matches_port(tunnel: dict, port: int) -> bool:
    address = tunnel.get("config", {}).get("addr", "")
    parsed = urlparse(address if "://" in address else "//" + address)
    return address == str(port) or parsed.port == port


def close_fusion_tunnels(port: int) -> int:
    request = Request(TUNNEL_API, headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=5) as response:
            tunnels = json.load(response).get("tunnels", [])
    except URLError as error:
        if isinstance(error.reason, ConnectionRefusedError):
            return 0  # ngrok agent not running: nothing to close
        raise
    removed = 0
    for tunnel in tunnels:
        if tunnel_matches_port(tunnel, port):
            name = tunnel.get("name")
            if not name:
                continue
            request = Request(f"{TUNNEL_API}/{quote(name, safe='')}", method="DELETE")
            with urlopen(request, timeout=5):
                pass
            removed += 1
    return removed


def log_result(name: str, result: subprocess.CompletedProcess, secret: str = "") -> None:
    output = (result.stdout or "") + (result.stderr or "")
    if secret:
        output = output.replace(secret, "[redacted]")
    log.info("%s exit=%s\n%s", name, result.returncode, tail(output, 4000))


def tail(text: str, limit: int = 1200) -> str:
    return text.strip()[-limit:]


async def deploy() -> tuple[str | None, str]:
    api_key = secrets.token_hex(32)
    try:
        write_api_key(api_key)
        result = await asyncio.to_thread(
            subprocess.run,
            ["bash", str(DEPLOY_SCRIPT)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as error:
        return None, f"배포 실행 실패: {error}"

    log_result("deploy", result, api_key)
    if result.returncode:
        detail = tail(result.stderr or result.stdout).replace(api_key, "[redacted]")
        return None, "배포 실패 (API 키는 공개하지 않았습니다)." + (f"\n```\n{detail}\n```" if detail else "")

    match = URL_PATTERN.search(result.stdout)
    if not match:
        return None, "배포 명령은 끝났지만 HTTPS 주소를 찾지 못했습니다. 키는 공개하지 않았습니다."
    swagger_url = match.group(1)
    base_url = swagger_url.removesuffix("/docs")
    return api_key, f"배포 완료\n주소: {base_url}\nSwagger: {swagger_url}"


async def stop_deployment() -> str:
    try:
        port = fusion_port()
        result = await asyncio.to_thread(
            subprocess.run,
            ["docker", "compose", "--project-name", COMPOSE_PROJECT, "--env-file", str(ENV_FILE), "down"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
    except (OSError, ValueError) as error:
        return f"배포 종료 실패: {error}"

    log_result("compose down", result)
    if result.returncode:
        detail = tail(result.stderr or result.stdout)
        return "Docker Compose 종료 실패." + (f"\n```\n{detail}\n```" if detail else "")

    try:
        clear_api_key()
    except OSError as error:
        key_status = f"\nAPI 키 파일 정리 실패: {error}"
    else:
        key_status = "\nAPI 키를 비웠습니다. 다음 배포 때 새 키가 발급됩니다."

    try:
        removed = await asyncio.to_thread(close_fusion_tunnels, port)
        tunnel_status = f"\nFusion ngrok 터널 {removed}개 종료"
    except (OSError, URLError, ValueError) as error:
        tunnel_status = f"\nngrok 터널 정리 확인 실패: {error}"

    return f"Fusion 배포를 종료했습니다. 데이터 볼륨은 보존했습니다.{key_status}{tunnel_status}"


def main() -> None:
    values = load_env_file()
    token = os.environ.get("DISCORD_BOT_TOKEN") or values.get("DISCORD_BOT_TOKEN", "")
    guild_value = os.environ.get("DISCORD_GUILD_ID") or values.get("DISCORD_GUILD_ID", "")
    allowed_value = os.environ.get("DISCORD_ALLOWED_USER_IDS") or values.get("DISCORD_ALLOWED_USER_IDS", "")
    if not token or not guild_value or not allowed_value:
        raise SystemExit("Set DISCORD_BOT_TOKEN, DISCORD_GUILD_ID, and DISCORD_ALLOWED_USER_IDS in .env")

    guild_id = int(guild_value)
    allowed_users = {int(item.strip()) for item in allowed_value.split(",") if item.strip()}
    if not allowed_users:
        raise SystemExit("DISCORD_ALLOWED_USER_IDS must contain at least one Discord user ID")

    guild = discord.Object(id=guild_id)
    intents = discord.Intents.default()
    client = discord.Client(intents=intents)
    tree = app_commands.CommandTree(client)
    operation_lock = asyncio.Lock()

    async def authorized(interaction: discord.Interaction) -> bool:
        if interaction.guild_id == guild_id and interaction.user.id in allowed_users:
            return True
        await interaction.response.send_message("이 서버 또는 사용자에게는 실행 권한이 없습니다.", ephemeral=True)
        return False

    @tree.command(name="배포", description="Fusion을 배포하고 새 API 키와 주소를 출력합니다.")
    async def deploy_command(interaction: discord.Interaction) -> None:
        if not await authorized(interaction):
            return
        if operation_lock.locked():
            await interaction.response.send_message("다른 배포 작업이 진행 중입니다.", ephemeral=True)
            return
        await operation_lock.acquire()
        try:
            await interaction.response.defer(thinking=True, ephemeral=False)
            api_key, message = await deploy()
            if api_key:
                message += f"\nAPI 키: {api_key}"
            await interaction.followup.send(message[:1900])
        finally:
            operation_lock.release()

    @tree.command(name="배포종료", description="Fusion을 종료하고 키와 Fusion ngrok 터널을 정리합니다.")
    async def stop_command(interaction: discord.Interaction) -> None:
        if not await authorized(interaction):
            return
        if operation_lock.locked():
            await interaction.response.send_message("다른 배포 작업이 진행 중입니다.", ephemeral=True)
            return
        await operation_lock.acquire()
        try:
            await interaction.response.defer(thinking=True, ephemeral=False)
            message = await stop_deployment()
            await interaction.followup.send(message[:1900])
        finally:
            operation_lock.release()

    @client.event
    async def on_ready() -> None:
        tree.copy_global_to(guild=guild)
        await tree.sync(guild=guild)
        print(f"Fusion deploy bot ready in guild {guild_id}")

    client.run(token)


if __name__ == "__main__":
    main()
