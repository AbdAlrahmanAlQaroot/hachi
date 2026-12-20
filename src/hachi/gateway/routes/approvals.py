"""The ``/approvals`` routes: list pending permission requests and resolve one."""

from __future__ import annotations

import secrets
from collections.abc import Callable, Sequence
from typing import Any, Literal, cast

from fastapi import APIRouter, HTTPException, Request, params

from hachi.core.security import PermissionDecision, get_approval_registry
from hachi.gateway.control_plane import GatewayControlPlane
from hachi.gateway.schemas.approvals import ApprovalActionRequest

_APPROVALS_AVAILABLE = True


def _is_approval_visible(
    control_plane: GatewayControlPlane,
    session_id: object,
    caller_hash: str,
) -> bool:
    """Return True when the caller may view a pending approval (BB-252)."""
    if not isinstance(session_id, str) or not session_id:
        return True
    owner = control_plane.get_session_owner(session_id)
    return owner is None or secrets.compare_digest(owner, caller_hash)


def _add_list_route(
    approvals_router: APIRouter,
    control_plane: GatewayControlPlane,
    _require_auth: Callable[[Request], str | None],
) -> None:
    """Add the route that lists pending permission requests."""

    @approvals_router.get("")
    async def get_approvals(request: Request) -> Any:
        """List pending permission requests visible to the authenticated caller.

        Returns:
            A JSON object ``{"pending": [...]}`` with unresolved requests from the
            approval registry scoped to sessions the caller owns (plus unbound or
            legacy ownerless requests). Each entry includes ``expiresAt``, an
            ISO-8601 timestamp the frontend uses for its countdown timer.
        """
        if not _APPROVALS_AVAILABLE:
            raise HTTPException(
                status_code=503,
                detail="Approvals module is not available.",
            )
        import datetime as _dt

        caller_hash = _require_auth(request)
        # Annotate each pending request with a conservative expiresAt.
        # The real per-request timeout is tracked inside RegistryApprover; here
        # we use a 60 s window that covers the default approval timeout.  Forward-
        # compatible: if the registry ever adds expiresAt itself, we skip injection.
        _default_ttl_s = 60
        _now = _dt.datetime.now(_dt.UTC)
        _expires_at = (_now + _dt.timedelta(seconds=_default_ttl_s)).isoformat()
        pending = get_approval_registry().list_pending()
        if caller_hash is not None:
            pending = [
                item
                for item in pending
                if _is_approval_visible(control_plane, item.get("session_id"), caller_hash)
            ]
        for item in pending:
            if "expiresAt" not in item:
                item["expiresAt"] = _expires_at
        return {"pending": pending}


def _add_decision_route(
    approvals_router: APIRouter,
    _require_auth: Callable[[Request], str | None],
    _check_session_ownership: Callable[[str, str | None], None],
) -> None:
    """Add the route that resolves a pending permission request."""

    @approvals_router.post("/{request_id}")
    async def post_approval_decision(
        request_id: str,
        payload: ApprovalActionRequest,
        request: Request,
    ) -> Any:
        """Resolve a pending permission request owned by the caller.

        Args:
            request_id: The opaque ID from the pending-request list.
            payload: ``{"action": "approve"|"deny"|"allow_once", "rationale": "..."}``
            request: Incoming FastAPI request used for caller ownership checks.

        Returns:
            ``{"resolved": true}`` on success.

        Raises:
            403: When ``request_id`` belongs to a session owned by another caller.
            404: When ``request_id`` is not found in the registry.
            422: When ``action`` is not a valid :class:`PermissionDecision` action.
        """
        if not _APPROVALS_AVAILABLE:
            raise HTTPException(
                status_code=503,
                detail="Approvals module is not available.",
            )
        caller_hash = _require_auth(request)
        registry = get_approval_registry()
        session_id = registry.get_session_id(request_id)
        if isinstance(session_id, str) and session_id:
            _check_session_ownership(session_id, caller_hash)
        valid_actions = {"approve", "deny", "allow_once"}
        if payload.action not in valid_actions:
            raise HTTPException(
                status_code=422,
                detail=f"action must be one of: {', '.join(sorted(valid_actions))}",
            )
        # The check above limits action to valid_actions, the PermissionDecision literals.
        action = cast(Literal["approve", "deny", "allow_once"], payload.action)
        decision = PermissionDecision(action=action, rationale=payload.rationale)
        resolved = registry.resolve(request_id, decision)
        if not resolved:
            raise HTTPException(status_code=404, detail=f"Unknown request_id: {request_id}")
        return {"resolved": True}


def build_approvals_router(
    control_plane: GatewayControlPlane,
    _require_auth: Callable[[Request], str | None],
    protected_dependencies: Sequence[params.Depends],
    _check_session_ownership: Callable[[str, str | None], None],
) -> APIRouter:
    """Build the approvals router, with its handlers bound to what create_gateway_app passes in."""
    # UC-PERM-006: Approvals inbox REST surface.
    # These endpoints expose the pending-permission queue so that the web
    # companion and other clients can approve/deny agent actions.
    # Both routes are protected by the same auth dependency and C1 ownership checks
    # as sessions, runs, and interactions (BB-252).
    approvals_router = APIRouter(
        prefix="/approvals", tags=["approvals"], dependencies=protected_dependencies
    )
    _add_list_route(approvals_router, control_plane, _require_auth)
    _add_decision_route(approvals_router, _require_auth, _check_session_ownership)
    return approvals_router
