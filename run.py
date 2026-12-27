import uvicorn
from twiggy.config import PORT
if __name__=="__main__":uvicorn.run("twiggy.app:app",host="0.0.0.0",port=PORT,log_level="warning")
