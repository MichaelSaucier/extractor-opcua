from pathlib import Path
from fastapi import APIRouter, FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.core.config import settings
from fastapi.middleware.cors import CORSMiddleware
from app.api.endpoints import tests
from app.api.endpoints import opcua_settings
from app.api.endpoints import health

root_router = APIRouter()
app = FastAPI(  title="Transpara OPC UA Extractor", 
                version=settings.VERSION,
                root_path=settings.BASE_PATH
                )

@root_router.get("/", status_code=200, include_in_schema=False)
async def root():
        return RedirectResponse(url=f'{settings.BASE_PATH}/docs')


app.include_router(tests.router)
app.include_router(opcua_settings.router)
app.include_router(health.router)
app.include_router(root_router)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)