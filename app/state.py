from typing import Any


services_repository: Any = None
users_repository: Any = None
mcp_keys_repository: Any = None
sessions_repository: Any = None
login_attempts_repository: Any = None


def set_services_repository(repository: Any) -> None:
    global services_repository
    services_repository = repository


def get_services_repository() -> Any:
    if services_repository is None:
        raise RuntimeError("Services repository has not been initialized")
    return services_repository


def set_users_repository(repository: Any) -> None:
    global users_repository
    users_repository = repository


def get_users_repository() -> Any:
    if users_repository is None:
        raise RuntimeError("Users repository has not been initialized")
    return users_repository


def set_mcp_keys_repository(repository: Any) -> None:
    global mcp_keys_repository
    mcp_keys_repository = repository


def get_mcp_keys_repository() -> Any:
    if mcp_keys_repository is None:
        raise RuntimeError("MCP keys repository has not been initialized")
    return mcp_keys_repository


def set_sessions_repository(repository: Any) -> None:
    global sessions_repository
    sessions_repository = repository


def get_sessions_repository() -> Any:
    if sessions_repository is None:
        raise RuntimeError("Sessions repository has not been initialized")
    return sessions_repository


def set_login_attempts_repository(repository: Any) -> None:
    global login_attempts_repository
    login_attempts_repository = repository


def get_login_attempts_repository() -> Any:
    if login_attempts_repository is None:
        raise RuntimeError("Login attempts repository has not been initialized")
    return login_attempts_repository
