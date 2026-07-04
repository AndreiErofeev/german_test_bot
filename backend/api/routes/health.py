from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from backend.core.db import check_db_connection

router = APIRouter()


@router.get("/healthz")
async def healthz(db_ok: bool = Depends(check_db_connection)):
    if not db_ok:
        return JSONResponse(status_code=503, content={"status": "error", "db": "unreachable"})
    return {"status": "ok", "db": "ok"}
