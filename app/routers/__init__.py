from fastapi import APIRouter
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from app.utilities.flash import get_flashed_messages
from app.utilities.timefmt import format_local_datetime
from jinja2 import Environment, FileSystemLoader, select_autoescape
from app.config import get_settings


template_env = Environment(
    loader=FileSystemLoader("app/templates"),
    autoescape=select_autoescape(["html"]),
)
template_env.globals['get_flashed_messages'] = get_flashed_messages
template_env.filters["local_dt"] = format_local_datetime
templates = Jinja2Templates(env=template_env)
static_files = StaticFiles(directory="app/static")

router = APIRouter(tags=["Jinja Based Endpoints"], include_in_schema=get_settings().env.lower() in ["dev","development"])
api_router = APIRouter(tags=["API Endpoints"], prefix="/api")

from . import (
    index,
    login,
    register,
    admin_home,
    user_home,
    users,
    logout,
    server_config,
    board,
    ui_graduate,
    ui_employer,
    ui_admin,
)

api_router.include_router(board.router)