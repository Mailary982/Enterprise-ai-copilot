
import asyncio
import uuid

from sqlalchemy import select

from app.auth.service import create_user
from app.db.session import AsyncSessionLocal
from app.models.business_data import ProjectRisk, RefundCase, SupportIncident
from app.models.tenant import Tenant
from app.models.user import User

TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")

EMAIL = "demo@example.com"
PASSWORD = "DemoPassword123!"
ANALYST_EMAIL = "analyst@example.com"
ANALYST_PASSWORD = "AnalystPassword123!"
VIEWER_EMAIL = "viewer@example.com"
VIEWER_PASSWORD = "ViewerPassword123!"


async def seed() -> None:
    async with AsyncSessionLocal() as session:
        tenant = await session.scalar(select(Tenant).where(Tenant.id == TENANT_ID))
        if tenant is None:
            tenant = Tenant(id=TENANT_ID, name="Demo Tenant", status="active")
            session.add(tenant)
            await session.commit()

        for email, pwd, is_admin, role in [
            (EMAIL, PASSWORD, True, "admin"),
            (ANALYST_EMAIL, ANALYST_PASSWORD, False, "analyst"),
            (VIEWER_EMAIL, VIEWER_PASSWORD, False, "viewer"),
        ]:
            user = await session.scalar(
                select(User).where(User.tenant_id == TENANT_ID, User.email == email)
            )
            if user is None:
                await create_user(
                    session=session,
                    tenant_id=TENANT_ID,
                    email=email,
                    password=pwd,
                    is_admin=is_admin,
                    role=role,
                )
                print(f"Created development user: {email} ({role})")

        existing_refund = await session.scalar(
            select(RefundCase).where(RefundCase.tenant_id == TENANT_ID)
        )
        if existing_refund is None:
            session.add_all(
                [
                    RefundCase(
                        tenant_id=TENANT_ID,
                        customer_name="Acme Global Corp",
                        customer_tier="enterprise",
                        amount_usd=12500.0,
                        reason="Duplicate billing cycle",
                        policy_applied="30-day standard refund policy",
                        exception_granted=False,
                        status="approved",
                    ),
                    RefundCase(
                        tenant_id=TENANT_ID,
                        customer_name="Northstar Logistics",
                        customer_tier="enterprise",
                        amount_usd=8400.0,
                        reason="Late cancellation post-30 days",
                        policy_applied="Executive exception >30 days",
                        exception_granted=True,
                        status="approved",
                    ),
                    RefundCase(
                        tenant_id=TENANT_ID,
                        customer_name="Beacon Retail",
                        customer_tier="standard",
                        amount_usd=950.0,
                        reason="Seat downgrade",
                        policy_applied="14-day standard refund policy",
                        exception_granted=False,
                        status="pending",
                    ),
                ]
            )

        existing_incident = await session.scalar(
            select(SupportIncident).where(SupportIncident.tenant_id == TENANT_ID)
        )
        if existing_incident is None:
            session.add_all(
                [
                    SupportIncident(
                        tenant_id=TENANT_ID,
                        ticket_key="INC-1042",
                        priority="P1",
                        response_minutes=18,
                        sla_target_minutes=30,
                        sla_met=True,
                        summary="Primary EU ingestion queue stall resolved via worker restart.",
                    ),
                    SupportIncident(
                        tenant_id=TENANT_ID,
                        ticket_key="INC-1049",
                        priority="P1",
                        response_minutes=36,
                        sla_target_minutes=30,
                        sla_met=False,
                        summary="Vector index lock contention during bulk re-embedding.",
                    ),
                    SupportIncident(
                        tenant_id=TENANT_ID,
                        ticket_key="INC-1053",
                        priority="P2",
                        response_minutes=75,
                        sla_target_minutes=120,
                        sla_met=True,
                        summary="SSO callback latency spike mitigated.",
                    ),
                ]
            )

        existing_risk = await session.scalar(
            select(ProjectRisk).where(ProjectRisk.tenant_id == TENANT_ID)
        )
        if existing_risk is None:
            session.add_all(
                [
                    ProjectRisk(
                        tenant_id=TENANT_ID,
                        project_name="Enterprise Copilot Rollout",
                        owner="Platform Security",
                        severity="high",
                        likelihood="medium",
                        mitigation_status="in_progress",
                        description=(
                            "Cross-tenant retrieval and prompt-injection guardrails "
                            "require regression gates in CI."
                        ),
                    ),
                    ProjectRisk(
                        tenant_id=TENANT_ID,
                        project_name="SOC2 Audit Readiness",
                        owner="Compliance Ops",
                        severity="medium",
                        likelihood="medium",
                        mitigation_status="open",
                        description=(
                            "Audit log retention policy and S3 lifecycle rules "
                            "pending final sign-off."
                        ),
                    ),
                ]
            )

        await session.commit()
        print("Seeded business analytics data.")


if __name__ == "__main__":
    asyncio.run(seed())
