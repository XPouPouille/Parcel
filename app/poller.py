import asyncio
import logging
from datetime import datetime, timezone

from aiohttp import ClientSession
from pyseventeentrack import Client

from . import db, settings_store
from .telegram import send_telegram_message

logger = logging.getLogger("parcel.poller")

_client: Client | None = None
_session: ClientSession | None = None
_lock = asyncio.Lock()
_wake_event = asyncio.Event()


def notify_settings_changed() -> None:
    """Réveille immédiatement la boucle de poll (ex. après changement de fréquence)."""
    _wake_event.set()


def _field(pkg, *names, default=None):
    for name in names:
        value = getattr(pkg, name, None)
        if value is not None:
            return value
    return default


def _status_str(pkg) -> str:
    status = pkg.status
    return str(getattr(status, "value", status))


def _event_at_str(pkg) -> str | None:
    ts = getattr(pkg, "timestamp", None)
    if ts is None:
        return None
    isoformat = getattr(ts, "isoformat", None)
    return isoformat() if isoformat else str(ts)


async def _new_client() -> tuple[Client, ClientSession]:
    creds = settings_store.get_runtime_settings()
    session = ClientSession()
    client = Client(session=session)
    await client.profile.login(creds["seventeentrack_email"], creds["seventeentrack_password"])
    return client, session


async def get_client() -> Client:
    global _client, _session
    async with _lock:
        if _client is None:
            _client, _session = await _new_client()
        return _client


async def reset_client() -> None:
    """Force une reconnexion à 17track (par ex. après changement d'identifiants)."""
    global _client, _session
    async with _lock:
        if _session is not None:
            await _session.close()
        _client = None
        _session = None


async def add_package_remote(tracking_number: str, friendly_name: str | None, carrier: int | None) -> None:
    client = await get_client()
    await client.profile.add_package(tracking_number, friendly_name, first_carrier=carrier)


async def archive_package_remote(tracking_number: str) -> None:
    client = await get_client()
    await client.profile.archive_package(tracking_number)
    await asyncio.to_thread(db.mark_archived, tracking_number)


async def poll_once() -> int:
    creds = settings_store.get_runtime_settings()
    if not creds["seventeentrack_email"] or not creds["seventeentrack_password"]:
        logger.warning("Identifiants 17track non configurés (voir la page Réglages), poll ignoré.")
        return 0

    client = await get_client()
    try:
        packages = await client.profile.packages()
    except Exception:
        logger.warning("Échec de récupération des colis, reconnexion à 17track...")
        await reset_client()
        client = await get_client()
        packages = await client.profile.packages()

    changes = 0
    checked_at = datetime.now(timezone.utc).isoformat()
    for pkg in packages:
        tracking_number = pkg.tracking_number
        status = _status_str(pkg)
        info_text = _field(pkg, "info_text", "info")
        location = _field(pkg, "location")
        event_at = _event_at_str(pkg)
        friendly_name = _field(pkg, "friendly_name", default=tracking_number)
        carrier = _field(pkg, "first_carrier")

        previous = await asyncio.to_thread(db.get_package, tracking_number)
        is_new = previous is None
        changed = (not is_new) and (
            previous.get("status") != status or previous.get("info_text") != info_text
        )

        await asyncio.to_thread(
            db.save_package,
            tracking_number,
            friendly_name,
            carrier,
            status,
            info_text,
            location,
            event_at,
            checked_at,
        )

        if changed or is_new:
            await asyncio.to_thread(
                db.add_history, tracking_number, status, info_text, location, event_at
            )

        if changed:
            changes += 1
            await notify_change(previous, friendly_name, tracking_number, status, info_text)

    return changes


async def notify_change(
    previous: dict,
    friendly_name: str,
    tracking_number: str,
    status: str,
    info_text: str | None,
) -> None:
    text = (
        f"\U0001F4E6 <b>{friendly_name}</b>\n"
        f"Statut : {previous.get('status') or '?'} \u2192 <b>{status}</b>\n"
        f"{info_text or ''}\n"
        f"Suivi : {tracking_number}"
    )
    await send_telegram_message(text)


async def run_forever() -> None:
    while True:
        try:
            changed = await poll_once()
            logger.info("Poll 17track terminé : %s changement(s)", changed)
        except Exception:
            logger.exception("Erreur pendant le poll 17track")

        try:
            interval_minutes = int(settings_store.get_runtime_settings()["poll_interval_minutes"])
        except (TypeError, ValueError):
            interval_minutes = 30
        interval_minutes = max(interval_minutes, 1)

        _wake_event.clear()
        try:
            await asyncio.wait_for(_wake_event.wait(), timeout=interval_minutes * 60)
        except asyncio.TimeoutError:
            pass
