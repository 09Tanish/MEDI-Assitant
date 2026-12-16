"""
ORM guard shared by governed configuration tables (PR 7): once a configuration row has left `draft`,
its content columns cannot be changed through the application. A change is a new version, and the
checksum is re-verified at every use (clinical/governance.Registry). Kept free of service imports so
model modules can use it without import cycles.
"""

from __future__ import annotations

from sqlalchemy import event, inspect


def protect_reviewed(model, key: str, frozen: tuple[str, ...]) -> None:
    """Refuse ORM changes to the `frozen` columns of a row whose status is no longer `draft`."""

    @event.listens_for(model, "before_update")
    def _reviewed_configurations_are_immutable(_mapper, _conn, target):
        state = inspect(target)
        status_hist = state.attrs.status.history
        previous_status = status_hist.deleted[0] if status_hist.deleted else target.status
        if previous_status == "draft":
            return
        for name in frozen:
            if state.attrs[name].history.has_changes():
                raise PermissionError(f"{model.__tablename__} {getattr(target, key)} v{target.version} is "
                                      f"{previous_status}; its content cannot be modified")
