import os

import uvicorn

uvicorn.run("web.server:application", host=os.environ.get("HOST", "127.0.0.1"),
            port=int(os.environ.get("PORT", 8420)), log_level="info")
