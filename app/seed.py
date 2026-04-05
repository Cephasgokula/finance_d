from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import get_password_hash
from app.models import FinancialRecord, RecordType, User, UserRole, UserStatus

settings = get_settings()


async def ensure_seed_data(db: AsyncSession) -> None:
    if not settings.enable_seed_data:
        return

    analyst_email = "analyst@company.com"
    viewer_email = "viewer@company.com"

    analyst = await db.scalar(
        select(User).where(User.email == analyst_email, User.is_deleted.is_(False))
    )
    if analyst is None:
        analyst = User(
            name="Anika Analyst",
            email=analyst_email,
            password_hash=get_password_hash("analyst123"),
            role=UserRole.ANALYST,
            status=UserStatus.ACTIVE,
            must_change_password=True,
        )
        db.add(analyst)

    viewer = await db.scalar(
        select(User).where(User.email == viewer_email, User.is_deleted.is_(False))
    )
    if viewer is None:
        viewer = User(
            name="Vikram Viewer",
            email=viewer_email,
            password_hash=get_password_hash("viewer123"),
            role=UserRole.VIEWER,
            status=UserStatus.ACTIVE,
            must_change_password=True,
        )
        db.add(viewer)

    await db.commit()

    existing_record = await db.scalar(
        select(FinancialRecord.id).where(FinancialRecord.is_deleted.is_(False)).limit(1)
    )
    if existing_record is not None:
        return

    admin = await db.scalar(
        select(User).where(
            User.email == settings.default_admin_email.strip().lower(),
            User.is_deleted.is_(False),
        )
    )
    if admin is None:
        return

    today = date.today()
    seed_records = [
        # ── Current month ──────────────────────────────────────────
        {
            "amount": Decimal("185000.00"),
            "type": RecordType.INCOME,
            "category": "Enterprise Sales",
            "date": today - timedelta(days=3),
            "description": "Quarterly renewal from apex banking client",
        },
        {
            "amount": Decimal("22000.00"),
            "type": RecordType.INCOME,
            "category": "Consulting",
            "date": today - timedelta(days=6),
            "description": "Advisory engagement for treasury optimization",
        },
        {
            "amount": Decimal("62000.00"),
            "type": RecordType.EXPENSE,
            "category": "Payroll",
            "date": today - timedelta(days=5),
            "description": "Finance and analytics team payroll",
        },
        {
            "amount": Decimal("8400.00"),
            "type": RecordType.EXPENSE,
            "category": "Infrastructure",
            "date": today - timedelta(days=7),
            "description": "Cloud hosting, observability, and data sync costs",
        },
        {
            "amount": Decimal("13800.00"),
            "type": RecordType.EXPENSE,
            "category": "Marketing",
            "date": today - timedelta(days=4),
            "description": "Conference booth, creative, and campaign spend",
        },
        {
            "amount": Decimal("47000.00"),
            "type": RecordType.INCOME,
            "category": "Partnership Revenue",
            "date": today - timedelta(days=2),
            "description": "Embedded reporting partnership payout",
        },
        # ── 1 month ago ────────────────────────────────────────────
        {
            "amount": Decimal("210000.00"),
            "type": RecordType.INCOME,
            "category": "Enterprise Sales",
            "date": today - timedelta(days=38),
            "description": "New contract signed with regional bank consortium",
        },
        {
            "amount": Decimal("18500.00"),
            "type": RecordType.INCOME,
            "category": "Consulting",
            "date": today - timedelta(days=35),
            "description": "Risk framework assessment for fintech startup",
        },
        {
            "amount": Decimal("9200.00"),
            "type": RecordType.EXPENSE,
            "category": "Software",
            "date": today - timedelta(days=33),
            "description": "Annual SaaS licenses — analytics and BI tooling",
        },
        {
            "amount": Decimal("62000.00"),
            "type": RecordType.EXPENSE,
            "category": "Payroll",
            "date": today - timedelta(days=36),
            "description": "Finance and analytics team payroll",
        },
        {
            "amount": Decimal("5600.00"),
            "type": RecordType.EXPENSE,
            "category": "Travel",
            "date": today - timedelta(days=30),
            "description": "Client site visits — London and Singapore",
        },
        {
            "amount": Decimal("3100.00"),
            "type": RecordType.EXPENSE,
            "category": "Utilities",
            "date": today - timedelta(days=32),
            "description": "Office electricity and internet — Q1 invoice",
        },
        # ── 2 months ago ───────────────────────────────────────────
        {
            "amount": Decimal("175000.00"),
            "type": RecordType.INCOME,
            "category": "Enterprise Sales",
            "date": today - timedelta(days=68),
            "description": "Upsell on existing enterprise analytics license",
        },
        {
            "amount": Decimal("31000.00"),
            "type": RecordType.INCOME,
            "category": "Partnership Revenue",
            "date": today - timedelta(days=65),
            "description": "White-label dashboard revenue share — Feb",
        },
        {
            "amount": Decimal("62000.00"),
            "type": RecordType.EXPENSE,
            "category": "Payroll",
            "date": today - timedelta(days=67),
            "description": "Finance and analytics team payroll",
        },
        {
            "amount": Decimal("14700.00"),
            "type": RecordType.EXPENSE,
            "category": "Marketing",
            "date": today - timedelta(days=60),
            "description": "Digital ad campaigns and brand design refresh",
        },
        {
            "amount": Decimal("7800.00"),
            "type": RecordType.EXPENSE,
            "category": "Infrastructure",
            "date": today - timedelta(days=62),
            "description": "CDN scale-up and security audit infrastructure",
        },
        {
            "amount": Decimal("4200.00"),
            "type": RecordType.EXPENSE,
            "category": "Compliance",
            "date": today - timedelta(days=64),
            "description": "GDPR external compliance review",
        },
        # ── 3 months ago ───────────────────────────────────────────
        {
            "amount": Decimal("198000.00"),
            "type": RecordType.INCOME,
            "category": "Enterprise Sales",
            "date": today - timedelta(days=98),
            "description": "Multi-year deal with insurance group — initial tranche",
        },
        {
            "amount": Decimal("27500.00"),
            "type": RecordType.INCOME,
            "category": "Consulting",
            "date": today - timedelta(days=95),
            "description": "CFO advisory retainer — Q1",
        },
        {
            "amount": Decimal("62000.00"),
            "type": RecordType.EXPENSE,
            "category": "Payroll",
            "date": today - timedelta(days=97),
            "description": "Finance and analytics team payroll",
        },
        {
            "amount": Decimal("11200.00"),
            "type": RecordType.EXPENSE,
            "category": "Infrastructure",
            "date": today - timedelta(days=92),
            "description": "Database migration and backup provisioning",
        },
        {
            "amount": Decimal("6300.00"),
            "type": RecordType.EXPENSE,
            "category": "Travel",
            "date": today - timedelta(days=90),
            "description": "Annual sales kick-off travel and accommodation",
        },
        {
            "amount": Decimal("2900.00"),
            "type": RecordType.EXPENSE,
            "category": "Insurance",
            "date": today - timedelta(days=94),
            "description": "Professional liability insurance — Q1 premium",
        },
        # ── 4 months ago ───────────────────────────────────────────
        {
            "amount": Decimal("162000.00"),
            "type": RecordType.INCOME,
            "category": "Enterprise Sales",
            "date": today - timedelta(days=128),
            "description": "Renewal and tier upgrade — retail banking client",
        },
        {
            "amount": Decimal("19000.00"),
            "type": RecordType.INCOME,
            "category": "Consulting",
            "date": today - timedelta(days=125),
            "description": "Data governance workshop and deliverable",
        },
        {
            "amount": Decimal("62000.00"),
            "type": RecordType.EXPENSE,
            "category": "Payroll",
            "date": today - timedelta(days=127),
            "description": "Finance and analytics team payroll",
        },
        {
            "amount": Decimal("8700.00"),
            "type": RecordType.EXPENSE,
            "category": "Software",
            "date": today - timedelta(days=120),
            "description": "New monitoring stack + alerting platform licences",
        },
        {
            "amount": Decimal("5100.00"),
            "type": RecordType.EXPENSE,
            "category": "Operations",
            "date": today - timedelta(days=122),
            "description": "Office supplies, hardware peripherals, and mail",
        },
        # ── 5 months ago ───────────────────────────────────────────
        {
            "amount": Decimal("143000.00"),
            "type": RecordType.INCOME,
            "category": "Enterprise Sales",
            "date": today - timedelta(days=158),
            "description": "Q3 enterprise pipeline close — asset manager",
        },
        {
            "amount": Decimal("33000.00"),
            "type": RecordType.INCOME,
            "category": "Partnership Revenue",
            "date": today - timedelta(days=155),
            "description": "Revenue share from embedded analytics partner",
        },
        {
            "amount": Decimal("62000.00"),
            "type": RecordType.EXPENSE,
            "category": "Payroll",
            "date": today - timedelta(days=157),
            "description": "Finance and analytics team payroll",
        },
        {
            "amount": Decimal("13400.00"),
            "type": RecordType.EXPENSE,
            "category": "Marketing",
            "date": today - timedelta(days=150),
            "description": "Trade show sponsorship — FinTech Connect Europe",
        },
        {
            "amount": Decimal("6100.00"),
            "type": RecordType.EXPENSE,
            "category": "Infrastructure",
            "date": today - timedelta(days=152),
            "description": "Disaster recovery environment setup",
        },
        {
            "amount": Decimal("3800.00"),
            "type": RecordType.EXPENSE,
            "category": "Compliance",
            "date": today - timedelta(days=154),
            "description": "SOC 2 Type II audit preparation costs",
        },
        # ── 6 months ago ───────────────────────────────────────────
        {
            "amount": Decimal("190000.00"),
            "type": RecordType.INCOME,
            "category": "Enterprise Sales",
            "date": today - timedelta(days=188),
            "description": "Platform license — pension fund operator",
        },
        {
            "amount": Decimal("24000.00"),
            "type": RecordType.INCOME,
            "category": "Consulting",
            "date": today - timedelta(days=185),
            "description": "Regulatory reporting automation consulting",
        },
        {
            "amount": Decimal("62000.00"),
            "type": RecordType.EXPENSE,
            "category": "Payroll",
            "date": today - timedelta(days=187),
            "description": "Finance and analytics team payroll",
        },
        {
            "amount": Decimal("9500.00"),
            "type": RecordType.EXPENSE,
            "category": "Infrastructure",
            "date": today - timedelta(days=182),
            "description": "Redundant cloud region activation",
        },
        {
            "amount": Decimal("4400.00"),
            "type": RecordType.EXPENSE,
            "category": "Travel",
            "date": today - timedelta(days=180),
            "description": "Mid-year team offsite — planning and strategy",
        },
    ]

    for seed_record in seed_records:
        db.add(
            FinancialRecord(
                amount=seed_record["amount"],
                type=seed_record["type"],
                category=seed_record["category"],
                date=seed_record["date"],
                description=seed_record["description"],
                created_by=admin.id,
            )
        )

    await db.commit()
