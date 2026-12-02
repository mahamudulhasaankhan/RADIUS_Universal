from sqlalchemy import delete, update
from sqlalchemy.orm import Session

from app.models import (
    CallingStationId,
    DeviceGroup,
    NasPermission,
    RadCheck,
    RadReply,
    RadUser,
    RadUserGroup,
    SiteSettings,
)
from app.utils import generate_nt_hash


class UserValidationError(ValueError):
    pass


def _sync_nt_password(db: Session, username: str, password_hash: str) -> None:
    rows = (
        db.query(RadCheck)
        .filter(RadCheck.username == username, RadCheck.attribute == "NT-Password")
        .order_by(RadCheck.id)
        .all()
    )
    if rows:
        rows[0].op = ":="
        rows[0].value = password_hash
        for duplicate in rows[1:]:
            db.delete(duplicate)
    else:
        db.add(RadCheck(username=username, attribute="NT-Password", op=":=", value=password_hash))


def _move_username_references(db: Session, old: str, new: str) -> None:
    if old == new:
        return

    for row in db.query(NasPermission).filter(NasPermission.username == old).all():
        duplicate = db.query(NasPermission.id).filter(
            NasPermission.username == new,
            NasPermission.devicegroup == row.devicegroup,
        ).first()
        if duplicate:
            db.delete(row)
        else:
            row.username = new

    for row in db.query(CallingStationId).filter(CallingStationId.username == old).all():
        duplicate = db.query(CallingStationId.id).filter(
            CallingStationId.username == new,
            CallingStationId.ipaddress == row.ipaddress,
        ).first()
        if duplicate:
            db.delete(row)
        else:
            row.username = new

    for model in (RadCheck, RadReply, RadUserGroup):
        db.execute(update(model).where(model.username == old).values(username=new))
    # The session factory disables autoflush; flush the coordinated renames before
    # the subsequent duplicate checks query rows under the new username.
    db.flush()


def save_user(
    db: Session,
    *,
    username: str,
    password: str | None,
    is_active: bool,
    full_name: str = "",
    email: str = "",
    phone_number: str = "",
    employee_id: str = "",
    department: str = "",
    nas_permissions: list[str] | None = None,
    calling_station_ids: list[str] | None = None,
    user_id: int | None = None,
) -> RadUser:
    username = username.strip()
    if not username or len(username) > 64:
        raise UserValidationError("Username is required and must be 64 characters or fewer.")
    if password is not None and password and len(password) > 128:
        raise UserValidationError("Password must be 128 characters or fewer.")
    limits = (
        ("Full name", full_name, 255), ("Email", email, 255),
        ("Phone number", phone_number, 20), ("Employee ID", employee_id, 50),
        ("Department", department, 100),
    )
    for label, value, maximum in limits:
        if len((value or "").strip()) > maximum:
            raise UserValidationError(f"{label} must be {maximum} characters or fewer.")

    user = db.get(RadUser, user_id) if user_id is not None else None
    if user_id is not None and user is None:
        raise UserValidationError("User was not found.")
    if user is None and not password:
        raise UserValidationError("Password is required for a new user.")
    duplicate = db.query(RadUser.id).filter(RadUser.username == username)
    if user_id is not None:
        duplicate = duplicate.filter(RadUser.id != user_id)
    if duplicate.first():
        raise UserValidationError("That username already exists.")

    old_username = user.username if user is not None else username
    try:
        if user is None:
            user = RadUser(username=username, password="", is_active=is_active)
            db.add(user)
        else:
            if old_username != username and calling_station_ids is not None:
                db.query(CallingStationId).filter(CallingStationId.username == old_username).delete(synchronize_session=False)
            _move_username_references(db, old_username, username)
            user.username = username

        user.is_active = is_active
        user.full_name = full_name.strip()
        user.email = email.strip()
        user.phone_number = phone_number.strip()
        user.employee_id = employee_id.strip()
        user.department = department.strip()

        if password:
            password_hash = generate_nt_hash(password)
            user.password = password_hash
            db.flush()
            _sync_nt_password(db, username, password_hash)
        elif user_id is not None and not db.query(RadCheck.id).filter(
            RadCheck.username == username, RadCheck.attribute == "NT-Password"
        ).first():
            # Repair a managed account missing its FreeRADIUS credential row.
            _sync_nt_password(db, username, user.password)

        if nas_permissions is not None:
            selected = set(nas_permissions)
            valid_groups = {name for (name,) in db.query(DeviceGroup.name).all()}
            if selected - valid_groups:
                raise UserValidationError("One or more selected NAS groups no longer exist.")
            existing = db.query(NasPermission).filter(NasPermission.username == username).all()
            existing_by_group = {p.devicegroup: p for p in existing}
            for group_name, permission in existing_by_group.items():
                if group_name not in selected:
                    db.delete(permission)
            settings = db.query(SiteSettings).filter(SiteSettings.id == 1).first()
            default_level = settings.default_permission_level if settings else "Mikrotik-Read"
            for group_name in selected:
                if not db.query(NasPermission.id).filter(
                    NasPermission.username == username,
                    NasPermission.devicegroup == group_name,
                ).first():
                    db.add(NasPermission(
                        username=username,
                        devicegroup=group_name,
                        permission_level=default_level or "Mikrotik-Read",
                    ))

        if calling_station_ids is not None:
            station_ids = list(dict.fromkeys(x.strip() for x in calling_station_ids if x.strip()))
            if any(len(value) > 45 for value in station_ids):
                raise UserValidationError("Calling Station ID values must be 45 characters or fewer.")
            db.query(CallingStationId).filter(CallingStationId.username == username).delete(synchronize_session=False)
            db.add_all([CallingStationId(username=username, ipaddress=value) for value in station_ids])

        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise


def set_user_password(db: Session, user_id: int, password: str) -> RadUser:
    user = db.get(RadUser, user_id)
    if user is None:
        raise UserValidationError("User was not found.")
    if not password or len(password) > 128:
        raise UserValidationError("Password is required and must be 128 characters or fewer.")
    try:
        password_hash = generate_nt_hash(password)
        user.password = password_hash
        _sync_nt_password(db, user.username, password_hash)
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise


def delete_user(db: Session, user_id: int) -> str:
    user = db.get(RadUser, user_id)
    if user is None:
        raise UserValidationError("User was not found.")
    username = user.username
    try:
        # Removing a managed user also removes RADIUS auth/reply/group policy,
        # otherwise orphaned credentials could keep the account usable.
        for model in (RadCheck, RadReply, RadUserGroup, NasPermission, CallingStationId):
            db.execute(delete(model).where(model.username == username))
        db.delete(user)
        db.commit()
        return username
    except Exception:
        db.rollback()
        raise
