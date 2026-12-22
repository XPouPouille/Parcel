import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import db, settings_store
from .poller import (
    add_package_remote,
    archive_package_remote,
    notify_settings_changed,
    poll_once,
    reset_client,
    run_forever,
)
from .telegram import send_test_message

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("parcel.main")

templates = Jinja2Templates(directory="app/templates")

_poller_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    global _poller_task
    _poller_task = asyncio.create_task(run_forever())
    yield
    if _poller_task:
        _poller_task.cancel()


app = FastAPI(title="Parcel", version="1.0.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/")
def index(request: Request, message: str | None = None):
    packages = db.get_all_packages()
    poll_interval = settings_store.get_runtime_settings()["poll_interval_minutes"]
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "packages": packages,
            "message": message,
            "poll_interval": poll_interval,
        },
    )


@app.post("/packages/add")
async def add_package(
    tracking_number: str = Form(...),
    friendly_name: str = Form(""),
    carrier: str = Form(""),
):
    carrier_id = int(carrier) if carrier.strip() else None
    try:
        await add_package_remote(tracking_number.strip(), friendly_name.strip() or None, carrier_id)
        await poll_once()
        msg = "Colis ajouté."
    except Exception as exc:
        logger.exception("Échec de l'ajout du colis %s", tracking_number)
        msg = f"Échec de l'ajout : {exc}"
    return RedirectResponse(url=f"/?message={msg}", status_code=303)


@app.post("/packages/{tracking_number}/archive")
async def archive_package(tracking_number: str):
    try:
        await archive_package_remote(tracking_number)
        msg = "Colis archivé."
    except Exception as exc:
        logger.exception("Échec de l'archivage du colis %s", tracking_number)
        msg = f"Échec de l'archivage : {exc}"
    return RedirectResponse(url=f"/?message={msg}", status_code=303)


@app.get("/packages/{tracking_number}/history")
def package_history(request: Request, tracking_number: str):
    package = db.get_package(tracking_number)
    if package is None:
        raise HTTPException(status_code=404, detail="Colis introuvable.")
    history = db.get_history(tracking_number)
    return templates.TemplateResponse(
        "history.html",
        {
            "request": request,
            "package": package,
            "history": history,
        },
    )


@app.post("/poll-now")
async def poll_now():
    try:
        changed = await poll_once()
        msg = f"Vérification effectuée, {changed} changement(s)."
    except Exception as exc:
        logger.exception("Échec de la vérification manuelle")
        msg = f"Échec de la vérification : {exc}"
    return RedirectResponse(url=f"/?message={msg}", status_code=303)


@app.get("/settings")
def settings_page(request: Request, message: str | None = None):
    current = settings_store.get_runtime_settings()
    return templates.TemplateResponse(
        "settings.html",
        {
            "request": request,
            "message": message,
            "seventeentrack_email": current["seventeentrack_email"],
            "telegram_chat_id": current["telegram_chat_id"],
            "has_password": bool(current["seventeentrack_password"]),
            "has_telegram_token": bool(current["telegram_bot_token"]),
            "poll_interval_minutes": current["poll_interval_minutes"],
        },
    )


@app.post("/settings")
async def save_settings(
    seventeentrack_email: str = Form(""),
    seventeentrack_password: str = Form(""),
    telegram_bot_token: str = Form(""),
    telegram_chat_id: str = Form(""),
    poll_interval_minutes: str = Form(""),
):
    values = {
        "seventeentrack_email": seventeentrack_email.strip(),
        "seventeentrack_password": seventeentrack_password.strip(),
        "telegram_bot_token": telegram_bot_token.strip(),
        "telegram_chat_id": telegram_chat_id.strip(),
    }

    interval = poll_interval_minutes.strip()
    if interval:
        try:
            interval_value = int(interval)
            if interval_value < 1:
                raise ValueError
        except ValueError:
            return RedirectResponse(
                url="/settings?message=Fréquence invalide (nombre entier de minutes ≥ 1 attendu).",
                status_code=303,
            )
        values["poll_interval_minutes"] = str(interval_value)

    await asyncio.to_thread(settings_store.update_runtime_settings, **values)
    if values["seventeentrack_email"] or values["seventeentrack_password"]:
        await reset_client()
    notify_settings_changed()
    return RedirectResponse(url="/settings?message=Paramètres enregistrés.", status_code=303)


@app.post("/settings/test-telegram")
async def test_telegram():
    ok, detail = await send_test_message()
    prefix = "Test Telegram réussi : " if ok else "Test Telegram échoué : "
    return RedirectResponse(url=f"/settings?message={prefix}{detail}", status_code=303)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}
