from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse, RedirectResponse
import os
import datetime
from backend import database

# Initialize database
database.Base.metadata.create_all(bind=database.engine)

app = FastAPI(title="IPQC Dashboard")

# Setup Templates
templates = Jinja2Templates(directory="frontend")

# Include IPQC API routers
from backend import ipqc_data, ipqc_report, oba_data, oba_report
app.include_router(ipqc_data.router, prefix="/api/ipqc/data", tags=["IPQC Data"])
app.include_router(ipqc_report.router, prefix="/api/ipqc/report", tags=["IPQC Report"])
app.include_router(oba_data.router, prefix="/api/oba/data", tags=["OBA Data"])
app.include_router(oba_report.router, prefix="/api/oba/report", tags=["OBA Report"])

# Static files if needed
os.makedirs("static", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# UI Routes
@app.get("/")
async def root():
    return RedirectResponse(url="/ipqc/data")

@app.get("/ipqc/data", response_class=HTMLResponse)
async def get_ipqc_data_page(request: Request):
    return templates.TemplateResponse(request=request, name="ipqc_data.html")

@app.get("/ipqc/report", response_class=HTMLResponse)
async def get_ipqc_report_page(request: Request):
    return templates.TemplateResponse(request=request, name="ipqc_report.html")

@app.get("/oba/data", response_class=HTMLResponse)
async def get_oba_data_page(request: Request):
    return templates.TemplateResponse(request=request, name="oba_data.html")

@app.get("/oba/report", response_class=HTMLResponse)
async def get_oba_report_page(request: Request):
    return templates.TemplateResponse(request=request, name="oba_report.html")

if __name__ == "__main__":
    import uvicorn
    import webbrowser
    import threading
    
    port = int(os.environ.get("PORT", 2223))
    
    # Automatically open the browser after 1.5 seconds if running locally on port 2223
    if port == 2223:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    
    uvicorn.run(app, host="0.0.0.0", port=port)
