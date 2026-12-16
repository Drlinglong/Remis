import os
import sys

# PATCH: Fix for PyInstaller where sys.stdout/stderr can be None
class MockStream:
    def write(self, msg): pass
    def flush(self): pass
    def isatty(self): return False
    def fileno(self): return -1

if sys.stdout is None:
    sys.stdout = MockStream()
if sys.stderr is None:
    sys.stderr = MockStream()

# PANIC LOGGER START
import datetime
import multiprocessing
import os
import json
import urllib.error
import urllib.request

# Add project root to Python path IMMEDIATELY
# This allows us to import system_utils right away
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from scripts.build_profile import get_build_profile, resolve_app_data_dir

def panic_log(msg):
    try:
        path = os.path.join(resolve_app_data_dir(), "startup_panic.log")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.datetime.now()}] {msg}\n")
    except:
        pass

def _fetch_existing_backend_health(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=0.6) as response:
            if response.status != 200:
                return None
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


def run_port_preflight():
    """Prepare the backend port when this module is launched as a server process."""
    try:
        from scripts.app_settings import get_backend_port
        backend_port = get_backend_port()
        existing_health = _fetch_existing_backend_health(backend_port)
        from scripts.utils.backend_identity import is_reusable_backend_health
        if is_reusable_backend_health(existing_health):
            panic_log(
                "Existing backend is healthy and matches current workspace/fingerprint. "
                "Reusing it and exiting new sidecar."
            )
            sys.exit(0)

        trusted_remis_pid = None
        if isinstance(existing_health, dict) and existing_health.get("app") == "remis":
            candidate_pid = existing_health.get("pid")
            if isinstance(candidate_pid, int) and not isinstance(candidate_pid, bool) and candidate_pid > 0:
                trusted_remis_pid = candidate_pid

        from scripts.utils.system_utils import force_free_port, is_port_available
        force_free_port(backend_port, trusted_remis_pid=trusted_remis_pid)
        if not is_port_available(backend_port):
            raise RuntimeError(
                f"Backend port {backend_port} remains occupied after safe Remis cleanup."
            )
    except SystemExit:
        raise
    except Exception as exc:
        panic_log(f"Port preflight failed: {exc}")
        raise

panic_log("=== WEB SERVER STARTUP (LOG_CONFIG=NONE) ===")

import time
import logging
import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

# Get logger for this module
logger_web = logging.getLogger(__name__)
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Import using absolute imports from project root
try:
    panic_log("Importing app_settings...")
    from scripts.app_settings import load_api_keys_to_env
    from scripts.utils import logger, i18n
except Exception as e:
    panic_log(f"Import Failed: {e}")
    raise e


# Load API keys from keyring into environment variables
load_api_keys_to_env()

# Setup logger and i18n BEFORE importing managers that use them
logger.setup_logger()
i18n.load_language() # Load default language

# Initialize Database (Cold Start / Seed Data)
# CRITICAL: This must be called BEFORE importing routers/services which instantiate managers
# that open persistent DB connections, otherwise we get "database is locked" during copy/init.
def initialize_task_center(db_path):
    """Recover Arena runs, then attach the task ledger even if recovery fails."""
    from scripts.core.repositories import model_arena_restart
    from scripts.core.repositories.task_repository import TaskRepository
    from scripts.shared import task_state

    try:
        model_arena_restart.recover_interrupted_arena_runs(db_path)
    except Exception:
        logging.exception("Arena startup recovery failed; continuing task-center initialisation.")
    task_state.configure_repository(TaskRepository(db_path), hydrate=True)


try:
    from scripts.core.db_initializer import initialize_database
    initialize_database()
    from scripts.app_settings import REMIS_DB_PATH

    initialize_task_center(REMIS_DB_PATH)
except Exception as e:
    panic_log(f"INIT CRASH: {e}")


# Declare Routers and Managers (Lazy Load in main block)
from scripts.core.services.backend_lifespan import backend_lifespan

app = FastAPI(
    lifespan=backend_lifespan,
    title="P社Mod本地化工厂 API",
    description="为P社Mod本地化工厂提供Web UI的后端API。",
    version="2.0.17",
)

@app.get("/")
def read_root():
    return {"message": "欢迎使用P社Mod本地化工厂API"}

@app.get("/api/health")
def health_check():
    from scripts.utils.backend_identity import get_backend_identity
    identity = get_backend_identity()
    identity["timestamp"] = time.time()
    return identity

def setup_app_routers():
    """Deferred import and registration of routers to speed up initial boot."""
    panic_log("Including routers...")
    from scripts.routers import (
        projects, project_watches, translation, translation_recovery, glossary, proofreading, docs, tools,
        neologism, validation, config, system, prompts,
        agent_workshop, agent, agent_incremental, agent_batch, agent_glossary_terminology, agent_localization_quality, agent_chinese_conversion,
        tasks, diagnostics,
        model_arena,
        archive_ab_review,
        steam_workshop, agent_steam_workshop, agent_baseline, workshop_publication,
    )
    from scripts.core.feature_policy import mod_archive_enabled
    from scripts.routers.advanced_agent_policy import include_advanced_router
    
    from scripts.routers import game_support, agent_game_support, translation_packages, mars_pipeline, mars_archive_recovery, translation_collections, agent_mars_base_patch
    app.include_router(game_support.router)
    from scripts.routers import agent_probably_stolen
    app.include_router(agent_probably_stolen.router)
    from scripts.routers import agent_probably_stolen_managed
    app.include_router(agent_probably_stolen_managed.router)
    from scripts.routers import agent_provider_reasoning
    app.include_router(agent_provider_reasoning.router)
    from scripts.routers import agent_probably_stolen_install
    app.include_router(agent_probably_stolen_install.router)
    from scripts.routers import agent_probably_stolen_review
    app.include_router(agent_probably_stolen_review.router)
    app.include_router(agent_game_support.router)
    app.include_router(translation_packages.router)
    app.include_router(translation_collections.router)
    app.include_router(mars_pipeline.router)
    include_advanced_router(app, agent_mars_base_patch.router)
    app.include_router(mars_archive_recovery.router)
    app.include_router(projects.router)
    app.include_router(project_watches.router)
    app.include_router(translation.router)
    app.include_router(translation_recovery.router)
    app.include_router(glossary.router)
    app.include_router(proofreading.router)
    app.include_router(agent_workshop.router)
    app.include_router(docs.router)
    app.include_router(tools.router)
    if mod_archive_enabled():
        from scripts.routers import context, context_archive, context_tree_v2, agent_context

        app.include_router(context.router)
        app.include_router(context_archive.router)
        app.include_router(context_tree_v2.router)
        app.include_router(agent_context.router)
    app.include_router(neologism.router)
    app.include_router(validation.router)
    app.include_router(config.router)
    app.include_router(system.router)
    app.include_router(prompts.router)
    app.include_router(agent.router)
    app.include_router(agent_incremental.router)
    include_advanced_router(app, agent_batch.router)
    app.include_router(agent_glossary_terminology.router)
    include_advanced_router(app, agent_localization_quality.router)
    app.include_router(agent_chinese_conversion.router)
    app.include_router(tasks.router)
    app.include_router(diagnostics.router)
    app.include_router(model_arena.router)
    app.include_router(archive_ab_review.router)
    app.include_router(steam_workshop.router)
    app.include_router(workshop_publication.router)
    app.include_router(agent_steam_workshop.router)
    app.include_router(agent_baseline.router)
    if copilot_router_enabled():
        from scripts.routers import copilot

        app.include_router(copilot.router)
    panic_log("Routers included.")


def copilot_router_enabled():
    """Keep the in-development Remis Copilot API out of normal packaged builds."""
    configured = os.getenv("REMIS_ENABLE_COPILOT")
    if configured is not None:
        return configured.strip().lower() in {"1", "true", "yes", "on"}
    if getattr(sys, "frozen", False):
        return get_build_profile().copilot_enabled
    return True

@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()
    
    # 记录请求进入 (Optional)
    # logger_web.info(f"➡️ [REQ] {request.method} {request.url.path}") 

    try:
        response = await call_next(request)
        process_time = (time.time() - start_time) * 1000
        
        # 记录请求完成 (包含状态码和耗时)
        logger_web.info(
            f"✅ [API] {request.method} {request.url.path} "
            f"- Status: {response.status_code} - Time: {process_time:.2f}ms"
        )
        return response
    except Exception as e:
        process_time = (time.time() - start_time) * 1000
        # 记录未捕获的异常 (炸厕所现场)
        logger_web.error(
            f"❌ [ERR] {request.method} {request.url.path} "
            f"- Time: {process_time:.2f}ms - Error: {str(e)}",
            exc_info=True # 打印堆栈信息
        )
        raise e

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "tauri://localhost",
        "http://tauri.localhost",
        "https://tauri.localhost",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Accept", "Content-Type", "Authorization"],
)


def get_frozen_log_config():
    """
    Returns a logging configuration that writes ONLY to a file.
    This bypasses any StreamHandler that might check isatty() on sys.stderr.
    """
    log_file = os.path.join(resolve_app_data_dir(), "logs", "uvicorn_frozen.log")
    os.makedirs(os.path.dirname(log_file), exist_ok=True)

    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {
                "format": "%(asctime)s - %(levelname)s - %(message)s",
                "class": "logging.Formatter", 
            },
            "access": {
                "format": "%(asctime)s - %(levelname)s - %(client_addr)s - \"%(request_line)s\" %(status_code)s",
                "class": "logging.Formatter",
            },
        },
        "handlers": {
            "file": {
                "class": "logging.FileHandler",
                "formatter": "default",
                "filename": log_file,
                "encoding": "utf-8",
                "mode": "a",
            },
            "access_file": {
                "class": "logging.FileHandler",
                "formatter": "access",
                "filename": log_file,
                "encoding": "utf-8",
                "mode": "a",
            },
        },
        "loggers": {
            "uvicorn": {"handlers": ["file"], "level": "INFO", "propagate": False},
            "uvicorn.error": {"handlers": ["file"], "level": "INFO", "propagate": False},
            "uvicorn.access": {"handlers": ["access_file"], "level": "INFO", "propagate": False},
        },
    }

# Load Routers at module level for compatibility with tests and uvicorn imports
setup_app_routers()

if __name__ == "__main__":
    multiprocessing.freeze_support()
    run_port_preflight()
    
    # Specific entry point for the frozen application (PyInstaller)
    import uvicorn
    import uvicorn.logging

    try:
        panic_log("Starting Uvicorn Server...")
        from scripts.app_settings import get_backend_port
        server_config = uvicorn.Config(
            app, 
            host="127.0.0.1", 
            port=get_backend_port(),
            log_config=None,
            reload=not getattr(sys, 'frozen', False)
        )
        server = uvicorn.Server(server_config)
        server.run()
    except Exception as e:
        if 'panic_log' in globals():
            panic_log(f"Uvicorn Crashed: {e}")
        raise e
