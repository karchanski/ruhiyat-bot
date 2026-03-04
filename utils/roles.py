def is_admin_role(user) -> bool:
    return bool(user and user.role in {"admin", "mario"})


def is_mario(user) -> bool:
    return bool(user and user.role == "mario")
