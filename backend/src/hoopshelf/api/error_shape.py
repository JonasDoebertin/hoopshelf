from fastapi.responses import JSONResponse


def error_response(
    status_code: int,
    code: str,
    params: dict | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "params": params or {}}},
        headers=headers,
    )
