"""Entry point — start the Creative Intelligence Engine API server."""

import uvicorn
from intelligence_engine.api.app import app

if __name__ == "__main__":
    uvicorn.run(
        "intelligence_engine.api.app:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info",
    )
