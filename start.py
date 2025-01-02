
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.api.main:app",host='0.0.0.0', port=10007, reload=True, workers=1)