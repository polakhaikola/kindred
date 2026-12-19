"""Account deletion and data export (day 17).

- DELETE /me: deletes the account and its personal data at once (app/services/accounts.py).
- GET /me/export: everything stored about you, as JSON (PDPA right of access; a first
  version, more is added as features store more).
- GET /account/delete: a public web page on how to delete an account, which Google Play
  requires for apps with accounts.
"""

import html
from datetime import UTC, datetime
from typing import Annotated, Any

import structlog
from fastapi import APIRouter, Depends, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, app_settings, current_user
from app.core.config import Settings
from app.core.db import get_session
from app.models import (
    DataRequest,
    DataRequestKind,
    DataRequestStatus,
    University,
    UserMode,
)
from app.services import accounts, consents, profiles

router = APIRouter(tags=["account"])
log = structlog.get_logger(__name__)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={401: {"description": "not_authenticated"}},
)
def delete_me(
    me: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> Response:
    """Delete your account and personal data now. Every token stops working. This cannot
    be undone; the app asks for confirmation first."""
    user_id = str(me.user.id)
    accounts.delete_account(session, me.user)
    session.commit()
    log.info("account_deleted", user_id=user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me/export", responses={401: {"description": "not_authenticated"}})
def export_me(
    me: Annotated[CurrentUser, Depends(current_user)],
    session: Annotated[Session, Depends(get_session)],
) -> dict[str, Any]:
    """Everything Kindred stores about you, as JSON. Works before consent too."""
    user = me.user
    uni = session.get_one(University, user.university_id)
    profile = profiles.get(session, user)
    now = datetime.now(UTC)
    session.add(
        DataRequest(
            user_id=user.id,
            kind=DataRequestKind.EXPORT,
            status=DataRequestStatus.COMPLETED,
            requested_at=now,
            completed_at=now,
        )
    )
    session.commit()
    return {
        "exported_at": now.isoformat(),
        "account": {
            "email": user.email,
            "university": uni.name,
            "created_at": user.created_at.isoformat(),
        },
        "profile": None
        if profile is None
        else {
            "display_name": profile.display_name,
            "department": profile.department,
            "year_of_study": profile.year_of_study,
            "summary": profile.summary,
            "big_five": {t: getattr(profile, f"big5_{t}") for t in ("o", "c", "e", "a", "n")},
        },
        "tags": [vars(t) for t in profiles.tags_of(session, user)],
        "modes": {
            m.mode.value: m.enabled
            for m in session.scalars(select(UserMode).where(UserMode.user_id == user.id))
        },
        "consents": [
            {
                "purpose": c.purpose.value,
                "policy_version": c.policy_version,
                "confirmed_18_plus": c.confirmed_18_plus,
                "granted_at": c.granted_at.isoformat(),
                "withdrawn_at": c.withdrawn_at.isoformat() if c.withdrawn_at else None,
            }
            for c in consents.history(session, user)
        ],
    }


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Delete your Kindred account</title>
<style>
body{{font:16px/1.6 system-ui,sans-serif;max-width:40rem;margin:2rem auto;padding:0 1rem;
color:#1F1B2E;background:#F6F5FB}}h1{{font-size:1.6rem}}li{{margin:.4rem 0}}
</style>
</head>
<body>
<h1>Delete your Kindred account</h1>
<p>You can delete your account and personal data at any time. Deletion happens at once
and cannot be undone.</p>
<h2>In the app</h2>
<ol>
<li>Open Kindred and go to <b>Profile</b>.</li>
<li>Tap <b>Delete account</b>, read what is deleted, and type DELETE to confirm.</li>
</ol>
<h2>Without the app</h2>
<p>{contact}</p>
<h2>What is deleted</h2>
<p>Your account and email, profile, tags, answers, matches, consents, sign-in sessions and
messages, and the encryption keys that protect your private data. A record that an
erasure was done is kept, with no personal data in it. Reports you made about others are
kept without your name, so moderators can finish them.</p>
</body>
</html>
"""


@router.get("/account/delete", response_class=HTMLResponse, include_in_schema=False)
def deletion_page(settings: Annotated[Settings, Depends(app_settings)]) -> HTMLResponse:
    if settings.privacy_contact_email:
        address = html.escape(settings.privacy_contact_email)
        contact = (
            f'Email <a href="mailto:{address}">{address}</a> from your university address '
            "and ask us to delete your account. We reply within 30 days."
        )
    else:
        contact = (
            "Email the privacy contact address on Kindred's Google Play listing from your "
            "university address and ask us to delete your account. We reply within 30 days."
        )
    return HTMLResponse(PAGE.format(contact=contact))
