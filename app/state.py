from typing import Any


services_repository: Any = None
users_repository: Any = None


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