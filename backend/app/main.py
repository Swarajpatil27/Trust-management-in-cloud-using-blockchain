from datetime import datetime, timezone
from fastapi import FastAPI, Depends, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .chain_service import chain_service
from .storage_service import storage_service
from .trust_engine import get_trust_thresholds
from .realtime import realtime_manager
from .services.event_service import (
    seed_initial_data,
    record_event_and_recompute_trust,
    create_security_alert,
    get_user_current_score,
    build_user_out,
    serialize_file,
    get_entity_trust_summary,
)
from .routers import auth_router, files_router, trust_router, admin_router

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Encrypted Cloud Storage with On-Chain Access Control & Dynamic Beta Reputation Trust Engine",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Module Routers
app.include_router(auth_router)
app.include_router(files_router)
app.include_router(trust_router)
app.include_router(admin_router)


@app.on_event("startup")
def on_startup():
    seed_initial_data()


@app.get("/health", tags=["System Health"])
def health_check(db: Session = Depends(get_db)):
    return {
        "status": "healthy",
        "blockchain_connected": chain_service.is_live_chain(),
        "contract_address": chain_service.contract_address,
        "s3_bucket": storage_service.bucket_name,
        "s3_online": storage_service.s3_online,
        "thresholds": get_trust_thresholds(db),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await realtime_manager.connect(websocket)
    try:
        await websocket.send_json(
            {
                "channel": "connected",
                "message": "Connected to TrustCloud Real-Time Telemetry Stream",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_json({"channel": "pong"})
    except WebSocketDisconnect:
        realtime_manager.disconnect(websocket)
    except Exception:
        realtime_manager.disconnect(websocket)
