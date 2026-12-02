from app.core.database import SessionLocal
from app.core.security import get_password_hash
from app.modules.user import crud


def create_admin(username: str = "admin", password: str = "admin123") -> None:
    """向 users 表写入/更新管理员账号；可重复运行。"""
    db = SessionLocal()
    try:
        user = crud.get_by_username(db, username)
        if user is None:
            user = crud.create(db, username, get_password_hash(password))
            crud.update(db, user, {"role": "admin"})
            print(f"已创建管理员：{username}")
        else:
            crud.update(db, user, {
                "password_hash": get_password_hash(password),
                "role": "admin",
            })
            print(f"已更新管理员：{username}")
    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
